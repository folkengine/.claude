pkcore pins Rust 1.100.1 and the newest stable is 1.101.0 (2026-12-24), one release ahead. Upgrading gains no measurable speed, so I recommend staying put. The gains are in code you can change today.

The report is at `docs/analysis/ANALYSIS_Rust_1.101_Opportunities.md`.

What is worth doing, largest first (times from an Apple M1):

1. **The equity engine does unused work** (`src/analysis/equity/engine.rs:231` and `:325`). It builds and sorts a best hand for each player, then keeps only the rank. Using `HandRank::from(seven.hand_rank_value())` took a serial heads-up preflop enumeration from 9.0 s to 2.2 s. This is not a Rust version issue.
2. **Std binary search in `Five::find_in_products`** (`src/arrays/five.rs:137`) takes `Seven::hand_rank_value` from 700 ns to 295 ns.
3. **`hint::select_unpredictable` in the best-of-21 loop** (`src/arrays/seven.rs:185`, stable since 1.88) takes it further, to 210 ns. It does little without item 2.

All three together: 9.0 s to 1.17 s serial, and 2.3–3.3 s to about 1 s parallel. Items 2 and 3 alone barely move the equity times, so do item 1 first.

I also found a bug: `Five::default().find_in_products()` panics in a debug build with a subtraction overflow. The change in item 2 fixes it.

No source files are changed; the only change in the repo is the new report. I tried the three changes in a scratch copy, where the `arrays::`, `analysis::equity` and `analysis::eval` library tests passed (2073 passed, 56 ignored). I did not run doc tests or integration tests, or measure wasm or x86-64.

Choices I made:
- I read "newer features" as both what 1.101.0 adds and std improvements the current pin already allows.
- I left the version and `CHANGELOG.md` alone, since this is only an analysis document.
- This work serves none of the `D-n` deliverables in `GOALS.md`. Your `CLAUDE.md` says to ask in that case; you asked for it directly, so I went ahead.
- I did not run the OKF validation; the report is outside `.okf/`.

To commit it:

```bash
git add docs/analysis/ANALYSIS_Rust_1.101_Opportunities.md && git commit -m "docs: analyze Rust 1.101 and std optimization opportunities

Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>"
```
