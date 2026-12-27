# Language Version Analysis: ledgerd

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | not a git repo |
| Scope | whole repo |
| Mode | normal; `bit_count`, `slots` and `fromisoformat` timed before and after in a throwaway copy, on macOS (not the production image) |
| Lookups | endoflife.date live on 2026-12-27; CPython `whatsnew` 3.9 to 3.15 from the local cache (under 12 hours old); PyPI and the `docker-library/python` Dockerfile live |
| Δ since last run | first run |

## TL;DR

`ledgerd` declares Python 3.8 (end of life 2024-10-07), production runs 3.11, and the latest stable release is **3.15.3** (2026-12-08). Nobody installs it as a library, so raising the floor to 3.11 cuts nobody off. **Speed:** `int.bit_count()` and `@dataclass(slots=True)` on `Posting` took the three benchmarked stages from 2.16 s to 1.20 s on 3.11 (M-1), and `slots` cut peak memory of a 2 M posting list by 23% (M-2). **Cleanup:** four of the five direct dependencies (`tomli`, `pytz`, `python-dateutil`, `async-timeout`) have standard-library replacements on 3.11. **Before moving the image past 3.11:** the CLI does not start on 3.12 or later (`distutils`), and `reconcile` then fails on 3.14 or later (`get_event_loop`); both can be fixed today. One thing matters for the speed figures: nothing under `src/` calls the benchmarked code (see "Seen on the way").

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Python | 3.8 (`pyproject.toml:5`) | 3.11.9 (`.python-version:1`), image 3.11 | 3.15.3 (released 2026-12-08) | 7 releases | 2024-10-07 | no |

Source of "latest" and end-of-life dates: https://endoflife.date/api/python.json

| Release | End of life |
|---|---|
| 3.8 | 2024-10-07 (past) |
| 3.9 | 2025-10-31 (past) |
| 3.10 | 2026-10-01 (past) |
| 3.11 | **2027-10-31** (10 months away) |
| 3.12 | 2028-10-31 |
| 3.13 | 2029-10-31 |
| 3.14 | 2030-10-31 |
| 3.15 | 2031-10-31 |

### Pins

| Where | Says | Role |
|---|---|---|
| `pyproject.toml:5` | `>=3.8` | floor |
| `pyproject.toml:22` | ruff `py37` | lint |
| `pyproject.toml:26` | mypy `3.8` | lint |
| `.python-version:1` | `3.11.9` | toolchain |
| `.github/workflows/ci.yml:8` | `3.9`, `3.11` | CI |
| `Dockerfile:1` | `python:3.11-slim` | production image |

### Pin findings

- The floor 3.8 is past end of life (`pyproject.toml:5`).
- CI never tests the floor: its lowest version is 3.9 (`.github/workflows/ci.yml:8`). The three tests do pass on 3.8.20 (run here), but they only cover `bits.py`.
- Ruff targets 3.7, below the floor (`pyproject.toml:22`), so it hides upgrade hints.
- Production and developers run 3.11 while the code is written for 3.8 (`Dockerfile:1`, `.python-version:1`).

---

## Python: ready now

Nothing here is a speed win: the speed features all need 3.10 or later. What the current floor does allow is removing the things that block a newer interpreter.

### RN-1. Drop `distutils`

| | |
|---|---|
| Since | replacement is plain Python (floor 3.8: allowed). `distutils` was removed in 3.12 |
| Win | safer |
| Payoff | 3: "removes ... a panic path, or a whole class of bug" |
| Cost | 2: "Needs judgment at each site" (a small function has to be written) |
| Sites | 1 |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-1 |

**Today** (`src/ledgerd/cli.py:5` and `:25`):

```python
from distutils.util import strtobool
...
dry_run = bool(strtobool(args.dry_run))
```

**Replacement:**

```python
def parse_bool(text: str) -> bool:
    value = text.lower()
    if value in ("y", "yes", "t", "true", "on", "1"):
        return True
    if value in ("n", "no", "f", "false", "off", "0"):
        return False
    raise ValueError(f"invalid truth value {value!r}")
```

The import is at module level, so every command fails, `ledgerd version` included. Checked here: in a virtual environment with the project installed, `version`, `serve` and `reconcile` all end in `ModuleNotFoundError: No module named 'distutils'` on 3.12, 3.14 and 3.15. Old and new agree on 20 inputs, invalid ones included.

