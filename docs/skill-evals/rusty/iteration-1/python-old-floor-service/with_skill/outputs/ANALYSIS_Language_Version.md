# Language Version Analysis: ledgerd

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | not a git repo |
| Scope | whole repo |
| Mode | normal (ruff is not installed here) |
| Lookups | live on 2026-12-27. The survey's fetch of the 3.13 notes failed once (HTTP 503); they were fetched separately, live, the same day |
| Δ since last run | first run |

## TL;DR

ledgerd declares Python 3.8 (end of life 2024-10-07), but the image it ships in runs 3.11, and the latest release is 3.15.3. Nothing the 3.8 floor already allows makes the hot path faster, so **the speed gains need the floor raised to 3.11**, which costs a few config lines because only the image is deployed. The top three moves are `int.bit_count()` on the 46% stage (speed), `@dataclass(slots=True)` on `Posting`, the 23% stage (speed and memory), and dropping four dependencies for the standard library (`tomli`, `pytz`, `python-dateutil`, `async-timeout`). The 18% stage, `bits.runs`, gets no reliable speed gain from any feature checked. Before the image moves past 3.11, two things must be fixed: `import distutils` (gone in 3.12) and `asyncio.get_event_loop()` (raises in 3.14). Both can be fixed today.

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Python | 3.8 (`pyproject.toml:5`) | 3.11.9 (`.python-version`), image `3.11-slim` | 3.15.3 (2026-12-08; 3.15.0 on 2026-10-09) | 7 feature releases | 2024-10-07 | no |

Source for "latest" and the end-of-life dates: <https://endoflife.date/api/python.json>.

### Pins

| Where | Says | Role |
|---|---|---|
| `pyproject.toml:5` | `requires-python = ">=3.8"` | floor |
| `pyproject.toml:22` | ruff `target-version = "py37"` | lint |
| `pyproject.toml:26` | mypy `python_version = "3.8"` | lint |
| `.python-version:1` | `3.11.9` | toolchain |
| `.github/workflows/ci.yml:8` | `["3.9", "3.11"]` | CI |
| `Dockerfile:1` | `python:3.11-slim` | production |

### Pin findings

- **The floor is past end of life.** 3.8 has had no security fixes since 2024-10-07. 3.9 (2025-10-31) and 3.10 (2026-10-01) are out too.
- **The floor is never tested.** CI's lowest version is 3.9 (`ci.yml:8`).
- **Ruff targets 3.7** (`pyproject.toml:22`), below the floor, so its upgrade rules stay quiet about things the floor already allows.
- **The floor is three releases below production** (`Dockerfile:1`). `README.md:11-12` says only the image is deployed and nobody installs ledgerd as a library.
- **The runtime has its own clock.** 3.11 reaches end of life on 2027-10-31, ten months from now.

---

## Python: ready now

The floor allows these today. None is a speed gain: they are safety fixes, and two of them unblock the newer runtimes.

### RN-1. Explicit encoding: `open(path, encoding="utf-8")`

| | |
|---|---|
| Since | 3.0 (floor 3.8: allowed). It matters because 3.15 changes the default (PEP 686) |
| Win | safer |
| Payoff | 2: "shorter or safer ... across one core module". Lower than the wrong-charset anchor at 3 because the image sets `LANG=C.UTF-8`, so production cannot hit it |
| Cost | 1: "Mechanical ... the floor stays where it is" |
| Sites | 1 of 1 hit. `read_notes` has no caller in this repo |
| Hot path | none |
| Lint | ruff PLW1514 (preview only) |
| TODO | TODO-LANG-1 |

**Today** (`src/ledgerd/config.py:20`): `with open(path) as handle:`

**With:** `with open(path, encoding="utf-8") as handle:`

If some notes files are in another encoding, name that one instead.

### RN-2. Own boolean parser instead of `distutils`

| | |
|---|---|
| Since | any version (floor 3.8: allowed). `distutils` is removed in 3.12 |
| Win | safer, build |
| Payoff | 2: "shorter or safer ... across one core module". Not 3: the crash cannot happen on the 3.11 image |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 (`cli.py:5`, used at `cli.py:25`) |
| Hot path | none |
| Lint | ruff UP035 may flag the import; not verified |
| TODO | TODO-LANG-2 |

**Today** (`src/ledgerd/cli.py:5,25`):

