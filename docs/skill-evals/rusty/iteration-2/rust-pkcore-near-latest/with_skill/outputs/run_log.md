# Run log

## Commands (summary, in order)

- Read SKILL.md, references/rust.md, anchors.md, report-template.md
- `python3 <skill-dir>/scripts/rusty.py survey .` (also `--lang rust --json`), `rusty.py notes rust 1.93 1.100`, `rusty.py notes rust 1.94 1.100`
- Reads with cat/sed/grep/rg of manifests, pins, CI files, hot-path sources, docs/perf, docs/audits
- `git status --short`, `git log --oneline` (read only)
- `rustup toolchain list`, `rustc --version`
- `rusty.py scratch .`; all builds, patches and timing in that copy (deleted afterwards)
- `cargo build --release` in perf/ (1.100.1 and `+1.101.0`, opt-level default and z, variant patches), `perf run <workload> --stdout` in alternating passes
- `cargo test --features full --lib -- arrays:: analysis::`, `cargo +1.101.0 test --features full --lib`, `RUSTFLAGS=-Dwarnings cargo +1.101.0 test --all --features full --no-run`
- `cargo clippy` (CI flags on both toolchains, all-targets, catalog lints, allow-to-expect trial), `cargo check` with `[lints.cargo]`
- A comparison harness `examples/zz_measure.rs` over all five-card hands (release and debug)
- `gh run list` / `gh run view 52125443286 --log` on ImperialBower/pkcore (read only)

## URLs fetched

- https://static.rust-lang.org/dist/channel-rust-stable.toml (survey, live)
- https://raw.githubusercontent.com/rust-lang/rust/main/RELEASES.md (survey, from cache)
- https://endoflife.date/api/python.json (survey, live)
- https://raw.githubusercontent.com/dtolnay/rust-toolchain/683b588c487a69d01f6c6ddf40f036ff682cc2c8/action.yml
- https://rust-lang.github.io/rustup/overrides.html
- https://raw.githubusercontent.com/rust-lang/rustup/master/doc/user-guide/src/overrides.md
- https://raw.githubusercontent.com/rust-lang/cargo/master/src/doc/src/reference/lints.md (no matching text returned)
- GitHub API through gh: Actions runs and log for ImperialBower/pkcore

## Files created or changed in the repository

- created: docs/analysis/ANALYSIS_Language_Version.md

## git status --short

```
?? docs/analysis/ANALYSIS_Language_Version.md
```
