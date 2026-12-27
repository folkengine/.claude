`ledgerd` declares Python 3.8, which reached end of life on 2024-10-07. Production runs 3.11 and the latest release is 3.15.3 (2026-12-08). You deploy only the image, so I recommend raising the floor to 3.11, which cuts nobody off.

**Speed first** (timed on 3.11 on this Mac, not on your Linux image):

| Change | Before | After |
|---|---|---|
| `flags.bit_count()` in `bits.py:10`, 2 M calls | 0.65 s | 0.10 s |
| `slots=True` on `Posting`, building 2 M objects | 1.32 s | 0.91 s |
| Same change, peak memory | 418 MB | 322 MB |

Both need 3.10. Do not put slots on `Account`, which adds attributes at run time.

**Then cleanup:** `tomli`, `pytz`, `python-dateutil` and `async-timeout` can all be replaced by the standard library on 3.11.
- `zoneinfo` also fixes a bug: the `pytz` code drops daylight saving time for dates from 2038.
- `fromisoformat` rejects some inputs that `isoparse` accepts, such as `2026-03`, so check your feed formats first.

**Fix these before moving the image off 3.11** (all can be done today):
- On 3.12 and later the CLI does not start, because `distutils` is gone.
- On 3.14 and later `reconcile` also fails, at `asyncio.get_event_loop()`.

3.11 stops getting security fixes on 2027-10-31. I suggest 3.14 as the next image.

**Check this before counting on the speed gains:** nothing under `src/` imports `bits` or `models`, and `reconcile` only fetches feeds. The gains show in `bench/bench_bits.py`, but not in the service as it is in this repo.

The report is in `docs/analysis/ANALYSIS_Language_Version.md`, with a TODO list and the measurements. It is the only file I added; I changed no code or pins. I read your request as covering the whole repo, and timed in a temporary copy that I have since deleted.
