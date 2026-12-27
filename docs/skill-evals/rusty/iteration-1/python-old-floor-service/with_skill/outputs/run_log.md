# Run log

## Files created or changed in the repository
- created `docs/analysis/ANALYSIS_Language_Version.md` (nothing else changed)

## Commands
- Read SKILL.md, references/{python,anchors,report-template}.md, catalog/python.toml; read every file in the repo.
- `python3 <skill>/scripts/rusty.py survey <repo>` (first run; lookups came from the script's cache)
- Note: SKILL.md and scripts/rusty.py in the skill folder were modified by someone else while this run was in progress (mtimes 07:18-07:19). Re-read SKILL.md and re-ran:
  `python3 <skill>/scripts/rusty.py survey <repo> --cache-dir <scratchpad>/spot-ledgerd-py/cache` (live; 3.13 notes failed with HTTP 503)
- grep/sed over the saved release notes; grep over the repo for callers.
- Spot checks: stand-alone stdlib snippets (`spot-ledgerd-py/spot.py` in the scratchpad, no repo imports) with Homebrew python3.11, 3.12, 3.13, 3.14, 3.15 (`-I`); `asyncio.get_event_loop()` one-liners on 3.12 and 3.14.
- Downloaded the python-dateutil 4.0.0 wheel to the scratchpad and read it with zipfile (not installed, not imported).
- `ls`, `uv python list --only-installed`. No installs, no git writes, no repo code, tests or benchmark run.

## URLs fetched
- https://endoflife.date/api/python.json
- https://raw.githubusercontent.com/python/cpython/main/Doc/whatsnew/3.{9..15}.rst
- https://www.python.org/api/v2/downloads/release/ (failed: shell quoting; not retried)
- https://pypi.org/pypi/{aiohttp,multidict,yarl,frozenlist,propcache,async-timeout,tomli,pytz,python-dateutil}/json and the python-dateutil wheel
- https://raw.githubusercontent.com/docker-library/python/master/{versions.json,3.11,3.14,3.15}/slim-trixie/Dockerfile
- https://docs.python.org/3/library/datetime.html, stdtypes.html
- https://dateutil.readthedocs.io/en/stable/parser.html
- https://raw.githubusercontent.com/dateutil/dateutil/master/NEWS
- https://docs.astral.sh/ruff/rules/{bit-count,slice-to-remove-prefix-or-suffix,zip-instead-of-pairwise,lru-cache-with-maxsize-none,unspecified-encoding,call-datetime-utcnow,non-pep585-annotation}/
