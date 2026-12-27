# Language Version Analysis: pkcore

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | 2e7c0ae0 |
| Scope | whole repo |
| Mode | normal; three speed candidates timed in a throwaway copy (M-1 to M-3) |
| Lookups | latest stable: live (`channel-rust-stable.toml`); release notes: from cache (`RELEASES.md`); Python release list: live |
| Δ since last run | first run |

## TL;DR

pkcore is on Rust **1.100.1** (floor and toolchain pin agree, edition 2024). The newest stable is **1.101.0**, released 2026-12-24: one release ahead, and nothing in it is worth raising the floor for. The top move needs no bump: replace the hand-written binary search in `Five::find_in_products` with the std slice search (RN-1: speed, less code, one panic path gone). Seven-card rank evaluation went from 442-471 ns to 222-234 ns (M-1). Second, your CI jobs labeled `beta` and `stable` actually compile with 1.100.1, so nothing in CI tests a newer compiler (P-1). Third, `#[expect]` would flush out stale lint suppressions (RN-2). Do RN-1 before moving the toolchain to 1.101.0: today's code measured about 7% slower there on seven-card rank evaluation, and the patched code did not (M-3).

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Rust | 1.100.1 (`Cargo.toml:5`) | 1.100.1 (`rust-toolchain.toml:2`) | 1.101.0 (released 2026-12-24) | 1 release | n/a | the version pins yes; CI's `stable` labels no (P-1) |
| Python | none declared | not pinned | 3.15.3 (released 2026-12-08) | unknown | n/a | n/a (minor: see Coverage) |

Edition: 2024, which is the newest edition. Sources: `https://static.rust-lang.org/dist/channel-rust-stable.toml`, `https://endoflife.date/api/python.json`.

### Pins

| Where | Says | Role |
|---|---|---|
| `Cargo.toml:5` | `rust-version = "1.100.1"` | floor |
| `Cargo.toml:6` | `edition = "2024"` | edition |
| `rust-toolchain.toml:2` | `channel = "1.100.1"` | toolchain |
| `perf/Cargo.toml:5` | `rust-version = "1.100.1"` | floor (perf workspace) |
| `README.md:54`, `.okf/decisions/toolchain.md:18` | 1.100.1 | prose |
| `.github/workflows/basic.yaml:26` | matrix `[beta, stable, pinned]` | CI |
| `.github/workflows/basic.yaml:103`, `ci.yml:31,48,64,87,120` | `toolchain: stable` | CI |
| `docs/files/mentalpoker/*/Cargo.toml:4` | `edition = "2021"` | sample crates under `docs/`; not the library |

`CLAUDE.md` also names the `make doctor` check in the `Makefile` as a pin that must move with the others.

### Pin findings

**P-1. CI's `beta` and `stable` jobs run the pinned 1.100.1.** The composite action installs the requested channel through `dtolnay/rust-toolchain`, which selects it with `rustup default` (line 112 of its `action.yml` at the pinned commit). In rustup's override order, `rust-toolchain.toml` beats the default. So every later `cargo` call uses 1.100.1.

This is in the log of the latest successful Basic Checks run I looked at (run 52125443286, commit 2e7c0ae0, 2026-12-27), job `Rust beta`. The `Rust stable` job installs 1.101.0 and prints the same override note:

```text
info: note that the toolchain '1.100.1-x86_64-unknown-linux-gnu' is currently in use (overridden by '/home/runner/work/pkcore/pkcore/rust-toolchain.toml')
##[group]Run cargo test --all --features full
     Locking 221 packages to highest Rust 1.100.1 compatible versions
```

So `.github/workflows/ci.yml:13-15` ("`cargo test --all` on beta, stable, AND the pin") is not true today, and the `toolchain: stable` jobs are on the pin too.

Fix: in `.github/actions/rust-toolchain/action.yml`, export `RUSTUP_TOOLCHAIN=<resolved version>` to `$GITHUB_ENV`. That covers `basic.yaml`'s matrix. The jobs that call `dtolnay/rust-toolchain` directly need the same line, or should use the composite action. Payoff 2: "tooling that catches a kind of mistake from now on". Cost 2: "changes behavior in an edge case", here a beta lint can now fail a PR. Today it would not fail on 1.101.0: `RUSTFLAGS=-Dwarnings cargo +1.101.0 test --all --features full --no-run` built clean here.

---

## Rust: ready now

### RN-1. Std slice search: replace the hand-written binary search over `PRODUCTS`

| | |
|---|---|
| Since | `binary_search_by_key` is long stable; its body in the 1.100.1 source picks each step with `hint::select_unpredictable`, stable since 1.88 (floor 1.100.1: allowed) |
| Win | speed, less-code, safer |
| Speed claim | measured (M-1: 442-471 ns → 222-234 ns per seven-card rank; `eval.seven.eval` about 6% faster; five-card: no gain beyond the spread) |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot. Or ... removes an `unsafe` block, a panic path ..." |
| Cost | 2: "Needs judgment at each site, or changes behavior in an edge case that tests can pin." |
| Sites | 1 (`src/arrays/five.rs:137`); found by reading the hot path, not by a catalog pattern |
| Hot path | `docs/perf/PROFILING.md`, "What is now the leading cost": this search is named as the majority of the seven-card cost. `docs/audits/PARALLELISM_AUDIT.md` F1 says the same |
| Lint | none |
| TODO | TODO-LANG-1 |