### RN-2. `asyncio.run` instead of `get_event_loop`

| | |
|---|---|
| Since | 3.7 (floor 3.8: allowed). 3.14 made the old form raise |
| Win | safer |
| Payoff | 3: "removes ... a panic path" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-2 |

**Today** (`src/ledgerd/fetch.py:23-24`):

```python
loop = asyncio.get_event_loop()
return loop.run_until_complete(asyncio.wait_for(fetch_all(urls), 60))
```

**With `asyncio.run`:**

```python
async def limited() -> List[bytes]:
    return await asyncio.wait_for(fetch_all(urls), 60)

return asyncio.run(limited())
```

With RN-1 patched out, `reconcile` warns on 3.12 (`DeprecationWarning: There is no current event loop`) and raises `RuntimeError` on 3.14 and 3.15. `asyncio.run` closes its loop afterwards; code that expects the same loop across two calls would notice. No such code is in the repo. The wrapper was checked on 3.8, 3.9 and 3.15 with a stand-in for `fetch_all`; the 3.11 form (NB-6) was run against local feeds.

### RN-3. Aware `now` instead of `utcnow`

| | |
|---|---|
| Since | 3.2 (floor 3.8: allowed). `utcnow` is deprecated from 3.12 |
| Win | safer |
| Payoff | 2: "safer ... across one core module" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 |
| Hot path | none |
| Lint | ruff `DTZ003` |
| TODO | TODO-LANG-3 |

**Today** (`src/ledgerd/timeutil.py:10`): `return datetime.utcnow()`

**Replacement:** `return datetime.now(timezone.utc)`

The result becomes timezone-aware. The one caller prints it (`src/ledgerd/cli.py:27`), so the output gains `+00:00`. Anything outside this repo that parses that line would see the change.

### RN-4. State the encoding in `read_notes`

| | |
|---|---|
| Since | any version (floor 3.8: allowed). 3.15 changes the default to UTF-8 |
| Win | safer |
| Payoff | 3: "a whole class of bug (... wrong charset)" |
| Cost | 2: "changes behavior in an edge case" (a machine whose locale is not UTF-8) |
| Sites | 1 |
| Hot path | none; `read_notes` has no callers in the repo |
| Lint | ruff `PLW1514` (preview rule), or run with `-X warn_default_encoding` on 3.10+ |
| TODO | TODO-LANG-4 |

**Today** (`src/ledgerd/config.py:20`): `with open(path) as handle:`

**Replacement:** `with open(path, encoding="utf-8") as handle:`

Low urgency. It matters only if the files were written in a non-UTF-8 code page.

## Python: needs a bump

### What the bump costs

- **Bump to:** floor **3.11**. It unlocks every finding below, and production already runs it.
- **Pins to change:** `pyproject.toml:5` (`>=3.11`), `:22` (`py311`), `:26` (`3.11`), `.github/workflows/ci.yml:8` (drop 3.9; keep 3.11 and add the version the image moves to next). `.python-version` and `Dockerfile` already say 3.11.
- **Who is cut off:** nobody. `README.md` says "We deploy the image only; nobody installs `ledgerd` as a library."
- **Breaks or warns on the way:** nothing new at 3.11 (`distutils` only warns there). The later breaks are RN-1 to RN-4.
- **Dependencies:** installed and the tests passed on 3.11, 3.12, 3.14 and 3.15 (macOS arm64). The current `aiohttp` 3.14.5 already requires 3.10 or later and `python-dateutil` 4.0.0 requires 3.11 or later, so a floor of 3.8 is not what the image resolves today.
- **Verdict:** worth it. Plan the next step too: 3.11 leaves support on 2027-10-31 (see Decision points).

Ordered speed first, then dependency removals, then other cleanup.

### NB-1. `int.bit_count()` for `flag_weight`

| | |
|---|---|
| Since | 3.10 (floor 3.8: needs the bump) |
| Win | speed |
| Speed claim | measured (M-1: 0.65 s → 0.10 s for 2 M calls, 3.11) |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot" |
| Cost | 2: "needs a floor bump that stays inside the project's support policy" |
| Sites | 1 of 1; not used yet |
| Hot path | `docs/PERF.md`: `flag_weight` is 46% of reconcile |
| Lint | ruff `FURB161` |
| TODO | TODO-LANG-6 |

