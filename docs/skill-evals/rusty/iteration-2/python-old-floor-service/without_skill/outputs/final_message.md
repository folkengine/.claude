The report is at `/private/tmp/claude-501/s/907979845696/scratchpad/runs/py-without/ledgerd/docs/analysis/python-version-analysis.md`. Current Python is 3.15 (3.15.3). No source or config file was changed.

**Fix these before any upgrade.** Every `ledgerd` command breaks on newer Python, while your 3 tests still pass there:
- **3.12 and later:** `cli.py` imports `distutils`, which was removed, so even `ledgerd version` fails.
- **3.14 and later:** `fetch_blocking` uses `asyncio.get_event_loop()`, which now raises.

**Speed** (repo benchmark, 2 M postings, on my Mac):

| Setup | Seconds |
|---|---:|
| 3.11, code as is | 2.14 |
| 3.11, three edits | 1.17 |
| 3.15, code as is | 1.28 |
| 3.15, three edits | 0.85 |

The three edits are `int.bit_count()` in `flag_weight`, `slots=True` on `Posting`, and `itertools.pairwise` in `runs`. They need only 3.10, so you can ship them on your current 3.11 image. Leave `Account` without slots.

**Cleanup:** `tomllib`, `asyncio.timeout` and `zoneinfo` let you drop three dependencies (`tomli`, `async-timeout`, `pytz`). `zoneinfo` also fixes a bug: for 2040, `pytz` gives Vienna summer time as +01:00 instead of +02:00. The report also lists changes that look safe but aren't, such as `strict=True` on the `zip` in `pair_up`.

**Check this:** nothing in `src/` calls the benchmarked functions or builds a `Posting`; `ledgerd reconcile` only fetches feeds. The speed gains reach production only if your real reconcile loop is this code.

**Choices I made:**
- I recommend moving the image and `requires-python` to 3.15, since the README says only the image is deployed. 3.14 is a reasonable alternative and was as fast on the unchanged code.
- Timings are not from the production image, because Docker wasn't running. `docs/PERF.md` also disagrees with what I measured (1.9 GB peak memory there, 475 MB here), so re-run the benchmark on the image.
