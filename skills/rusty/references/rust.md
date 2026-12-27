# Rust

## Three dials, not one

| Dial | Where it is set | What it means |
|---|---|---|
| **Floor (MSRV)** | `rust-version` in `Cargo.toml` (`[package]` or `[workspace.package]`) | The lowest toolchain the crate promises to build on. Cargo refuses older ones. Clippy reads it and keeps quiet about anything newer. |
| **Toolchain** | `rust-toolchain.toml` `channel`, CI `toolchain:`, a `FROM rust:` image | What developers and CI build with. Often newer than the floor. |
| **Edition** | `edition` in `Cargo.toml`, per crate | The language dialect: 2015, 2018, 2021, 2024. Each has a minimum toolchain (2024 needs 1.85). |

- With no `rust-version`, the real floor is the oldest toolchain CI tests.
  With only a floating `stable`, there is no floor at all: the code may
  use anything, and nothing tells a user on an older toolchain why the
  build fails. Recommend declaring it.
- The manifest nearest the repo root rules. Sample crates under `docs/` or
  `examples/` on an older edition are a remark, not the repo's edition.
- A floor equal to the toolchain pin, both recent, is the mark of an
  application or a library whose policy is "latest stable". There a bump
  costs two lines. Say so, and do not pad the cost.

## What a bump costs

- **Application or unpublished crate** (`publish = false`, a binary, a
  service): the team owns every toolchain that builds it. Cost is the pin
  lines plus CI images.
- **Published library:** a higher `rust-version` cuts off users on older
  toolchains, and their resolver (since 1.84, when it became MSRV-aware)
  silently keeps them on the last version that fits. Look for a stated
  policy in the README ("MSRV is N-2", "latest stable") and a CI job that
  tests the floor.
- **Toolchain without floor:** raising `rust-toolchain.toml` alone gives
  every "free with the upgrade" gain (codegen, std speed-ups, the linker)
  and cuts nobody off. Keep it apart from raising `rust-version`.
- **Edition:** a migration, not a bump. `cargo fix --edition` does most
  of it (do not run it; name it). Edition 2024 changes what `impl Trait`
  captures, the scope of temporaries in `if let` and tail expressions,
  makes `extern` blocks and some attributes need `unsafe`, makes
  `std::env::set_var` unsafe, and reserves `gen`. It is cost 3 by the
  anchors unless the crate is small.
- **Compatibility Notes:** every release has a section. Read it for the
  whole gap and search the code for what it names.

## Lookups

| What | Where |
|---|---|
| Latest stable | `https://static.rust-lang.org/dist/channel-rust-stable.toml`, the `[pkg.rust]` version line |
| Release notes | `https://raw.githubusercontent.com/rust-lang/rust/main/RELEASES.md` (one section per version: Language, Compiler, Libraries, Stabilized APIs, Cargo, Compatibility Notes) |
| One API's first version | the "1.NN.0" badge on its page under `https://doc.rust-lang.org/std/` |
| Edition changes | `https://doc.rust-lang.org/edition-guide/` |

`rusty.py notes rust <from> <to>` saves any range of the notes, for
example to read up on versions at or below the floor.

## Reading the notes for this repo

Read "Language" and "Stabilized APIs" with the repo's domain in mind:

- **Bit and integer work** (evaluators, hashing, codecs): new integer
  methods arrive in most releases (`ilog2`, `isqrt`, `div_ceil`,
  `midpoint`, `strict_*`, `isolate_lowest_one`, `bit_width`,
  `funnel_shl`). Each replaces a hand-written trick that had an edge case.
- **Hot loops over slices:** `as_chunks`, `array_windows`, `first_chunk`,
  `get_disjoint_mut`. These put a length into the type, so bounds checks
  go away.
- **Branch and inlining hints:** `hint::select_unpredictable`,
  `hint::cold_path`, `hint::assert_unchecked`, `#[optimize]`,
  `#[inline(always)]` with `#[target_feature]`.
- **Lazy statics and globals:** `OnceLock`, `LazyLock`, `LazyCell`
  replace `lazy_static` and `once_cell`.