**Today** (`src/ledgerd/bits.py:10`): `return bin(flags).count("1")`

**With `bit_count`:** `return flags.bit_count()`

It counts bits without building a string. Old and new agree on 200,011 integers, including zero, negatives (both count the bits of the absolute value), booleans and values past 64 bits. On 3.14 and 3.15 the old form is itself faster (M-5), so the gap there is about 3 times instead of 6.

### NB-2. `@dataclass(slots=True)` on `Posting`

| | |
|---|---|
| Since | 3.10 (floor 3.8: needs the bump) |
| Win | speed, and memory |
| Speed claim | measured (M-1: construction 1.32 s → 0.91 s; M-2: peak RSS 418 MB → 322 MB) |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 of 2 dataclasses |
| Hot path | `docs/PERF.md`: construction is 23%; peak memory is "almost all" `Posting` objects |
| Lint | none |
| TODO | TODO-LANG-7 |

**Today** (`src/ledgerd/models.py:13-21`):

```python
@dataclass
class Posting:
    account: str
    side: Side
    cents: int
    flags: int = 0
    memo: Optional[str] = None
```

**With slots:** `@dataclass(slots=True)`, nothing else changes.

What changes in behaviour: setting a new attribute raises `AttributeError`, `vars(posting)` raises `TypeError`, and `pickle` protocols 0 and 1 raise `TypeError` (2 and later work, the default included). Equality, `repr`, `asdict`, `replace` and `copy` behave as before. No code in the repo does any of the three.

**Do not apply it to `Account`** (`models.py:24-39`): `annotate` adds attributes at run time and `extras` reads `__dict__`.

Attribute reads showed no reliable gain (M-2), so none is claimed.

### NB-3. `datetime.fromisoformat` replaces `python-dateutil`

| | |
|---|---|
| Since | 3.11 for full ISO 8601 input (floor 3.8: needs the bump) |
| Win | drops-dep, speed |
| Speed claim | measured (M-3: parse 2.86 µs → 0.075 µs). `cutoff` is not on a benchmarked path, so this matters less than NB-1 and NB-2 |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 (`timeutil.py:15`), the only use of `dateutil` |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-8 |

**Today** (`src/ledgerd/timeutil.py:15`): `parsed = isoparse(stamp)`

**With `fromisoformat`:** `parsed = datetime.fromisoformat(stamp)`

**Check your feeds first.** `isoparse` accepts these and `fromisoformat` raises `ValueError` (M-3):

| Input | Meaning under `isoparse` |
|---|---|
| `2026-03` | 1 March |
| `2026` | 1 January |
| `2026-088` | ordinal day |
| `2026-03-29T24:00:00` | next midnight |
| `2026-03-29t01:30:00z` | lowercase `t` and `z` |

This list comes from 22 test strings, so it may not be complete. `tzdata` also leaves the Python install if nothing else asks for it, because `python-dateutil` 4.0.0 is what pulls it in (see NB-4).

### NB-4. `zoneinfo` replaces `pytz`

| | |
|---|---|
| Since | 3.9 (floor 3.8: needs the bump) |
| Win | drops-dep, safer |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 function (`timeutil.py:17-18`), the only use |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-9 |

**Today** (`src/ledgerd/timeutil.py:16-18`):

```python
if parsed.tzinfo is None:
    parsed = pytz.utc.localize(parsed)
return parsed.astimezone(pytz.timezone(zone))
```

**With `zoneinfo`:**

```python
if parsed.tzinfo is None:
    parsed = parsed.replace(tzinfo=timezone.utc)
return parsed.astimezone(ZoneInfo(zone))
```

This also fixes a date bug. **From 2038 on, the current code drops daylight saving time**: for `2038-03-28T07:11:00+00:00` in `Europe/Vienna` it returns `08:11+01:00`, and `zoneinfo` returns `09:11+02:00`. From 1971 to 2036 the old and new pipelines agreed on every one of 80,172 stamps in each of four zones (M-3).

Other differences:

- An empty zone name raises `ValueError` instead of a `KeyError` subclass.
- `pytz` accepts `europe/vienna`. `zoneinfo` looks names up as files, so on Linux a wrong case should fail (reasoned; on macOS it was accepted here).
- `zoneinfo` reads the system time zone database. The official `slim-trixie` Dockerfile installs `tzdata`. On Windows, add the `tzdata` package.

### NB-5. `tomllib` replaces `tomli`

