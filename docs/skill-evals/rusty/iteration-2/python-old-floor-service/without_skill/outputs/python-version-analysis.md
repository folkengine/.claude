# ledgerd: Python 3.8 floor against current Python

Date: 2026-12-27. Current release: **Python 3.15** (latest patch 3.15.3, 2026-12-08).
No source or config file was changed; this report is the only addition.

## Summary

- **Do not bump the image yet.** On Python 3.12 and later, every `ledgerd` command crashes at
  import. The test suite still passes there, so CI would not catch it.
- **Most of the speed needs only Python 3.10,** which the production image (3.11) already has.
  Three small edits took the benchmark from 2.14 s to 1.17 s on 3.11.
- **Upgrading as well takes it to 0.85 s** on 3.15 (2.5x faster than today).
- **The 3.8 floor is not real support.** 3.8 reached end of life on 2024-10-07 and CI does not
  test it. The README says nobody installs ledgerd as a library, so raising the floor to the
  image version costs no user anything.
- **Caveat on all speed figures:** nothing in `src/` calls `bits.*` or builds a `Posting`.
  `ledgerd reconcile` only fetches feeds. The gains are for `bench/bench_bits.py`; they reach
  production only if the real reconcile loop is this code.

## What the repo declares

| Where | Version |
|---|---|
| `pyproject.toml` `requires-python` | >=3.8 |
| `pyproject.toml` mypy `python_version` | 3.8 |
| `pyproject.toml` ruff `target-version` | py37 |
| `.github/workflows/ci.yml` | 3.9, 3.11 |
| `.python-version` | 3.11.9 |
| `Dockerfile` (production) | 3.11-slim |

Release status: 3.8, 3.9 and 3.10 are end of life. 3.11 and 3.12 get security fixes only
(3.11 until 2027-10). 3.14 and 3.15 get bug fixes.

The floor also holds dependencies back. A fresh install on 3.8 resolves aiohttp 3.10.11 and
python-dateutil 3.0.0; on 3.11 and later it resolves aiohttp 3.14.5 and python-dateutil 4.0.0.

**Recommendation:** image, `.python-version` and CI on 3.15, `requires-python = ">=3.15"`, mypy and
ruff to match. 3.14 is a reasonable choice if you prefer a release with a longer record: it was
as fast as 3.15 on the unchanged code here.

## 0. Blockers to fix first

| Breaks on | Where | Problem | Fix |
|---|---|---|---|
| 3.12 | `cli.py:5` | `from distutils.util import strtobool`. `distutils` was removed. The import is at module top, so even `ledgerd version` fails. | A small local parser |
| 3.14 | `fetch.py:23` | `asyncio.get_event_loop()` with no running loop raises `RuntimeError`. | `asyncio.run()` (works on 3.8 too) |

`distutils` can appear to work on 3.12+ where `setuptools` happens to be installed, because
setuptools supplies a copy. A fresh venv on 3.12 to 3.15 did not have it.

```python
# cli.py: same accepted words and same ValueError as distutils
def _strtobool(value: str) -> bool:
    lowered = value.lower()
    if lowered in ("y", "yes", "t", "true", "on", "1"):
        return True
    if lowered in ("n", "no", "f", "false", "off", "0"):
        return False
    raise ValueError(f"invalid truth value {value!r}")

# fetch.py
def fetch_blocking(urls: List[str]) -> List[bytes]:
    async def bounded() -> List[bytes]:
        return await asyncio.wait_for(fetch_all(urls), 60)

    return asyncio.run(bounded())
```

`tests/` only imports `bits`. Add a smoke test that runs `version`, `serve` and `reconcile`
(with no feeds) so this class of failure shows up in CI.

## 1. Speed

### Measured: the repo benchmark

`bench/bench_bits.py`, 2 M postings, best of 5, seconds. "Edited" is a scratch copy with the
blocker fixes and edits 1.1 to 1.3.

| Stage | 3.11 as is | 3.11 edited | 3.15 as is | 3.15 edited |
|---|---:|---:|---:|---:|
| `flag_weight` | 0.65 | 0.10 | 0.29 | 0.10 |
| `runs` | 0.18 | 0.17 | 0.17 | 0.13 |
| `Posting` construction | 1.31 | 0.90 | 0.82 | 0.62 |
| **Sum of the three** | **2.14** | **1.17** | **1.28** | **0.85** |
| Peak memory | 475 MB | 364 MB | 442 MB | 362 MB |