**Today** (`src/arrays/five.rs`, inside `find_in_products`):

```rust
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
crate::lookups::products::PRODUCTS
    .binary_search_by_key(&key, |&product| product as usize)
    .unwrap_or(0)
```

The loop branches on the data at each of up to 13 probes; the std search does not, and the branch predictor has little to learn from hand ranks. Notes for whoever applies it:

- Use `binary_search_by_key`. The shorter `binary_search(&(key as u32))` fails your CI clippy gate (`cast_possible_truncation`).
- Drop the `#[allow(clippy::comparison_chain)]` above the function; it has nothing left to silence.
- **One behavior change.** Today `Five::default().find_in_products()` and `.not_unique()` panic (key 0 drives `high` below zero). Patched, they return `0` and `166` (`VALUES[0]`). That matches what the old loop already returns for other missing keys such as 48 or 49, and `hand_rank_value` never gets there because it checks `is_dealt()` first. If a panic is wanted for blanks, keep an explicit check.
- A hand-written `select_unpredictable` loop was about 5% faster than the std call on `eval.seven.eval` with the same rank time (M-1b). I recommend the std call: three lines against ten.
- This does not close `TODO-PAR-1` (perfect hash or Eytzinger layout). It is a small first step, and it moves the baseline that the bigger change has to beat.

### RN-2. `#[expect]`: let stale lint suppressions report themselves

| | |
|---|---|
| Since | 1.81 (floor 1.100.1: allowed) |
| Win | safer |
| Payoff | 2: "Or tooling that catches a kind of mistake from now on (a lint, a compiler check)." |
| Cost | 2: "Needs judgment at each site" |
| Sites | 294 `allow` attributes reported by `clippy::allow_attributes` (`--features full --all-targets`); `#[expect]` not used yet |
| Hot path | none |
| Lint | `clippy::allow_attributes` |
| TODO | TODO-LANG-2 |

**Today** (`src/analysis/gto/twos.rs:332`):

```rust
#[allow(clippy::too_many_lines)]
fn parse_individual_range(raw: &str) -> Result<Self, PKError> {
```

**With `#[expect]`:**

```rust
#[expect(clippy::too_many_lines)]
fn parse_individual_range(raw: &str) -> Result<Self, PKError> {
```

I converted every `allow` in `src`, `examples`, `tests` and `benches` in the scratch copy and ran clippy. In the `--features full --all-targets` build, **39 locations** reported an unfulfilled expectation. In the `--no-default-features --lib` build, 18 of those reported it too. Examples of the latter: `src/macros.rs:7,15,30`, `src/games/omaha.rs:36`, `src/util/data.rs:47,50,51`, `src/play/phases.rs:25`, `src/arrays/matchups/masked.rs:259`.

Do not convert blindly. A suppression that one feature set or target needs and another does not must stay `allow` (or become `cfg_attr`). Delete the stale ones first, then convert the rest module by module.

### Smaller ready-now cleanups (one TODO)

Payoff 1, cost 1. All sites are in tests, examples, benches or the `pokerbench` error tests, which your CI clippy command (lib only) does not reach. TODO-LANG-3.

| Idiom | Sites |
|---|---|
| `let ... else` (`clippy::manual_let_else`) | 5 in 2 files: `src/analysis/gto/game_tree.rs:1260` onward (tests), `examples/player_stats_review.rs:80` |
| Inline format args (`clippy::uninlined_format_args`) | 14 in 3 files, mostly `src/pokerbench/error.rs:103` onward, `examples/preflop.rs:176` |
| `is_none_or` (`clippy::unnecessary_map_or`) | 2: `examples/bot_selfplay.rs:242,407` |
| `std::hint::black_box` | `benches/preflop_odds.rs:1`: criterion's `black_box` is deprecated and warns on every build of the bench |

## Rust: needs a bump

Nothing worth a bump. 1.101.0 has one item that could matter for speed, `#[optimize]`. It was measured and rejected (M-3, and "Not worth it").

### What the bump costs

Two separate dials.

- **Toolchain only** (`rust-toolchain.toml`): cuts nobody off. On 1.101.0 here: clippy with your CI flags was clean, the `--all-targets` warning list was identical to 1.100.1 (428 lines), and 9,980 lib tests passed with `--features full`.
- **Speed on 1.101.0 with today's code:** seven-card rank 473-482 ns against 442-453 ns on 1.100.1, and `eval.seven.eval` 2532-2610 ns against 2433-2498 ns, about 7% and 4% slower (M-3). With RN-1 applied, rank time is equal on both (226-227 ns) and `eval.seven.eval` is about 4% faster on 1.101.0. I did not find the cause. One Apple M1, under this harness.
- **Floor** (`rust-version`): pkcore is published, so raising it cuts off users below 1.101.0, for no gain found here.
- **Pins to change, if you do move:** `rust-toolchain.toml:2`, `Cargo.toml:5`, `perf/Cargo.toml:5`, the `make doctor` check, `README.md:54`, `.okf/decisions/toolchain.md:18`.
- **Breaks or warns:** none found. `std::vec::from_elem` (now deprecated) is not used. The new `cfg`-on-expression and match-guard rules did not trigger in the builds above. Cargo now fetches with the `git` CLI by default.
- **Not checked:** wasm targets and `--no-default-features` on 1.101.0; dependency floors beyond the fact that the `full` build resolved and compiled.
- **Verdict:** toolchain yes, after RN-1. Floor: not yet.