| | |
|---|---|
| Since | 3.11 (floor 3.8: needs the bump) |
| Win | drops-dep |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: "needs a floor bump that stays inside the project's support policy" |
| Sites | 1 (`config.py:6`, `:15`), the only use |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-10 |

`import tomli` becomes `import tomllib`, and `tomli.load` becomes `tomllib.load`. The file is already opened in binary mode (`config.py:14`). On 3.15 `tomllib` also reads TOML 1.1.0.

### NB-6. `asyncio.timeout` replaces `async-timeout`

| | |
|---|---|
| Since | 3.11 (floor 3.8: needs the bump) |
| Win | drops-dep, less-code |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: "needs a floor bump that stays inside the project's support policy" |
| Sites | 2 (`fetch.py:11`, `:24`) |
| Hot path | none |
| Lint | ruff `UP041` covers the exception alias only |
| TODO | TODO-LANG-11 |

**Today** (`src/ledgerd/fetch.py:11`): `async with timeout(10):`

**With `asyncio.timeout`:** `async with asyncio.timeout(10):`, and for RN-2:

```python
async def limited() -> List[bytes]:
    async with asyncio.timeout(60):
        return await fetch_all(urls)

return asyncio.run(limited())
```

The dependency really leaves: `aiohttp` asks for `async-timeout` only below 3.11, and `uv pip tree` on 3.11 shows it only as a direct dependency of `ledgerd`. Both forms raise the built-in `TimeoutError` on 3.11 (checked).

### NB-7. `TaskGroup` for the feed fetches

| | |
|---|---|
| Since | 3.11 (floor 3.8: needs the bump) |
| Win | safer |
| Payoff | 2: "safer ... across one core module" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-12 |

**Today** (`src/ledgerd/fetch.py:18-19`):

```python
# If one feed fails we want the others cancelled, but today they keep running.
return await asyncio.gather(*(fetch_one(session, url) for url in urls))
```

**With `TaskGroup`:**

```python
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(fetch_one(session, url)) for url in urls]
return [task.result() for task in tasks]
```

This does what the comment asks: in a test, the sibling task finished anyway under `gather` and was cancelled under `TaskGroup`. **The exception changes**: a failed feed now raises `ExceptionGroup`, not `ClientConnectorError`. Nothing in the repo catches it today, but any new `except` needs `except*`.

### NB-8. Typing syntax and small idioms (one autofix)

| | |
|---|---|
| Since | 3.9 (`list[int]`, `removeprefix`, `cache`), 3.10 (`X \| Y`) (floor 3.8: needs the bump) |
| Win | less-code |
| Payoff | 2: "Makes code shorter or safer at ten or more sites" |
| Cost | 2: "needs a floor bump that stays inside the project's support policy" |
| Sites | 14 `List`/`Dict`/`Tuple` uses and 2 `Optional`/`Union` uses in 4 files; 1 `lru_cache(maxsize=None)` (`bits.py:23`); 1 prefix strip (`models.py:43-45`) |
| Hot path | none |
| Lint | ruff `UP006`, `UP035`, `UP007`, `UP045`, `UP033`, `FURB188` |
| TODO | TODO-LANG-13 |

**Today** (`src/ledgerd/bits.py:34`):

```python
def pair_up(debits: Sequence[int], credits: Sequence[int]) -> List[Tuple[int, int]]:
```

**With built-in generics:**

```python
def pair_up(debits: Sequence[int], credits: Sequence[int]) -> list[tuple[int, int]]:
```

Also `memo: str | None` (`models.py:21`), `@cache` (`bits.py:23`) and `code.removeprefix(prefix)` (`models.py:43-45`). `Sequence` and `Iterable` move to `collections.abc`. Ruff is not installed here, so these counts are from a text search.

## Python: free with the upgrade

These need no code change. Running a newer image delivers them; the floor does not have to move.

| Since | Gain | Source |
|---|---|---|
| 3.12 | List, dict and set comprehensions "up to two times" faster | `whatsnew/3.12`, PEP 709 |
| 3.14 | asyncio standard benchmarks improved "by 10-20%" | `whatsnew/3.14`, asyncio |
| 3.15 | A built-in sampling profiler (`profiling.sampling`) | `whatsnew/3.15`, PEP 799 |

