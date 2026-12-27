# Skill Benchmark: rusty

**Model**: general-purpose subagents (model not recorded)
**Date**: 2026-12-27T16:36:26Z
**Evals**: java-polyglot-monolith, python-old-floor-service, rust-pkcore-near-latest (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 98% ± 4% | 75% ± 2% | +0.23 |
| Time | 576.5s ± 111.2s | 962.3s ± 640.7s | -385.8s |
| Tokens | 152833 ± 39170 | 108225 ± 30174 | +44608 |
## Notes

- Round three tests the tightened measuring rules: three measurements picked up front, ten minutes on the clock, every number copied from a shown output line, time the code you recommend, follow a crash-turned-value to the caller, reports of about 300 lines. Small sample again: 3 test cases, 1 run each. The runs without the skill are the round-one runs, carried over unchanged.
- Pass rate: with skill 47 of 48 checks (round two: 43 of 48), without skill 36 of 48.
- The one miss with the skill: pkcore's measurement blocks give the low and high of the passes (for example 8.35 to 8.90) and those bounds are in no output line. Every headline before/after number is backed, and so is every number in the final message.
- Run time came back down. With the skill: 508 s (Python), 516 s (Java), 705 s (pkcore), 576 s on average, against 1,279 s in round two and 345 s in round one with no measuring. Each run logged its building and timing at about 5 to 6 minutes, inside the ten-minute limit. All three ran at once on one machine, so the times are still somewhat inflated. Tokens: 153k on average (round two 172k, round one 155k).
- Reports are short again: 340 lines (Python), 343 (Java), 277 (pkcore), against 474 to 591 in round two. Each has exactly three measurement blocks. All three graders said the report reads in one sitting.
- pkcore: the blank-hand gap from round two is closed. The proposed code returns 0 for a blank hand, which is the crate's own NO_HAND_RANK_VALUE and no real hand has it, and the report says so. It also found that today's code returns 166 (a real rank: four deuces and a trey) for a missing key, which is a quiet wrong answer in the current code. The grader confirmed both from the lookup tables. Nobody built pkcore with the patch to run its full test suite.
- pkcore numbers in this round (Apple M1, loaded machine, fastest of five passes): seven-card ranking 473.60 ns to 217.72 ns with std binary_search in place of the hand-written search; exact heads-up flop equity about 4.80 ms to 4.43 ms. Rust 1.101.0 gave no gain in the perf harness, so the report says not to bump for speed.
- pkcore CI: the report says the jobs 'stable', 'beta' and 'Doc' compile with 1.100.1 and quotes one log line for all three, naming the run by title and date, not by run ID. The fix it proposes (set RUSTUP_TOOLCHAIN on those steps) does outrank rust-toolchain.toml; the grader notes the pokerbench job may then also need the clippy component.
- Still wrong in round three, not caught by any check: two Python code samples that fail when pasted (one drops the ClientSession line and raises NameError; one is a fragment with a missing 'if' line), one Java sample that needs an import the report does not name, and summaries at the top that state a gain more surely than the body does (Java: 'unlocks the two profiled hot spots' when commons-codec already gives 39 ns on Java 11; the virtual-thread sentence does not say the gain comes from lifting the 200-call cap). pkcore's measurement blocks show no patch as a diff.
- Added AFTER these runs, so tested only on the saved reports and by unit tests, not in a live run: `rusty.py check-report <repo> <report>`. The skill now runs it before it hands the report over. On the saved round-three reports it finds the Python fragment (line 164) and the missing patches in the pkcore blocks, which matches what the graders found by hand. It cannot find a sample that parses but fails at run time (the NameError case), or a summary that overstates.
- What the checks still do not test: whether a replacement sample runs, whether the summary is as careful as the body, and whether a recommended fix is complete (the clippy component above). Those need a human reader or a build.
