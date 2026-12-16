# SECURITY_AUDIT.md template

Fill every section. Write "None." rather than deleting a section, so reruns
diff cleanly. Keep finding IDs (`TMB-NN`) stable for the same issue across
runs.

````markdown
# Security audit: <repo name>

> **Verdict: <NO RED FLAGS | USE WITH CARE | DO NOT RUN | INCONCLUSIVE>** — <one sentence: the main reason>.

| | |
|---|---|
| Source | <local path, or URL> |
| Commit | <short sha, or "not a git repo"> |
| Audited | <YYYY-MM-DD> by /trustmebro |
| Size | <files> files, <lines> lines, ecosystems: <list> |
| Findings | CRITICAL <n> · HIGH <n> · MEDIUM <n> · LOW <n> · INFO <n> |

## Bottom line

- <3–5 bullets in plain words: what this repo does to you if you run it, what
  to do instead, what the biggest risk is if you ship it.>

## What to do

1. <The concrete precaution or next step. e.g. "Install with
   `npm install --ignore-scripts`", "Don't open this folder in VS Code with
   workspace trust", "Upgrade `lodash` to ≥4.17.21 before deploying", or
   "Fine to proceed with normal care.">

## Risk to you (clone / install / open / run)

### TMB-01 · <SEVERITY> · <Confirmed|Likely|Unverified> — <short title>

- **Where:** `path/to/file:line`
- **What happens:** <when it fires — on install, on folder open, on import — and what it does>
- **Evidence:**
  ```<lang>
  <the smallest snippet that proves it; secrets redacted as abcd…>
  ```
- **Why it matters:** <one or two sentences>
- **Do:** <the fix or the precaution>

<!-- repeat per finding; "None." if empty -->

## Risk in the code (if you ship or depend on it)

<same finding format>

## Owner hygiene

<same finding format; LOW/INFO items may be a table: ID · Sev · Where · Note>

## Things that will run on your machine

Every command the repo can make your machine run without you typing it
(install hooks, build scripts, folder-open tasks, devcontainer commands,
agent hooks, MCP servers), legit or not:

| Trigger | File | Command / behavior | Assessment |
|---|---|---|---|

"None found." if the table is empty.

## Coverage

Sandbox: <docker|podman> <version>, image `<tag from raw/sandbox.txt>` — or
**"none: host mode"** as the first gap.

| Scanner | Status | Version | Notes |
|---|---|---|---|
| tripwire.py | ran | bundled | <n> leads |
| betterleaks (history) | ran / missing / skipped | | |
| betterleaks (tree) | | | |
| osv-scanner | | | |
| semgrep | | | |
| <ecosystem tools> | | | |

**Read in full:** <list of files / areas read completely>

**Sampled:** <areas read partially, and how chosen>

**Not checked:** <every gap, plainly: unread minified bundles, binaries
without source, dependencies' own install scripts, history (if git unsafe),
network lookups skipped, etc.>

## Dismissed leads

| Lead | Where | Why dismissed |
|---|---|---|

## Evidence appendix

- Commands run (exact), with exit codes.
- Raw counts: tripwire leads by family, scanner findings by severity before
  and after triage.
- Raw output files: <paths in the work folder>

## Notes (human)

<preserved verbatim across reruns; create empty on first run>
````

## Δ notes on rerun

Under a finding's title, add one line when it changed since the last audit:

`Δ new since <prev date>` · `Δ severity HIGH → MEDIUM (lodash upgraded)` ·
and list fixed findings in a short `## Resolved since <prev date>` section
just before Coverage.
