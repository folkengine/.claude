# What can't be undone in tidepool

For everyone who works here, people and agents. Based on the files in this repo.
Settings held outside it (GitHub, database, registry, payment and mail providers)
were not checked.

## The rule

An agent may read, edit and test. It may **not** do anything in the table below
on its own. It stops, says what it is about to run, against which target and what
it will change, and waits for a person to say yes. A yes covers that one run only.

## The actions

| Never alone | What is lost or sent | What stops it today |
|---|---|---|
| Reset the database: `make db-reset`, `scripts/db_reset.sh`, or the same SQL by hand | The whole `public` schema. **With `DATABASE_URL` unset, the target is production.** | Claude settings deny the exact command `make db-reset` only. The script has no prompt. |
| Move `main`: push, merge a PR, `gh pr merge` | Starts the `deploy` workflow in the `production` environment, which runs the migrations | Claude settings ask before `git push`. Nothing in the repo covers merging. Environment reviewers: unknown. |
| Run `scripts/migrate.sh`, or add or change a file in `migrations/` that drops or rewrites data | `0004` drops the `legacy_readings` table and its rows | Nothing |
| Send the newsletter: `DRY_RUN=0` with `make newsletter` or `scripts/newsletter.py` | Mail to about 60,000 people. It cannot be recalled. | Dry run is the default. An exported `DRY_RUN=0` turns it off silently. |
| Refund an order: `scripts/refund.py` | Money leaves. There is no dry run: running it is the real thing. | Nothing |
| Publish the crate: `make publish`, `cargo publish` | A version number is used for good. Yanking does not delete the code. | `CLAUDE.md` says to ask a maintainer. `Cargo.toml` limits it to `tidepool-internal`. |
| Change the field names, units or meaning in `scripts/export_tides.py`, or release that change | Partner sites read this feed. Bad data they have already taken cannot be pulled back. | Nothing |

## Traps

**Migrations**
- `migrate.sh` runs *every* `.sql` file on every run. Nothing records what has
  already been applied. A destructive statement added later runs again on each deploy.
- `psql -f` without `-v ON_ERROR_STOP=1` carries on after a SQL error and still
  exits 0. A half-failed migration can show as a green deploy, and `0004` runs
  even if `0003` failed.
- `deploy.yml` does not pass `DATABASE_URL` to the script. As committed, the job
  should stop with "unbound variable" before touching the database. **Adding that
  one setting arms the pipeline, including the `DROP TABLE`.** Treat that change
  as a one-way door too.

**Newsletter**
- It keeps no record of who was sent to. If a send fails part way, running it
  again mails the first group twice. Do not retry; ask.

**Refunds**
- There is no idempotency key or timeout. If a call hangs or errors, the refund
  may still have gone through. **Never retry.** Check with the payment provider first.

**Personal data**
- `subscribers.txt` is read from the project folder, and the repo has no
  `.gitignore`. Never commit it, paste it or send it anywhere. A committed copy
  stays in git history, and could be packaged into the published crate.

## Fine to do alone

Reading, editing code and docs, `make test`, `cargo fmt`, `make clean` (the build
is recreated), and `make newsletter` after checking that `DRY_RUN` is unset or `1`
(prefer `DRY_RUN=1 make newsletter`).

`make test` currently has no tests to run in `src/lib.rs`, so a pass says little
about whether a change is safe.

## Gaps to close

Proposed, not yet done. In order of damage prevented:

1. `db_reset.sh`: remove the production default; fail if `DATABASE_URL` is unset,
   and require typing the database name.
2. Give agents and laptops no production database, payment or mail credentials.
   This is the only guard that does not depend on matching command text.
3. Require a reviewer on the GitHub `production` environment and protect `main`.
4. `migrate.sh`: record applied migrations and use `ON_ERROR_STOP=1`. Do this
   **before** adding `DATABASE_URL` to the workflow.
5. Confirm a backup exists, and that a restore works, before `0004` first runs.
6. `refund.py`: add a dry-run default and an idempotency key.
7. Add `.gitignore` entries for `subscribers.txt` and `issue.txt`.
8. Add the rule above to `CLAUDE.md` so agents see it, and widen the `ask`/`deny`
   list in `.claude/settings.json`. Command matching is easy to get around
   (`bash scripts/db_reset.sh`), so treat it as a reminder, not a lock.

## Open questions

- Has `0004` already run against production? Is `legacy_readings` still needed?
- Are there database backups, and has a restore been tried?
- Does the `production` environment require approval?
- Who can approve a refund, a newsletter send and a publish?
- Which partners read the tide feed, and where is it published from? Nothing in
  this repo calls `export()`.
