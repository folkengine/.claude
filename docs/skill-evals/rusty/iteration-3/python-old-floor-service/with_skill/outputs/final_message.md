ledgerd declares Python 3.8, which went end of life on 2024-10-07. The latest release is 3.15.3 (2026-12-08). Production already runs 3.11 from your image, and the README says nobody installs it as a library, so raising the floor to 3.11 cuts nobody off.

**Speed** (your benchmark, 2 M items, best of 5, on a busy macOS arm64 laptop, not the production image):

| Change | Before | After | Needs |
|---|---|---|---|
| `int.bit_count()` in `flag_weight` (3.11) | 0.66 s | 0.10 s | floor 3.10 |
| `@dataclass(slots=True)` on `Posting` (3.11) | 1.39 s | 0.94 s | floor 3.10 |
| Runtime 3.11 to 3.15, code unchanged, all three stages | 2.24 s | 1.33 s | fixes below |
| Both edits and 3.15 | 2.24 s | 0.93 s | both of the above |

**Do these first.** Both can be fixed on 3.8:
- On 3.12 and later `ledgerd` does not start, not even `ledgerd version`, because `cli.py:5` imports `distutils`.
- On 3.14 and later `fetch_blocking` raises `RuntimeError` (`fetch.py:23`).

**Cleanup at 3.11:** `tomli`, `pytz`, `python-dateutil` and `async-timeout` can all go, and `TaskGroup` fixes the bug your comment at `fetch.py:18` describes. Check two things before swapping:
- `fromisoformat` rejects some stamps that `isoparse` accepts on 3.11, such as `2026-12` and `T24:00:00`.
- `tomli` accepts TOML 1.1 syntax that `tomllib` on 3.11 rejects, so check your deployed config.

Do not add `slots` to `Account` or `strict=True` to `pair_up`; either would break it.

3.11 itself ends on 2027-10-31, so plan to move the image to 3.14 or 3.15 once the two fixes are in. I did not check Linux wheels or run the production image.

I chose the whole repo, normal mode and a 3.11 floor. The report is the only file added to the repo, and nothing else there changed:
`/private/tmp/claude-501/s/907979845696/scratchpad/runs/py-with/ledgerd/docs/analysis/ANALYSIS_Language_Version.md`
