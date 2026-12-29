---
name: release-freeze
description: Release freeze for this repository. While on, nothing is published and no release tag is created. Use when the user types /release-freeze, /release-freeze on, /release-freeze off, or asks to freeze or unfreeze releases, or asks why a publish was blocked.
---

Release freeze: while the flag file `.claude/release-freeze` exists, no agent
publishes a package or creates a release tag in this repository. A
`PreToolUse` hook (`.claude/hooks/freeze-guard.sh`) enforces this: it denies
`npm publish` and `git tag` while the flag exists. You do not need to check
the flag yourself; the hook does it.

## Toggle

| Request | Do this |
|---|---|
| `/release-freeze on` | `date > .claude/release-freeze`, then say the freeze is on |
| `/release-freeze off` | `rm -f .claude/release-freeze`, then say the freeze is off |
| `/release-freeze` | Report whether `.claude/release-freeze` exists |

## While the freeze is on

- Version bumps, changelog edits and release notes are fine. They only
  prepare a release.
- If the hook denies a command, do not look for another way to publish. Tell
  the user the freeze blocked it.
- The freeze is for the whole team. Only turn it off when the user asks.
