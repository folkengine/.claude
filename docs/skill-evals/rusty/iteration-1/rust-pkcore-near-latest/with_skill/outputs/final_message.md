pkcore is on **Rust 1.100.1** (floor, toolchain pin and `perf/` floor all agree, edition 2024). The newest stable is **1.101.0**, released 2026-12-24. **Raising the floor is not worth it yet:** I found nothing in 1.101 that would pay off in this code, and it would cut off users on 1.100.x.

The gains are in what 1.100.1 already allows. Top three:

1. **Two unused dev-dependencies.** No `.rs` file references `testing_logger` or `test-log`. Remove them, and Cargo's new `unused_dependencies` lint can likely replace the nightly `cargo udeps` target.
2. **A panic in `Five::find_in_products()`** (`src/arrays/five.rs`). The hand-written binary search underflows on a hand with a blank card, and `Five::default().not_unique()` can reach it. I reproduced it with a stand-alone copy of the loop, not the crate itself. `PRODUCTS.binary_search` fixes it and may be faster, but I have not measured that.
3. **`assert_matches!`** for 56 `assert!(matches!(..))` sites, so failures print the value.

**Check this first:** your CI jobs labelled `stable` and `beta` appear to run 1.100.1, because `rust-toolchain.toml` overrides the `rustup default` that the toolchain action sets. So CI is probably not testing 1.101 at all. I worked this out from the action and the rustup docs, not from a CI log; one `Rust stable` run log will confirm it.

The report is at `docs/analysis/ANALYSIS_Language_Version.md`, with a six-item TODO list and the features I rejected and why.

Choices I made: I limited the run to Rust (the three Python helper scripts get one coverage line), and used normal mode, so there was no build, clippy run or benchmark. No code, manifests or CI files were changed, and nothing was committed. To commit the report:

```
git add docs/analysis/ANALYSIS_Language_Version.md && git commit -m "docs: add Rust language version analysis"
```
