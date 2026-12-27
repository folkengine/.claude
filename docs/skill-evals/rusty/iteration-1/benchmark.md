# Skill Benchmark: rusty

**Model**: general-purpose subagents (model not recorded)
**Date**: 2026-12-27T15:40:34Z
**Evals**: java-polyglot-monolith, python-old-floor-service, rust-pkcore-near-latest (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 100% ± 0% | 84% ± 1% | +0.16 |
| Time | 345.3s ± 169.4s | 962.3s ± 640.7s | -617.0s |
| Tokens | 155127 ± 44443 | 108225 ± 30174 | +46902 |
## Notes

- Small sample: 3 test cases, 1 run each per side. Treat every number as a first look, not a measurement.
- Pass rate: with skill 38 of 38 checks, without skill 32 of 38. The six misses without the skill: no line numbers at all in the Java report (0 file:line references); Ruby and C++ analysed and rewritten when the skill's scope is Java only; Python report does not tie int.bit_count() to the 46% share in docs/PERF.md and does not name the source of '3.15.3'; pkcore report applies no feature newer than 1.88 and never says edition 2024 is the newest.
- The checks do not separate the two sides well. 32 of the 38 checks pass on both sides, so most of them test 'is this a competent report', not 'did the skill add something'. Read the reports themselves before you trust the 100%.
- What the checks miss, in favour of the runs WITHOUT the skill: they measured. The pkcore run built a scratch copy and timed three changes (it reports 9.0 s to 1.17 s for a heads-up preflop enumeration, most of it from a change in src/analysis/equity/engine.rs that has nothing to do with the Rust version). The Python run timed the repo's benchmark on 3.11 and 3.15. The runs with the skill followed its 'do not run long benchmarks' rule and wrote 'not measured'. This is the main open design question for the skill.
- What the checks miss, in favour of the runs WITH the skill: (1) pkcore: it found that the CI jobs named 'stable' and 'beta' most likely run the pinned 1.100.1, because rust-toolchain.toml outranks the action's 'rustup default'. The run without the skill says the opposite ('CI already tests stable, so 1.101.0 is covered'). (2) pkcore: two dev-dependencies that no .rs file uses (testing_logger, test-log), confirmed by the grader. (3) pkcore: its fix for the find_in_products crash returns None for a blank hand; the other run's fix would return a real-looking rank (166) for a blank hand, and its report does not say so. (4) Python: it checked wheels and found frozenlist has no 3.15 wheel, so it recommends a 3.11 floor now and 3.14 for the runtime; the other run recommends 3.15. (5) Every report has a re-runnable shape: a TODO list with stable IDs, a 'Not worth it' list, and a Notes section that a rerun keeps.
- Both pkcore runs found the same crash on their own: Five::default().not_unique() reaches a hand-written binary search in src/arrays/five.rs that computes 0 - 1 on a usize. A grader reproduced it with a stand-alone copy of the loop on rustc 1.100.1. Nobody built pkcore itself to confirm it.
- Speed numbers without the skill are not backed by saved output: the graders found the run logs name the benchmark runs but record none of their results. The Python numbers could be matched to a scratch file; the pkcore numbers could not be checked.
- Time and tokens: with the skill 345 s and 155k tokens on average; without it 962 s and 108k tokens. The time gap is mostly the builds and benchmarks that the runs without the skill chose to do, and all six runs shared one machine, so the timing is noisy. The Python run without the skill waited for the CPU to go quiet and was told to wrap up after about 50 minutes. The extra tokens with the skill are the skill's own files and the survey output.
- Honesty note 1: three checks were changed after the first grades and those checks were graded again by hand. Two were too strict (they failed a report for a sound refusal: no record for Money because its toString() is part of the audit line; no 3.14/3.15 feature applied because none paid). One was too loose (the Java and Python 'cited sites exist' checks now need at least 10 file:line references, as the pkcore one always did). Net effect: with skill went from 36 to 38 passes, without skill from 33 to 32.
- Honesty note 2: the skill's script was edited while runs were in progress (a private cache folder, a fresh 'latest version' lookup on every run, corrected release dates). One run noticed and re-ran the survey. The runs with the skill therefore did not all see exactly the same script.
- Faults in the skill that these runs exposed, all fixed in the script since: 'latest version' answered from a 12-hour cache; wrong release dates shown for Rust 1.101.0, Python 3.15.3 and Ruby 4.0.10; the Ruby feed two days behind the real newest release (4.1.0); assert!(matches!(..)) sites under-counted on pkcore (56 reported, 72 real) because calls split over two lines were missed; itertools.pairwise listed as a speed win when it is not one on 3.11.
- Graders' view of the checks: 'only the report changed' and 'no nightly/preview findings' can hardly fail; 'cited sites exist' proves a line exists, not that it supports the claim; nothing checks that a speed number has saved output behind it, or that proposed replacement code keeps the old behaviour. Those two would be the most useful checks to add next.
