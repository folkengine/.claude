pkcore is on Rust **1.100.1** (floor and toolchain pin agree, edition 2024). The newest stable is **1.101.0**, released 2026-12-24. It is one release behind, and I found nothing in 1.101.0 worth raising the floor for. The useful changes are available on your current version.

Top three moves:

1. **Faster seven-card evaluation (speed).** Replace the hand-written binary search in `Five::find_in_products` with `PRODUCTS.binary_search_by_key(..)`. In a throwaway copy, seven-card rank evaluation went from 442-471 ns to 222-234 ns. The path the equity engine calls gained only about 6%, and five-card evaluation did not change. All 2,598,960 five-card hands give the same answer. One difference: `Five::default().find_in_products()` panics today and would return 0.
2. **Fix CI (safer).** The jobs labeled `beta` and `stable` actually compile with 1.100.1, because `rust-toolchain.toml` overrides the default they set. A CI log from today confirms it, so CI is not testing any newer compiler.
3. **Use `#[expect]` instead of `#[allow]` (safer).** In a trial conversion, 39 places reported a suppression that no longer fires in the full-feature build. Check other feature sets before deleting any.

**Moving to 1.101.0:** do move 1 first. With today's code, seven-card rank evaluation measured about 7% slower on 1.101.0; with the change, it was the same on both. I don't know the cause. Lib tests and your CI clippy command passed on 1.101.0.

A larger speed gain, unrelated to the Rust version: the equity engine builds and sorts the winning five-card hand, then throws it away (`src/analysis/equity/engine.rs:231` and `:325`). Your profiling notes already mention this, and it is still there.

The report is at `/private/tmp/claude-501/s/907979845696/scratchpad/runs/pkcore-with/pkcore/docs/analysis/ANALYSIS_Language_Version.md`. It is the only file I added to the repo; I changed no code or pins and made no git changes.

Choices I made: I ran the normal (not deep) audit, and did not analyse the three Python scripts, which declare no version.
