# Language Version Analysis: ledgerd

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | not a git repo |
| Scope | whole repo |
| Mode | normal; three speed measurements (M-1 to M-3) in a throwaway copy, best of 5 passes, on a busy machine |
| Lookups | endoflife.date live on 2026-12-27; CPython "What's New" 3.9 to 3.15 from the survey's cache (under 12 hours old) |
| Δ since last run | first run |

## TL;DR

ledgerd declares Python 3.8 (end of life 2024-10-07), the latest stable release is 3.15.3 (2026-12-08), and production already runs 3.11, so this application can raise its floor to 3.11 without cutting anyone off. **Speed:** `int.bit_count()` took the popcount stage from 0.66 s to 0.10 s and `@dataclass(slots=True)` took `Posting` construction from 1.39 s to 0.94 s (2 M items, Python 3.11.18 on a macOS arm64 laptop, not the production image); moving the runtime alone to 3.15, code unchanged, took the three-stage total from 2.24 s to 1.33 s on the same machine. **Before any runtime move:** `ledgerd` does not start on 3.12 or later (`distutils`), and `reconcile` would then fail on 3.14 or later (`get_event_loop`); both can be fixed today, on 3.8. **Cleanup:** a 3.11 floor lets four dependencies go (`tomli`, `pytz`, `python-dateutil`, `async-timeout`) and fixes the feed-cancellation bug noted in `fetch.py:18`.

Suggested order: RN-1 and RN-2, then floor 3.11 with NB-1 and NB-2, then the cleanup, then the image.

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Python | 3.8 (`pyproject.toml:5`) | 3.11.9 (`.python-version:1`) | 3.15.3 (2026-12-08, endoflife.date) | 7 releases | 2024-10-07 | no |

Release end-of-life dates from the same source: 3.9 2025-10-31, 3.10 2026-10-01, **3.11 2027-10-31**, 3.12 2028-10-31, 3.13 2029-10-31, 3.14 2030-10-31, 3.15 2031-10-31.

### Pins

| Where | Says | Role |
|---|---|---|
| `pyproject.toml:5` | `>=3.8` | floor |
| `pyproject.toml:22` | ruff `py37` | lint |
| `pyproject.toml:26` | mypy `3.8` | lint |
| `.python-version:1` | 3.11.9 | toolchain |
| `.github/workflows/ci.yml:8` | 3.9, 3.11 | CI |
| `Dockerfile:1` | `python:3.11-slim` | production (`README.md:11-12`: image only, no library users) |

### Pin findings

- The floor is past end of life. 3.9 (in CI) and 3.10 are too, so 3.11 is the oldest supported choice, with ten months left.
- CI never tests 3.8. It does work today: the 3 tests pass and `ledgerd version` runs on 3.8.20. pip resolves an older `aiohttp` (3.10.11) there.
- ruff targets 3.7, below the floor (`pyproject.toml:22`), which hides upgrade hints.

---

## Python: ready now

No speed finding on the hot path is available at 3.8. These are the fixes that unblock a newer runtime.

### RN-1. Replace `distutils.util.strtobool`

**Since** 3.8 (needed by 3.12) · **Win** safer · **Payoff** 3 · **Cost** 1 · **Sites** 1 · **Lint** none · **TODO-LANG-1**

`cli.py:5` is a top-level import of a module removed in 3.12. On 3.12.16, 3.14.11 and 3.15.3, in a fresh venv, even `ledgerd version` ends in `ModuleNotFoundError: No module named 'distutils'`. It works on 3.11 only because the module still exists there.

```python
_TRUE = {"y", "yes", "t", "true", "on", "1"}
_FALSE = {"n", "no", "f", "false", "off", "0"}


def strtobool(text: str) -> bool:
    word = text.lower()
    if word in _TRUE:
        return True
    if word in _FALSE:
        return False
    raise ValueError(f"invalid truth value {word!r}")
```

Then `cli.py:25` becomes `dry_run = strtobool(args.dry_run)`. Compared with the 3.11 stdlib function on 17 inputs, valid and invalid: `strtobool inputs 17 differences 0`.

### RN-2. `asyncio.run` in `fetch_blocking`

**Since** 3.7 (needed by 3.14) · **Win** safer · **Payoff** 3 · **Cost** 2 · **Sites** 1 · **TODO-LANG-2**

