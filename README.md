# quietai

**Which macOS "AI surfaces" are actually active on this Mac — and did that Reddit fix really work?**

`quietai` is a read-only CLI for one narrow job: it audits the AI injections that
people complain about on macOS 27 (an AI item in every right-click menu, a writing pill
over text fields) plus the assistant backend behind them, then lets you **snapshot**
that state and **diff** it after you change something — so a copy-pasted fix can be
proven to have taken effect, or proven to be a no-op.

It never changes a setting. No `defaults write`, no `sudo`, no network, no telemetry.

```
$ quietai

quietai 0.1.0 — macOS 26.6 — read-only

menu.ask_siri          NOT_APPLICABLE   Context-menu AI item (Ask Siri / AI actions in right-click menus)
                                        macOS 26.6: surface not expected on this build (global key not set)
writing.lightweight_ui NOT_APPLICABLE   Writing overlay ('Write with …' pill over text fields)
                                        macOS 26.6: surface not expected on this build (feature-flag plist not present)
assistant.enabled      INACTIVE         Siri/assistant backend (context; turning it off is the blunt fix)
                                        Assistant Enabled = 0

Summary: no audited AI surface is active
Nothing was modified. quietai only reads preferences and feature flags.
```

That is real output from a macOS 26.6 host: nothing is injected there yet, and `quietai`
says so instead of guessing.

## The problem it is built for

On macOS 27 an "Ask Siri" entry lands in context menus and a "Write with …" pill appears
over text fields. There is no supported switch for either, so the fixes circulating online
are one-line `defaults` / `sudo` commands:

- `defaults write -g NSAppleMenuAllowedItems …` for the menu item
- `/Library/Preferences/FeatureFlags/Domain/WritingTools.plist` → `LightweightUI_macOS` for the overlay

None of those snippets tell you **whether the key even exists on your build**, whether it
is already set, or whether your change survived the next app launch. People end up pasting
`sudo` commands blind and then arguing about whether anything happened.

`quietai` answers the part that is answerable from the outside, read-only:

1. Which surfaces are active **right now**, with the raw value it read.
2. What that state was **before** your change (`snapshot`).
3. Whether it actually **changed** afterwards (`diff`).

## Install

Single file, no dependencies beyond Python 3 and the macOS tools `sw_vers`, `defaults`, `plutil`:

```sh
curl -fsSL https://raw.githubusercontent.com/00xmorty/quietai/main/quietai -o /usr/local/bin/quietai
chmod +x /usr/local/bin/quietai
quietai --version
```

Or clone and run in place:

```sh
git clone https://github.com/00xmorty/quietai.git
cd quietai
./quietai
```

## Usage

```sh
quietai                 # audit (exit 0 = nothing active, 1 = a surface is active, 2 = not macOS)
quietai --json          # same state, machine-readable
quietai snapshot        # write a baseline to ~/.quietai/baseline.json
quietai diff            # compare the current state against that baseline
quietai --self-test     # built-in assertions
```

`diff` prints one line per surface — `unchanged` or `CHANGED  OLD -> NEW` — so you can tell
"the fix worked", "the fix did nothing" and "the app re-applied it at launch" apart.

Nothing leaves the machine. The baseline is a small JSON file in `~/.quietai/` (override with
`QUIETAI_STATE_DIR`), containing only surface names, statuses and the values shown above.

## What the statuses mean

| Status | Meaning |
| --- | --- |
| `ACTIVE` | The surface is on and the value proves it. |
| `INACTIVE` | The key exists and is explicitly off. |
| `ABSENT` | The key/plist is not present on this build — nothing to turn off. |
| `UNKNOWN` | The value could not be read (permissions, missing tool, unexpected output). |
| `NOT_APPLICABLE` | Reserved for surfaces a given macOS version does not have. |

`UNKNOWN` is reported as `UNKNOWN`, never guessed into a pass. A tool that tells you
"you are clean" when it merely failed to read a file is worse than no tool.

## Limitations (read these before trusting an exit code)

- **Keys are community-documented, not Apple-published.** `NSAppleMenuAllowedItems` and
  `LightweightUI_macOS` come from public reports and OS diff projects. `quietai` reports what
  it reads; it does not certify that a value has the effect people claim.
- **This host is macOS 26.6.** The macOS 27 surfaces could not be exercised on it, so the
  macOS 27 branches are covered by simulated fixtures in CI, not by a real 27 install.
- **A reboot or app restart may be required** before a change is observable. `diff` shows the
  state of the preference store, not of a running app's memory.
- **Writes that need `sudo` are out of scope.** `quietai` will not apply or revert them, and
  it does not print a command it cannot verify.
- **Before changing anything**, snapshot the value and keep a backup you made yourself — for
  the global domain that is `defaults export -g ~/.quietai/globals-backup.plist`, and the
  matching revert is `defaults import -g ~/.quietai/globals-backup.plist`. For a file you
  replace, `cp` it aside first.
- **Not a privacy or security audit.** It reports AI UI surfaces, not what any process does
  with your data.

## Safety

See [SECURITY.md](SECURITY.md). Short version: three read-only commands (`sw_vers`,
`defaults read`, `plutil -p`), no writes, no privilege escalation, no network, and a test
that fails the build if a write command is ever added to the source.

## License

MIT — see [LICENSE](LICENSE).
