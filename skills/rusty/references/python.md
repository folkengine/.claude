# Python

## The floor

| Role | Where it is set | What it means |
|---|---|---|
| **Floor** | `requires-python` in `pyproject.toml` (`[project]`), `python_requires` in `setup.cfg` or `setup.py`, Poetry's `python = "^3.x"`, `Pipfile` | The lowest interpreter the package installs on. The lower bound of the specifier is the floor. |
| **Toolchain** | `.python-version`, `.tool-versions`, `runtime.txt`, a conda `environment.yml` | What a developer or a deploy runs. |
| **CI** | `python-version:` in workflows, `tox.ini` `envlist` | What is tested. A floor that CI does not test is a floor in name only. |
| **Lint target** | ruff `target-version`, mypy `python_version`, pyright `pythonVersion`, black `target-version` | What the linters assume. Ruff's upgrade rules only fire for syntax the target allows, so a stale target hides every hint. |
| **Image** | `FROM python:3.x` | What production runs. |

- An **application** with no `requires-python` has no declared floor: its
  real floor is the image or the deploy runtime. Use that and recommend
  declaring it.
- A release gets five years of support. The survey prints the floor's
  end-of-life date. A floor past it is a finding on its own: no security
  fixes, and libraries drop it one by one. The sensible floor for most
  projects is the oldest release still in support.
- A new release appears each October. "Latest" is whatever the lookup
  says, patch level included.

## What a bump costs

- **Application:** the image, the runtime pin, CI, the lint targets.
  Nobody is cut off. The risk is in the dependencies and the removals.
- **Library:** users on the old interpreter stay on the last version that
  fits, so the bump is quiet, but it is a support decision. Look at what
  the CI matrix promises.
- **Removals and deprecations:** the survey's "Breaks or warns" list
  (`distutils` and `imp` gone in 3.12, the dead batteries of PEP 594 gone
  in 3.13, `asyncio.get_event_loop()` strict in 3.14, UTF-8 by default in
  3.15). Read "Porting to Python 3.x" and "Removed" in each saved
  `whatsnew` file for the gap and search the code for what they name.
- **Dependencies:** compiled packages need wheels for the new version.
  Name the heavy ones (numpy, pandas, cryptography, grpc, pydantic-core)
  and say the wheels were not checked, unless you checked.
- **Two dials:** running a newer interpreter while `requires-python`
  stays put delivers every free speed gain and cuts nobody off. Keep it
  apart from raising the floor.

## Lookups

| What | Where |
|---|---|
| Latest stable and end-of-life dates | `https://endoflife.date/api/python.json` |
| Release notes | `https://raw.githubusercontent.com/python/cpython/main/Doc/whatsnew/3.NN.rst` |
| When a function arrived | "Added in version 3.NN" on its page under `https://docs.python.org/3/library/` |

Each `whatsnew` file is long. The survey prints its section headings with
line numbers: read "Summary", "New features", "Improved modules" for the
modules this repo imports, "Optimizations", "Removed", and "Porting".

## Reading the notes for this repo

- **"Optimizations"** is the list of free gains. Quote the line for each
  one you report: 3.11's general speed-up, 3.12's inlined comprehensions,
  and whatever the newer files state. Do not carry numbers from memory.
- **Modules the code imports.** Grep the imports, then read only those
  entries under "Improved modules": `asyncio`, `itertools`, `functools`,
  `pathlib`, `dataclasses`, `typing`, `datetime`, `sqlite3`, `re`.
- **Third-party stand-ins for the stdlib** are `drops-dep` candidates:
  `tomli`, `pytz`, `python-dateutil` (ISO parsing only), `async-timeout`,
  `typing_extensions` (for names the floor now has), `zstandard`,
  `uuid6`, `frozendict`, `more-itertools` (for `batched`, `pairwise`),
  `importlib-metadata`, `backports.*`, `dataclasses` (the 3.6 backport),
  `mock` (use `unittest.mock`), `six`, `future`.
- **Start-up time** matters for command-line tools: lazy imports (3.15),
  deferred annotations (3.14).
- **CPU-bound work** split over processes: free threading and
  sub-interpreters are deployment decisions. They go to Decision points.

## Measuring

Speed in Python depends on the interpreter version as much as on the
code. Time on the version the code really runs on (the runtime pin or
the image), and say which interpreter you used. List what is installed
with `uv python list --only-installed`, `pyenv versions`, or
`ls /usr/local/bin/python3.*`; do not install one.

- **The repo has a benchmark script or a `bench/` folder:** run it in the
  copy, before and after, with the same arguments.
- **No benchmark covers it:** `python -m timeit -s "<setup that imports
  the real function>" "<the call>"`, or a small script in the copy that
  calls the real function over realistic data and takes the best of
  several repeats. Import the function from the copy
  (`PYTHONPATH=<copy>/src`), not a retyped version of it.
- **Old against new on more than one version** when the gap is wide: the
  same edit can be 5 times faster on 3.11 and 1.5 times on 3.14, because
  the old form also got faster. Give both rows.
- **Same answers:** run the repo's tests for the module in the copy, and
  compare old and new over many values, with zero, negatives, empty
  input and very large numbers included.
- A gain you can only show on a version above the floor belongs to the
  `needs a bump` bucket, with the version that it needs.

## `deep` mode: ruff

Ruff's `UP` rules are pyupgrade. They are gated by the target version,
which gives both buckets exactly:

```bash
# Ready now: what the floor already allows
ruff check --no-cache --no-fix --select UP,FURB,PERF,C4 --target-version py<floor> --statistics <repo>
# Needs a bump: run again with the newest target ruff accepts; the extra hits are the bump bucket
ruff check --no-cache --no-fix --select UP,FURB,PERF,C4 --target-version py<latest> --statistics <repo>
```

`--no-cache` keeps ruff from writing `.ruff_cache` into the repo. Never
pass `--fix`. If ruff is not installed, say so under Coverage; do not
install it. Use `--isolated` when the repo's own ruff config gets in the
way, and say that you did.

## Traps

- **Annotation syntax is early everywhere.** With
  `from __future__ import annotations`, `list[int]` and `int | None` in
  annotations work back to 3.7, because annotations are not evaluated.
  That makes them ready now on any floor, *unless* something evaluates
  annotations at run time (pydantic models, `typing.get_type_hints`,
  dataclass-based serializers, FastAPI signatures). Check before you
  count them.
- **`match` is not faster** than `if`/`elif`. It is a `less-code` win
  for code that takes a value apart, and nothing for a chain of equality
  tests.
- **`@dataclass(slots=True)` breaks** new attributes, `__dict__`,
  `cached_property`, `weakref` without a slot, and multiple inheritance
  with fields. Recommend it for classes made in bulk, after reading how
  they are used.
- **`zip(strict=True)` raises** where the old code silently truncated.
  Where truncation was relied on, it is a bug to add it.
- **`TaskGroup` is not `gather`.** It cancels siblings on the first
  failure and raises an `ExceptionGroup`. `gather(return_exceptions=True)`
  has no direct twin.
- **`tomllib` only reads**, and wants a binary file handle.
- **`datetime.now(UTC)` is aware; `utcnow()` was naive.** Mixing the two
  raises on comparison. The fix touches every place the value flows to.
- **`typing` clean-ups are taste** unless a linter does them all in one
  autofix. Bundle them into one TODO.
- **Scripts are not the package.** A repo that is mostly another language
  with a few `.py` helper scripts gets a Coverage line, not findings.
