# Hooked: migration-planner

**0 to fix · 2 to add · 1 belongs elsewhere · 6 stay as text · 0 already fine**

I would add two hooks: one that stops edits to migrations already on `main`, and one that runs your checker after a migration is written. The "never run alembic or psql" rule should be a permission rule, not a hook. Leave the rest as text. Nothing in your project is changed or registered; the drafts are in `outputs/drafts/`.

Paths below are relative to your project. `SKILL.md` means `.claude/skills/migration-planner/SKILL.md`.

## Add

### H-1 · ADD · Guard merged migrations
- **Rule:** "Never edit a migration that is already on `main`. Write a new one." (`SKILL.md:35`)
- **Moment:** `PreToolUse`, matcher `Edit|Write`.
- **Decidable:** yes. The script asks git whether the file exists on `main` or `origin/main`. A permission rule cannot tell an old migration from a new one.
- **Miss cost:** high. An applied migration and its file stop matching, and nothing warns you.
- **Fire cost:** one Python start on each edit or write; git runs only for files in `migrations/versions/`.
- **Misfire cost:** low. It fails open with no repo or no `main`. To change a merged file on purpose, edit it yourself.
- **Limits:** it does not see `sed` or `>` through Bash, a stale local `main` can miss a recent merge, and a `master` branch needs the script changed.
- **Draft:** `drafts/merged-migration-guard.py`

### H-2 · ADD · Run the checker after a migration is written
- **Rule:** "After you write or edit a file under `migrations/versions/`, always run `python3 scripts/check_migration.py <file>`" (`SKILL.md:18-22`)
- **Moment:** `PostToolUse`, matcher `Edit|Write`.
- **Decidable:** yes, from the file path.
- **Miss cost:** an empty `downgrade()` or an unmarked drop reaches review.
- **Fire cost:** small. Your skill says the check takes under a second, and it runs only for migration files.
- **Misfire cost:** it cannot undo the write; it sends the problems back to Claude. If the checker is missing, it reports an error and does not block.
- **Draft:** `drafts/check-migration-hook.py`

**Fix the checker before you add H-2.** It rejects a type-annotated `down_revision: str = "0002"` as "down_revision is missing", because `check_migration.py:14-15` only looks at plain assignments. I reproduced this. As far as I know, recent Alembic templates write the annotated form. The fix is to accept `ast.AnnAssign` there too. I have not changed the file.

**Where both live:** the skill's frontmatter (`drafts/SKILL-frontmatter.yaml`), with the two scripts in `.claude/skills/migration-planner/hooks/`. They travel with the skill, so there is no separate settings step. They start when the skill is invoked and stay until `/clear` or you leave the session. Edits made without the skill are not covered.

Once they are in, change step 4 to say: "A hook runs `scripts/check_migration.py` after each edit; fix what it reports. If `/hooks` does not list it, run the script yourself."

**CI for H-1:** the rule binds people too, and a Claude hook covers only Claude. In a CI job on pull requests, this should print nothing, and the job should fail if it prints a file:

```bash
git diff --diff-filter=a --name-only origin/main...HEAD -- migrations/versions
```

## Belongs elsewhere

### H-3 · ELSEWHERE · Never apply migrations
- **Rule:** "Never run `alembic upgrade`, `alembic downgrade`, `alembic stamp` or any `psql` command." (`SKILL.md:28-29`, also `SKILL.md:9` and `CLAUDE.md:6-7`)
- **Put it in:** `permissions.deny` in `.claude/settings.json`; the block is in `drafts/settings.json`. It is committed, so it applies to everyone who uses Claude Code on the repo, with or without the skill.
- **Why not a hook:** these are fixed command patterns.
- **Limits:** the leading `*` also catches `python -m alembic upgrade` and `poetry run alembic upgrade`. It will also block a harmless command that contains those words, such as a `grep` for "alembic upgrade". It is not a security boundary: a script or Makefile target that calls Alembic gets through. The real protection is that laptops hold no credentials for the production database.

## Stays as text

| ID | Rule | Why |
|---|---|---|
| H-4 | Read the models and the newest migration first (`SKILL.md:13-14`) | A hook could only check that a file was opened, not that the head was understood |
| H-5 | Write the plan, with lock times, in chat (`SKILL.md:15-16`) | Its quality is judgment |
| H-6 | Finish with a summary and rollback steps (`SKILL.md:23-24`) | A missed summary costs little; a `Stop` hook would fire on every turn |
| H-7 | Imperative migration names (`SKILL.md:30-31`) | Style; you see it in review |
| H-8 | Lock time on `entries` and `postings`, additive changes (`SKILL.md:32-34`) | Judgment. A model-based hook would cost a call per edit, and you review the file anyway |
| H-9 | Schema changes go through the skill (`CLAUDE.md:5`) | A script cannot reliably tell that a request is a schema change |

## What is registered now

The project has no settings file and no hooks. Your user-level and plugin hooks (notifications, language mode, security guidance) do not enforce any rule above.

Outside this task: the inventory also shows that your `dog` and `slop-guard` skills name hook scripts that are not registered. `/hooked check` would cover that.

## Tested, and not

| Draft | Input | Result |
|---|---|---|
| Checker hook | good migration | exit 0 |
| Checker hook | empty `downgrade()` | exit 2, problem shown |
| Checker hook | annotated `down_revision` | exit 2, the false alarm above |
| Checker hook | a file outside `migrations/versions/` | exit 0, ignored |
| Guard | file "on main" (stand-in `git`) | deny |
| Guard | two files not on main (stand-in `git`) | allowed |
| Guard | your `0001` file, real `git` | allowed, because the project folder is not committed |

The guard's deny path used a stand-in `git`, to avoid creating a test repository. I checked the real `git cat-file` syntax separately on a committed file and a missing one.

Not tested:
- The hooks inside a live session. The docs' skill-frontmatter example shows only `PreToolUse`, so check `/hooks` for the `PostToolUse` one after invoking the skill.
- The permission rules. The settings file parses as JSON, but no command was matched against it.

## Questions for you

1. Add H-1 and H-2 to the skill, and fix the checker's annotated-assignment case?
2. Add the H-3 deny rules to the shared `.claude/settings.json`, or try them in `.claude/settings.local.json` first?
3. Should the merged-migration guard also apply when the skill is not in use? If so, it goes in `.claude/settings.json` instead.
4. Is your main branch called `main`, and do you have CI where the H-1 check can go?