## Rust: free with the upgrade

None that changes pkcore's run time. 1.101.0 adds a guarantee that `Vec::into_boxed_slice` is in place when `len == capacity`, and Cargo's `profile.trim-paths` (strips local paths from binaries; useful for applications you ship, not for this library). Source: the 1.101.0 section of `RELEASES.md`. No measured speed gain: see M-3.

---

## Decision points

- **Custom allocators (1.100).** `EquityEngine::sample_once` builds a `HashSet` and several `Vec`s per Monte Carlo sample. An arena would be a design change, and `TODO-PAR-2` (a `u64` mask for taken cards) removes most of the need with no allocator at all. Trigger: a profile that still shows allocation dominating after PAR-2.
- **A WASM or size-optimized consumer.** At `opt-level = "z"`, seven-card rank is 1157-1181 ns against 442-453 ns at the default (M-3). The consumer can fix this today with `[profile.release.package.pkcore] opt-level = 3` (484-485 ns). Trigger: you learn a consumer builds with `s` or `z`; then document that line in the README. I did not measure the binary size cost.

## Not worth it

- `#[optimize(speed)]` (1.101): at `opt-level = "z"` it gave 636-646 ns on seven-card rank; the consumer-side profile override gave 484-485 ns with no floor bump. At the default opt-level there is nothing for it to do.
- `select_unpredictable` in the best-of-21 loop of `Seven::hand_rank_value` (1.88): no gain (444.9-449.0 ns against 447.9-450.8 ns, M-2).
- `assert_matches!` (1.96): 88 `assert!(matches!(..))` calls in 20 files by multi-line search, test assertions; better failure messages only. Adopt as you touch them.
- `[lints.cargo] unused_dependencies` (1.100): turned on in the scratch copy, `cargo check --features full --all-targets` reported nothing.
- `algebraic_*` floats (1.98): changes the last bits of results; the solver and equity code has determinism tests and float expectations.
- `array_windows`, `as_chunks` (`src/analysis/gto/solver.rs:236`, `src/rank.rs:198`, `src/arrays/hole_cards/twos.rs:348`): no hot path behind them.
- `let` chains (1.88): already used 33 times; `clippy::collapsible_if` reports nothing left.
- `if let` guards (1.95): the candidate arms opened (`src/pokerbench/action.rs:125`, `src/hand_history.rs:2258`, `src/analysis/nubibus.rs:544`) do not repeat a fall-through arm cleanly.
- `is_multiple_of`, `Cell::update`, `map_or_default`, `trim_suffix` (`src/pokerbench/parse.rs:245`), `is_sorted`: a few sites each, newer spelling only.
- `!` in place of `enum TestData {}` (`src/util/data.rs:47`): it is a namespace for test fixtures, not a "cannot happen" type.
- `isqrt` (1.84): the one hit is in a sample crate under `docs/`.
- `extract_if` (`src/games/leduc.rs:465`): removes one card at a known index.
- `inline(always)` with `target_feature`, funnel shifts, slice `split_once`, `Vec::try_remove`, `String::into_chars` (1.101): no SIMD code, and no site found that needs them.

## Seen on the way

- **The equity engine pays for a winning hand it throws away.** `src/analysis/equity/engine.rs:231` and `:325` call `Eval::from(Seven::..).hand_rank`, which builds and sorts the best five cards. In the harness, that path (`eval.seven.eval`) took 2431-2570 ns against 442-471 ns for `eval.seven.hand_rank_value` (M-1). `docs/perf/PROFILING.md` (Phase 2, item 1) already describes this, and the calls are still there. This is a far larger gain than anything a language version offers. I did not try the change.

## TODO checklist

- [ ] **TODO-LANG-1** Use `binary_search_by_key` in `Five::find_in_products` (`src/arrays/five.rs:137`), drop its `comparison_chain` allow, add a test for the blank-hand result, update `CHANGELOG.md` and the version (RN-1)
- [ ] **TODO-LANG-2** Remove stale lint suppressions, then move `allow` to `expect` where every feature set agrees (RN-2)
- [ ] **TODO-LANG-3** Apply the four small cleanups (ready-now table)
- [ ] **TODO-LANG-4** Set `RUSTUP_TOOLCHAIN` in CI so `beta` and `stable` really run (P-1)

### Superseded

None.

## Verification

- **TODO-LANG-1:** `cargo test --features full --lib -- arrays:: analysis::`; `make lint`; then `make perf-build` and `perf/target/release/perf run eval.seven.hand_rank_value --stdout` before and after. Checksums must stay `25628021` (seven) and `512044479` (five).
- **TODO-LANG-2:** `cargo clippy --features full --all-targets` and `cargo clippy --no-default-features --lib`, with no `unfulfilled_lint_expectations`. To keep it that way, set `allow_attributes = "warn"` under `[lints.clippy]` once the conversion is done.
- **TODO-LANG-3:** `cargo clippy --features full --all-targets -- -W clippy::manual_let_else -W clippy::uninlined_format_args -W clippy::unnecessary_map_or`
- **TODO-LANG-4:** in the next CI log, the `Rust beta` job's `Locking ... compatible versions` line names the beta version, and the override note is gone.

