# Run log

## Commands
- Read SKILL.md, references/rust.md, anchors.md, report-template.md
- `python3 .../scripts/rusty.py survey <repo>`; `rusty.py notes rust 1.98 1.100.1`; `rusty.py scratch <repo>`
- Repo reading: cat/sed/rg over Cargo.toml, CI, docs/perf, docs/audits, src
- `git status --short`, `git log --oneline`
- `rustup toolchain list`, `rustc --version`, `uptime`
- In the scratch copy: `cargo build --release --features "equity sim"` in perf/ (1.100.1 and `cargo +1.101.0`), a debug build of zz_measure, `cargo test --features full --lib -- arrays::five arrays::six arrays::seven analysis::equity`, `cargo clippy --features full --lib -- -Dclippy::all -Dclippy::pedantic`, `perf-<variant> run <workload> --stdout` (5 interleaved passes), Python patch and compare scripts
- `rustc +1.100.1 --test` on a two-line file to check the assert_matches import
- Read-only GitHub queries: `gh run list -R ImperialBower/pkcore --workflow basic.yaml|ci.yml`, `gh run view <id> -R ImperialBower/pkcore --log`

## URLs fetched
- https://static.rust-lang.org/dist/channel-rust-stable.toml (live, by the survey)
- https://raw.githubusercontent.com/rust-lang/rust/main/RELEASES.md (cache, by the survey)
- https://endoflife.date/api/python.json (live, by the survey)
- https://raw.githubusercontent.com/dtolnay/rust-toolchain/683b588c487a69d01f6c6ddf40f036ff682cc2c8/action.yml

## Building and timing clock (2026-12-27, PST)
- Start: 08:22:20
- End: 08:30:00 (last build/check finished)
- Scratch copy deleted afterwards.

## Files created or changed in the repository
- docs/analysis/ANALYSIS_Language_Version.md (created)

`git status --short`:

```
?? docs/analysis/ANALYSIS_Language_Version.md
```