**Today** (`src/ledgerd/fetch.py:23-24`):

```python
    loop = asyncio.get_event_loop()
    return loop.run_until_complete(asyncio.wait_for(fetch_all(urls), 60))
```

```python
    return asyncio.run(asyncio.wait_for(fetch_all(urls), 60))
```

Calling `fetch_blocking([])` today: fine on 3.11, `DeprecationWarning` on 3.12, `RuntimeError There is no current event loop` on 3.14 and 3.15. The one difference: `asyncio.run` makes and closes its own loop and refuses to run inside a running one. The only caller (`cli.py:29`) is synchronous.

### RN-3. Aware UTC time and an explicit encoding

**Since** 3.8 · **Win** safer · **Payoff** 2 (neither is wrong in production today) · **Cost** 1 · **Sites** 2 · **TODO-LANG-3**

- `timeutil.py:10`: `datetime.utcnow()` is deprecated since 3.12. Use `datetime.now(timezone.utc)`. The result becomes timezone-aware; its one user prints it (`cli.py:27`), so the line gains `+00:00`.
- `config.py:20`: `open(path)` should say `encoding="utf-8"`. 3.15 makes that the default. The official image sets `LANG C.UTF-8`, so only other environments could differ. `read_notes` has no caller in this repo.

## Python: needs a bump

### What the bump costs

- **Bump to:** 3.11. 3.10 unlocks both speed edits but is already past end of life, and the cleanup needs 3.11.
- **Pins to change:** `pyproject.toml:5` (`>=3.11`), `:22` (`py311`), `:26` (`3.11`), `.github/workflows/ci.yml:8` (drop 3.9; add the next image version). `Dockerfile:1` and `.python-version` already say 3.11.
- **Who is cut off:** nobody. The image is the only way it is deployed. Anyone developing on 3.8 to 3.10 has to move.
- **Breaks or warns on the way:** nothing between 3.8 and 3.11 that the tests or the trial patches hit. 3.12 and later: RN-1, RN-2, RN-3.
- **Dependencies:** binary wheels of `aiohttp` 3.14.5 and its requirements installed on 3.11, 3.12, 3.14 and 3.15 on macOS arm64. Linux wheels for the image were not checked.
- **Verdict:** worth it. No production runtime change is needed for any NB finding.

### NB-1. `int.bit_count()` in `flag_weight`

**Since** 3.10 (floor 3.8: needs the bump) · **Win** speed · **Payoff** 3 · **Cost** 2 · **Sites** 1 of 1 · **Lint** ruff FURB161 · **TODO-LANG-4**
**Speed** measured (M-1): 0.66 s → 0.10 s on 3.11, 0.30 s → 0.11 s on 3.15, 2 M calls · **Hot path** 46% of reconcile in `docs/PERF.md`

**Today** (`src/ledgerd/bits.py:10`): `return bin(flags).count("1")`

**With `bit_count`:** `return flags.bit_count()`

It no longer builds a string per posting. Both count the bits of the absolute value, so negatives agree.

### NB-2. `@dataclass(slots=True)` on `Posting`

**Since** 3.10 (floor 3.8: needs the bump) · **Win** speed, memory · **Payoff** 3 · **Cost** 2 · **Sites** 1 of 2 · **TODO-LANG-5**
**Speed** measured (M-2): construction 1.39 s → 0.94 s on 3.11, 0.86 s → 0.65 s on 3.15; allocated bytes for 2 M objects 241130912 → 161128344 on 3.11 · **Hot path** 23% of reconcile and most of the 1.9 GB peak (`docs/PERF.md`)

**Today** (`src/ledgerd/models.py:13-14`):

```python
@dataclass
class Posting:
```

```python
@dataclass(slots=True)
class Posting:
```

`Posting` then rejects new attributes and has no `__dict__`. Nothing in the repo does either to a `Posting`, and a pickle round trip still works. **Do not do this to `Account`** (`models.py:24-39`): `annotate` sets unknown attributes and `extras` reads `__dict__`.

### NB-3. `TaskGroup` and `asyncio.timeout`

**Since** 3.11 · **Win** safer, drops-dep (`async-timeout`), less-code · **Payoff** 3 · **Cost** 2 · **Sites** 2 · **TODO-LANG-6**

**Today** (`src/ledgerd/fetch.py:11` and `:19`):

