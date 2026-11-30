# quietai v0.1.0

First release. Read-only audit of macOS "AI surfaces", plus snapshot/diff so you can prove
a change actually took effect.

## What it does

- `quietai` — audits three surfaces and prints one line each with the raw value it read:
  - `menu.ask_siri` — the global `NSAppleMenuAllowedItems` entry behind context-menu AI items
  - `writing.lightweight_ui` — the `LightweightUI_macOS` feature flag in
    `/Library/Preferences/FeatureFlags/Domain/WritingTools.plist`
  - `assistant.enabled` — the assistant backend, as context for the blunt "turn Siri off" fix
- `quietai --json` — the same state as machine-readable JSON (`read_only: true`).
- `quietai snapshot` — writes `~/.quietai/baseline.json`.
- `quietai diff` — prints `unchanged` or `CHANGED  OLD -> NEW` per surface.
- `quietai --self-test` — built-in assertions.

Exit codes: `0` nothing active, `1` at least one AI surface active, `2` not macOS / usage error.

## Statuses

`ACTIVE`, `INACTIVE`, `ABSENT`, `UNKNOWN`, `NOT_APPLICABLE`. Unreadable values stay `UNKNOWN`;
they are never reported as clean.

## Safety

Read-only. Three external commands only: `sw_vers -productVersion`, `defaults read`,
`plutil -p`. No `defaults write`, no `sudo`, no network, no telemetry. The only file written is
your own baseline under `~/.quietai/`. `TestSafety` fails the build if a write construct is added.

## Known limitations

- Preference keys are community-documented, not Apple-published. The tool reports what it reads;
  it does not claim a specific UI effect.
- Verified on macOS 26.6 in this environment. The macOS 27 branches are covered by simulated
  fixtures in CI, not by a real macOS 27 install.
- A change may need an app restart or reboot before it is observable; `diff` shows the preference
  store, not a running app's memory.
- `sudo`-gated writes are out of scope: `quietai` neither applies nor prints them.

## Verification at release

- Local: `python3 -m py_compile quietai` clean; 13/13 tests green
  (`python3 -m unittest discover -s test`).
- Real user path on macOS 26.6: `./quietai` → exit 0, all three surfaces read
  (`NOT_APPLICABLE`, `NOT_APPLICABLE`, `INACTIVE`); `snapshot` wrote a 804-byte baseline;
  `diff` reported all surfaces `unchanged`.
- CI: macOS + Ubuntu.
