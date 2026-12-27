# Report template

Write `<docs>/analysis/ANALYSIS_Language_Version.md` in this shape. Slots
marked REQUIRED appear in every report, even when the answer is "none".
One "Language" block per covered language; a repo with one language has
one block.

````markdown
# Language Version Analysis: <repo name>

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | <YYYY-MM-DD> |
| Commit | <short hash, or "not a git repo"> |
| Scope | <whole repo / path / language> |
| Mode | <normal / quick / deep>; <what was measured, or why nothing was> |
| Lookups | <live on DATE / from cache / failed for X> |
| Δ since last run | <what moved: floor, latest release, ranks; or "first run"> |

## TL;DR

<REQUIRED. Three to six sentences. Where each language stands (floor, latest,
gap). The top three moves, each with its win kind. Whether a bump is worth
it. No arithmetic score.>

## Version standing

<REQUIRED. One row per language found, covered or not.>

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Rust | 1.xx (`Cargo.toml:5`) | 1.xx | 1.yy (released DATE) | n releases | n/a | yes / no |

<For Rust add the edition and the newest edition. For Java add the newest LTS.
Name the source of each "latest" value.>

### Pins

<REQUIRED. The survey's pin table, trimmed to the rows that matter.>

| Where | Says | Role |
|---|---|---|

### Pin findings

<REQUIRED, may be "none". Missing floor, pins that disagree, a floor no CI job
tests, a floor past end of life, floating channels. Each with file:line.>

---

## <Language>: ready now

<REQUIRED per covered language. Findings the floor already allows. If none:
"Nothing: the code already uses what its floor offers", and say what was
checked.>

### RN-1. <feature>: <what changes>

**Since** <version> · **Win** <speed / less-code / safer / drops-dep / build> · **Payoff** <n> · **Cost** <n> · **Sites** <n real, of k hits; j already adopted> · **Lint** <rule or none> · **TODO-LANG-<n>**

<Only for a speed win, one more line:>
**Speed** <measured (M-n): before → after, and the condition it holds under / documented / reasoned> · **Hot path** <which one, and the evidence>

**Today** (`path/file.ext:line`):

```<lang>
<the real code, a few lines>
```

**With <feature>:**

```<lang>
<the same lines rewritten>
```

<Why it pays, in two or three sentences. What does not qualify and why.
Other sites: `path:line`, `path:line`, ...>

## <Language>: needs a bump

<REQUIRED per covered language. If the floor is the latest release: "Nothing:
the floor is the latest stable release".>

### What the bump costs

<REQUIRED when there is at least one NB finding.>

- **Bump to:** <the lowest version that unlocks the findings worth having>
- **Pins to change:** <every file:line from the pin table>
- **Who is cut off:** <nobody (application) / users on versions below X>
- **Breaks or warns on the way:** <sites the newer releases remove or deprecate, with file:line; compatibility notes that touch this code; or "nothing found">
- **Dependencies:** <what they need for the new version, or "not checked">
- **Verdict:** <worth it / not yet / only the toolchain, not the floor>

### NB-1. <feature>: <what changes>

<Same table and snippets as RN, with "Since <version> (floor <version>: needs
the bump)".>

## <Language>: free with the upgrade

<REQUIRED per covered language, may be "none". Compiler, runtime and
standard-library gains that need no code change, each with its source in the
release notes. Say which dial delivers them: the toolchain or runtime alone,
or the floor.>

---

## Decision points

<REQUIRED, may be "none". Big-ticket items that are a decision, not an edit:
an edition or major-version migration, a new concurrency model, an arena
allocator, replacing a native boundary. Each with the trigger that would
justify it.>

## Not worth it

<REQUIRED. Features that were checked and rejected, one line each with the
reason: taste only, too few sites, changes meaning, preview or nightly only,
no hot path behind the speed claim.>

## Seen on the way

<Only when there is something. At most three items that are not about the
language version but that the reader would want to know: a larger speed gain
found while timing, a crash on an edge input, a build that cannot start. Each
with `file:line`, and its number when it was measured. No TODO IDs.>

## TODO checklist

<REQUIRED. IDs are stable across runs.>

- [ ] **TODO-LANG-1** <one line: what, where, which finding (RN-1)>
- [ ] **TODO-LANG-2** ...

### Superseded

<IDs from earlier runs that no longer apply, with the reason. Never reuse a number.>

## Verification

<REQUIRED. How to prove each TODO did no harm and did some good: the test
command, the benchmark to run before and after for speed claims, the lint to
turn on so the old idiom does not come back.>

## Measurements

<REQUIRED. "Nothing measured: <reason>" when that is the case (quick mode, no
toolchain, the build did not fit the time). Else, first one line for the
setup: machine, OS, load on the machine, toolchain or interpreter version,
where the scratch copy came from (commit). Then one block per measurement,
three blocks at most outside `deep` mode. Variants of one site share a block.
Every number in a block's Result line, and every number the TL;DR or a finding
takes from it, is copied digit for digit from an output line shown in the
block. A row with no output line behind it is cut. Keep each diff under about
20 lines and each output under about 10: the lines with the numbers.>

### M-1. <what was timed> (for RN-1)

- **Harness:** <the repo's benchmark `name`, or "throwaway harness" and what it calls with which inputs>
- **Command:** `<the exact command>`
- **Result:** <before> → <after> (<best or median of n passes; spread>)
- **Same answers:** <tests run and their result; inputs compared, edge inputs included; any difference>

```diff
<the trial patch, as a diff against the repo>
```

```text
<the raw output lines the numbers come from, trimmed>
```

## Coverage

<REQUIRED. What was scanned (files per language, scope). What was not:
languages not covered yet (Ruby, C++) with their pins; minor languages given
one line; lookups that failed; versions newer than the catalog that were
covered by reading the notes; anything skipped in normal mode that `deep`
would add.>

## Notes (human)

<Kept word for word across runs. Empty on the first run.>
````

## Rules for filling it

- Every finding cites real `file:line` sites that you opened. Snippets are
  the repo's own code, not invented examples.
- Finding IDs: `RN-n` (ready now) and `NB-n` (needs a bump), numbered per
  language block when there is more than one language (`RN-R1`, `RN-P1`,
  `RN-J1`), plain when there is one.
- Group by feature, not by file. One finding per feature, with its sites
  listed.
- Keep the report readable in one sitting: aim for 300 lines, and cut
  when it passes 400. Ten strong findings beat forty thin ones; the thin
  ones belong in "Not worth it" or in one bundled TODO. Where to cut
  first: before-and-after code for anything below the top five findings
  (the header line and the sites are enough), rows of "free with the
  upgrade" that do not touch this code, and raw output beyond the lines
  that carry the numbers.
- Payoff and cost are the anchor numbers. Add the anchor's words only
  where the rank was a close call between two lines, in one short clause.
- A "With <feature>" snippet is code that the reader will paste. Keep the
  indent and the surrounding block of the original, and where you ran a
  trial patch, paste the code you ran. Count the sites you list: a site
  count that the listed sites do not add up to makes the reader doubt
  every other number.
- A number in the TL;DR carries its condition in the same sentence: the
  machine, the stub or the assumed input that it depends on. "420 ms to
  240 ms" alone reads as a promise.
- Write version numbers exactly as the lookup gave them, with the release
  date for the latest one.
- Every time, ratio or percentage in the report points at its source: a
  file in the repo, a line in the saved release notes, or a measurement
  block. A number that points at nothing gets cut.