```python
    async with timeout(10):
        ...
        return await asyncio.gather(*(fetch_one(session, url) for url in urls))
```

```python
    async with asyncio.timeout(10):
        ...
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(fetch_one(session, url)) for url in urls]
        return [task.result() for task in tasks]
```

Also delete `from async_timeout import timeout` (`fetch.py:7`). This is what the comment at `fetch.py:18` asks for. Tried against a local server with one slow and one refused feed: today 1 `fetch_one` task is still running after the error, with the change 0. **Behaviour change:** callers get an `ExceptionGroup` wrapping `ClientConnectorError`, not the bare error; no code here catches it. `aiohttp` requires `async-timeout` only below 3.11, so the package leaves the build.

### NB-4. `zoneinfo` instead of `pytz`

**Since** 3.9 · **Win** drops-dep, safer · **Payoff** 3 · **Cost** 2 · **Sites** 2 in `timeutil.py` · **TODO-LANG-7**

```python
from zoneinfo import ZoneInfo
...
        parsed = parsed.replace(tzinfo=UTC)          # was pytz.utc.localize(parsed)
    return parsed.astimezone(ZoneInfo(zone))         # was pytz.timezone(zone)
```

`UTC` is `datetime.UTC` (3.11). In 80,000 random instants over four zones, 15,968 differ, **all from 2037 on**: `pytz` stops applying daylight saving there and `zoneinfo` does not. Edge inputs to know: an empty zone name raises `ValueError` (not a `KeyError`); a wrong-case name such as `europe/vienna` is accepted by `pytz`, and by `zoneinfo` on macOS, but should be expected to fail on Linux (not tested). `zoneinfo` needs system tzdata, which the official slim image installs.

### NB-5. `tomllib` instead of `tomli`

**Since** 3.11 · **Win** drops-dep · **Payoff** 3 · **Cost** 2 · **Sites** 1 (`config.py:6`, `:15`) · **TODO-LANG-8**

`import tomllib` and `tomllib.load(handle)`; the file is already opened in binary mode. **Check the deployed config first:** `tomli` 2.5.0 accepts TOML 1.1 syntax (a multi-line inline table), and `tomllib` on 3.11.18 rejects it with `TOMLDecodeError`. On 3.15.3 `tomllib` accepts it.

### NB-6. `datetime.fromisoformat` instead of `dateutil`

**Since** 3.11 · **Win** drops-dep · **Payoff** 3 · **Cost** 2 · **Sites** 1 (`timeutil.py:15`) · **TODO-LANG-9**

`parsed = datetime.fromisoformat(stamp)`. **It accepts less.** On 3.11 these parse with `isoparse` and raise `ValueError` with `fromisoformat`: `2026-12`, `2026`, `2026-361` (ordinal date), `2026-12-27T24:00:00`. The last one parses on 3.14 and 3.15. Offsets, `Z`, basic format, week dates and long fractions agreed. Check real supplier stamps before switching. No speed claim: `cutoff` is not on a measured path.

`pyproject.toml:9` allows any version from 2.8 up, and pip now installs `python-dateutil` 4.0.0, which pulls in `tzdata`. 2.9.0.post0 pulls in `six`. The differences above were the same on both.

### NB-7. Spelling clean-ups (one autofix pass)

**Since** 3.9 to 3.11 · **Win** less-code · **Payoff** 1 · **Cost** 1 after the bump · **TODO-LANG-10**

Built-in generics and `X | None` (`bits.py`, `config.py`, `fetch.py`, `models.py`), `@cache` (`bits.py:23`), `removeprefix` (`models.py:43-45`), `pairwise` (`bits.py:15`), `|` for dicts (`config.py:16`, `models.py:49`), `StrEnum` (`models.py:8`). One caution: `StrEnum` changes `f"{Side.DEBIT}"` from `Side.DEBIT` to `debit`. No site here formats it.

## Python: free with the upgrade

Raising the runtime (`Dockerfile:1`) is a separate step from raising the floor, and needs RN-1 and RN-2 first.

| Runtime, code unchanged (M-3) | 3.11 | 3.12 | 3.13 | 3.14 | 3.15 |
|---|---|---|---|---|---|
| `flag_weight`, s | 0.66 | 0.68 | 0.60 | 0.29 | 0.30 |
| `runs`, s | 0.19 | 0.18 | 0.18 | 0.17 | 0.17 |
| `Posting` construction, s | 1.39 | 1.09 | 0.93 | 0.91 | 0.86 |
| total, s | 2.24 | 1.95 | 1.71 | 1.37 | 1.33 |
| total with NB-1 and NB-2, s | 1.23 | 1.18 | 1.02 | 0.99 | 0.93 |