On this repo's benchmark, unchanged code got faster on newer interpreters (M-5, fastest of 5 runs): `flag_weight` 0.66 s on 3.11 and 0.30 s on 3.15; `Posting` construction 1.31 s and 0.84 s. `runs`, a list comprehension, did not move beyond noise. The machine was heavily loaded and these are Homebrew and asdf builds on macOS, so treat the figures as a direction, not a forecast for the image. **The image cannot move past 3.11 until RN-1 is done**, or past 3.13 until RN-2 is done.

---

## Decision points

- **Which image next.** 3.11 stops getting security fixes on 2027-10-31. Suggestion: **3.14** (supported to 2030-10-31). `frozenlist` 1.8.0, an `aiohttp` dependency, has `cp314` wheels on PyPI and no `cp315` wheels; on 3.15 it installs the pure-Python wheel. Go to 3.15 instead once those wheels exist. Trigger: RN-1 to RN-3 merged; do it before autumn 2027.
- **Multi-core reconcile** (free-threaded build, or `InterpreterPoolExecutor`, both 3.14). The free-threaded build is supported but optional, and `whatsnew/3.14` puts its single-thread penalty at "roughly 5-10%". Trigger: reconcile is wired into the service, NB-1 and NB-2 are done, and a profile still shows it too slow on one core.
- **The experimental JIT.** `whatsnew/3.15` reports gains on its own benchmark suite, but it is experimental. Trigger: it is enabled by default in the official images.

## Not worth it

- **`itertools.pairwise` in `runs`** (3.10): no speed gain on the hot path, 0.137 s against 0.136 s (M-4). It avoids one list copy; take it only if memory in `runs` matters.
- **`zip(strict=True)`**: `pair_up` drops the checksum row on purpose (`bits.py:35-36`, and `tests/test_bits.py:13`). In `runs` the two inputs differ in length by design, so `strict` would raise. **Do not add it**, and leave ruff `B905` off.
- **`slots=True` on `Account`**: breaks `annotate` and `extras`.
- **`math.prod`** (`bits.py:20`, 3.8, allowed today): one site, no callers, no measured hot path. Fine to change while passing by.
- **`itertools.batched`** (3.12): yields tuples where `chunked` yields slices of the input type, and needs a floor of 3.12.
- **`StrEnum`** for `Side`: changes what `str(Side.DEBIT)` returns, for no gain.
- **Lazy imports** (3.15): `cli.py:20-22` already keeps start-up fast on every version.
- **`frozendict`, `sentinel`** (3.15): the present forms work, and both would force a floor of 3.15.
- **Dict `|`** (3.9): same length, same behaviour.

## Seen on the way

- **The hot path is not reachable from the service.** Nothing under `src/` imports `bits` or `models`; `reconcile` only fetches the feeds and prints a count (`src/ledgerd/cli.py:29-30`). NB-1 and NB-2 speed up `bench/bench_bits.py` today. If the real reconcile code lives elsewhere, check that it uses these functions.
- **`bucket` has an unbounded cache** keyed on the amount (`src/ledgerd/bits.py:23`), so memory grows with every distinct value. It has no callers in the repo.
- **`docs/PERF.md` cannot be compared with these runs.** It records 4.81 s for `flag_weight`; this machine took 0.65 s with the same input size. The file names no hardware or interpreter version.

## TODO checklist

Do 1 to 5 first: they are safe today and the floor bump tidies up after them.

- [ ] **TODO-LANG-1** Replace `distutils.strtobool` in `cli.py` (RN-1)
- [ ] **TODO-LANG-2** Use `asyncio.run` in `fetch_blocking` (RN-2)
- [ ] **TODO-LANG-3** Replace `utcnow` in `timeutil.py` (RN-3)
- [ ] **TODO-LANG-4** Add `encoding="utf-8"` in `read_notes` (RN-4)
- [ ] **TODO-LANG-5** Raise the floor to 3.11 in `pyproject.toml:5`, `:22`, `:26` and the CI matrix (pin findings)
- [ ] **TODO-LANG-6** `flags.bit_count()` in `bits.py:10` (NB-1)
- [ ] **TODO-LANG-7** `slots=True` on `Posting` only (NB-2)
- [ ] **TODO-LANG-8** Check feed timestamp formats, then use `fromisoformat` and drop `python-dateutil` (NB-3)
- [ ] **TODO-LANG-9** Use `zoneinfo` and drop `pytz` (NB-4)
- [ ] **TODO-LANG-10** Use `tomllib` and drop `tomli` (NB-5)
- [ ] **TODO-LANG-11** Use `asyncio.timeout` and drop `async-timeout` (NB-6)
- [ ] **TODO-LANG-12** Use `TaskGroup` in `fetch_all` (NB-7)
- [ ] **TODO-LANG-13** Turn on ruff `UP` and `FURB188` and apply the autofix (NB-8)

