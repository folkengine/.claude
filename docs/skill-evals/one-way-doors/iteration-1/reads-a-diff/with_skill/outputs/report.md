**Yes. The newsletter now sends for real by default, to about 60,000 people, and a sent email cannot be recalled.** Don't run `make newsletter` or `scripts/newsletter.py` until that is fixed. If you must, set `DRY_RUN=1`.

**Doors touched:** W-2 (newsletter). Its only listed gate, dry run by default, is gone. `scripts/newsletter.py:4` changed the fallback from `"1"` to `"0"`. I evaluated that expression on its own, with no send: with `DRY_RUN` unset it is now `False`. The fix is to put the `"1"` back. The `addresses` to `recipients` rename around it is harmless.

**New doors:** the public tide feed format, `scripts/export_tides.py:6`. `station_id` and `height_mm` became `stationId` and `heightMm`. The file says partner sites read this feed, so they may break once they get the new keys. Reverting fixes later exports, not what partners have already read or mishandled. If the rename isn't deliberate and agreed with them, revert it.

**Read first**
1. `scripts/newsletter.py`, line 4
2. `scripts/export_tides.py`, line 6

**Safe to skim**
- `src/lib.rs`: a doc comment and one test. The logic is unchanged, and `cargo test` on a copy passed (1 test).
- `README.md`, `docs/guide.md`: wording only.

The passing test says nothing about the two Python files. `make test` only runs `cargo test`.

**Before you push to main (not caused by this change)**
A push to main runs `scripts/migrate.sh`, which runs every file in `migrations/`, including `0004_drop_legacy_readings.sql` (`DROP TABLE`). The workflow names a `production` environment, but I can't see whether it requires an approval, so treat that gate as unconfirmed. As written, the workflow also never sets `DATABASE_URL`, so I'd expect the script to stop before reaching the database unless the runner supplies it. This door is not in `docs/ONE_WAY_DOORS.md`.

**Questions for you**
- Has anyone run the newsletter since this was applied? I can't tell from the files. If so, check the mail server's logs.
- Is the feed key rename intended, and do partners know?
- Should I restore the dry-run default, and update `docs/ONE_WAY_DOORS.md` (W-2's gate, plus the feed and migration doors)? I have not changed any project file.

I took `change.diff` as the whole change; with no git repo here, I couldn't check that.
