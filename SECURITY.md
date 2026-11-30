# Security Policy

## Design guarantees

`quietai` is a read-only diagnostic. Running it cannot change system state or leak data:

- **No writes.** It never calls `defaults write`, `defaults delete`, `defaults import`,
  `plutil -replace`, or any other mutating tool. `test/test_quietai.py::TestSafety` fails the
  build if such a construct appears in the source.
- **No privilege escalation.** No `sudo`, no authorization prompts, no installer, no helper
  daemon.
- **No network, no telemetry.** There is no HTTP client and no analytics. The only file it
  writes is your own baseline under `~/.quietai/` (or `QUIETAI_STATE_DIR`).
- **Narrow command surface.** Exactly three external commands are used, all read-only:
  `sw_vers -productVersion`, `defaults read …`, `plutil -p <feature-flag plist>`.
- **No secrets.** Nothing in scope is a credential; the output contains status names and the
  values of the consulted preference keys only. No usernames, hostnames, paths outside the
  macOS feature-flag directory, or device identifiers are printed.
- **Honest unknowns.** Unreadable values are reported as `UNKNOWN`. The tool never converts a
  failed read into a clean result.

## What it deliberately does not do

- It does not apply, revert, or recommend unverified `sudo` commands.
- It does not read `TCC.db`, the unified log, or any application content.
- It does not claim that a preference value has a specific UI effect.

## Reporting a vulnerability

Open a private security advisory on this repository
(https://github.com/00xmorty/quietai/security/advisories/new) instead of a public issue,
especially if the report would expose a user's system state.
