# Report template

Fill every slot marked REQUIRED. Keep the section order: the first screen
answers the question, the evidence comes last, and a stable shape keeps the
refreshed file's diffs readable.

````markdown
# Plasticity Audit: <repo name>

**Date:** <YYYY-MM-DD> · **Commit:** `<short hash>` · **Mode:** read | run
**Kind:** <library | binary | service | web app | workspace> (<one sentence why>)   <!-- REQUIRED -->

## Verdict

<!-- REQUIRED. 2–4 plain sentences that answer the user's question: how far a newcomer
     gets, and where they stop. -->

**Newcomer walk:** <N> steps · <G> guesses · <B> broken promises

## Blockers, in the order a newcomer hits them

<!-- REQUIRED. The 3–7 findings that stop or mislead a newcomer, in walk order.
     Each: what happens, where, and the fix ID. Silent gaps (a knob that does nothing,
     a command that does less than it says) belong here even though nothing fails. -->

1. **<what happens, in plain words>.** <evidence: file:line or command output>. Fix: P-n.
2. …

## Scores

| Dimension | Score | Anchor matched | Δ |
|---|---|---|---|
| Front door | n/5 | "<quote>" | |
| Agreement | n/5 | "<quote>" | |
| Install path | n/5 | "<quote>" | |
| Use path | n/5 | "<quote>" | |
| Simplicity | n/5 | "<quote>" | |
| Flexibility | n/5 | "<quote>" | |

<!-- No overall score. Δ only when a previous audit exists: "was 3: README now lists prerequisites". -->

## Findings

| ID | Dimension | Problem | Evidence | Smallest fix | Fixable here | Status |
|---|---|---|---|---|---|---|
| P-1 | Agreement | README names `make run`; no such target | README.md:40; `make -n run`: No rule | Change the doc to `cargo run`, or add `run:` | yes | open |

<!-- Every finding, blockers included. Status: open → Fixed | Skipped after step 7. -->

## Fixes applied

<!-- Filled after step 7: one line per finding the user picked, with the file changed, plus the
     verification run (inventory re-run, make help, make -n). "None" if the user skipped all. -->

---

## Evidence

### Newcomer walk

| # | Step, as documented | Where | Result | Guess needed |
|---|---|---|---|---|
| 1 | `git clone …` | README.md:12 | ok | — |
| 2 | `make build` | README.md:20 | read: dry run ok / run: exit 0, 41 s | Which Rust version? Only in rust-toolchain.toml |

<!-- Read mode: Result comes from the dry run and the recipe. Run mode: exit code, wall time,
     first error line, and the test count for test steps. A step that was not run because it
     writes outside the copy says so. -->

### Variations a regular would want

| Variation | Knob | Documented? |
|---|---|---|
| Run one test | `make test TEST=x` | no: only in Makefile:40 |

### Broken promises

<!-- Documented, does not work. Primary docs first. "None" only after checking the commands the
     script does not cover (npm, python, app flags, config files). -->

### Hidden features

<!-- Works, nobody documents it: targets, env vars, flags. -->

### Target inventory

| Target | Purpose line | In docs | Dry run | Note |
|---|---|---|---|---|

<!-- Every target a person would run. File targets and pure aliases can be left out; say so in one line. -->

**Inventory run:** `python3 <skill-dir>/scripts/inventory.py <repo>`; make ran: yes | no (<blocker>); cargo checked: yes | no (<blocker>)

## Notes (human)

<!-- Kept exactly as written on every refresh. -->
````