The gains overlap: after NB-1, `flag_weight` is 0.10 to 0.11 s on every version. 3.14 and 3.15 are too close here to choose on speed. 3.15 has a year more support; if its Linux wheels or behaviour cause trouble, use 3.14.5 or later (3.14.0 to 3.14.4 shipped a garbage collector that was reverted for memory pressure).

---

## Decision points

- **When to leave 3.11.** It ends on 2027-10-31. Once the image runs 3.14 or 3.15, raise the floor to match; this is an application, so nothing is gained by keeping it lower.
- **Parallel reconcile** (free-threaded build, sub-interpreters): a design change, worth a look only if reconcile is still too slow after NB-1, NB-2 and the runtime move. The reconcile driver is not in this repo.

## Not worth it

- `math.prod` (`bits.py:20`, ready now): same answers on the 4 inputs tried, but `scale` has no caller here.
- `itertools.batched` (`bits.py:30`): yields tuples, not slices; `chunked` has no caller here.
- `pairwise` for speed: spelling only (NB-7).
- `zip(strict=True)`: **never on `pair_up`** (`bits.py:37`), which drops the checksum row on purpose (`tests/test_bits.py:12`). In `runs` the two inputs always differ by one, so it would raise.
- `lazy import` (3.15): `cli.py:20-22` already defers the slow imports.
- `frozendict`, `sentinel` (3.15): would force a 3.15 floor for taste (`config.py:8`, `:10`).
- The 3.15 JIT: the release notes call it experimental.

## Seen on the way

- Dependencies have only lower bounds and `Dockerfile:4` installs without a lock file, so a rebuild can pick up a new major version (today `python-dateutil` 4.0.0) with no code change.
- `bits.py:23`: `bucket` has an unbounded cache keyed on amounts. It has no caller here; if outside code feeds it many distinct values, memory grows.

## TODO checklist

- [ ] **TODO-LANG-1** Replace `distutils` `strtobool` in `cli.py` (RN-1)
- [ ] **TODO-LANG-2** Use `asyncio.run` in `fetch.py` (RN-2)
- [ ] **TODO-LANG-3** `now(timezone.utc)` and `encoding="utf-8"` (RN-3)
- [ ] **TODO-LANG-4** Raise floor, lint targets and CI to 3.11; `bit_count` in `bits.py` (NB-1)
- [ ] **TODO-LANG-5** `slots=True` on `Posting` only (NB-2)
- [ ] **TODO-LANG-6** `TaskGroup`, `asyncio.timeout`; drop `async-timeout` (NB-3)
- [ ] **TODO-LANG-7** `zoneinfo`; drop `pytz` (NB-4)
- [ ] **TODO-LANG-8** `tomllib`; drop `tomli`, after checking the deployed config (NB-5)
- [ ] **TODO-LANG-9** `fromisoformat`; drop `python-dateutil`, after checking feed stamps (NB-6)
- [ ] **TODO-LANG-10** ruff `UP` autofix (NB-7)

Moving the image to 3.14 or 3.15 comes after TODO-LANG-1 and 2.

### Superseded

None.

## Verification

- `pytest -q` on every CI version. The 3 tests cover `flag_weight`, `runs` and `pair_up` only; nothing covers `cli`, `fetch`, `config` or `timeutil`, so add tests with TODO-LANG-1, 2, 6, 8 and 9.
- For TODO-LANG-4 and 5: `PYTHONPATH=src python bench/bench_bits.py` on the production image, before and after, then update `docs/PERF.md`. The sum printed by `flag_weight` must not change.
- Before an image move: `ledgerd version` and `ledgerd reconcile` under `python -W error::DeprecationWarning`.
- Keep old idioms out: ruff `target-version = "py311"` with `UP` and `FURB` selected.

Trial result: with RN-1, RN-2, NB-3 to NB-6 and `now(UTC)` applied in the copy, the 3 tests passed on 3.11 and 3.15, and `python -W error -m ledgerd.cli reconcile` with an empty config printed `fetched 0 feeds`.

