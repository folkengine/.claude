Only two of your nine rules need a Claude hook: formatting and lint. Others are better enforced by something cheaper, and `make test` after every change should not be automated at all.

I haven't changed your project. The drafts are in `outputs/drafts/`.

| # | Rule | Where it should live | Added time |
|---|------|----------------------|------------|
| 1 | Don't read `.env` or `secrets/` | Permission `deny` rules | none |
| 2 | `ruff format` after edits | **Hook** after each edit | about 0.04 s per edit |
| 3 | `make test` after every change | **Not a hook.** Reword it | none |
| 4 | `make lint` passes before done | **Hook** when Claude finishes | 0.02 s if nothing changed, otherwise your lint time (about 8 s) |
| 5 | Small functions, explain trade-offs | Stays as text (judgement) | none |
| 6 | Conventional Commits | Git `commit-msg` hook | negligible |
| 7 | No commit or push unless asked | Permission `ask` rules | one click per commit or push |
| 8 | Read `ARCHITECTURE.md` at start | `@docs/ARCHITECTURE.md` in CLAUDE.md | no time, a little context |
| 9 | No SQL in routes | Ruff rule, run by `make lint` | negligible |

**Notes on the choices**

- **Rule 3:** a 12-minute hook would stall the work, and as text it asks for something so costly that it is likely to be skipped. I suggest `make test-fast` after code changes, and `make test` before merge or when database code changes. That loosens your rule, so it is your call. I saw no CI config in the project; CI is the natural home for the full suite.
- **Rule 6:** you said it applies to people too, and a Claude hook only sees Claude. Each clone has to opt in with `git config core.hooksPath .githooks` (yours to run). That replaces any hooks in `.git/hooks`, and `--no-verify` skips it, so add a CI check if it must be guaranteed.
- **Rule 7:** a hook can't tell whether you asked. A prompt lets you decide. `git -C . commit` would slip past the pattern, and I didn't confirm how `ask` behaves in bypass-permissions mode.
- **Rule 1:** this is not airtight. The deny rules cover Claude's file tools and commands such as `cat`, but not a Python script that opens the file, or `grep -r` over the whole folder. For a hard guarantee, use Claude Code's sandbox. `.env.*` also blocks any `.env.example`.
- **Rule 9:** this bans importing `sqlalchemy` or `psycopg` anywhere outside `repo/`, which matches your architecture doc and also covers people. A raw SQL string with no import would still get through. If you set up the database connection outside `repo/`, that file needs an exception.

**What the lint hook does**

It runs `make lint` only if a Python file, `pyproject.toml`, `uv.lock` or the `Makefile` changed since the last pass. If lint fails, Claude is sent back once to fix it. If it still fails, Claude is allowed to stop and you see a warning, so it can't loop. That means it is a strong nudge, not an absolute block. Your completion sound runs in parallel, so it can chime while Claude is being sent back.

**Why rules get forgotten**

CLAUDE.md is guidance that Claude reads, not something Claude Code enforces. Yours is short, so length is unlikely to be the problem. The draft `CLAUDE.md` keeps the judgement rules, the reworded test rule and short reminders for the enforced ones.

**What I tested**

On a throwaway copy of the project I ran the scripts with simulated hook input:
- The format script reformatted a file.
- The lint script passed on clean code, skipped when nothing changed, blocked a `sqlalchemy` import in `routes/`, then warned instead of blocking a second time.
- The commit message script accepted and rejected the sample messages correctly.

I did not test the hooks or permission rules inside a live Claude Code session. The clean lint run took 3 s on that small copy.

**To adopt it**

1. Copy `drafts/.claude/` into the project's `.claude/`. The `settings.json` there keeps your existing allow list and sound.
2. Append `pyproject.additions.toml` to `pyproject.toml`, and `gitignore.additions` to `.gitignore`.
3. Copy `drafts/.githooks/` and run the `git config` command above.
4. Replace `CLAUDE.md` with the draft once you've settled rule 3.

The hook scripts need `jq` on each machine.

**Questions for you**

1. Are you happy to replace "full suite after every change" with the fast tests plus a full run before merge?
2. Should `make test-fast` also run in the lint hook? It would add about 20 s to each turn that changed code.
3. Should Claude ever commit or push? If never, change `ask` to `deny`. Your personal global instructions already forbid Claude from changing git state.
4. Do teammates use Claude Code too? If not, the settings could go in `.claude/settings.local.json` instead.
5. Is there CI elsewhere that could run the full tests and check commit messages?

Docs used: [hooks](https://code.claude.com/docs/en/hooks), [permissions](https://code.claude.com/docs/en/permissions), [memory](https://code.claude.com/docs/en/memory).
