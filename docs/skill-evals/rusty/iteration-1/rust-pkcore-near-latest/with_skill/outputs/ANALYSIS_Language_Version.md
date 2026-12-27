# Language Version Analysis: pkcore

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | `2e7c0ae0` |
| Scope | Rust |
| Mode | normal (no build, no clippy run) |
| Lookups | latest stable checked live on 2026-12-27; release notes from the survey's copy of the same day |
| Δ since last run | first run |

## TL;DR

pkcore's floor, toolchain pin and `perf/` floor are all **1.100.1**, on edition
2024. The latest stable is **1.101.0**, one release ahead, and **the bump is not
worth making for code reasons**: nothing in 1.101 has a use here that pays. The
value is in what 1.100.1 already allows: drop two dev-dependencies that nothing
references and let Cargo's new lint keep it that way (`drops-dep`), replace the
hand-written binary search in `Five::find_in_products()` with the std one, which
removes a panic path and is likely faster (`safer`, `speed`, not measured), and
adopt `assert_matches!` (`less-code`). One thing to fix first: the CI jobs
labelled `stable` and `beta` appear to run 1.100.1, so CI is probably not
testing 1.101 or the beta at all.

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Rust | 1.100.1 (`Cargo.toml:5`) | 1.100.1 | 1.101.0 (2026-12-24) | 1 release | n/a | yes |
| Python | none declared | not pinned | 3.15.3 | n/a | n/a | n/a (3 helper scripts, see Coverage) |

Edition 2024, which is the newest edition the survey knows. Latest Rust is from
<https://static.rust-lang.org/dist/channel-rust-stable.toml>
(`rustc 1.101.0 (4fe83d837 2026-12-22)`, manifest dated 2026-12-24). The date in
the table is the one in `RELEASES.md`.

### Pins

| Where | Says | Role |
|---|---|---|
| `Cargo.toml:5` | `rust-version = "1.100.1"` | floor |
| `Cargo.toml:6` | `edition = "2024"` | edition |
| `rust-toolchain.toml:2` | `channel = "1.100.1"` | toolchain |
| `perf/Cargo.toml:5` | `rust-version = "1.100.1"` | floor (separate workspace) |
| `Makefile:392` | `check "rust 1.100.1"` | `make doctor` |
| `README.md:54` | `1.100.1` | docs |
| `fuzz/Cargo.toml:4` | `edition = "2024"`, no `rust-version` | unpublished |
| `.github/workflows/basic.yaml` test matrix | `[beta, stable, pinned]` | ci |
| `.github/workflows/ci.yml:31,48,64,87,120`, `basic.yaml:103` | `toolchain: stable` | ci |
| `docs/files/mentalpoker/*/Cargo.toml:4` | `edition = "2021"` | teaching crates, not the repo's edition |

### Pin findings

**P1. CI's `stable` and `beta` jobs probably run 1.100.1** (payoff 2: "tooling
that catches a kind of mistake from now on"; cost 1; TODO-LANG-3).

- `dtolnay/rust-toolchain` at the SHA pinned here selects its toolchain with
  `rustup default` and does not set `RUSTUP_TOOLCHAIN`.
