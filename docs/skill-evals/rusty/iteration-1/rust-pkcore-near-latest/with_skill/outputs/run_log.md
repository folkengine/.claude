# Run log

## Commands
- `python3 <skill>/scripts/rusty.py survey .` (also `--lang rust --json`, saved to the scratchpad)
- `python3 <skill>/scripts/rusty.py notes rust 1.90 1.100`
- Read-only `cat`, `sed -n`, `grep`, `ls`, `git status`, `git log`, `git rev-parse`, `rustc --version` in the repo copy
- Short `python3 -I` scripts to read the survey JSON, classify `#[allow]` lines and check that `PRODUCTS` is sorted
- In the scratchpad only: compiled and ran a stand-alone copy of the `find_in_products` loop with `rustc` (debug assertions on, then `-O`); both panicked for key 0
- One `sed -i ''` edit to the report to correct a line reference
- No cargo build, clippy, test or benchmark of the repo

## URLs fetched
By the survey script (from its 12 h cache):
- https://static.rust-lang.org/dist/channel-rust-stable.toml
- https://raw.githubusercontent.com/rust-lang/rust/main/RELEASES.md
- https://endoflife.date/api/python.json

Directly with curl:
- https://static.rust-lang.org/dist/channel-rust-stable.toml
- https://raw.githubusercontent.com/rust-lang/rust/1.100.1/library/core/src/slice/mod.rs
- https://raw.githubusercontent.com/rust-lang/rust/1.100.1/library/std/src/lib.rs
- https://raw.githubusercontent.com/rust-lang/rust/1.100.1/library/std/src/prelude/v1.rs
- https://raw.githubusercontent.com/rust-lang/cargo/master/src/doc/src/reference/lints.md (404)
- https://doc.rust-lang.org/cargo/reference/lints.html
- https://doc.rust-lang.org/cargo/reference/config.html
- https://doc.rust-lang.org/cargo/reference/resolver.html
- https://raw.githubusercontent.com/dtolnay/rust-toolchain/683b588c487a69d01f6c6ddf40f036ff682cc2c8/action.yml
- https://raw.githubusercontent.com/bheisler/criterion.rs/master/src/lib.rs
- https://raw.githubusercontent.com/criterion-rs/criterion.rs/criterion-v0.8.0/src/lib.rs
- https://doc.rust-lang.org/std/macro.assert_matches.html (nothing usable extracted)
- https://rust-lang.github.io/rustup/overrides.html (nothing usable extracted)
- https://raw.githubusercontent.com/rust-lang/rustup/main/doc/user-guide/src/overrides.md

## Notes on the skill
- The survey reports 1.101.0 as "released 2026-12-22" (the compiler commit date). RELEASES.md and the channel manifest date say 2026-12-24; the report uses 2026-12-24.

## Files created or changed in the repository
- `docs/analysis/ANALYSIS_Language_Version.md` (new)

## git status --short
```
?? docs/analysis/ANALYSIS_Language_Version.md
```
