# Run log

## Commands (in order, abbreviated where long)
- `cat` of SKILL.md, references/python.md, anchors.md, report-template.md; `cat -n` of every repo file
- `python3 <skill>/scripts/rusty.py survey <repo>`; interpreter versions; `uv python list --only-installed`; `which ruff` (not installed)
- `grep`/`awk`/`sed` over the saved What's New notes in `~/.cache/rusty/notes`; `grep` for call sites in the repo
- `rusty.py scratch <repo>`; `shasum` of the repo before and after
- Copy: patched `_after/` (bit_count, slots); `run.sh` (bench/bench_bits.py, 5 passes x 3.11-3.15 x before/after); `agg.py`; `mem.py`
- Venvs in the copy (3.8, 3.11, 3.12, 3.14, 3.15, plus `_clean`, `_du2`): `pip install --only-binary=:all:` aiohttp, pytz, python-dateutil, tomli, async-timeout, pytest (from PyPI); `pip install --no-deps` of the copied package; `pytest`; `ledgerd version`
- Behaviour checks: `loop.py`, `same.py`, `fix.py`, `cancel.py` (local 127.0.0.1 server), `patch.py` trial of RN-1/2 and NB-3..6; `python -W error -m ledgerd.cli reconcile`
- `uptime`, `date`; deleted the scratch copy

## URLs fetched
- https://endoflife.date/api/python.json (live, by the survey and once more with curl)
- https://raw.githubusercontent.com/python/cpython/main/Doc/whatsnew/3.9.rst .. 3.15.rst (served from the survey's cache)
- https://raw.githubusercontent.com/docker-library/python/master/3.11/slim-trixie/Dockerfile
- https://raw.githubusercontent.com/docker-library/python/master/3.14/slim-trixie/Dockerfile
- PyPI, through pip

## Clock
- Building and timing started 08:21:45, ended 08:26:56 (2026-12-27), includes behaviour checks
- After that, one short comparison against python-dateutil 2.9.0.post0 (not timed work)
- Load average during timing: 2.67 to 53.59

## Files created or changed in the repository
- created: docs/analysis/ANALYSIS_Language_Version.md