## Measurements

Setup: macOS (Darwin 27.2.0) arm64, Homebrew CPython 3.11.18, 3.12.16, 3.13.18, 3.14.11, 3.15.3. Not the Linux production image. Load average ran from 2.67 to 53.59 during the runs, so every figure is the **fastest of 5 passes**. The copy came from the working folder (not a git repo). "Before" and "after" ran alternately in one loop; the after tree holds both M-1 and M-2 patches, which touch separate stages. `docs/PERF.md` was recorded on the production image, so its seconds and shares differ from these.

```bash
(cd $root && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src /opt/homebrew/bin/python$v bench/bench_bits.py)
```

### M-1. `flag_weight` (for NB-1)

- **Harness:** the repo's `bench/bench_bits.py`
- **Same answers:** 3 tests pass; `bin(v).count("1")` against `v.bit_count()` on 100009 values (0, negatives, 2**64, -(2**100), booleans, random): `differences 0`. Bench sum `48003594` in every run.

```diff
-    return bin(flags).count("1")
+    return flags.bit_count()
```

```text
flag_weight py3.11 before best 0.66 median 0.67 worst 1.6
flag_weight py3.11 after best 0.1 median 0.1 worst 0.11
flag_weight py3.15 before best 0.3 median 0.31 worst 1.07
flag_weight py3.15 after best 0.11 median 0.12 worst 0.29
```

### M-2. `Posting` construction and size (for NB-2)

- **Harness:** the repo's bench for time; a throwaway script that builds the same 2,000,000 postings under `tracemalloc` (allocated bytes) or reads `ru_maxrss` (peak process size, inputs included)
- **Same answers:** 3 tests pass with slots; pickle round trip equal

```diff
-@dataclass
+@dataclass(slots=True)
 class Posting:
```

```text
postings py3.11 before best 1.39 median 1.46 worst 2.7
postings py3.11 after best 0.94 median 0.97 worst 1.18
postings py3.15 before best 0.86 median 1.07 worst 2.6
postings py3.15 after best 0.65 median 0.71 worst 1.54
py3.11 before traced_bytes 241130912
py3.11 after traced_bytes 161128344
py3.11 before maxrss_bytes 446775296
py3.11 after maxrss_bytes 354926592
```

### M-3. The same benchmark across runtimes (for "free with the upgrade")

- **Harness:** the repo's `bench/bench_bits.py`, unchanged code ("before") and M-1 plus M-2 ("after"); `total_of_bests` adds the three fastest stage times
- **Same answers:** identical `flag_weight` sum, `runs` count (999416) and posting count on all five versions

```text
flag_weight py3.12 before best 0.68 median 0.69 worst 1.54
flag_weight py3.13 before best 0.6 median 0.64 worst 1.83
flag_weight py3.14 before best 0.29 median 0.32 worst 1.25
flag_weight py3.12 after best 0.1 median 0.11 worst 0.23
flag_weight py3.13 after best 0.1 median 0.11 worst 0.16
flag_weight py3.14 after best 0.1 median 0.11 worst 0.42
postings py3.12 before best 1.09 median 1.12 worst 2.47
postings py3.13 before best 0.93 median 0.96 worst 2.39
postings py3.14 before best 0.91 median 0.96 worst 2.98
runs py3.11 before best 0.19 median 0.2 worst 0.48
runs py3.12 before best 0.18 median 0.18 worst 0.46
runs py3.13 before best 0.18 median 0.19 worst 0.39
runs py3.14 before best 0.17 median 0.18 worst 0.91
runs py3.15 before best 0.17 median 0.18 worst 0.5
total_of_bests py3.11 before 2.24
total_of_bests py3.11 after 1.23
total_of_bests py3.12 before 1.95
total_of_bests py3.12 after 1.18
total_of_bests py3.13 before 1.71
total_of_bests py3.13 after 1.02
total_of_bests py3.14 before 1.37
total_of_bests py3.14 after 0.99
total_of_bests py3.15 before 1.33
total_of_bests py3.15 after 0.93
```

## Coverage

Scanned: 9 Python files, `pyproject.toml`, `Dockerfile`, CI workflow, `docs/PERF.md`. No other languages. Not done: ruff is not installed, so no linter counts (`/rusty deep` would add them); the production image was not built or run; Linux wheels and dependency security advisories were not checked.

## Notes (human)