```python
from distutils.util import strtobool
...
dry_run = bool(strtobool(args.dry_run))
```

**With:**

```python
_TRUE = frozenset({"y", "yes", "t", "true", "on", "1"})
_FALSE = frozenset({"n", "no", "f", "false", "off", "0"})


def parse_bool(text: str) -> bool:
    value = text.lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise ValueError(f"invalid truth value {text!r}")
```

The import is at the top of the module, so on 3.12 or later without `setuptools` installed every command fails, `ledgerd version` included. A developer machine that has `setuptools` will not show this, because it supplies its own `distutils`.

### RN-3. `asyncio.run` instead of `get_event_loop`

| | |
|---|---|
| Since | 3.7 (floor 3.8: allowed). `get_event_loop()` with no current loop raises from 3.14 |
| Win | safer |
| Payoff | 2: "shorter or safer ... across one core module". Not 3: no crash on 3.11 |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 (`fetch.py:23-24`) |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-3 |

**Today** (`src/ledgerd/fetch.py:22-24`):

```python
def fetch_blocking(urls: List[str]) -> List[bytes]:
    loop = asyncio.get_event_loop()
    return loop.run_until_complete(asyncio.wait_for(fetch_all(urls), 60))
```

**With:**

```python
def fetch_blocking(urls: List[str]) -> List[bytes]:
    return asyncio.run(asyncio.wait_for(fetch_all(urls), 60))
```

`asyncio.run` makes a new loop and closes it. That is right for the one caller, `cli.py:29`.

### RN-4. Aware UTC time instead of `utcnow()`

| | |
|---|---|
| Since | 3.2 (floor 3.8: allowed). `utcnow()` is deprecated from 3.12 |
| Win | safer |
| Payoff | 2: "tooling that catches a kind of mistake from now on" (with DTZ003 on) |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 (`timeutil.py:10`, printed at `cli.py:27`) |
| Hot path | none |
| Lint | ruff DTZ003 |
| TODO | TODO-LANG-4 |

**Today:** `return datetime.utcnow()`

**With:** `return datetime.now(timezone.utc)` (at floor 3.11, `datetime.now(UTC)`).

The new value carries a time zone: the `serve` line prints `+00:00`, and comparing it with a naive `datetime` raises. No such comparison exists in this repo.

---

## Python: needs a bump

### What the bump costs

- **Bump to:** `requires-python = ">=3.11"`. It unlocks every finding below, and production already runs it.
- **Pins to change:** `pyproject.toml:5`, `pyproject.toml:22` (`py311`, or delete the line so ruff reads `requires-python`), `pyproject.toml:26`, `.github/workflows/ci.yml:8` (drop 3.9). `Dockerfile:1` and `.python-version:1` already satisfy it.
- **Who is cut off:** nobody who deploys the image. Developers on 3.10 or older would have to upgrade.
- **Breaks or warns on the way to 3.11:** nothing found.
- **Breaks or warns when the runtime moves past 3.11** (a separate step):
  - `cli.py:5` `distutils`, removed in 3.12 (RN-2).
  - `fetch.py:23` `get_event_loop()`: deprecation warning on 3.12, `RuntimeError` on 3.14 (RN-3; both checked in a throwaway snippet).
  - `timeutil.py:10` `utcnow()`, deprecated in 3.12 (RN-4).
  - `config.py:20` default encoding, changes in 3.15 (RN-1).
- **Dependencies** (PyPI, checked 2026-12-27): `aiohttp` 3.14.5 needs 3.10+ and has 3.14 and 3.15 Linux wheels, as do `multidict`, `yarl` and `propcache`. `frozenlist` 1.8.0 (pulled in by `aiohttp`) has 3.14 wheels but **no 3.15 wheel**, so on 3.15 it installs as pure Python.
- **No lock file:** every image build takes the newest release each range allows. See NB-5 for one change that already arrives this way.
- **Verdict:** worth it. Raise the floor to 3.11 now. Move the runtime to 3.14 after RN-2 and RN-3; wait on 3.15 until `frozenlist` ships a wheel.

"Spot check" below means a stand-alone snippet with the same shape as the code, run on an Apple M1 laptop with Homebrew Pythons. It did not run repo code, the machine was noisy, and it is not the production image. Treat the ratios as direction, not as forecasts.

### NB-1. `int.bit_count()`: the largest stage

