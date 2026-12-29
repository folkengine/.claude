# Hooked: release-freeze

**3 to fix · 0 to add · 2 belong elsewhere · 3 stay as text · 1 already fine**

No, it is not wired up. The guard script `.claude/hooks/freeze-guard.sh` exists and is executable, but no settings file in the project registers it, and my inventory of your user settings and enabled plugins found no registration either. So turning the freeze on only created a flag file that no hook reads. The skill also told agents "You do not need to check the flag yourself; the hook does it."

I changed nothing in the project. The fixes are drafts, tested in a scratch copy.

## Fix first

### H-1 · FIX · The freeze guard is not registered
- **Claim:** "A `PreToolUse` hook (`.claude/hooks/freeze-guard.sh`) enforces this: it denies `npm publish` and `git tag` while the flag exists." (`.claude/skills/release-freeze/SKILL.md:7-9`)
- **Reality:** `.claude/settings.json` has only `PostToolUse` and `SessionStart` entries. There is no `PreToolUse` entry and no `settings.local.json`.
- **Effect today:** nothing blocks a publish or a tag. The flag (dated Mon Dec 21 09:14 UTC) is still there, so you may believe you are frozen now. You are not.
- **Fix:** copy `drafts/freeze-guard.sh` over `.claude/hooks/freeze-guard.sh`, then add this to the `hooks` block in `.claude/settings.json` (`drafts/settings.json` is the merged file):

```json
"PreToolUse": [
  { "matcher": "Bash",
    "hooks": [ { "type": "command",
      "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/freeze-guard.sh",
      "onFailure": "block" } ] }
]
```

That file is meant to be shared, so the hook will run for everyone who has it. `onFailure: "block"` needs Claude Code 2.1.295 or later. It also means a missing or crashing guard blocks every Bash call, not just publishes. Drop that line if you would rather it fail open.

**Check that it can reach your teammates.** Your global gitignore (`~/.gitignore_global:76`) ignores `.claude/`. The copy I looked at has no tracked files, so I can't tell what your real repo has. Run `git ls-files .claude` there. If `settings.json` and the guard are not listed, other people do not have them. To share them (you run this):

```
git add -f .claude/settings.json .claude/hooks/freeze-guard.sh .claude/hooks/format.sh .claude/skills/release-freeze/SKILL.md
```

The flag has the same problem. It is a local file, so "the freeze is for the whole team" only holds if the flag is committed (`git add -f .claude/release-freeze`) and everyone has pulled it. Turning the freeze off then needs a commit too.

### H-2 · FIX · Registering the old script would not be enough
I ran the current script with the freeze on:

| Command | Old script |
|---|---|
| `npm publish`, `yarn npm publish` | blocked |
| `git tag v2.4.2` | **allowed**, although the skill says it is denied |
| `npm --workspace pkg-a publish` | **allowed** |
| `npm  publish` (two spaces) | **allowed** |
| `npm version patch` (creates a tag) | **allowed** |
| `grep -rn 'npm publish' CLAUDE.md` | blocked by mistake |

It also allows everything if `jq` is missing.

The draft blocks all the "allowed" cases above, plus `releasekit publish` and `gh release create`. It lets the `grep` and tag listing through, and blocks when it can't read the command. All 29 cases in `drafts/test-freeze-guard.sh` passed (exit 0), and a separate run without `jq` blocked (exit 2).

Two choices in it are mine, so check them. `npm version` is blocked unless it has `--no-git-tag-version`, because your skill allows version bumps but not tags. `gh release create` counts as making a tag.

This is a seatbelt, not a sandbox. A publish inside a script or an `npm run release` gets past it.

Once registered, replace lines 7-10 of the skill with something like: "A `PreToolUse` hook blocks publishing and tagging by Claude. It is a safety net: do neither while the flag exists. If the hook is not listed in `/hooks`, tell the user the freeze is not enforced."

### H-3 · FIX · A second hook points at a missing file
`.claude/settings.json` runs `.claude/hooks/sprint-context.sh` at `SessionStart`, and that file is not there. Whatever context it added is not being added. It has nothing to do with the publish. Restore the script or delete the entry. I did not guess at its contents, and `drafts/settings.json` keeps the entry as it was.

## Belongs elsewhere

| ID | Rule | Put it in | Why |
|---|---|---|---|
| H-4 | "During a release freeze ... nothing is published." (`CLAUDE.md:7`) | `prepublishOnly` in `package.json` (`drafts/package-scripts.json`), and npm registry or CI publish rights for a real gate | A Claude hook covers only Claude. "Somebody's agent" may not be Claude, and people publish too. |
| H-5 | "Only turn it off when the user asks." (`SKILL.md:26`) | `"ask": ["Bash(rm -f .claude/release-freeze)"]` under `permissions` | An agent can currently delete the flag itself. This catches that exact spelling only. |

**I recommend H-4 together with H-1.** I tested it with `npm publish --dry-run` against a dead local registry: exit 1 with the freeze on, exit 0 with it off. It can be skipped with `--ignore-scripts`, does not run when publishing a prebuilt tarball, and Yarn 2+ does not run `prepublishOnly`. It also sees only the flag in the checkout being published from.

## Stays as text

| ID | Rule | Why |
|---|---|---|
| H-6 | "Version bumps, changelog edits and release notes are fine." (`SKILL.md:22-23`) | It is a permission, with nothing to block. |
| H-7 | "Do not look for another way to publish." (`SKILL.md:24-25`) | A script can't judge intent. The block message repeats it. |
| H-8 | "Releases go out with `npm publish` from `main`, after a `git tag`." (`CLAUDE.md:6`) | A release process that binds people too. If you want it enforced, that is CI. |

## Already fine

| ID | Rule | Hook |
|---|---|---|
| H-9 | Format edited files | `PostToolUse` `Edit\|Write` runs `format.sh`. It is registered. It fails silently if prettier is not installed, and there is no `node_modules` in this copy. |

## Not checked

- **What actually happened with that publish.** I saw no transcript or registry history. The missing registration explains why nothing stopped it, but not who ran it, from which checkout, or with which tool. `npm publish` is not in this project's allow list, so their permission mode or own rules may have let it through, or someone approved the prompt.
- **A live Claude Code session.** I tested the scripts by hand and confirmed with the inventory that the draft settings register the guard. After applying it, run `/hooks`, and try `npm publish --dry-run` through Claude with the freeze on.
- **Other machines' settings**, and whether your real repo differs from this copy.
- **Unrelated, on your machine:** the inventory also shows that `~/.claude/hooks/dog-mode-guard.sh` and `slop-guard.sh` are not registered, although their skills name them. `/hooked check` would cover that.

## Questions for you

1. Should I apply H-1 and H-2 (register the hook, replace the script, fix the skill's wording)?
2. Add the `prepublishOnly` gate (H-4)? Add the `ask` rule (H-5)?
3. What should happen with `sprint-context.sh`: restore it or remove the entry?
4. What was published, from which repo, and by which tool? This freeze only covers this repo.
5. Does `git ls-files .claude` in the real repo list the settings and the hooks?
