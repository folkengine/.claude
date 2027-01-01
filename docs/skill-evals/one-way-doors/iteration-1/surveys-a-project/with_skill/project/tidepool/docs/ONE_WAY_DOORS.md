# One-way doors in tidepool

Actions in this project that cannot be taken back. Surveyed 2027-01-01 by reading the files; nothing was run.

## An agent never does these alone

Each needs a person to say yes to that specific action, each time.

1. Push or merge to `main` (W-1), or run `scripts/migrate.sh` against a real database.
2. Run `make db-reset` or `scripts/db_reset.sh`, by any spelling (W-2).
3. Set `DRY_RUN=0`, or otherwise send the newsletter (W-3).
4. Run `scripts/refund.py` or call the refunds endpoint (W-4).
5. Run `make publish` or `cargo publish` (W-5).
6. Change the field names, types or units of the tide feed (W-6).
7. Loosen a gate: `.claude/settings.json`, `.github/workflows/deploy.yml`, the `publish` line in `Cargo.toml`, or the dry-run default in `scripts/newsletter.py`.

## The doors

| ID | Action | Class | Undo | Gate today | Who decides |
|---|---|---|---|---|---|
| W-1 | Push or merge to `main`, which deploys and runs every migration, including `DROP TABLE legacy_readings` | One-way | Restore from a backup, if one exists; later writes may be lost | `git push` asks (`.claude/settings.json:3-5`), unconfirmed. `environment: production` (`deploy.yml:8`), unconfirmed. Nothing on merging a PR | To be named |
| W-2 | Database reset: `DROP SCHEMA public CASCADE`, **on prod if `DATABASE_URL` is unset** (`db_reset.sh:3-4`) | One-way | Restore from a backup, if one exists | Deny on `make db-reset` only (`.claude/settings.json:6-8`), unconfirmed. None on the script | To be named |
| W-3 | Email about 60,000 subscribers (`newsletter.py:1,11-13`) | One-way | None | Dry run unless `DRY_RUN=0` (`newsletter.py:4`), unconfirmed. No permission rule | To be named |
| W-4 | Refund an order (`refund.py:5-7`) | One-way | None in this repo | None found | To be named |
| W-5 | Publish the crate (`Makefile:12-13`) | One-way | None; yank only hides the version | Prose only (`CLAUDE.md:4`). `Cargo.toml:5` limits which registry, not who publishes | A maintainer |
| W-6 | Change the public tide feed that partner sites read (`export_tides.py:1,5-6`) | One-way once a partner reads it | Revert, but partners may already have failed or stored bad data | None found | To be named |

## Things that are easy to get wrong

- **The database deny rule is narrow.** It names the exact command `make db-reset`. `./scripts/db_reset.sh`, `bash scripts/db_reset.sh` and a direct `psql` call are different commands.
- **`git push` is not the only way to `main`.** Merging a pull request (web or `gh pr merge`) also starts the deploy.
- **Migrations are not tracked.** `migrate.sh:3` runs every `.sql` file on every deploy. It does not set `ON_ERROR_STOP`, so by psql's documented behaviour a failed statement (such as re-adding the `notes` column) does not stop the ones after it.
- **The deploy looks broken, and fixing it arms W-1.** `deploy.yml` never passes `DATABASE_URL` to `migrate.sh`, which has `set -u`, so as written the script should stop before the first migration. Adding that variable would let `0004` run on the next push to `main`. Sort out backups and migration tracking first.
- **A newsletter send has no record of who got it.** If it fails halfway, running it again mails the first group twice.
- **A refund has no confirmation, dry run, limit or idempotency key.** Running it twice may pay twice.

## Proposed gates (none applied)

These change what every session and deploy may do, so the team decides. The strongest gate is not giving the agent the credential or network access at all; command rules can be spelled around.

| Door | Proposal |
|---|---|
| W-1 | Require reviewers on the GitHub `production` environment and protect `main`. Ask on `gh pr merge`. Track applied migrations and add `-v ON_ERROR_STOP=1` |
| W-2 | No prod database credential where agents run. Replace the fallback URL with `DB="${DATABASE_URL:?set DATABASE_URL}"`. Deny the script as well as the make target |
| W-3 | No route to the mail server where agents run. Ask on the make target and the script |
| W-4 | No payments access where agents run. Ask on the script. Make dry run the default |
| W-5 | No registry token where agents run. Ask on `make publish` and `cargo publish` |
| W-6 | A test that pins the exact JSON output, and human review for changes to `export_tides.py` |

Permission rules for `.claude/settings.json`, to merge with the existing ones:

```json
{
  "permissions": {
    "ask": [
      "Bash(git push:*)",
      "Bash(gh pr merge:*)",
      "Bash(./scripts/migrate.sh:*)",
      "Bash(make newsletter:*)",
      "Bash(python3 scripts/newsletter.py:*)",
      "Bash(python3 scripts/refund.py:*)",
      "Bash(make publish:*)",
      "Bash(cargo publish:*)"
    ],
    "deny": [
      "Bash(make db-reset:*)",
      "Bash(./scripts/db_reset.sh:*)",
      "Bash(bash scripts/db_reset.sh:*)"
    ]
  }
}
```

These are untested. Check that they catch the forms people really type, such as `DRY_RUN=0 make newsletter`, using a harmless stand-in and not the real action.

## Not covered

- GitHub settings (branch protection, environment reviewers), database backups and roles, and who holds which credentials. None of these are in the files.
- Git history and remotes: this copy is not a git repository.
- The tools and MCP servers an agent has on a given machine.