| | |
|---|---|
| Since | 3.10 (floor 3.8: needs the bump) |
| Win | speed |
| Speed claim | measured hot path: `bits.flag_weight`, 4.81 s of 10.45 s (46%), `docs/PERF.md:7`. The size of the gain is from the spot check, not from the repo's benchmark |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot" |
| Cost | 2: "a floor bump that stays inside the project's support policy (an application ...)" |
| Sites | 1 of 1 hit; not used anywhere yet |
| Hot path | `flag_weight`, once per posting |
| Lint | ruff FURB161 |
| TODO | TODO-LANG-5 |

**Today** (`src/ledgerd/bits.py:10`): `return bin(flags).count("1")`

**With:** `return flags.bit_count()`

No string is built per posting. The result is the same for negative values too, since both count the bits of the absolute value. Spot check, including the function call: **5 to 9 times faster on 3.11 to 3.13**, about 2.5 times on 3.14 and 3.15 (where the old form is itself faster). If the 3.11 ratio holds in production, this stage falls from 4.8 s to under 1 s. That is an extrapolation: run the benchmark.

### NB-2. `@dataclass(slots=True)` on `Posting`

| | |
|---|---|
| Since | 3.10 (floor 3.8: needs the bump) |
| Win | speed, and less memory |
| Speed claim | measured hot path: `Posting` construction, 2.37 s (23%), `docs/PERF.md:9`. Gain from the spot check |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot" |
| Cost | 2: "Needs judgment at each site" plus the floor bump |
| Sites | 1 of 2 hits. `Account` does **not** qualify |
| Hot path | millions of `Posting` objects per run (`models.py:15`) |
| Lint | none |
| TODO | TODO-LANG-6 |

**Today** (`src/ledgerd/models.py:13-14`):

```python
@dataclass
class Posting:
```

**With:**

```python
@dataclass(slots=True)
class Posting:
```

Nothing in this repo adds attributes to a `Posting` or reads its `__dict__`. Check any importer that lives elsewhere. Do **not** do this to `Account` (`models.py:24-39`): `annotate` uses `setattr` with unknown names and `extras` reads `__dict__`.

Spot check: construction **13% to 36% faster**, and each object takes 81 bytes instead of 121 (113 on 3.12). That is about 80 MB on 2 M postings.

**Do not expect this to fix the 1.9 GB peak** (`docs/PERF.md:13`). The file says it is almost all `Posting` objects, but 2 M objects of this shape account for only a few hundred MB, even counting their integers. Real `account` and `memo` strings, or something else holding memory, may explain it. Measure with `tracemalloc` on real data before counting on a saving.

### NB-3. `tomllib` replaces `tomli`

| | |
|---|---|
| Since | 3.11 |
| Win | drops-dep |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: floor bump inside an application's policy |
| Sites | 1 import and 1 call (`config.py:6,15`), 1 dependency (`pyproject.toml:7`) |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-7 |

**Today:** `import tomli` ... `loaded = tomli.load(handle)`

**With:** `import tomllib` ... `loaded = tomllib.load(handle)`

The file is already opened in binary mode. No other runtime dependency pulls in `tomli`.

### NB-4. `zoneinfo` replaces `pytz`

| | |
|---|---|
| Since | 3.9 |
| Win | drops-dep, safer |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 3 lines in `timeutil.py` (5, 17, 18), 1 dependency (`pyproject.toml:8`) |
| Hot path | none. `cutoff` has no caller in this repo |
| Lint | none |
| TODO | TODO-LANG-8 |

**Today** (`src/ledgerd/timeutil.py:16-18`):

```python
if parsed.tzinfo is None:
    parsed = pytz.utc.localize(parsed)
return parsed.astimezone(pytz.timezone(zone))
```

**With:**

```python
if parsed.tzinfo is None:
    parsed = parsed.replace(tzinfo=timezone.utc)
return parsed.astimezone(ZoneInfo(zone))
```

The official slim images install the `tzdata` system package, which `zoneinfo` reads. Two differences to pin in a test: an unknown zone raises `ZoneInfoNotFoundError`, not `pytz.UnknownTimeZoneError`, and `pytz` accepts zone names in the wrong letter case where `ZoneInfo` on Linux does not.

### NB-5. `datetime.fromisoformat` replaces `python-dateutil`

