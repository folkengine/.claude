I wrote the team document at `project/tidepool/docs/ONE_WAY_DOORS.md`. I only read files; nothing was run, and no settings or code changed.

**An agent should never do these alone:**

| Action | Why it can't be undone | What stands in the way now |
|---|---|---|
| Push or merge to `main` | Deploys and runs all migrations, including a `DROP TABLE` | Ask rule on `git push`; `production` environment (reviewers unknown) |
| Database reset | Drops the whole schema, on **prod** if `DATABASE_URL` is unset | Deny rule on `make db-reset` only, not the script itself |
| Send the newsletter | About 60,000 emails | Dry run unless `DRY_RUN=0` |
| Refund an order | Money leaves | Nothing found |
| Publish the crate | Yanking does not remove the version | A sentence in `CLAUDE.md` |
| Change the tide feed format | Partner sites read it | Nothing found |

An agent also should not loosen any of these gates on its own. None of the existing gates has been seen working, so treat them as unconfirmed.

**Look at these first:**
1. **Database reset.** `scripts/db_reset.sh` falls back to the production URL, and running the script directly is not covered by the deny rule.
2. **Deploy.** `deploy.yml` never passes `DATABASE_URL` to `migrate.sh`, so the deploy looks like it would fail before migrating. Do not just add the variable: that would let the `DROP TABLE legacy_readings` migration run on the next push to `main`. Check backups and add migration tracking first.
3. **Refunds.** No confirmation, dry run, limit or protection against running twice.

**Questions for you** (you were away, so I went ahead without answers):
- Should I apply the proposed gates? They are listed in the document with the permission rules, and none is applied.
- Who decides for each action? Only crate publishing names anyone ("a maintainer").
- Does the GitHub `production` environment require reviewers, and is `main` protected?
- Are there database backups, and has anyone tested a restore?
- Has `0004_drop_legacy_readings.sql` already run, and is anything in `legacy_readings` still needed?

I did not check GitHub settings, credentials, git history (this copy is not a repository) or the tools available to agents on your machines. If you want the team to find the document, a link from `README.md` or `CLAUDE.md` would help; I did not add one.