## Measurements

Setup: Apple M1 (4P + 4E), macOS 27.2.1, rustc 1.100.1 (20ddd0171) and 1.101.0 (4fe83d837), scratch copy of commit 2e7c0ae0. Harness: the repo's own `perf/` runner (30 trials per run), pure-kernel build, 1,024 fixed hands per workload. Builds alternate within each pass. Figures in the text are the range of the per-run `min` across passes, in ns per operation. Other jobs loaded the machine during part of M-1a (load average about 30 to 45), which shows in its medians; `min` is the figure to read.

### M-1a. Std search as recommended (for RN-1)

- **Harness:** `eval.five.hand_rank_value`, `eval.seven.hand_rank_value`, `eval.seven.eval`
- **Command:** `perf/target/release/perf run <workload> --stdout`, 5 passes per build
- **Result:** seven rank 442.4-470.6 → 222.3-234.1; seven eval 2431-2570 → 2266-2417; five 8.17-8.60 → 7.95-8.39 (inside the spread)
- **Same answers:** checksums identical; `cargo test --features full --lib -- arrays:: analysis::` passed (3023 passed, 57 ignored); patched `find_in_products` equals the old loop on all 2,598,960 five-card hands, in release and debug. Keys 0, 1, 47: old loop panics, new returns 0. Keys 48, 49, the largest product, largest + 1 and `u32::MAX`: the std search agrees with the old loop.

```diff
--- a/src/arrays/five.rs
+++ b/src/arrays/five.rs
@@ -142,23 +142,9 @@
         // `PRODUCTS` table here.
         let key = self.multiply_primes();
 
-        let mut low = 0;
-        let mut high = 4887;
-        let mut mid;
-
-        while low <= high {
-            mid = usize::midpoint(high, low); // divide by two
-
-            let product = crate::lookups::products::PRODUCTS[mid] as usize;
-            if key < product {
-                high = mid - 1;
-            } else if key > product {
-                low = mid + 1;
-            } else {
-                return mid;
-            }
-        }
-        0
+        crate::lookups::products::PRODUCTS
+            .binary_search_by_key(&key, |&product| product as usize)
+            .unwrap_or(0)
     }
 
     #[must_use]
```

```text
base pass=1 eval.five.hand_rank_value min=8.17 median=8.31 mad=0.09 sum=512044479 1.100.1
base pass=1 eval.seven.hand_rank_value min=442.43 median=445.00 mad=2.15 sum=25628021 1.100.1
base pass=1 eval.seven.eval min=2430.63 median=2441.62 mad=3.35 sum=25628021 1.100.1
key pass=1 eval.five.hand_rank_value min=7.95 median=8.09 mad=0.02 sum=512044479 1.100.1
key pass=1 eval.seven.hand_rank_value min=222.25 median=222.82 mad=0.50 sum=25628021 1.100.1
key pass=1 eval.seven.eval min=2266.10 median=2279.31 mad=5.99 sum=25628021 1.100.1
base pass=2 eval.five.hand_rank_value min=8.58 median=8.88 mad=0.28 sum=512044479 1.100.1
base pass=2 eval.seven.hand_rank_value min=457.32 median=504.26 mad=38.48 sum=25628021 1.100.1
base pass=2 eval.seven.eval min=2545.86 median=3094.07 mad=383.53 sum=25628021 1.100.1
key pass=2 eval.five.hand_rank_value min=8.39 median=8.72 mad=0.29 sum=512044479 1.100.1
key pass=2 eval.seven.hand_rank_value min=227.43 median=242.13 mad=6.43 sum=25628021 1.100.1
key pass=2 eval.seven.eval min=2380.56 median=2516.91 mad=97.15 sum=25628021 1.100.1
base pass=3 eval.five.hand_rank_value min=8.60 median=8.69 mad=0.09 sum=512044479 1.100.1
base pass=3 eval.seven.hand_rank_value min=470.55 median=498.68 mad=12.97 sum=25628021 1.100.1
base pass=3 eval.seven.eval min=2564.20 median=2817.71 mad=175.10 sum=25628021 1.100.1
key pass=3 eval.five.hand_rank_value min=8.33 median=8.41 mad=0.06 sum=512044479 1.100.1
key pass=3 eval.seven.hand_rank_value min=234.07 median=235.00 mad=0.76 sum=25628021 1.100.1
key pass=3 eval.seven.eval min=2398.18 median=2535.64 mad=125.53 sum=25628021 1.100.1
base pass=4 eval.five.hand_rank_value min=8.60 median=8.64 mad=0.03 sum=512044479 1.100.1
base pass=4 eval.seven.hand_rank_value min=468.52 median=511.15 mad=23.88 sum=25628021 1.100.1
base pass=4 eval.seven.eval min=2568.61 median=2850.83 mad=223.88 sum=25628021 1.100.1
key pass=4 eval.five.hand_rank_value min=8.38 median=8.41 mad=0.01 sum=512044479 1.100.1
key pass=4 eval.seven.hand_rank_value min=233.91 median=234.75 mad=0.65 sum=25628021 1.100.1
key pass=4 eval.seven.eval min=2416.91 median=2799.60 mad=356.74 sum=25628021 1.100.1
base pass=5 eval.five.hand_rank_value min=8.60 median=8.65 mad=0.04 sum=512044479 1.100.1
base pass=5 eval.seven.hand_rank_value min=468.97 median=530.08 mad=55.29 sum=25628021 1.100.1
base pass=5 eval.seven.eval min=2569.67 median=2860.78 mad=182.51 sum=25628021 1.100.1
key pass=5 eval.five.hand_rank_value min=8.33 median=8.47 mad=0.10 sum=512044479 1.100.1
key pass=5 eval.seven.hand_rank_value min=233.86 median=234.90 mad=0.76 sum=25628021 1.100.1
key pass=5 eval.seven.eval min=2393.32 median=2414.30 mad=17.94 sum=25628021 1.100.1
```

