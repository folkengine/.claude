ledgerd declares Python 3.8 (end of life since 2024-10-07), ships on 3.11, and the latest release is 3.15.3. The report is at `/private/tmp/claude-501/s/907979845696/scratchpad/runs/py-with/ledgerd/docs/analysis/ANALYSIS_Language_Version.md`. I changed no code or config.

**Speed** (needs `requires-python = ">=3.11"`, which production already runs)

1. `bits.py:10`: `bin(flags).count("1")` to `flags.bit_count()`. This is the 46% stage. A stand-alone snippet on my laptop ran 5 to 9 times faster on 3.11 to 3.13; run your benchmark to confirm.
2. `models.py:13`: `slots=True` on `Posting` (the 23% stage). Construction was 13 to 36% faster and each object 40 bytes smaller. That is only about 80 MB at 2 M postings, so don't expect it to fix the 1.9 GB peak. Leave `Account` as it is; it adds attributes at run time.
3. `bits.runs` (18%): no reliable gain from anything I checked, including `pairwise`.

**Cleanup**
- `tomli`, `pytz`, `python-dateutil` and `async-timeout` can all go in favor of the standard library.
- `TaskGroup` fixes the problem your comment in `fetch.py:18` describes: one failed feed leaves the others running.
- Don't add `zip(strict=True)` to `pair_up`; it drops the checksum row on purpose.

**Fix soon**
- `import distutils` in `cli.py` breaks every command on 3.12+ without `setuptools`.
- `get_event_loop()` in `fetch.py` raises on 3.14. Both can be fixed today on 3.8.
- With no lock file, your next image build installs `python-dateutil` 4.0.0, whose `isoparse` rejects some stamps it used to accept.

**Choices I made**
- I treated ledgerd as an application, because the README says only the image is deployed. So raising the floor cuts off nobody who deploys it.
- I recommend a floor of 3.11 now and a runtime of 3.14 after the two breakages are fixed. One `aiohttp` dependency, `frozenlist`, has no 3.15 wheel yet.

**Limits**
- I didn't run your code, tests or benchmark, and ruff isn't installed here.
- Your tests cover only three functions in `bits.py`, so add tests before changing fetch, time or CLI code.
- Nothing in this repo outside the benchmark and tests calls the hot-path functions (`ledgerd reconcile` only fetches feeds). Check that the real reconcile code is where you think it is.