- rustup ranks `rust-toolchain.toml` **above** the default toolchain
  ([override order](https://rust-lang.github.io/rustup/overrides.html)).
- So every `cargo` call in the repo checkout uses the file's 1.100.1. This
  covers the `beta` and `stable` rows of the test matrix
  (`.github/actions/rust-toolchain/action.yml`), the five `stable` jobs in
  `ci.yml`, and the Doc job.

This comes from reading the action and the rustup docs. No CI log was checked:
open one `Rust stable` run and look for the compiler version. The comment in
`ci.yml` ("`cargo test --all` on beta, stable, AND the pin") would then be wrong,
and `docs/RUST_STYLE_GUIDE.md` section 1 asks for exactly that matrix.

Fix: in the composite action, after installing, run
`echo "RUSTUP_TOOLCHAIN=$version" >> "$GITHUB_ENV"`, and route the direct
`dtolnay/rust-toolchain` steps through the composite action. Expect new warnings
from 1.101 or beta to fail jobs under `-Dwarnings`; that is the point of the
matrix.

Also noted: `fuzz/` declares no floor. It is unpublished, so this needs no change.

---

## Rust: ready now

### RN-1. Cargo's `unused_dependencies` lint: two dev-dependencies nothing references

| | |
|---|---|
| Since | 1.100 (floor 1.100.1: allowed) |
| Win | drops-dep, build |
| Payoff | 3: "Or removes a dependency from the build." (dev build only; consumers are not affected) |
| Cost | 1: "Mechanical. A linter autofix or a search-and-replace, no change in behavior, the floor stays where it is." |
| Sites | 2 manifest lines |
| Hot path | none |
| Lint | `cargo::unused_dependencies` |
| TODO | TODO-LANG-1 |

**Today** (`Cargo.toml:457`, `Cargo.toml:459`):

```toml
testing_logger = "0.1.1"
test-log = "0.2.19"
```

Neither `testing_logger` nor `test_log` appears in any `.rs` file under `src/`,
`tests/`, `examples/`, `benches/`, `perf/` or `fuzz/`.

**With the lint:** remove both lines, then make the level explicit:

```toml
[lints.cargo]
unused_dependencies = "deny"
```

Cargo's linting system, including this lint, arrived in 1.100. The Cargo docs
list it as `warn` by default, so a build of all targets on the pinned toolchain
may already print it; that was not run here. The docs also say it is only
emitted when every target that could use a dependency is built, so check it with
`--all-targets --all-features`.

It can likely replace `make unused-deps` (`Makefile:287-289`), which needs
nightly and `cargo udeps`. The two `getrandom` renames
(`Cargo.toml:190-191`) are never named in code on purpose (they only switch on
`wasm_js`), so confirm the lint does not flag them on the wasm target before
setting `deny`.

### RN-2. std binary search (`select_unpredictable`, 1.88) for `find_in_products`

| | |
|---|---|
| Since | `binary_search` is 1.0; std's version uses `hint::select_unpredictable`, stable since 1.88 (floor 1.100.1: allowed) |
| Win | safer, speed, less-code |
| Speed claim | reasoned |
| Payoff | 3: "Or removes an `unsafe` block, a panic path, or a whole class of bug" |
| Cost | 2: "Needs judgment at each site, or changes behavior in an edge case that tests can pin." |
| Sites | 1 |
| Hot path | five-card evaluation of every non-flush hand with a repeated rank, 21 times per seven-card evaluation (`docs/audits/PARALLELISM_AUDIT.md` F1; `docs/perf/PROFILING.md` measured `not_unique` at 23 ns) |
| Lint | none |
| TODO | TODO-LANG-2 |

**Today** (`src/arrays/five.rs:143-161`):

```rust
let key = self.multiply_primes();

let mut low = 0;
let mut high = 4887;
let mut mid;

while low <= high {
    mid = usize::midpoint(high, low); // divide by two

    let product = crate::lookups::products::PRODUCTS[mid] as usize;
    if key < product {
        high = mid - 1;
    } else if key > product {
        low = mid + 1;
    } else {
        return mid;
    }
}
0
```

**With the std search:**

```rust
u32::try_from(self.multiply_primes())
    .ok()
    .and_then(|key| crate::lookups::products::PRODUCTS.binary_search(&key).ok())
    .unwrap_or(0)
```

**The panic.** A blank card has prime 0, so a `Five` holding one has `key == 0`,
below the first table entry (48). The loop walks down to `mid == 0` and computes
`high = mid - 1` on a `usize`. A stand-alone copy of the loop, run outside the
repo, panicked with "attempt to subtract with overflow" with debug assertions on,
and with "index out of bounds" in an optimized build. `find_in_products()` and
`not_unique()` are both `pub`, so `Five::default().not_unique()` reaches it.
`hand_rank_value()` is safe because it checks `is_dealt()` first. The new code
returns 0 for every miss, which is what the function already does for a miss
above the table. `PRODUCTS` was checked: 4,888 entries, sorted, no duplicates.

**The speed.** The std search keeps a fixed iteration count and picks the next
base with a conditional move, where this loop takes a data-dependent branch on
each step. It also always runs all steps (no early exit), so **measure before
claiming a gain**. If `TODO-PAR-1` (perfect hash) lands, it replaces this
function and supersedes the speed half; the panic fix is worth having until then.

### RN-3. `assert_matches!`: failures that show the value

| | |
|---|---|
| Since | 1.96 (floor 1.100.1: allowed) |
| Win | less-code (and better failure messages) |
| Payoff | 2: "Makes code shorter or safer at ten or more sites, or across one core module." |
| Cost | 1: "Mechanical. A linter autofix or a search-and-replace, no change in behavior, the floor stays where it is." |
| Sites | 56 pattern hits in 16 files, all test or example assertions; none use the new form yet |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-4 |

**Today** (`src/analysis/eval.rs:585`):

```rust
assert!(matches!(result, Err(PKError::NoLow)));
```

**With `assert_matches!`:**

```rust
use std::assert_matches;

assert_matches!(result, Err(PKError::NoLow));
```

On failure the old form prints only the source text; the new one also prints the
value. The macro is not in the prelude, so each test module needs the `use`, and
the value must be `Debug` (not checked by compiling). Where a site already passes
a message (`src/analysis/gto/subgame.rs:658`), keep it. Largest groups:
`src/analysis/gto/solver.rs`, `src/bot/profile.rs`, `src/games/street.rs`,
`src/casino/table.rs`, `src/analysis/gto/subgame.rs`.

### RN-4. `#[expect]`: suppressions that report when they go stale

| | |
|---|---|
| Since | 1.81 (floor 1.100.1: allowed) |
| Win | safer |
| Payoff | 2: "Or tooling that catches a kind of mistake from now on" |
| Cost | 2: "Needs judgment at each site" |
| Sites | 159 candidates in 85 files, of 323 hits (the other 164 are `non_snake_case` for the `__` test-module convention, which `CLAUDE.md` sets on purpose); 139 of the 159 are in `src/` |
| Hot path | none |
| Lint | `clippy::allow_attributes` (do not enable crate-wide: it would also flag the test-module convention) |
| TODO | TODO-LANG-5 |

**Today** (`src/arrays/five.rs:136`, a suppression that RN-2 would make stale):

```rust
#[allow(clippy::comparison_chain)]
```

**With `expect`:**

```rust
#[expect(clippy::comparison_chain)]
```

With `allow`, nothing says when the suppression stops being needed. Good first
targets are the `#[allow(deprecated)]` sites (for example
`src/bot/hand_order.rs:430`, `src/bot/exploit.rs:490`) and the numeric cast
allows. Keep `allow` where the lint fires only under some features or targets:
`perf/src/catalog.rs:302` (`unused_mut`) is one, and the allows inside macro
expansions (`src/macros.rs`) need the same care. Convert module by module and run
clippy under both `--features full` and `--no-default-features`.

## Rust: needs a bump

No finding. The 1.101.0 notes were read in full and checked against the code:

| 1.101 feature | Why it does not pay here |
|---|---|
| `#[optimize]` | pkcore is a library built by its consumers' profiles; no size-optimized profile here needs a hot-function override |
| `<uN>::funnel_shl` / `funnel_shr` | no site found |
| slice `split_once`, `Vec::try_remove`, `String::into_chars` | no site that gains |
| `fmt::DebugStruct::field_with` | taste |
| `inline(always)` with `target_feature` | no `target_feature` code |
| Cargo `profile.trim-paths`, `build.profile` | settings for whoever builds a binary, not for this library |

So there is no "What the bump costs" block to act on. For the record, raising
the floor would mean changing `Cargo.toml:5`, `perf/Cargo.toml:5`,
`rust-toolchain.toml:2`, `Makefile:392` and `README.md:54`, and it would cut
off users on 1.100.x: pkcore is a published library, and `CHANGELOG.md` records
that the last MSRV raise left older compilers on an earlier minor version.
**Verdict: not yet.**

### Breaks or warns on the way

- `benches/preflop_odds.rs:1` imports `criterion::black_box`, which criterion 0.8
  marks `#[deprecated]` in favor of `std::hint::black_box`. This is a warning
  today, independent of the Rust version (TODO-LANG-6).
- `std::vec::from_elem` is deprecated in 1.101: no use found.
- 1.101 stops leaking `OUT_DIR` into `cargo run`: no use of `OUT_DIR` found in
  any `.rs` file.
- Not checked without a build: the new rejections around `#[cfg]` on expressions
  and match-guard mutation, and any new clippy lints. Fixing P1 is the cheap way
  to check them.

## Rust: free with the upgrade

None worth naming. 1.101.0 lists no run-time or compile-time speed gain that
applies to this crate. Its `Vec::into_boxed_slice` in-place guarantee writes down
behavior and changes no code.

---

## Decision points

- **Dependency cooldown (Cargo, 1.100).**
  `[registry] global-min-publish-age` in Cargo config makes the resolver skip
  versions published too recently. It is a supply-chain policy choice, not a
  code change. Trigger: you want new releases to age before `cargo update` can
  take them.
- **Custom allocators (1.100).** `Vec::new_in` could put per-sample buffers in an
  arena. Trigger: a profile shows allocation dominating Monte Carlo sampling
  *after* `TODO-PAR-3` (bitmask deck) has landed.

## Not worth it

- **Let chains** (17 hits): none of the shipping-crate hits qualifies; the outer
  block has an `else` or does more than the inner `if`. The one near-match is in
  an edition 2021 teaching crate.
- **`let ... else`** (28 hits): most `match` arms bind the error to log or return
  it, which `let-else` cannot do. One real site
  (`examples/player_stats_review.rs:80`) and two in `examples/retired/`.
- **Float `algebraic_*`** (8 hits): changes the last bits; solver and equity tests
  compare numbers.
- **`build.warnings` (1.97)** instead of `RUSTFLAGS=-Dwarnings`: may avoid some
  rebuilds when switching between `make lint` and plain `cargo`, but that was not
  measured.
- **`if let` guards** (7 hits): the fall-through arm is not repeated, so nothing
  gets shorter.
- **`Cell::update`** (5 hits): taste; the two in `src/lib.rs` are in a test
  allocator probe.
- **`is_multiple_of`** (5 hits): taste.
- **`array_windows`** (4) and **`is_sorted`** (2): validation and test code, no
  hot path. `perf/src/sweep.rs:123` checks equality, not order.
- **`map_or_default`** (4): tests and examples.
- **`as_chunks`** (2): `src/rank.rs:198` keeps the short remainder, so it does not
  qualify; `src/arrays/hole_cards/twos.rs:348` is one cold site.
- **`extract_if`** (2): each removes a single item.
- **Never type** (1): `TestData` is a namespace for an `impl`, not "cannot happen".
- **`trim_suffix`** (1, `src/pokerbench/parse.rs:245`), **`isqrt`** (1, a teaching
  crate that wants the ceiling): too small.
- **`cold_path`, more `select_unpredictable`:** no measurement points at another
  branch.
- **`LazyLock` tables as `const`:** the ones seen build `HashMap`, `HashSet` or
  `Vec` values that cannot be built in a constant.

## TODO checklist

- [ ] **TODO-LANG-1** Remove `testing_logger` and `test-log`; add `unused_dependencies` under `[lints.cargo]`; retire `make unused-deps` if the lint covers it (RN-1)
- [ ] **TODO-LANG-2** Use `PRODUCTS.binary_search` in `Five::find_in_products()`, with a test for the blank hand (RN-2)
- [ ] **TODO-LANG-3** Make CI's `stable` and `beta` jobs really use those toolchains (P1)
- [ ] **TODO-LANG-4** Replace `assert!(matches!(..))` with `assert_matches!` (RN-3)
- [ ] **TODO-LANG-5** Move suppressions other than `non_snake_case` to `#[expect]`, module by module (RN-4)
- [ ] **TODO-LANG-6** Lint tidy-up outside the library: `std::hint::black_box` in `benches/preflop_odds.rs`, and `clippy::unnecessary_map_or` (`examples/bot_selfplay.rs:246,407`) and `clippy::uninlined_format_args` (test modules such as `src/pokerbench/error.rs`, and examples) under `--all-targets`

### Superseded

None.

## Verification

Per the repo's rules, a code change also takes a version bump and a
`CHANGELOG.md` entry.

- **TODO-LANG-1:** `cargo tree -i test-log` and `cargo tree -i testing_logger`
  should find nothing afterwards. Run `cargo test --features full` and
  `cargo check --all-targets --all-features`, and check the wasm target with
  `make check-wasm`.
- **TODO-LANG-2:** first add a test that `Five::default().not_unique()` returns
  without panicking. Run `cargo test --features full --lib -- arrays::five arrays::seven`.
  Run the `eval.five.hand_rank_value` and `eval.seven.hand_rank_value` perf
  workloads before and after (`make perf-native`); checksums must not change.
  Keep the change for speed only if the numbers say so.
- **TODO-LANG-3:** add `rustc --version` as a step and read it in the `stable`
  and `beta` job logs.
- **TODO-LANG-4, 5, 6:** `make lint`, then
  `cargo clippy --all-targets --features full`, then the tests of the touched
  modules.

## Coverage

- **Scanned:** 360 Rust files (git-listed) with the survey's pattern catalog,
  which covers through 1.101. Candidate sites were opened selectively:
  core-module hits one by one, repetitive groups (`assert!(matches!)`,
  `#[allow]`, format arguments) by line, not in full context.
- **Release notes:** 1.101.0 in full; 1.91 to 1.100 for Language, Compiler,
  Libraries, Stabilized APIs and Cargo, to catch features the catalog misses.
  Versions before 1.91 rest on the catalog.
- **Not done:** no build, no clippy, no benchmark. `deep` mode would turn the
  clippy-backed candidates into exact counts. The perf numbers in
  `docs/perf/RESULTS.md` are from pkcore 0.3.2 on rustc 1.97.1 and were not
  treated as current.
- **Python:** 3 helper scripts with no version pin; outside this Rust-scoped run.
- **Ruby, C++:** none found.

## Notes (human)