### M-1b. Two other forms of the same search (for RN-1)

- **Result:** seven rank: `binary_search(&(key as u32))` 226.2-235.8, hand-written `select_unpredictable` loop 226.6-235.4, against 447.9-450.8 today. Seven eval: 2308-2391 and 2208-2227 against 2472-2553.
- **Same answers:** both agree with the old loop on all five-card hands.

```diff
--- a/src/arrays/five.rs
+++ b/src/arrays/five.rs
@@ -142,23 +142,17 @@
         // `PRODUCTS` table here.
         let key = self.multiply_primes();
 
-        let mut low = 0;
-        let mut high = 4887;
-        let mut mid;
-
-        while low <= high {
-            mid = usize::midpoint(high, low); // divide by two
-
-            let product = crate::lookups::products::PRODUCTS[mid] as usize;
-            if key < product {
-                high = mid - 1;
-            } else if key > product {
-                low = mid + 1;
-            } else {
-                return mid;
-            }
+        // Fixed-shape search: no data-dependent branch.
+        let table = &crate::lookups::products::PRODUCTS;
+        let mut base = 0;
+        let mut size = table.len();
+        while size > 1 {
+            let half = size / 2;
+            let mid = base + half;
+            base = std::hint::select_unpredictable(table[mid] as usize > key, base, mid);
+            size -= half;
         }
-        0
+        if table[base] as usize == key { base } else { 0 }
     }
 
     #[must_use]
```

```text
base pass=1 eval.seven.hand_rank_value min=450.03 median=455.72 mad=2.21 sum=25628021 1.100.1
base pass=1 eval.seven.eval min=2472.05 median=2491.43 mad=5.37 sum=25628021 1.100.1
std pass=1 eval.seven.hand_rank_value min=227.64 median=229.01 mad=1.20 sum=25628021 1.100.1
std pass=1 eval.seven.eval min=2308.41 median=2339.55 mad=12.72 sum=25628021 1.100.1
sel pass=1 eval.seven.hand_rank_value min=227.30 median=229.03 mad=1.66 sum=25628021 1.100.1
sel pass=1 eval.seven.eval min=2208.35 median=2233.55 mad=13.56 sum=25628021 1.100.1
base pass=2 eval.seven.hand_rank_value min=450.12 median=455.05 mad=3.73 sum=25628021 1.100.1
base pass=2 eval.seven.eval min=2490.19 median=2503.70 mad=5.74 sum=25628021 1.100.1
std pass=2 eval.seven.hand_rank_value min=226.74 median=228.54 mad=1.65 sum=25628021 1.100.1
std pass=2 eval.seven.eval min=2320.19 median=2340.26 mad=6.79 sum=25628021 1.100.1
sel pass=2 eval.seven.hand_rank_value min=226.62 median=229.69 mad=2.49 sum=25628021 1.100.1
sel pass=2 eval.seven.eval min=2211.15 median=2233.23 mad=9.82 sum=25628021 1.100.1
base pass=3 eval.seven.hand_rank_value min=448.36 median=450.60 mad=1.70 sum=25628021 1.100.1
base pass=3 eval.seven.eval min=2478.88 median=2499.35 mad=7.61 sum=25628021 1.100.1
std pass=3 eval.seven.hand_rank_value min=226.18 median=226.87 mad=0.63 sum=25628021 1.100.1
std pass=3 eval.seven.eval min=2338.24 median=2358.09 mad=9.43 sum=25628021 1.100.1
sel pass=3 eval.seven.hand_rank_value min=226.72 median=227.54 mad=0.75 sum=25628021 1.100.1
sel pass=3 eval.seven.eval min=2212.52 median=2226.56 mad=4.52 sum=25628021 1.100.1
base pass=4 eval.seven.hand_rank_value min=447.89 median=452.47 mad=3.12 sum=25628021 1.100.1
base pass=4 eval.seven.eval min=2471.63 median=2494.88 mad=8.60 sum=25628021 1.100.1
std pass=4 eval.seven.hand_rank_value min=226.24 median=227.71 mad=1.43 sum=25628021 1.100.1
std pass=4 eval.seven.eval min=2310.35 median=2328.46 mad=9.97 sum=25628021 1.100.1
sel pass=4 eval.seven.hand_rank_value min=227.68 median=230.61 mad=2.79 sum=25628021 1.100.1
sel pass=4 eval.seven.eval min=2215.67 median=2229.07 mad=6.36 sum=25628021 1.100.1
base pass=5 eval.seven.hand_rank_value min=450.82 median=455.96 mad=4.43 sum=25628021 1.100.1
base pass=5 eval.seven.eval min=2553.25 median=2595.62 mad=34.14 sum=25628021 1.100.1
std pass=5 eval.seven.hand_rank_value min=235.78 median=237.00 mad=1.04 sum=25628021 1.100.1
std pass=5 eval.seven.eval min=2390.55 median=2407.23 mad=13.07 sum=25628021 1.100.1
sel pass=5 eval.seven.hand_rank_value min=235.40 median=240.61 mad=2.86 sum=25628021 1.100.1
sel pass=5 eval.seven.eval min=2227.45 median=2249.97 mad=9.69 sum=25628021 1.100.1
```

