I wrote the team doc at /private/tmp/claude-501/s/760693859666/scratchpad/ws/one-way-doors/iteration-1/surveys-a-project/without_skill/project/tidepool/docs/one-way-doors.md (copy in /private/tmp/claude-501/s/760693859666/scratchpad/ws/one-way-doors/iteration-1/surveys-a-project/without_skill/outputs/one-way-doors.md).

**An agent should never do these alone:**
- Reset the database.
- Push or merge to `main`.
- Run migrations, or add destructive ones.
- Send the newsletter for real (about 60,000 people).
- Issue a refund.
- Publish the crate.
- Change the tide feed that partner sites read.

**Fix these first:**
- `scripts/db_reset.sh` targets **production** when `DATABASE_URL` is unset. The Claude settings deny only `make db-reset`, not the script itself.
- `scripts/migrate.sh` re-runs every migration each time, including the `DROP TABLE` in `0004`, and `psql` carries on past SQL errors.
- The deploy workflow does not pass `DATABASE_URL`, so as committed it should fail before changing anything. Adding that setting would make the drop live, so fix the migration script first.
- `scripts/refund.py` has no dry run and no protection against refunding twice.

**How I checked:** I read the project files and ran `migrate.sh` and `db_reset.sh` on a scratch copy with a fake `psql`, so no database was touched. The `psql` error behaviour comes from how `psql` is documented to work, not from a run. I did not check GitHub, the database, the registry, or the payment and mail providers.

I only added that one doc. I did not change any code, `CLAUDE.md` or settings.

**Questions for you:**
1. Has `0004` already run in production, and is `legacy_readings` still needed?
2. Are there database backups, and has a restore been tried?
3. Does the GitHub `production` environment require approval?
4. Who can approve a refund, a newsletter send and a publish?
5. Which partners read the tide feed?
6. Should I add the never-alone rule to `CLAUDE.md`, so agents see it without being told to open the doc?