### Superseded

None (first run).

## Verification

- **All TODOs:** `pytest -q` in CI on 3.11 and on the next image version. The three tests cover only `bits.py`, so add tests with each change below.
- **1 to 4:** run `python -W error::DeprecationWarning -m ledgerd.cli serve` and `... reconcile` on 3.11 and on 3.14. Add a `parse_bool` test with an invalid value.
- **6 and 7:** `python bench/bench_bits.py` on the production image, before and after. Record the image and hardware in `docs/PERF.md`.
- **8 and 9:** a `cutoff` test with naive and aware stamps, both daylight saving changes, one date after 2038, and every timestamp shape your feeds send.
- **11 and 12:** a test that serves two feeds locally, one failing, and checks the exception type and that the other request is cancelled.
- **13:** `ruff check` with `target-version = "py311"`.

A combined trial of TODOs 1 to 4 and 8 to 12 (RN-2 in its NB-6 form) ran cleanly on 3.11 and 3.15 with `-W error::DeprecationWarning`: two local feeds fetched, `serve` and `reconcile` worked, and the three tests passed.

## Measurements

Apple M1, 8 cores, 16 GB, macOS 27.2.1. Homebrew CPython 3.11.18 unless stated (production is `python:3.11-slim` on Linux, not measured). Scratch copy made by `rusty.py scratch` from the working tree (not a git repo). Load average was about 3 to 4 for M-1 and M-2, and 16 to 55 for M-3 to M-5, caused by other work on the machine.

### M-1. The repo benchmark (for NB-1, NB-2)

- **Harness:** `bench/bench_bits.py`, 2,000,000 items, original and patched `src` alternating.
- **Command:** `PYTHONPATH=<scratch>/<src or src_after> python3.11 bench/bench_bits.py`, 7 passes each
- **Result (median, range):** `flag_weight` 0.65 s (0.64-0.66) → 0.10 s (0.10-0.10); `postings` 1.32 s (1.30-1.57) → 0.91 s (0.89-0.99); `runs`, unchanged code, 0.19 s → 0.19 s.
- **Same answers:** the bit total (48003594) and run count (999416) match; 3 tests pass; 200,011 integers compared with 0 differences.

```diff
--- src/ledgerd/bits.py
+++ src_after/ledgerd/bits.py
-    return bin(flags).count("1")
+    return flags.bit_count()
--- src/ledgerd/models.py
+++ src_after/ledgerd/models.py
-@dataclass
+@dataclass(slots=True)
 class Posting:
```

```text
== 3.11 src pass 2            == 3.11 src_after pass 2
flag_weight 0.65 48003594     flag_weight 0.1 48003594
runs 0.19 999416              runs 0.19 999416
postings 1.31 2000000         postings 0.91 2000000
== 3.11 src pass 3            == 3.11 src_after pass 3
flag_weight 0.65 48003594     flag_weight 0.1 48003594
runs 0.18 999416              runs 0.19 999416
postings 1.3 2000000          postings 0.89 2000000
```

### M-2. Memory and attribute reads (for NB-2)

- **Harness:** throwaway. `rss.py` builds 2,000,000 `Posting` objects and reads `ru_maxrss`; `mem.py` builds them under `tracemalloc` and times a `cents + flags` loop.
- **Command:** `PYTHONPATH=<scratch>/<src or src_after> python3.11 mem.py` (and `rss.py`), 3 passes each
- **Result:** peak RSS 418 MB → 322 MB; traced 241.1 MB → 161.1 MB; attribute loop 0.167 s → 0.160 s (one pass of the old code took 0.283 s; no gain claimed).
- **Same answers:** sums match. The behaviour differences are listed in NB-2.

```text
== src                                  == src_after
traced_MB 241.1                         traced_MB 161.1
attr_read_s 0.167 281525904858537338085 attr_read_s 0.16 281525904858537338085
maxrss_MB 418.2                         maxrss_MB 321.8
```