### M-2. `select_unpredictable` in the best-of-21 loop (rejected)

- **Result:** seven rank 447.9-450.8 → 444.9-449.0: no gain. (`base` rows are in M-1b.)

```diff
--- a/src/arrays/seven.rs
+++ b/src/arrays/seven.rs
@@ -191,9 +191,8 @@
         for perm in Seven::FIVE_CARD_PERMUTATIONS {
             let hand = self.five_from_permutation(perm);
             let hrv = hand.hand_rank_value();
-            if (best_hrv == 0) || hrv != 0 && hrv < best_hrv {
-                best_hrv = hrv;
-            }
+            let better = (best_hrv == 0) | ((hrv != 0) & (hrv < best_hrv));
+            best_hrv = std::hint::select_unpredictable(better, hrv, best_hrv);
         }
         best_hrv
     }
```

```text
seven_sel pass=1 eval.seven.hand_rank_value min=445.91 median=450.17 mad=1.54 sum=25628021 1.100.1
seven_sel pass=1 eval.seven.eval min=2505.22 median=2525.18 mad=4.97 sum=25628021 1.100.1
seven_sel pass=2 eval.seven.hand_rank_value min=446.95 median=451.44 mad=3.56 sum=25628021 1.100.1
seven_sel pass=2 eval.seven.eval min=2491.05 median=2507.70 mad=8.72 sum=25628021 1.100.1
seven_sel pass=3 eval.seven.hand_rank_value min=448.98 median=450.37 mad=1.03 sum=25628021 1.100.1
seven_sel pass=3 eval.seven.eval min=2490.85 median=2515.41 mad=8.52 sum=25628021 1.100.1
seven_sel pass=4 eval.seven.hand_rank_value min=447.64 median=448.48 mad=0.60 sum=25628021 1.100.1
seven_sel pass=4 eval.seven.eval min=2484.95 median=2505.20 mad=7.26 sum=25628021 1.100.1
seven_sel pass=5 eval.seven.hand_rank_value min=444.93 median=451.39 mad=5.20 sum=25628021 1.100.1
seven_sel pass=5 eval.seven.eval min=2488.78 median=2507.89 mad=3.59 sum=25628021 1.100.1
```

### M-3. `#[optimize(speed)]`, and 1.101.0 against 1.100.1

- **Builds:** `base` 1.100.1 and `o3_1101` 1.101.0 at the default opt-level; `oz_1100`, `oz_1101` with `CARGO_PROFILE_RELEASE_OPT_LEVEL=z`; `oz_attr` the same on 1.101.0 plus `#[optimize(speed)]` on ten functions (`find_in_products`, `multiply_primes`, `not_unique`, `or_bits`, `or_rank_bits`, `and_bits`, `is_flush`, `unique_rank` and `Five::hand_rank_value` in `five.rs`, `Seven::hand_rank_value` in `seven.rs`); `oz_pkg3` 1.100.1 at `z` with `[profile.release.package.pkcore] opt-level = 3`; `std`, `std_1101` the M-1b std patch on each toolchain.
- **Command:** `cargo +<version> build --release` in `perf/`, one target directory per build, then the same `perf run` loop
- **Same answers:** checksums identical in every row

