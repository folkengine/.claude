# Run log

Repository: /private/tmp/claude-501/s/907979845696/scratchpad/runs/py-without/ledgerd (not a git repo).
Scratch work: /private/tmp/claude-501/s/907979845696/scratchpad/pyold (and py-wn-*.html/txt beside it).
No skill was invoked and nothing under either skills directory was read.

## Files created or changed in the repository
- docs/analysis/python-version-analysis.md (created; new directory docs/analysis)

Verified by comparing SHA-1 sums of all repository files before and after: that is the only difference.

## Commands
- Listed and read every file in the repo; grep for callers of each function and type.
- Looked for interpreters and tools (which, uv python list, docker info: daemon not running, not started).
- uv python install 3.8 (into scratch). Homebrew 3.9 to 3.15 used as found.
- Per version 3.8 to 3.15: copy of repo, venv, pip install of the copy plus pytest (from PyPI);
  pytest; `ledgerd version|serve|reconcile`; pip list; check for setuptools/distutils.
- behave.py on 3.11 and 3.15 (bit_count, pairwise, zip strict, pytz vs zoneinfo, isoparse vs
  fromisoformat, utcnow, str-enum, fetch_blocking, gather vs TaskGroup), and locale/encoding check.
- micro.py (CPU-time timings and tracemalloc) on 3.8, 3.11 to 3.15; bench/bench_bits.py from copies
  (first pass discarded: load average up to 110; final pass 5 repetitions on 3.11 and 3.15).
- /usr/bin/time -l for peak memory.
- Scratch "patched" copy with the two blocker fixes and three speed edits; tests, CLI and benchmark.
- uvx ruff check (UP, FURB, B, DTZ, PTH, RUF; target py314) on a scratch copy.
- pip download --only-binary=:all: for Linux x86_64 / CPython 3.15.

## URLs fetched
- https://www.python.org/api/v2/downloads/release/?is_published=true
- https://peps.python.org/api/release-cycle.json
- https://docs.python.org/3/whatsnew/3.14.html
- https://docs.python.org/3/whatsnew/3.15.html
- https://hub.docker.com/v2/repositories/library/python/tags/?page_size=20&name=3.15
- https://raw.githubusercontent.com/docker-library/python/master/3.15/slim-trixie/Dockerfile
- https://pypi.org/pypi/{aiohttp,multidict,yarl,frozenlist,propcache,python-dateutil}/json
- PyPI package downloads through pip, uv and uvx.