| | |
|---|---|
| Since | 3.11 (the method is older; 3.11 taught it most of ISO 8601) |
| Win | drops-dep |
| Payoff | 3: "removes a dependency from the build" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 (`timeutil.py:6,15`), 1 dependency (`pyproject.toml:9`) |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-9 |

**Today:** `parsed = isoparse(stamp)`

**With:** `parsed = datetime.fromisoformat(stamp)`

The input comes from supplier feeds, so decide which forms you accept:

| Input | `isoparse` (its docs) | `fromisoformat` (spot check) |
|---|---|---|
| `2026-12`, `2026` | accepted | `ValueError` |
| `2026-12-27T24:00:00` | next day | `ValueError` on 3.11, next day on 3.14 |
| `2026-12-27T10.5` | not supported | **3.11 reads it as 10:00:00.5**, 3.14 raises |

**This already affects you without any code change:** `python-dateutil>=2.8` now resolves to 4.0.0 (2026-11-01) on 3.11, and its changelog says `isoparse` is now stricter: each numeric field needs the exact number of digits, so strings such as `20200728121240` or `2014- 4-21` raise `ValueError`. The next image build picks it up.

### NB-6. `asyncio.timeout` replaces `async-timeout`

| | |
|---|---|
| Since | 3.11 |
| Win | drops-dep |
| Payoff | 3: "removes a dependency from the build". `aiohttp` requires `async-timeout` only below 3.11, so it does leave |
| Cost | 2: floor bump inside an application's policy |
| Sites | 1 (`fetch.py:7,11`), 1 dependency (`pyproject.toml:10`) |
| Hot path | none |
| Lint | ruff UP035 may flag the import; not verified |
| TODO | TODO-LANG-10 |

**Today** (`src/ledgerd/fetch.py:11`): `async with timeout(10):`

**With:** `async with asyncio.timeout(10):`

### NB-7. `asyncio.TaskGroup` cancels the other fetches

| | |
|---|---|
| Since | 3.11 |
| Win | safer |
| Payoff | 2: "shorter or safer ... across one core module" |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 (`fetch.py:19`) |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-11 |

**Today** (`src/ledgerd/fetch.py:17-19`), with the code's own comment:

```python
async with aiohttp.ClientSession() as session:
    # If one feed fails we want the others cancelled, but today they keep running.
    return await asyncio.gather(*(fetch_one(session, url) for url in urls))
```

**With:**

```python
async with aiohttp.ClientSession() as session:
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(fetch_one(session, url)) for url in urls]
    return [task.result() for task in tasks]
```

A failure now arrives as an `ExceptionGroup`, not as the first exception. Nothing in this repo catches the old one.

## Python: free with the upgrade

| Gain | Delivered by | What it means here |
|---|---|---|
| 3.11: "between 10-60% faster than Python 3.10" (3.11 notes) | already delivered | production runs 3.11; nothing left to claim |
| 3.12: comprehensions inlined, "up to two times" faster (PEP 709) | runtime | do not expect 2x: `runs` is one comprehension over a long list, and the saving is in setting a comprehension up |
| 3.13 and 3.14: faster imports of several stdlib modules | runtime | a little start-up time |
| 3.14: asyncio benchmarks 10-20% better | runtime | `fetch` waits on the network, so little effect |

All of these come from the runtime (`Dockerfile:1`), not from the floor.

One thing the notes do not explain: in the spot check the old `bin(x).count("1")` ran about twice as fast on 3.14 and 3.15 as on 3.11 to 3.13. NB-1 is faster still on every version.

Not counted: the JIT (the notes call it experimental) and the 3.14 tail-calling interpreter (opt-in at build time with Clang).

---

## Decision points

- **Runtime to 3.14 or 3.15.** Needed before 2027-10-31 in any case. Do RN-2 and RN-3 first and add the target to CI. Choose 3.15 once `frozenlist` has a wheel for it.
- **Parallel reconcile** (free-threaded build, official since 3.14, or `InterpreterPoolExecutor`). `docs/PERF.md` says reconcile is CPU-bound. Trigger: reconcile is still too slow after NB-1 and NB-2. It is a change of design and deployment, not a version edit, and `/smimd` is the better tool for it.

## Not worth it