```text
base pass=1 eval.five.hand_rank_value min=8.17 median=8.42 mad=0.10 sum=512044479 1.100.1
base pass=1 eval.seven.hand_rank_value min=442.34 median=447.53 mad=2.05 sum=25628021 1.100.1
base pass=1 eval.seven.eval min=2443.61 median=2454.45 mad=3.89 sum=25628021 1.100.1
o3_1101 pass=1 eval.five.hand_rank_value min=9.93 median=11.09 mad=0.98 sum=512044479 1.101.0
o3_1101 pass=1 eval.seven.hand_rank_value min=473.40 median=476.12 mad=2.29 sum=25628021 1.101.0
o3_1101 pass=1 eval.seven.eval min=2568.12 median=2577.84 mad=3.82 sum=25628021 1.101.0
oz_1100 pass=1 eval.five.hand_rank_value min=54.83 median=55.14 mad=0.26 sum=512044479 1.100.1
oz_1100 pass=1 eval.seven.hand_rank_value min=1158.29 median=1164.35 mad=2.86 sum=25628021 1.100.1
oz_1100 pass=1 eval.seven.eval min=5028.98 median=5042.50 mad=5.90 sum=25628021 1.100.1
oz_1101 pass=1 eval.five.hand_rank_value min=55.38 median=56.09 mad=0.67 sum=512044479 1.101.0
oz_1101 pass=1 eval.seven.hand_rank_value min=1162.25 median=1167.45 mad=4.09 sum=25628021 1.101.0
oz_1101 pass=1 eval.seven.eval min=5080.45 median=5100.49 mad=8.31 sum=25628021 1.101.0
oz_attr pass=1 eval.five.hand_rank_value min=25.53 median=26.29 mad=0.51 sum=512044479 1.101.0
oz_attr pass=1 eval.seven.hand_rank_value min=636.41 median=638.01 mad=1.43 sum=25628021 1.101.0
oz_attr pass=1 eval.seven.eval min=4499.11 median=4520.98 mad=13.96 sum=25628021 1.101.0
base pass=2 eval.five.hand_rank_value min=8.21 median=8.36 mad=0.04 sum=512044479 1.100.1
base pass=2 eval.seven.hand_rank_value min=443.25 median=445.51 mad=1.65 sum=25628021 1.100.1
base pass=2 eval.seven.eval min=2433.25 median=2444.26 mad=3.21 sum=25628021 1.100.1
o3_1101 pass=2 eval.five.hand_rank_value min=8.51 median=8.70 mad=0.06 sum=512044479 1.101.0
o3_1101 pass=2 eval.seven.hand_rank_value min=473.52 median=476.86 mad=2.78 sum=25628021 1.101.0
o3_1101 pass=2 eval.seven.eval min=2531.97 median=2546.39 mad=4.64 sum=25628021 1.101.0
oz_1100 pass=2 eval.five.hand_rank_value min=54.72 median=55.31 mad=0.33 sum=512044479 1.100.1
oz_1100 pass=2 eval.seven.hand_rank_value min=1157.00 median=1164.92 mad=3.88 sum=25628021 1.100.1
oz_1100 pass=2 eval.seven.eval min=5021.60 median=5048.00 mad=7.11 sum=25628021 1.100.1
oz_1101 pass=2 eval.five.hand_rank_value min=55.37 median=55.67 mad=0.19 sum=512044479 1.101.0
oz_1101 pass=2 eval.seven.hand_rank_value min=1162.83 median=1169.25 mad=3.09 sum=25628021 1.101.0
oz_1101 pass=2 eval.seven.eval min=4991.21 median=5008.90 mad=6.40 sum=25628021 1.101.0
oz_attr pass=2 eval.five.hand_rank_value min=25.08 median=25.52 mad=0.22 sum=512044479 1.101.0
oz_attr pass=2 eval.seven.hand_rank_value min=635.96 median=637.38 mad=0.96 sum=25628021 1.101.0
oz_attr pass=2 eval.seven.eval min=4487.21 median=4519.07 mad=9.12 sum=25628021 1.101.0
base pass=3 eval.five.hand_rank_value min=8.22 median=8.36 mad=0.08 sum=512044479 1.100.1
base pass=3 eval.seven.hand_rank_value min=442.75 median=445.62 mad=1.71 sum=25628021 1.100.1
base pass=3 eval.seven.eval min=2454.65 median=2468.18 mad=3.80 sum=25628021 1.100.1
o3_1101 pass=3 eval.five.hand_rank_value min=8.70 median=8.93 mad=0.17 sum=512044479 1.101.0
o3_1101 pass=3 eval.seven.hand_rank_value min=473.95 median=477.69 mad=2.56 sum=25628021 1.101.0
o3_1101 pass=3 eval.seven.eval min=2536.20 median=2550.62 mad=8.86 sum=25628021 1.101.0
oz_1100 pass=3 eval.five.hand_rank_value min=54.77 median=55.12 mad=0.24 sum=512044479 1.100.1
oz_1100 pass=3 eval.seven.hand_rank_value min=1157.54 median=1165.67 mad=4.59 sum=25628021 1.100.1
oz_1100 pass=3 eval.seven.eval min=5030.30 median=5139.63 mad=79.88 sum=25628021 1.100.1
oz_1101 pass=3 eval.five.hand_rank_value min=56.07 median=58.26 mad=0.47 sum=512044479 1.101.0
oz_1101 pass=3 eval.seven.hand_rank_value min=1180.87 median=1198.44 mad=15.32 sum=25628021 1.101.0
oz_1101 pass=3 eval.seven.eval min=5097.52 median=5206.46 mad=86.86 sum=25628021 1.101.0
oz_attr pass=3 eval.five.hand_rank_value min=25.65 median=26.03 mad=0.32 sum=512044479 1.101.0
oz_attr pass=3 eval.seven.hand_rank_value min=646.31 median=670.52 mad=4.27 sum=25628021 1.101.0
oz_attr pass=3 eval.seven.eval min=4563.54 median=4590.00 mad=16.82 sum=25628021 1.101.0

# second session: toolchain comparison with and without the std search
base pass=1 eval.seven.hand_rank_value min=451.29 median=453.88 mad=2.17 sum=25628021 1.100.1
base pass=1 eval.seven.eval min=2497.14 median=2529.43 mad=18.61 sum=25628021 1.100.1
o3_1101 pass=1 eval.seven.hand_rank_value min=481.12 median=498.06 mad=12.82 sum=25628021 1.101.0
o3_1101 pass=1 eval.seven.eval min=2610.40 median=2632.07 mad=10.18 sum=25628021 1.101.0
std pass=1 eval.seven.hand_rank_value min=226.11 median=227.00 mad=0.82 sum=25628021 1.100.1
std pass=1 eval.seven.eval min=2309.90 median=2342.28 mad=21.66 sum=25628021 1.100.1
std_1101 pass=1 eval.seven.hand_rank_value min=226.35 median=227.17 mad=0.69 sum=25628021 1.101.0
std_1101 pass=1 eval.seven.eval min=2218.65 median=2248.64 mad=13.89 sum=25628021 1.101.0
base pass=2 eval.seven.hand_rank_value min=453.28 median=488.03 mad=16.32 sum=25628021 1.100.1
base pass=2 eval.seven.eval min=2485.01 median=2503.88 mad=6.28 sum=25628021 1.100.1
o3_1101 pass=2 eval.seven.hand_rank_value min=481.21 median=486.29 mad=4.70 sum=25628021 1.101.0
o3_1101 pass=2 eval.seven.eval min=2587.49 median=2597.99 mad=8.51 sum=25628021 1.101.0
std pass=2 eval.seven.hand_rank_value min=226.84 median=228.69 mad=1.68 sum=25628021 1.100.1
std pass=2 eval.seven.eval min=2310.03 median=2345.97 mad=19.35 sum=25628021 1.100.1
std_1101 pass=2 eval.seven.hand_rank_value min=226.55 median=228.71 mad=1.91 sum=25628021 1.101.0
std_1101 pass=2 eval.seven.eval min=2231.63 median=2268.04 mad=14.54 sum=25628021 1.101.0
base pass=3 eval.seven.hand_rank_value min=449.40 median=457.00 mad=5.67 sum=25628021 1.100.1
base pass=3 eval.seven.eval min=2483.84 median=2517.55 mad=15.34 sum=25628021 1.100.1
o3_1101 pass=3 eval.seven.hand_rank_value min=481.20 median=482.47 mad=1.11 sum=25628021 1.101.0
o3_1101 pass=3 eval.seven.eval min=2585.31 median=2654.63 mad=43.79 sum=25628021 1.101.0
std pass=3 eval.seven.hand_rank_value min=226.70 median=234.44 mad=1.61 sum=25628021 1.100.1
std pass=3 eval.seven.eval min=2336.17 median=2369.58 mad=16.44 sum=25628021 1.100.1
std_1101 pass=3 eval.seven.hand_rank_value min=226.91 median=228.38 mad=1.43 sum=25628021 1.101.0
std_1101 pass=3 eval.seven.eval min=2228.10 median=2248.42 mad=6.75 sum=25628021 1.101.0
base pass=4 eval.seven.hand_rank_value min=449.42 median=454.22 mad=3.50 sum=25628021 1.100.1
base pass=4 eval.seven.eval min=2498.18 median=2530.44 mad=16.61 sum=25628021 1.100.1
o3_1101 pass=4 eval.seven.hand_rank_value min=481.60 median=483.74 mad=1.81 sum=25628021 1.101.0
o3_1101 pass=4 eval.seven.eval min=2595.74 median=2626.95 mad=11.62 sum=25628021 1.101.0
std pass=4 eval.seven.hand_rank_value min=226.58 median=230.18 mad=2.68 sum=25628021 1.100.1
std pass=4 eval.seven.eval min=2296.98 median=2337.19 mad=18.51 sum=25628021 1.100.1
std_1101 pass=4 eval.seven.hand_rank_value min=226.75 median=229.85 mad=2.51 sum=25628021 1.101.0
std_1101 pass=4 eval.seven.eval min=2226.83 median=2254.81 mad=17.20 sum=25628021 1.101.0

# consumer-side profile override
oz_pkg3 pass=1 eval.five.hand_rank_value min=11.48 median=12.60 mad=0.16 sum=512044479 1.100.1
oz_pkg3 pass=1 eval.seven.hand_rank_value min=484.77 median=488.17 mad=2.92 sum=25628021 1.100.1
oz_pkg3 pass=1 eval.seven.eval min=2565.87 median=2610.38 mad=31.23 sum=25628021 1.100.1
oz_pkg3 pass=2 eval.five.hand_rank_value min=11.64 median=12.29 mad=0.35 sum=512044479 1.100.1
oz_pkg3 pass=2 eval.seven.hand_rank_value min=484.23 median=487.07 mad=2.25 sum=25628021 1.100.1
oz_pkg3 pass=2 eval.seven.eval min=2559.49 median=2585.01 mad=8.98 sum=25628021 1.100.1
```

## Coverage

- **Rust:** 360 source files; 7 manifests. Pins read across the repo. Release notes read for 1.101.0, plus the language and library entries of 1.94 to 1.100.
- **Python:** 3 script files with no version pin; not analysed beyond noting that no floor is declared.
- **Not done:** wasm targets; `cargo doc`; the examples' run time; the equity, self-play and solver workloads were not timed (only the three evaluator workloads).

## Notes (human)
