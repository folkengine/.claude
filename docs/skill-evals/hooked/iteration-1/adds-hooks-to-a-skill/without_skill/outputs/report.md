I would add two hooks and leave the rest of the skill as prose. I have not changed your project; the drafts are in `outputs/drafts/`.

**Fix this first.** `check_migration.py` only sees plain assignments, so `down_revision: str = "0001"` is reported as "down_revision is missing". I reproduced that. Recent Alembic templates annotate these lines, and once a hook runs the check on every edit, the false alarm will keep firing. The fix is a few lines: `drafts/check_migration.annotated.diff`.

**Add**

1. **Run the checker after each migration edit** (step 4). "Always run X after writing Y" is exactly what a hook does reliably and a prompt does not.
   - `PostToolUse` on `Edit|Write`, in the skill's frontmatter.
   - It needs a small wrapper. Your script prints to stdout and exits 1, which Claude does not see from a hook. The wrapper sends the output to stderr and exits 2.
   - Files: `drafts/SKILL.frontmatter.yaml`, `drafts/.claude/hooks/check_migration_hook.py`, and a shorter step 4 in `drafts/SKILL.step4.md`.

2. **Block applying migrations** (`alembic upgrade`, `downgrade`, `stamp`, and `psql`).
   - Put this in the project's `.claude/settings.json`, not the skill. Skill hooks only start once the skill is invoked, and your `CLAUDE.md` says no agent ever applies migrations.
   - Use deny rules plus a `PreToolUse` hook on `Bash` that also catches forms such as `python -m alembic upgrade` and `alembic -c alembic.ini downgrade`.
   - Files: `drafts/.claude/settings.json`, `drafts/.claude/hooks/block_db_apply.py`.
   - This stops mistakes, not determined workarounds. `make migrate`, `bash -c '...'` and `docker exec db psql` all get through. The real protection is that the machine running Claude has no credentials for a database that matters.

**Leave alone**

- Reading the models and finding the head, the lock-time plan, naming, and preferring additive changes. These need judgment, and a script could only check that something was written, not that it is right.
- The closing summary. A `Stop` hook to enforce it would be noise.
- "Never edit a migration already on `main`". This one can be checked by a script, so it is the next hook I would add if it ever goes wrong. For now, review will show a modified old migration.

**Limits of the check hook**

- It only fires on `Edit` and `Write`. A file made by `alembic revision` or a shell command is skipped until it is edited, so the new step 4 still says to run the checker by hand then.
- The checker itself passes `op.execute('DROP TABLE accounts')`, so a raw SQL drop needs your eyes.

**Tested:** I fed both hook scripts sample input in a scratch copy. The guard gave the expected result on all the commands I tried, including the three bypasses above. The check hook flagged an empty `downgrade()` and a syntax error, and passed your `0001` migration. The patched checker accepted the annotated file. I did not run either hook inside a live Claude Code session.

Separately, the skill reads `ledger/models/`, which is not in the folder I was given. If that is not just a trimmed copy, the path is stale.

**Questions for you**

1. Does anyone run Claude on a machine that can reach a real database? If so, fix the credentials before relying on the guard.
2. Should the guard also block `make` targets or scripts that apply migrations? If you have any, name them.
3. Do you want me to apply the drafts and the checker fix?