- **"These APIs are now stable in const contexts":** each one may let a
  `LazyLock` or a runtime-built table become a `const` or `static`. That
  is a real speed and start-up win for lookup tables.
- **Cargo section:** `[lints]` tables, `[lints.cargo]` and its unused
  dependency lint, the MSRV-aware resolver, profile settings. These are
  `build` wins.
- **Nightly crates:** every `#![feature(name)]` whose name the notes list
  as stabilized is a finding. If all are, the crate can leave nightly.

## Measuring

In the scratch copy the pinned toolchain applies by itself
(`rust-toolchain.toml` travels with the copy). Check with
`rustc --version` and write it in the Measurements setup line.

- **The repo has benchmarks** (`benches/`, a `[[bench]]` entry, a `perf`
  crate): run only the one that covers the site, before and after, for
  example `cargo bench --bench <name> -- <filter>`. Criterion prints the
  change itself; keep those lines.
- **No benchmark covers it:** add one small file in the copy, such as
  `examples/zz_measure.rs`, that calls the real function over realistic
  inputs in a loop, wraps inputs and results in `std::hint::black_box`,
  and times it with `std::time::Instant`. Build with `--release` and
  take the best of several passes. A debug build measures nothing.
- **Same answers:** `cargo test --lib <module path>` for the changed
  module, plus a loop in the harness that compares old and new over many
  inputs, with the default value and the blank or empty case included.
  Run that comparison once in a debug build too: overflow checks are on
  there, and that is how an underflow shows.
- **Time budget:** the first release build of a large crate can take
  most of the ten minutes. Start it early. Never point
  `CARGO_TARGET_DIR` at the repo's own `target/`: that writes into the
  user's tree and throws away their incremental build.
- A `needs a bump` finding is timed on both toolchains only when the new
  one is already installed (`rustup toolchain list`). Run it with
  `cargo +<version>`; do not install it.

## `deep` mode: clippy

Clippy has a lint for many catalog entries (the survey prints it in the
`Lint:` field). It honors `rust-version`, so it only reports what the
floor allows: its hits are exact "ready now" counts.

```bash
cargo clippy --all-targets -- \
  -W clippy::manual_let_else -W clippy::uninlined_format_args \
  -W clippy::unnecessary_map_or -W clippy::manual_div_ceil   # one -W per lint with candidates
```

This builds the crate. Run it only in `deep` mode, add `--features` to
match what CI builds, and never pass `--fix`. If the repo's own clippy
gate already runs pedantic lints, say which catalog lints it covers: an
idiom the gate already forbids needs no TODO.

## Traps

- **`drops-dep` needs the tree.** `lazy_static` or `once_cell` in
  `Cargo.toml` goes away only if no other dependency pulls it in. Name
  the check (`cargo tree -i once_cell`) in Verification, or read
  `Cargo.lock`.
- **`async fn` in traits is not dyn-compatible.** A trait used as
  `dyn Trait` must keep `#[async_trait]`.
- **let chains need edition 2024**, and merging two `if let` blocks moves
  where temporaries drop. Only collapse a block that holds nothing but
  the inner `if`.
- **`#[expect]` is not a blanket swap for `#[allow]`.** An `allow` that
  is true on one target or feature set and false on another turns into a
  warning under `expect`.
- **`LazyLock` is not `once_cell::Lazy` in every corner.** Check the
  methods the code calls (`force`, `get`, `into_value`) against the floor.
- **Integer methods change edge cases on purpose.** `ilog2` panics on
  zero, `isqrt` floors, `strict_add` panics in release builds,
  `is_multiple_of(0)` does not panic. That is the win; it is also a
  behavior change to mention.
- **Float changes move results.** `algebraic_*`, `mul_add`, reordering a
  sum: the last bits change. A repo with golden outputs or cross-platform
  determinism tests should not take them.
- **A `speed` claim for an iterator or slice method needs a hot path.**
  `array_windows` in a test helper is taste.
- **Tests and examples count less.** The survey sorts shipping code
  first. A finding whose sites are all in `tests/` or `examples/` drops
  one payoff level.
