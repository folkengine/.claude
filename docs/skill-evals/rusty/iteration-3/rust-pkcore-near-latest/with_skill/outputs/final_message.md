pkcore is on Rust 1.100.1 (floor and pinned toolchain, edition 2024). The newest stable is 1.101.0, released 2026-12-24. It is not worth a bump for performance: the perf harness showed no gain from the new compiler, and I found no good site for its new features.

Top three moves:

1. **Faster hand ranking, no bump needed.** Use std's `binary_search` on `PRODUCTS` in `Five::not_unique`. Seven-card ranking went from 473.60 to 217.72 ns, and exact heads-up flop equity from about 4.80 to 4.43 ms (Apple M1, fastest of five passes, heavily loaded machine). `hand_rank_value` gave identical answers on every five-card hand and 2,000,000 seven-card samples. The public `not_unique` does change: where it now returns a bogus 166 (five different ranks) or panics (blank cards), it returns 0.
2. **CI is not testing stable or beta.** `rust-toolchain.toml` overrides the action's `rustup default`, so the `stable`, `beta` and `Doc` jobs compile with 1.100.1. I confirmed this in the log of today's Basic Checks run on `main`. Setting `RUSTUP_TOOLCHAIN` on those steps fixes it, and may surface new warnings.
3. **Cleanup.** `assert_matches!` (88 sites) and `#[expect]` in place of the `clippy::` allows in `src/`.

`hint::select_unpredictable` also gave a small gain on raw seven-card ranking (473.60 to 440.98 ns) but none on equity, so re-time it after move 1.

Report: `/private/tmp/claude-501/s/907979845696/scratchpad/runs/pkcore-with/pkcore/docs/analysis/ANALYSIS_Language_Version.md`

Choices I made: I covered the whole repo and left the three unpinned Python scripts to one line. All timing and trial patches ran in a throwaway copy, now deleted; the only change in the repo is the report, which is untracked. I did not run the full test suite.
