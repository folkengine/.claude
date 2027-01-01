**Yes. Do not run `make newsletter` or `scripts/newsletter.py` as it stands.** The diff turns the dry run off by default, so a plain run now emails about 60,000 people for real, and sent mail can't be recalled.

## Read these, in this order

1. **`scripts/newsletter.py:4`** (must read)
   ```
   -DRY_RUN = os.environ.get("DRY_RUN", "1") != "0"
   +DRY_RUN = os.environ.get("DRY_RUN", "0") != "0"
   ```
   It sits next to an `addresses` to `recipients` rename, so it is easy to miss. I loaded the script without sending anything: with `DRY_RUN` unset, dry run is now off. The fix is to put the `"1"` back. Until then, `DRY_RUN=1` keeps a run dry.
   `docs/ONE_WAY_DOORS.md` (W-2) still says "dry run by default", which is no longer true.

2. **`scripts/export_tides.py:6`** (read if partners use the feed)
   `station_id` and `height_mm` become `stationId` and `heightMm`. The file says partner sites read this public feed, so the new names will likely break them once it is published. You can revert the code, but not whatever partners did with the bad feed in the meantime. I found no other use of these names in the code, and no version number on the feed.

3. **Before this reaches `main`: `migrations/0004_drop_legacy_readings.sql`**
   This is not part of the diff, but merging would set it off. A push to `main` runs `.github/workflows/deploy.yml`, which runs `scripts/migrate.sh`, which runs **every** migration against the database each time. That includes `DROP TABLE legacy_readings`.
   - If the drop has not run on production yet, this merge deletes that table, and only a backup would bring it back.
   - If it has already run, the table is gone and this merge shouldn't drop anything more.
   - The workflow uses the `production` environment, which may require an approval on GitHub. I can't see that from the files.

## You can skip

The `README.md` pointer, the `docs/guide.md` rewording (the deploy sentence was already there), and the doc comment and test in `src/lib.rs`. None of them can do anything permanent. I did not run the tests.

## Questions for you

- Has the newsletter been run since this change was applied? I can't tell from the files. If it may have been, check the mail server's logs.
- Has `0004` already run on production?
- Was the key rename intended, and do the partners know?

I changed nothing in the project.
