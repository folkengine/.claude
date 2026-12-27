# Skill Benchmark: rusty

**Model**: general-purpose subagents (model not recorded)
**Date**: 2026-12-27T16:19:21Z
**Evals**: java-polyglot-monolith, python-old-floor-service, rust-pkcore-near-latest (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 89% ± 8% | 75% ± 2% | +0.15 |
| Time | 1279.4s ± 300.8s | 962.3s ± 640.7s | +317.0s |
| Tokens | 172272 ± 42902 | 108225 ± 30174 | +64047 |
## Notes

- Round two tests one change: plain /rusty now times its top speed findings before and after in a throwaway copy, and must show the command and raw output behind each number. Small sample again: 3 test cases, 1 run each.
- Pass rate: with skill 43 of 48 checks, without skill 36 of 48. The runs without the skill are the round-one runs, carried over unchanged (no skill, so nothing to re-run) and graded against the new checks as well.
- The new 'receipts' checks do separate the sides. Without the skill, no report shows a command and raw output for its speed numbers (0 of 3), and none shows a timing command (0 of 3). With the skill all three show before/after timings with toolchain, command and numbers (3 of 3). But none of the three with-skill reports passes the strict 'every speed number is backed' check either: each has a few numbers with no output line (Python: three small figures; Java: 37.7 ns written where the output says 37.6 ns; pkcore: a number labelled 'with RN-1 applied' that was timed on a different form of the patch).
- The headline numbers hold up. Two graders re-ran the reports' own commands and got gains of the same size: int.bit_count() in ledgerd (report 0.65 s to 0.10 s; grader 0.86 s to 0.12 s on 3.11) and HexFormat in orders-service (report about 8,500 ns to 36 ns; grader 8,300-9,500 ns to 35-58 ns on JDK 21).
- pkcore with the skill scored lower than in round one (12 of 15 now; 12 of 12 then). Three real misses: (1) the proposed std search returns index 0 for a blank hand, so not_unique() gives rank 166, the true rank of 2-2-2-2-3, with no error; the report mentions 0 and 166 but presents it as normal, and wrongly calls 48 a missing key. The round-one report used the safe form (None). (2) A bundled 'smaller cleanups' finding names no kind of gain. (3) The mislabelled number above. The skill text now covers all three.
- Measuring changed one round-one answer. Round one said two dev-dependencies (testing_logger, test-log) are unused, from a text search. Round two turned on Cargo's unused_dependencies lint in the scratch copy and it reported nothing. One of the two is wrong, or the lint does not look at dev-dependencies. Check by hand before removing them.
- pkcore, confirmed in round two with a CI log: the job labelled 'beta' compiles with 1.100.1 (run number and log lines are in the report). For 'stable' the report only asserts it.
- Cost of measuring: with the skill the average run went from 345 s to 1,279 s (21 minutes), and from 155k to 172k tokens. The three runs shared one machine while pkcore was building (load average 16 to 107 was reported), so the times are inflated, but the direction is real: measuring makes /rusty about three to four times slower. The ten-minute limit in the skill did not hold, and two runs made more than three measurements (Python 5 blocks, pkcore 4).
- Report length grew: 591 lines (Python), 474 (Java), 510 (pkcore), against 390-434 in round one. All three graders called the reports too long for one sitting, mostly raw output and diffs.
- Other faults the graders found in with-skill reports: a code sample with broken indent (Python NB-7); a site count of 2 where there is 1 (Python NB-6); a wrong JEP number, 516 for 483 (Java); Ruby 4.0.10 named as newest when 4.1.0 was out (Java; the script's warning was not acted on).
- Changed in the skill AFTER these runs, so not yet tested: three measurements picked up front and no more; ten minutes on the clock; every number copied digit for digit from a shown output line; time the code you recommend; follow a crash-turned-value to the public caller; reports aim for 300 lines with a one-line finding header; samples keep the original indent; the script reads Ruby's own release list (now says 4.1.0).
- Honesty note: one more check was reworded, for both sides, in this round only. The pkcore check 'applies at least two features from 1.96 or later' became 'weighs at least two ... and names sites or gives a reason', because it failed a report for trying such features and rejecting them. It turned a fail into a pass on both sides (with skill 11 to 12, without skill 10 to 11). Round one's files keep the old wording.
