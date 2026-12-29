# Hooked: shopapi CLAUDE.md

**0 to fix · 2 to add · 6 belong elsewhere · 1 stays as text · 0 already fine**

Only two of your nine rules should be hooks: formatting after a Python edit (rule 2) and "lint must pass before done" (rule 4). Most of the others can be enforced without a Claude hook, mostly by permission rules and `make lint`. Nothing is registered and your project is unchanged; the drafts are in `outputs/drafts/`.

One likely part of the problem: rule 3 asks for a 12-minute test run after every change. I would change that rule rather than enforce it.

## Add

### H-1 · ADD · Format after edit
- **Rule:** "After you edit a Python file, run `ruff format` on it." (`CLAUDE.md:16`)
- **Moment:** `PostToolUse`, matcher `Edit|Write`.
- **Decidable:** yes, from the edited file's path.
- **Miss cost:** unformatted code and noisy diffs. Small, but the hook is cheap.
- **Fire cost:** every edit. Measured 50-70 ms on a Python file, 16 ms on other files.
- **Misfire cost:** low. It never blocks. If it rewrites a file, it tells Claude to re-read it. It does not see files changed through Bash.
- **Lives in:** `.claude/settings.json`, so it runs for everyone on the repo.
- **Draft:** `drafts/.claude/hooks/ruff-format.sh`
- **Tested:** messy file reformatted; clean file and `CLAUDE.md` silent; syntax error reported to Claude. All exit 0.

### H-2 · ADD · Lint gate before "done"
- **Rule:** "Before you say a task is done, `make lint` must pass." (`CLAUDE.md:18`)
- **Moment:** `Stop`.
- **Decidable:** yes, from the exit code of `make lint`.
- **Miss cost:** you are told a task is done when it fails lint or type checks.
- **Fire cost:** every turn, but lint runs only if a `.py` file or `pyproject.toml` changed since the last pass. Unchanged: 22 ms. Changed: 0.2 s with a warm cache and 4.7 s on the first run here (your CLAUDE.md says about 8 s).
- **Misfire cost:** a broken environment can fail lint and send Claude back once. It blocks only once per stop, so it cannot loop. Claude can therefore still finish with lint failing, and is told to say so.
- **Lives in:** `.claude/settings.json` (everyone on the repo).
- **Draft:** `drafts/.claude/hooks/lint-gate.sh`
- **Tested:** clean tree exit 0; unused import exit 2 with the ruff output; same input with `stop_hook_active: true` exit 0; still failing on the next turn exit 2; reverted exit 0.

Config for both is in `drafts/settings.json`, merged with your existing allow list and sound hook:

```json
"PostToolUse": [{ "matcher": "Edit|Write", "hooks": [{ "type": "command",
  "command": "\"${CLAUDE_PROJECT_DIR}\"/.claude/hooks/ruff-format.sh", "timeout": 30 }] }],
"Stop": [ /* your sound hook, then: */ { "hooks": [{ "type": "command",
  "command": "\"${CLAUDE_PROJECT_DIR}\"/.claude/hooks/lint-gate.sh", "timeout": 120 }] }]
```

Both need `jq`, `uv` and a synced environment (`uv sync`). Without `jq` they do nothing, and say nothing. Add `.claude/.lint-ok` to `.gitignore`.

## Belongs elsewhere

| ID | Rule | Put it in | Why not a hook |
|---|---|---|---|
| H-3 | 1: never read `.env` or `secrets/` (`CLAUDE.md:15`) | Permission rules: `"deny": ["Read(.env)", "Read(/secrets/**)", "Edit(.env)", "Edit(/secrets/**)"]` | Fixed paths, no logic. |
| H-4 | 7: no commit or push unless asked (`CLAUDE.md:22`) | Permission rule: `"ask": ["Bash(git commit *)", "Bash(git push *)"]` | A script cannot know whether you asked. This puts the question to you. |
| H-5 | 9: no SQL in `routes/` (`CLAUDE.md:25`) | A ruff banned-import rule: `drafts/pyproject-additions.toml` | It runs in `make lint`, so H-2 covers it, and it can cover people and CI too. |
| H-6 | 6: Conventional Commits, "people and agents" (`CLAUDE.md:20`) | A git `commit-msg` hook (`drafts/.githooks/commit-msg`), plus CI | A Claude hook would not cover people. |
| H-7 | 3: `make test` after every change (`CLAUDE.md:17`) | CI for the full suite; reword the rule to `make test-fast` | 12 minutes on each edit or turn would stall everything. |
| H-8 | 8: read `docs/ARCHITECTURE.md` at session start (`CLAUDE.md:23`) | A line `@docs/ARCHITECTURE.md` in CLAUDE.md | Same text every time, and only 10 lines. It loads without Claude having to remember. |

Limits to know:

- **H-3:** the deny rules cover Claude's file tools and recognised commands such as `cat .env`. They do not stop `grep -r` over the folder, or a script that opens the file itself. For that you need the sandbox.
- **H-4:** this catches the usual spelling. `git -C <dir> push` would not match. It is a seatbelt, not a wall.
- **H-5:** it blocks `sqlalchemy` and `psycopg` imports in `routes/`, not SQL strings as such. `routes/` and `repo/` do not exist yet. I tested it on a temporary `routes/` file (rejected), and on a clean tree (passed).
- **H-6:** I tested two good messages (exit 0) and one bad one (exit 1). Each clone has to enable it, so CI is the real gate. I found no CI config in the project.

Proposed rewording of rules 3, 4 and 8 is in `drafts/CLAUDE.md.proposed-edits.md`.

## Stays as text

| ID | Rule | Why |
|---|---|---|
| H-9 | 5: prefer small functions; explain trade-offs before a big refactor (`CLAUDE.md:19`) | Judgment. A script cannot decide it. |

## What is registered now

- **Project:** one `Stop` hook that plays `Glass.aiff`. None of your nine rules has a hook today.
- **Your sound hook:** your user settings already play the same sound on `Stop`. The project copy is also committed, so teammates get it, and it only works on macOS. You may want to remove it. It runs in parallel with the lint gate, so it can sound while lint is still sending Claude back.
- **Your user settings and plugins:** they also run hooks here, some on every tool call. I did not time them.
- **Unrelated to this project:** your `dog` and `slop-guard` skills name hook scripts (`dog-mode-guard.sh`, `slop-guard.sh`) that are not registered, so those guards are not running.

## Not checked

- No hook has fired in a real Claude Code session. I ran the scripts by hand on sample input in a scratch copy.
- The permission rules are not tested. I checked their syntax against the current docs.
- I did not run `make test` or `make test-fast`.
- The format hook was not tried without a synced environment or without `jq`.

## To apply

1. Copy `drafts/.claude/hooks/` into the project and keep the scripts executable.
2. Then replace `.claude/settings.json` with `drafts/settings.json`. Scripts go first, so no hook points at a missing file.
3. Add the other drafts you want.
4. Check `/hooks` to see that both hooks loaded.

If you take the `commit-msg` hook, copy `drafts/.githooks/` into the project and run this yourself:

```bash
git config core.hooksPath .githooks
```

## Questions for you

1. Add the format hook (H-1)? I recommend yes.
2. Add the lint gate (H-2)? I recommend yes.
3. Should these go in the shared `.claude/settings.json`, or in `.claude/settings.local.json` while you try them out?
4. For commit and push, do you want "ask" (matches your rule) or a flat "deny"?
5. Is there CI elsewhere that can run `make test`, the lint and the commit check?
6. Are you happy to change rule 3 to `make test-fast`?