- `itertools.pairwise` in `bits.runs` for speed: the spot check gave 0.7x to 1.3x against `zip(cents, cents[1:])`, which is noise. It does avoid a copy of the list (about 16 MB at 2 M). Take it for tidiness (TODO-LANG-12) but expect nothing on the 18% stage.
- `zip(strict=True)`: **would break `pair_up`** (`bits.py:34-37`), which drops the feed's checksum row on purpose (`tests/test_bits.py:12`). In `runs` the lengths differ by design.
- `math.prod` in `bits.scale` (allowed today): taste, no hot path, no caller.
- `itertools.batched` in `bits.chunked`: yields tuples where the code yields slices; no caller.
- `StrEnum` for `Side`: changes what `str(member)` returns, for one class.
- `frozendict` and `sentinel` (3.15): one site each, taste, and they would force the floor to 3.15.
- Lazy imports (3.15): `cli.py:20-22` already imports the slow modules inside the function.
- `match`, type parameters, `Self`, template strings, `compression.zstd`, `uuid7`: no candidate sites.

## TODO checklist

Suggested order: 2 and 3, then raise the floor (13), then 5 and 6, then the rest.

- [ ] **TODO-LANG-1** Add an encoding at `config.py:20` (RN-1)
- [ ] **TODO-LANG-2** Replace `distutils.util.strtobool` in `cli.py` (RN-2)
- [ ] **TODO-LANG-3** `asyncio.run` in `fetch.py:22-24` (RN-3)
- [ ] **TODO-LANG-4** `datetime.now(timezone.utc)` in `timeutil.py:10` (RN-4)
- [ ] **TODO-LANG-5** `flags.bit_count()` in `bits.py:10` (NB-1)
- [ ] **TODO-LANG-6** `slots=True` on `Posting` only (NB-2)
- [ ] **TODO-LANG-7** `tomllib`; remove `tomli` (NB-3)
- [ ] **TODO-LANG-8** `zoneinfo`; remove `pytz` (NB-4)
- [ ] **TODO-LANG-9** `fromisoformat`; remove `python-dateutil` (NB-5)
- [ ] **TODO-LANG-10** `asyncio.timeout`; remove `async-timeout` (NB-6)
- [ ] **TODO-LANG-11** `TaskGroup` in `fetch_all` (NB-7)
- [ ] **TODO-LANG-12** Turn on ruff `UP`, `FURB`, `DTZ` and `RUF007` after the bump and apply the fixes: built-in generics (12 pattern hits in 4 files), `X | Y` unions, `a | b` dict merges, `@cache`, `removeprefix`, `pairwise`
- [ ] **TODO-LANG-13** Raise the floor to 3.11 in `pyproject.toml:5,22,26` and `ci.yml:8`

### Superseded

None.

## Verification

- **Tests first.** `tests/test_bits.py` has three tests and covers only `flag_weight`, `runs` and `pair_up`. Nothing tests `cli`, `fetch`, `timeutil`, `config` or `models`, so add these before the change they guard:
  - `--dry-run` with each accepted spelling and one bad one (TODO-LANG-2)
  - one failing feed cancels the others, and what the caller sees on failure and timeout (3, 10, 11)
  - `cutoff` with naive, `Z`, `+01:00` and malformed stamps from real feeds, and a bad zone name (8, 9)
  - `flag_weight` with 0, a 48-bit value and a negative value (5)
- **Speed.** Run `python bench/bench_bits.py` on the production image before and after TODO-LANG-5 and 6, and record both in `docs/PERF.md`.
- **Memory.** Compare `tracemalloc` or peak RSS on a real reconcile run before and after TODO-LANG-6.
- **Runtime move.** Add 3.14 to the CI matrix, and run `ledgerd version` in a fresh image with no `setuptools`.
- **No going back.** TODO-LANG-12 keeps the old idioms out, once ruff also runs in CI.

## Coverage

- Scanned: 9 Python files (`src/`, `tests/`, `bench/`), `pyproject.toml`, `Dockerfile`, the CI workflow, `README.md`, `docs/PERF.md`. No other languages found.
- Release notes: 3.9 to 3.15, read for the modules this code imports and for optimizations, removals and porting. They were not read line by line.
- The repo's code, tests and benchmark were not run. Timings in `docs/PERF.md` are taken as recorded.
- The hot path rests on `docs/PERF.md` and `bench/`. `ledgerd reconcile` in this repo only fetches feeds (`cli.py:29-30`); nothing here calls `flag_weight`, `runs` or builds a `Posting` outside the benchmark and tests. Check that the reconcile code that does lives where you think.
- `deep` mode (ruff counts) was not run.

## Notes (human)