(Sums are of the rounded stage minima, so ratios are approximate: about 1.8x for the edits
alone, 1.7x for the upgrade alone, 2.5x for both.)

### Measured: the interpreter alone, unchanged code

Nanoseconds of CPU per item, best of 3 runs of 40 repetitions over 200,000 items.

| Stage | 3.8 | 3.11 | 3.12 | 3.13 | 3.14 | 3.15 |
|---|---:|---:|---:|---:|---:|---:|
| `flag_weight` | 368 | 333 | 334 | 295 | 145 | 149 |
| `runs` | 68 | 65 | 57 | 58 | 54 | 55 |
| `Posting` construction | 532 | 349 | 317 | 234 | 212 | 210 |

### 1.1 `bits.py:10`: `int.bit_count()` (3.10+). Largest gain

```python
return flags.bit_count()          # was: bin(flags).count("1")
```

41 to 44 ns per call against 145 to 333 ns (3.14 to 3.11). Results matched on 100,006 values,
including negatives, zero, `True` and very large integers.

If the real caller only sums the weights, `sum(map(int.bit_count, flags))` cost 11 to 12 ns per
item, because it skips the Python-level function call. That changes the call site, not
`flag_weight`.

### 1.2 `models.py:13`: `@dataclass(slots=True)` on `Posting` (3.10+)

| | 3.11 | 3.14 | 3.15 |
|---|---:|---:|---:|
| Construction, ns, without / with slots | 349 / 280 | 212 / 152 | 210 / 150 |
| Bytes per posting, without / with | 120 / 80 | 120 / 80 | 120 / 80 |

(Bytes include the list entry, not the shared field values.)

Nothing in the repo adds attributes to a `Posting` or reads its `__dict__`. Check any code
outside this repo that does, since both stop working.

**Do not add slots to `Account`.** `annotate()` sets attributes that are not known in advance
and `extras()` reads `__dict__`.

### 1.3 `bits.py:15`: `itertools.pairwise` (3.10+)

```python
return [(a, b) for a, b in pairwise(cents) if (a < 0) != (b < 0)]
```

Also avoids copying the list (`cents[1:]`). 65 to 61 ns on 3.11, 54 to 45 ns on 3.14, 55 to
45 ns on 3.15. Output was the same as the current code on the inputs tried.

### 1.4 Looked at, little or nothing to gain

- `bits.scale`: `math.prod` is already available on 3.8. It was somewhat faster than `reduce`
  in a coarse timing, and nothing calls `scale`.
- `bits.bucket`: `functools.cache` is the same thing as `lru_cache(maxsize=None)`; cleanup only.
  The cache is unbounded on every version.
- `bits.chunked`: `itertools.batched` (3.12) yields tuples, not slices of the input. Leave it.
- Feed fetching is network-bound. No version change here was measured or expected to matter.
- The 3.15 JIT is experimental. The official 3.15 slim image build does not enable it, and it
  was not measured.

## 2. Cleanup

"Floor" is the lowest version that has the feature.

| Where | Change | Floor | Behaviour to watch |
|---|---|---|---|
| `config.py:6` | `tomli` to stdlib `tomllib`; drop the dependency | 3.11 | None expected |
| `fetch.py:7,11` | `async_timeout.timeout` to `asyncio.timeout`; drop the dependency | 3.11 | None for this use |
| `fetch.py:19` | `gather` to `TaskGroup` | 3.11 | **Changes behaviour**, see below |
| `timeutil.py:10` | `utcnow()` to `datetime.now(UTC)` (deprecated in 3.12) | 3.11 for `UTC` | **Result becomes timezone-aware**; `serve` output gains `+00:00` |
| `timeutil.py:5,17-18` | `pytz` to `zoneinfo`; drop the dependency | 3.9 | See below |
| `models.py:44` | `code.removeprefix(prefix)` | 3.9 | Same |
| `models.py:49` | `base \| override` | 3.9 | Same for dicts |
| `bits.py:23` | `@functools.cache` | 3.9 | Same |
| all modules | `list`, `dict`, `tuple`, `X \| None`; `Iterable`, `Mapping`, `Sequence` from `collections.abc` | 3.10 | None |
| `config.py:8` | `_MISSING = sentinel("_MISSING")` | 3.15 | Only the repr improves |
| `config.py:10` | `frozendict` instead of `MappingProxyType` | 3.15 | `frozendict` is not a `dict` subclass |
| `config.py:20` | `open(path, encoding="utf-8")` | any | See below |