### M-3. Timestamp parsing and `cutoff` (for NB-3, NB-4)

- **Harness:** throwaway `iso.py`: `timeit` on `isoparse` and `fromisoformat`, and on the old and new `cutoff` bodies; then both bodies compared every 7 h 13 min.
- **Command:** `venv3.11/bin/python iso.py` (`python-dateutil` 4.0.0, `pytz` 2026.6), 7 repeats
- **Result (fastest):** parse with `Z` 2.86 µs → 0.075 µs; with offset 4.09 µs → 0.105 µs; whole `cutoff` 5.10 µs → 0.37 µs.
- **Same answers:** no. See the tables and lists in NB-3 and NB-4.

```diff
-    parsed = isoparse(stamp)
+    parsed = datetime.fromisoformat(stamp)
     if parsed.tzinfo is None:
-        parsed = pytz.utc.localize(parsed)
-    return parsed.astimezone(pytz.timezone(zone))
+        parsed = parsed.replace(tzinfo=timezone.utc)
+    return parsed.astimezone(ZoneInfo(zone))
```

```text
parse 2026-03-29T01:30:00Z isoparse min_us 2.863 max_us 2.913
parse 2026-03-29T01:30:00Z fromisoformat min_us 0.075 max_us 0.089
cutoff Europe/Vienna 1971 2037 inputs 80172 differences 0
cutoff Europe/Vienna 2038 2100 inputs 75310 differences 44115 ('2038-03-28T07:11:00+00:00', '2038-03-28T08:11:00+01:00', '2038-03-28T09:11:00+02:00')
cutoff old min_us 5.099 max_us 15.756
cutoff new min_us 0.369 max_us 0.382
```

### M-4. `pairwise` in `runs` (rejected)

- **Harness:** throwaway `pw.py`, the real `bits.runs` against a `pairwise` version, 2,000,000 amounts, 7 repeats, twice.
- **Command:** `PYTHONPATH=<scratch>/src python3.11 pw.py`
- **Result:** no gain.
- **Same answers:** yes, including empty, one item and zero.

```diff
-    return [(a, b) for a, b in zip(cents, cents[1:]) if (a < 0) != (b < 0)]
+    return [(a, b) for a, b in pairwise(cents) if (a < 0) != (b < 0)]
```

```text
zip min 0.136 max 0.144
pairwise min 0.136 max 0.141
zip min 0.137 max 0.147
pairwise min 0.133 max 0.138
```

### M-5. The same benchmark across interpreters (free gains)

- **Harness:** `bench/bench_bits.py`, 5 passes per version and side. Homebrew builds, except 3.13.7 from asdf.
- **Command:** as M-1 with `python3.10` to `python3.15`
- **Result:** fastest of 5, in seconds. Medians varied too widely under load to use.
- **Same answers:** totals match on every version.

| Python | `flag_weight` old → new | `postings` old → new | `runs` (old) |
|---|---|---|---|
| 3.10 | 0.74 → 0.17 | 1.64 → 1.11 | 0.19 |
| 3.11 | 0.66 → 0.10 | 1.31 → 0.89 | 0.18 |
| 3.12 | 0.67 → 0.10 | 1.08 → 0.94 | 0.17 |
| 3.13 | 0.62 → 0.10 | 0.98 → 0.80 | 0.19 |
| 3.14 | 0.30 → 0.10 | 0.85 → 0.65 | 0.17 |
| 3.15 | 0.30 → 0.11 | 0.84 → 0.65 | 0.18 |

```text
('3.11', 'src', 'flag_weight') median 0.67 min 0.66 max 0.67
('3.15', 'src', 'flag_weight') median 0.33 min 0.3 max 0.57
('3.11', 'src', 'postings') median 1.43 min 1.31 max 1.45
('3.15', 'src', 'postings') median 0.94 min 0.84 max 0.98
```

## Coverage

- **Scanned:** 9 Python files (`src/`, `tests/`, `bench/`), `pyproject.toml`, `.python-version`, the CI workflow, `Dockerfile`, `README.md`, `docs/PERF.md`. No other languages.
- **Not done:** the production Linux image was not built or timed. Ruff is not installed, so there are no linter counts (`deep` mode would add them). mypy was not run.
- **Release notes:** searched for the features, modules and removals that touch this code, not read line by line. The feature catalog reaches 3.15.

## Notes (human)
