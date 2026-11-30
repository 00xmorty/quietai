#!/usr/bin/env python3
"""Behaviour tests for quietai. Hermetic: fake `defaults`/`plutil`/`sw_vers` on PATH."""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "quietai")


def write_exe(path, body):
    with open(path, "w") as handle:
        handle.write(body)
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)


class FakeHost:
    """A fake macOS: only the three read-only commands quietai may call."""

    def __init__(self, version="27.2", menu=None, writing=None, assistant="0"):
        self.dir = tempfile.mkdtemp(prefix="quietai-test-")
        self.bin = os.path.join(self.dir, "bin")
        os.makedirs(self.bin)
        self.state = os.path.join(self.dir, "state")
        self.menu = menu
        self.assistant = assistant
        self.write_exe("sw_vers",
                       '#!/bin/sh\n[ "$1" = "-productVersion" ] && echo "%s" || exit 1\n' % version)
        self.render_defaults()
        self.set_writing(writing)

    def write_exe(self, name, body):
        write_exe(os.path.join(self.bin, name), body)

    def render_defaults(self):
        """One fake `defaults` that answers both read paths quietai uses."""
        if self.menu is None:
            menu_branch = (
                'echo "The domain/default pair of (kCFPreferencesAnyApplication, '
                'NSAppleMenuAllowedItems) does not exist" >&2\nexit 1'
            )
        else:
            rendered = "".join('    "%s",\n' % item for item in self.menu)
            menu_branch = "printf '(\\n%s)\\n'" % rendered
        body = (
            "#!/bin/sh\n"
            'case "$*" in\n'
            '  "read -g NSAppleMenuAllowedItems")\n    %s\n    ;;\n'
            '  "read com.apple.assistant.support Assistant Enabled")\n    echo %s\n    ;;\n'
            '  *)\n    echo "unexpected defaults call: $*" >&2\n    exit 64\n    ;;\n'
            "esac\n"
        ) % (menu_branch, self.assistant)
        self.write_exe("defaults", body)

    def set_menu(self, menu):
        self.menu = menu
        self.render_defaults()

    def set_assistant(self, value):
        self.assistant = value
        self.render_defaults()

    def set_writing(self, writing):
        if writing is None:
            self.write_exe(
                "plutil",
                '#!/bin/sh\necho "No such file or directory" >&2\nexit 1\n',
            )
            return
        value = "true" if writing else "false"
        self.write_exe(
            "plutil",
            '#!/bin/sh\nprintf \'{\\n  "LightweightUI_macOS" => %s\\n}\\n\'\n' % value,
        )

    def env(self):
        return {
            "PATH": self.bin,
            "QUIETAI_STATE_DIR": self.state,
            "HOME": self.dir,
        }

    def run(self, *args):
        return subprocess.run(
            [sys.executable, TOOL] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            env=self.env(),
            cwd=self.dir,
        )

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TestParser(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, ROOT)
        import importlib.util

        spec = importlib.util.spec_from_loader("quietai_mod", loader=None)
        module = importlib.util.module_from_spec(spec)
        with open(TOOL) as handle:
            code = handle.read()
        module.__dict__["__name__"] = "quietai_mod"
        exec(compile(code, TOOL, "exec"), module.__dict__)
        self.mod = module

    def test_multiline_array(self):
        text = '(\n    "Ask Siri",\n    "Open With"\n)'
        self.assertEqual(self.mod.parse_defaults_array(text), ["Ask Siri", "Open With"])

    def test_single_line_array(self):
        self.assertEqual(self.mod.parse_defaults_array('( "Ask Siri", "Open With" )'), ["Ask Siri", "Open With"])

    def test_empty_arrays(self):
        self.assertEqual(self.mod.parse_defaults_array("()"), [])
        self.assertEqual(self.mod.parse_defaults_array("(\n)"), [])

    def test_unquoted_fallback(self):
        self.assertEqual(self.mod.parse_defaults_array("(\n    KERN,\n    Apple\n)"), ["KERN", "Apple"])

    def test_overall_exit_codes(self):
        self.assertEqual(self.mod.overall({"macos_version": None, "surfaces": {}})[0], 2)
        self.assertEqual(self.mod.overall({"macos_version": "26.1", "surfaces": {"menu.ask_siri": {"status": "ABSENT"}}})[0], 0)
        self.assertEqual(self.mod.overall({"macos_version": "27.2", "surfaces": {"menu.ask_siri": {"status": "ACTIVE"}}})[0], 1)


class TestCli(unittest.TestCase):
    def test_active_menu_item_exits_1(self):
        host = FakeHost(menu=["Ask Siri", "Open With"])
        try:
            proc = host.run("audit", "--json")
            self.assertEqual(proc.returncode, 1, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["read_only"])
            self.assertEqual(data["surfaces"]["menu.ask_siri"]["status"], "ACTIVE")
            self.assertEqual(data["surfaces"]["menu.ask_siri"]["entries"], ["Ask Siri", "Open With"])
        finally:
            host.cleanup()

    def test_absent_key_is_not_unknown(self):
        host = FakeHost(menu=None)
        try:
            proc = host.run("audit", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["surfaces"]["menu.ask_siri"]["status"], "ABSENT")
        finally:
            host.cleanup()

    def test_writing_flag_true_and_false(self):
        host = FakeHost(menu=None, writing=True)
        try:
            data = json.loads(host.run("audit", "--json").stdout)
            self.assertEqual(data["surfaces"]["writing.lightweight_ui"]["status"], "ACTIVE")
            host.set_writing(False)
            data = json.loads(host.run("audit", "--json").stdout)
            self.assertEqual(data["surfaces"]["writing.lightweight_ui"]["status"], "INACTIVE")
        finally:
            host.cleanup()

    def test_snapshot_then_diff_reports_change(self):
        host = FakeHost(menu=None, writing=False)
        try:
            snap = host.run("snapshot")
            self.assertEqual(snap.returncode, 0, snap.stderr)
            unchanged = host.run("diff")
            self.assertIn("No surface changed", unchanged.stdout, unchanged.stdout)

            host.set_writing(True)
            changed = host.run("diff")
            self.assertEqual(changed.returncode, 0, changed.stderr)
            self.assertIn("CHANGED", changed.stdout)
            self.assertIn("INACTIVE -> ACTIVE", changed.stdout)
        finally:
            host.cleanup()

    def test_diff_without_snapshot_fails_loudly(self):
        host = FakeHost()
        try:
            proc = host.run("diff")
            self.assertEqual(proc.returncode, 2)
            self.assertIn("no baseline", proc.stderr)
        finally:
            host.cleanup()

    def test_text_output_mentions_read_only(self):
        host = FakeHost(menu=["Ask Siri"])
        try:
            proc = host.run()
            self.assertIn("read-only", proc.stdout)
            self.assertIn("Nothing was modified", proc.stdout)
        finally:
            host.cleanup()


class TestSafety(unittest.TestCase):
    def test_no_write_commands_in_source(self):
        with open(TOOL) as handle:
            code = handle.read()
        stripped = "\n".join(line.split("#")[0] for line in code.splitlines())
        for forbidden in ("defaults write", "defaults delete", "defaults import",
                          "plutil -replace", "sudo", "shell=True", "os.system"):
            self.assertNotIn(forbidden, stripped, "forbidden construct: %s" % forbidden)

    def test_only_expected_external_commands(self):
        with open(TOOL) as handle:
            code = handle.read()
        for allowed in ('"defaults"', '"plutil"', '"sw_vers"'):
            self.assertIn(allowed, code)


if __name__ == "__main__":
    unittest.main(verbosity=2)
