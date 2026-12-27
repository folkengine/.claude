# Run log

## Files created or changed in the repository
- `docs/analysis/ANALYSIS_Language_Version.md` (created)

Nothing else. The repository is not a git repo; no git command changed anything.

## Commands
In the repository (read only, except writing the report):
- `ls -R`, `git status`, `git log` (not a repo), `find`, `cat -n` on all files, `grep`, `rg`
- `python3 <skill-dir>/scripts/rusty.py survey .`
- `python3 <skill-dir>/scripts/rusty.py scratch .`
- `mkdir -p docs/analysis`, wrote the report, then small text fixes to it

In the scratch copy under `$TMPDIR` (deleted afterwards, with its `-inst` sibling):
- `bench/bench_bits.py` on original and patched `src`: 7 alternating passes on 3.11; 5 passes on 3.10 to 3.15 (run twice; the first, noisy run was discarded)
- throwaway harnesses `mem.py`, `rss.py`, `same.py`, `iso.py`, `pw.py`, `tg.py`, `sm.py`, `sb.py`, `agg.py`
- `uv venv` / `uv pip install <copy> pytest` for 3.8, 3.11, 3.12, 3.14, 3.15; `uv pip list`, `uv pip tree`
- `pytest -q -p no:cacheprovider`, `ledgerd version|reconcile|serve`
- trial patches with `sed` and Python string replacement

Elsewhere: a small `asyncio.run` check in a temporary folder of the session scratchpad on 3.8, 3.9, 3.15 (deleted); version and machine queries (`which`, `uv python list`, `sysctl`, `sw_vers`, `uptime`, `docker images`); read the saved release notes in `~/.cache/rusty/notes`; copied the report to this outputs folder. Stopped one background wait loop that I had started.

## URLs fetched
- https://endoflife.date/api/python.json
- https://raw.githubusercontent.com/python/cpython/main/Doc/whatsnew/3.9.rst to 3.15.rst (served from the skill's cache)
- https://pypi.org/pypi/<name>/json for aiohttp, async-timeout, pytz, python-dateutil, tomli, tzdata, multidict, yarl, frozenlist, propcache, aiosignal, aiohappyeyeballs, attrs
- https://raw.githubusercontent.com/docker-library/python/master/3.11/slim-trixie/Dockerfile
- the package index, through `uv pip install` into scratch virtual environments