**`TaskGroup`.** The comment at `fetch.py:18` asks for this. Tested on 3.11 and 3.15: when one
task fails, `gather` lets the others finish, while `TaskGroup` cancels them. It also raises
`ExceptionGroup` instead of the original exception, so callers that catch `aiohttp.ClientError`
or `OSError` need `except*`. Make it a separate, deliberate change.

**`zoneinfo`.** This also fixes a bug. For 2040, `pytz` puts Vienna in summer at +01:00;
`zoneinfo` gives the correct +02:00. In a sample of 420 instants over five zones, the two
differed on 85, in the years 1890, 2040 and 2060. Other differences: unknown zones raise
`ZoneInfoNotFoundError` instead of `UnknownTimeZoneError` (both are `KeyError`), and `pytz`
accepts `europe/vienna` and normalises the case, which `zoneinfo` does not promise to do (on
macOS it kept the lower-case key; expect a failure on Linux, not tested). The official slim
image installs system `tzdata`; add the `tzdata` package if you also run elsewhere.

**Encoding.** From 3.15, `open()` without `encoding` uses UTF-8 whatever the locale is. The
official image sets `LANG=C.UTF-8`, so production should not change. Stating the encoding makes
that true everywhere.

### Changes that look safe and are not

- **`zip(..., strict=True)` in `bits.pair_up`.** The credit side carries a trailing checksum row
  that must be dropped. `strict=True` raises on it. If a linter asks for `strict`, write
  `strict=False` and keep the comment.
- **`Side` to `StrEnum`.** `str(Side.DEBIT)` changes from `Side.DEBIT` to `debit`. Check logs,
  reports and stored strings before changing it.
- **`isoparse` to `datetime.fromisoformat`.** Not equivalent: `isoparse` accepts `2026`,
  `2026-12` and `2026-361`, which `fromisoformat` rejects. Feed stamps are external input, so
  keep `dateutil` unless you know the formats.
- **`lazy import` (3.15) in `cli.py`.** The imports inside `main()` already do this job and are
  there on purpose. Switching gains nothing and is a syntax error before 3.15.

## Suggested order

1. Fix the two blockers and add the CLI smoke test. Works on today's 3.11.
2. Raise `requires-python` to `>=3.11`, set mypy and ruff to 3.11, drop 3.9 from CI. Apply
   1.1 to 1.3. No image change needed.
3. Re-run the benchmark on the production image and update `docs/PERF.md`.
4. Move image, `.python-version`, CI and floor to 3.15 (add 3.15 to CI before the image).
5. Cleanup, with `TaskGroup` and the aware-datetime change as their own commits.

## How this was checked, and limits

- Machine: Apple M1, macOS, CPython 3.8.20 (uv) and 3.9 to 3.15 (Homebrew). **Not the
  production image**: Docker was not running. Expect different absolute times on Linux.
- The interpreter table was timed while the machine was heavily loaded, using CPU time and the
  minimum; the three runs mostly agreed closely. The repository benchmark was timed later on a
  quieter machine.
- The existing 3 tests passed on every version from 3.8 to 3.15, and on the edited copy on 3.15,
  where `version`, `serve` and `reconcile` (no feeds) also ran. Real feed fetching was not
  exercised.
- On 3.15 for Linux x86_64, all dependencies resolved as wheels (`pip download
  --only-binary=:all:`). The image was not built.
- `docs/PERF.md` does not match what was measured. It reports `flag_weight` as the largest stage
  (46%); here `Posting` construction was largest on 3.11. It reports a 1.9 GB peak; the
  benchmark peaked at 475 MB here. Different hardware explains times more easily than shares or
  memory, so re-record it from the image.

Sources: [What's New in 3.14](https://docs.python.org/3/whatsnew/3.14.html),
[What's New in 3.15](https://docs.python.org/3/whatsnew/3.15.html),
[release cycle](https://peps.python.org/api/release-cycle.json),
[3.15 slim image build](https://github.com/docker-library/python/blob/master/3.15/slim-trixie/Dockerfile).
