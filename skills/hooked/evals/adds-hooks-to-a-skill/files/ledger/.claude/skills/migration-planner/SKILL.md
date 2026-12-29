---
name: migration-planner
description: Plan and write Alembic database migrations for the ledger service. Use when the user asks for a schema change, a new table or column, an index, a data backfill, or types /migration-planner.
---

# Migration planner

You plan a schema change and write the Alembic migration file for it. A human
reviews the file and applies it. You never apply it.

## Steps

1. Read the models in `ledger/models/` and the newest file in
   `migrations/versions/` so you know the current head.
2. Write the plan in the chat: what changes, in which order, and how long each
   step holds a lock.
3. Write the migration file under `migrations/versions/`.
4. After you write or edit a file under `migrations/versions/`, always run
   `python3 scripts/check_migration.py <file>`. It takes under a second. It
   fails when `downgrade()` is empty, when the file drops a table or column
   with no `# safe-drop:` comment, or when `down_revision` is missing. Fix
   what it reports before you go on.
5. Finish with a summary: each migration you wrote, what it does, and how to
   roll it back.

## Rules

- Never run `alembic upgrade`, `alembic downgrade`, `alembic stamp` or any
  `psql` command. Migrations are applied by a human, from the deploy box.
- Name the migration for what it does, in the imperative
  (`add_currency_to_accounts`, not `accounts_changes`).
- Think hard about lock time on the big tables (`entries`, `postings`).
  Prefer additive changes: add a nullable column, backfill in batches, then
  add the constraint in a later migration.
- Never edit a migration that is already on `main`. Write a new one.
