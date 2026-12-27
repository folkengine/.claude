# Language Version Analysis: pkcore

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | 2e7c0ae0 |
| Scope | whole repo |
| Mode | normal; three speed measurements in a throwaway copy (M-1 to M-3) |
| Lookups | live: `static.rust-lang.org/dist/channel-rust-stable.toml`, `endoflife.date/api/python.json`; cache: rust-lang `RELEASES.md` |
| Δ since last run | first run |

## TL;DR

pkcore is on Rust 1.100.1 (floor and pinned toolchain, edition 2024). The latest stable is 1.101.0, released 2026-12-24, one release ahead, and nothing in it is worth raising the floor for: the perf harness showed no gain from the new compiler (M-3). The best speed move is available today: searching `PRODUCTS` with std's `binary_search` took seven-card evaluation from 473.60 to 217.72 ns and exact flop equity from 4799375.00 to 4425000.00 ns (RN-1; Apple M1, fastest of five passes on a heavily loaded machine). Second, CI does not test what it says it tests: the `stable`, `beta` and `Doc` jobs all compile with 1.100.1, because `rust-toolchain.toml` overrides them. The rest is cleanup: `assert_matches!` and `#[expect]`.

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Rust | 1.100.1 (`Cargo.toml:5`) | 1.100.1 | 1.101.0 (released 2026-12-24) | 1 release | n/a | yes |
| Python (helper scripts) | none declared | unknown | 3.15.3 (released 2026-12-08) | unknown | unknown | no pin |

Rust edition 2024, the newest edition. Sources: the Rust channel file and endoflife.date, above.

### Pins

| Where | Says | Role |
|---|---|---|
| `rust-toolchain.toml:2` | `1.100.1` | toolchain |
| `Cargo.toml:5`, `perf/Cargo.toml:5` | `1.100.1` | floor |
| `Cargo.toml:6` | `2024` | edition |
| `Makefile:392` | `rust 1.100.1` | `make doctor` check |
| `README.md:54`, `.okf/decisions/toolchain.md:18` | `1.100.1` | docs |
| `.github/workflows/basic.yaml:26` | `[beta, stable, pinned]` | CI matrix |
| `.github/workflows/basic.yaml:103`, `ci.yml:31,48,64,87,120` | `stable` | CI |
| `docs/files/mentalpoker/*/Cargo.toml:4` (4 files) | edition `2021` | sample crates |

### Pin findings

**P-1. CI's `stable` and `beta` runs use 1.100.1.** · **Win** safer · **TODO-LANG-2**

The action runs `rustup default <channel>`, but `rust-toolchain.toml` ranks above the default, so the later `cargo` commands use the pin. The log of the Basic Checks run for "backlog: 0.27.0 released" on `main` (2026-12-27) says so in the `Rust stable`, `Rust beta` and `Doc` jobs:

```text
note that the toolchain '1.100.1-x86_64-unknown-linux-gnu' is currently in use (overridden by '/home/runner/work/pkcore/pkcore/rust-toolchain.toml')
```

The `rustc 1.101.0` and `rustc 1.102.0-beta.3` lines in those logs come from an explicit `rustc +<channel> --version` inside the action, not from the build. `RUSTUP_TOOLCHAIN` appears nowhere in the log. The `ci.yml` jobs use the same action SHA with `stable`, so the same rule applies to them (their log was not read). The comments at `basic.yaml:22-25` and `ci.yml:13-18`, and `.okf/decisions/toolchain.md:18`, say stable and beta are tested. The floor itself is tested.

Fix for the `test` matrix: give the toolchain step an `id` (for example `tc`) and set the variable on the test step, which outranks the file.

```yaml
      - run: cargo test --all --features full
        env:
          RUSTUP_TOOLCHAIN: ${{steps.tc.outputs.version}}
```

The composite action already outputs `version`, and it resolves `pinned` to the real channel. The `dtolnay` steps need `RUSTUP_TOOLCHAIN: stable` if they are meant to run stable; otherwise change their label to the pin. Expect new warnings to fail under `-Dwarnings` the first time: the full test suite has not been run on 1.101.0 (only the library and the perf harness were built with it, for M-3).

---

## Rust: ready now

### RN-1. `slice::binary_search` for the `PRODUCTS` lookup

**Since** 1.0 as an API; the gain comes from the current std implementation · **Win** speed, safer · **Payoff** 3 · **Cost** 2 · **Sites** 1 · **Lint** none · **TODO-LANG-1**

**Speed** measured (M-1): seven-card `hand_rank_value` 473.60 → 217.72 ns, five-card 8.45 → 8.04 ns, exact heads-up flop equity 4799375.00 → 4425000.00 ns · **Hot path** every non-flush hand with a repeated rank goes through it, inside the 21-hand loop of `Seven` (`docs/audits/PARALLELISM_AUDIT.md`, F1)

**Today** (`src/arrays/five.rs:173-176`, which calls the hand-written loop at `:137-162`):

```rust
    #[must_use]
    pub fn not_unique(&self) -> u16 {
        crate::lookups::values::VALUES[self.find_in_products()]
    }
```

**With std's search** (the code that was timed; add it inside `impl Five`):

```rust
    /// Where this hand's prime product sits in `PRODUCTS`, or `None` when it is not there.
    fn product_index(&self) -> Option<usize> {
        // The product of five `u32` rank primes, so it came from a `u32`.
        #[allow(clippy::cast_possible_truncation)]
        let key = self.multiply_primes() as u32;
        crate::lookups::products::PRODUCTS.binary_search(&key).ok()
    }

    #[must_use]
    pub fn not_unique(&self) -> u16 {
        self.product_index()
            .map_or(NO_HAND_RANK_VALUE, |index| crate::lookups::values::VALUES[index])
    }
```

The likely reason for the gain is that std's search picks each half without a hard-to-predict branch; that mechanism was not checked in the generated code. This is a cheap first step before the perfect hash in `TODO-PAR-1`, not a replacement for it.

**One behavior change, in the public `not_unique`.** `hand_rank_value` gave the same answer on all 2,598,960 five-card hands and 2,000,000 seven-card samples. `not_unique` differs on 1317888 hands, all the same way: for a hand with five different ranks (not in `PRODUCTS`) it returns 166 today, which is `VALUES[0]`, a real-looking rank; the new form returns `NO_HAND_RANK_VALUE` (0). It also returns 0 instead of panicking on blank cards. It needs a test, a doc test, a version bump and a CHANGELOG line.

**Leave `find_in_products` as it is.** It is public and returns `usize`, and 0 is a real index, so routing it through `unwrap_or(0)` would turn its panic on blank cards into a quiet index. Changing it to `Option<usize>` is a breaking change; deprecating it is the gentle route.

### RN-2. `hint::select_unpredictable` in the best-of-21 loop

**Since** 1.88 · **Win** speed · **Payoff** 2 (the benchmarked gain is small and does not reach equity) · **Cost** 1 · **Sites** 1 timed, more untimed · **Lint** none · **TODO-LANG-3**

**Speed** measured (M-2): seven-card `hand_rank_value` 473.60 → 440.98 ns; exact flop equity 4799375.00 → 4802084.00 ns, no gain · **Hot path** `Seven::hand_rank_value`

**Today** (`src/arrays/seven.rs:194-196`):

```rust
            if (best_hrv == 0) || hrv != 0 && hrv < best_hrv {
                best_hrv = hrv;
            }
```

**With the hint:**

```rust
            let better = (best_hrv == 0) || hrv != 0 && hrv < best_hrv;
            best_hrv = core::hint::select_unpredictable(better, hrv, best_hrv);
```

Same answers on every input tried. It was timed without RN-1; whether the two gains add up was not measured, so time it again after RN-1 and drop it if the gain is gone. The same shape is at `src/arrays/six.rs:136` (not timed). The sites at `seven.rs:170,211` and `six.rs:115,153` also assign the hand, and do not qualify as written.

### RN-3. `assert_matches!`

**Since** 1.96 · **Win** less-code, safer tests (a failure prints the value) · **Payoff** 2 · **Cost** 1 · **Sites** 88 `assert!(matches!` in 20 files by multi-line search, 85 of them in 18 files under `src/`, some in doc comments; none use the new form · **Lint** none · **TODO-LANG-4**

**Today** (`src/analysis/gto/oracle.rs:659`):

```rust
        assert!(matches!(solver.export_profile(), Err(SolverError::Profile(_))));
```

**With `assert_matches!`** (it is not in the prelude: add `use std::assert_matches;`, checked with rustc 1.100.1):

```rust
        assert_matches!(solver.export_profile(), Err(SolverError::Profile(_)));
```

The matched value must be `Debug`; the compiler will name any that is not. Most are in `src/casino/table.rs` (13), `src/bot/profile.rs` (13) and `src/analysis/gto/solver.rs` (10).

### RN-4. `#[expect(lint)]` instead of `#[allow(lint)]`

**Since** 1.81 · **Win** safer (a suppression that no longer fires becomes a warning) · **Payoff** 2 · **Cost** 2 · **Sites** 111 `allow(clippy::…)` lines in 59 files under `src/`, not each opened; no `expect` yet · **Lint** `clippy::allow_attributes` · **TODO-LANG-5**

Start with the `clippy::` allows in shipping code, for example `#[allow(clippy::cast_precision_loss)]` at `src/analysis/gto/solver.rs:1505`. Change one module at a time and delete whatever turns out to be stale. Do not touch the `#[allow(non_snake_case)]` pairing on test modules (157 outer attributes across `src`, tests, examples, benches and perf): `CLAUDE.md` asks for it. Feature-gated code can fire under one feature set and not another, so check both `--features full` and `--no-default-features`.

## Rust: needs a bump

Nothing worth a bump. The only thing above the floor is 1.101.0, and its new items have no good site here (see "Not worth it").

### What the bump costs

- **Bump to:** not recommended for this audit's reasons. If you keep the habit of tracking stable, it is 1.101.0.
- **Pins to change:** `rust-toolchain.toml:2`, `Cargo.toml:5`, `perf/Cargo.toml:5`, `Makefile:392-393`, `README.md:54`, `.okf/decisions/toolchain.md:18`. `CLAUDE.md` asks for the first four to agree.
- **Who is cut off:** pkcore is a library (CI compares it with the crates.io release), so users below 1.101.0.
- **Breaks or warns on the way:** nothing found by search: no `std::vec::from_elem`, no `OUT_DIR` reads in Rust sources. The library and perf harness build on 1.101.0 with the `equity` and `sim` features; the full suite, clippy and docs were not run on it.
- **Dependencies:** not checked beyond that build.
- **Verdict:** not yet. Fix P-1 first, so CI can tell you whether 1.101.0 is clean.

## Rust: free with the upgrade

None that this code would notice. 1.101.0 lists a guaranteed in-place `Vec::into_boxed_slice` and inline attributes now applying to `async fn` poll; neither is a hot path here. Measured: no gain on three workloads (M-3).

---

## Decision points

- **Replace the `PRODUCTS` search altogether** (perfect hash, or a seven-card table evaluator). Already tracked as `TODO-PAR-1` and the decision point in `docs/audits/PARALLELISM_AUDIT.md`. Trigger: seven-card evaluation still dominates the profile after RN-1.
- **Custom allocators** (stable since 1.100). Trigger: a profile showing allocation dominates the Monte Carlo path. The bitmask deck already proposed in the parallelism audit removes the `HashSet` without one.

## Not worth it

- `algebraic_add` and friends (1.98): they change the last bits of float results in solver code whose tests compare numbers.
- `#[optimize]`, `funnel_shl`/`shr`, `<[T]>::split_once`, `Vec::try_remove`, `String::into_chars`, `Debug*::field_with` (1.101): no hot or repeated site found; all would need the bump.
- `#[inline(always)]` with `#[target_feature]` (1.101): no `std::arch` or `target_feature` code.
- `LocalKey::update` (1.99) at `src/lib.rs:490,501`: those use `try_with` inside a test allocator, and `update` would not keep that.
- `Cell::update` (1.88): two sites (`src/play/phases.rs:60`, `perf/src/runner.rs:303`), taste.
- `array_windows`, `as_chunks`, `is_sorted`, `extract_if`: the hits are validation or formatting code; `src/games/leduc.rs:465` removes a single item.
- `let ... else`, `is_multiple_of`, inline format args, `is_none_or`, `map_or_default`, `trim_suffix`, `if let` guards, let chains: taste, or the hits are in tests and examples, or the block has an `else` that blocks the rewrite (`src/bot/sim.rs:1031`, `src/pokerbench/action.rs:126`). Library clippy with pedantic already covers several.
- `LazyLock` tables to `const`: most are `HashSet`s, which cannot be built in const.
- `never type` for `pub enum TestData {}` (`src/util/data.rs:48`): a public type with no gain.
- `cargo::unused_dependencies` (1.100): already on; the test build in M-1 and M-2 printed no warnings.

## Seen on the way

Not language-version matters, and not measured in this run.

- The equity engine builds and sorts the best five-card hand, then keeps only the rank: `Eval::from(Seven…).hand_rank` at `src/analysis/equity/engine.rs:231,325`. An older result file has `eval.seven.eval` at 4131.60 ns against 734.02 ns for `eval.seven.hand_rank_value` (`docs/perf/RESULTS.md`, all-features run, pkcore 0.3.2, rustc 1.97.1). This is probably why M-1 moves flop equity far less than raw ranking.
- `Five::find_in_products` panics on a hand with blank cards (`src/arrays/five.rs:137`), and it is public library code.

## TODO checklist

- [ ] **TODO-LANG-1** Use `PRODUCTS.binary_search` in `not_unique`, with tests, version bump and CHANGELOG (RN-1)
- [ ] **TODO-LANG-2** Make CI's stable, beta and Doc jobs run the toolchain they name (P-1)
- [ ] **TODO-LANG-3** After TODO-LANG-1, re-time `select_unpredictable` in `Seven::hand_rank_value`; keep it only if it still wins (RN-2)
- [ ] **TODO-LANG-4** Replace `assert!(matches!` with `assert_matches!` (RN-3)
- [ ] **TODO-LANG-5** Turn `clippy::` allows into `expect` in `src/`, module by module (RN-4)

### Superseded

None.

## Verification

- TODO-LANG-1: `cargo test --features full --lib -- arrays:: analysis::equity`, `make lint`, and `cd perf && cargo run --release --features "equity sim" --bin perf -- run eval.seven.hand_rank_value --stdout` before and after. The checksum must stay 25628021.
- TODO-LANG-2: the `Rust stable` log must no longer say `overridden by`.
- TODO-LANG-3: the same perf command, with RN-1 in both builds.
- TODO-LANG-4: `cargo test --features full`.
- TODO-LANG-5: `cargo clippy --features full --all-targets` and the same with `--no-default-features`; turn on `clippy::allow_attributes` only once the exceptions are settled.

## Measurements

Setup: Apple M1 (8 cores), macOS, load averages 10 to 54 during the run, so each figure is the **fastest** of five interleaved passes; rustc 1.100.1 (20ddd0171 2026-11-25) unless stated; scratch copy of commit 2e7c0ae0, since deleted. Harness: the repo's `perf` runner built with `--release --features "equity sim"`, one binary per variant. Command for every block, for each workload `eval.five.hand_rank_value`, `eval.seven.hand_rank_value`, `equity.exact.hu_flop`:

```text
perf run <workload> --stdout        # min = fastest of the runner's trials, in ns per operation
```

All lines below carry status `ok` and the same checksum per workload in every variant (512044479, 25628021, 990).

### M-1. std `binary_search` in `not_unique` (for RN-1)

- **Result:** five 8.45 → 8.04 (passes: 8.45 to 8.90 before, 8.04 to 8.35 after); seven 473.60 → 217.72 (473.60 to 491.54, 217.72 to 229.32); flop 4799375.00 → 4425000.00 (up to 5065584.00, up to 4527458.00)
- **Same answers:** a throwaway `zz_measure` binary dumped `find_in_products`, `not_unique` and `hand_rank_value` for every five-card hand and 2,000,000 seven-card hands, plus blank and repeated-card inputs; a debug build matched the release dump. With M-1 and M-2 both applied, `cargo test --features full --lib -- arrays::five arrays::six arrays::seven analysis::equity` passed, and library clippy with `-Dclippy::all -Dclippy::pedantic` finished clean.

The diff is the RN-1 snippet. Raw lines:

```text
pass2 base-1100 eval.five.hand_rank_value min=8.45 median=8.63
pass1 p1-1100 eval.five.hand_rank_value min=8.04 median=8.36
pass2 base-1100 eval.seven.hand_rank_value min=473.60 median=482.48
pass3 p1-1100 eval.seven.hand_rank_value min=217.72 median=224.55
pass2 base-1100 equity.exact.hu_flop min=4799375.00 median=4864958.50
pass1 p1-1100 equity.exact.hu_flop min=4425000.00 median=4535916.50
five-card differences over 2598960: find_in_products=0 not_unique=1317888 hand_rank_value=0; not_unique differences that are not old-miss 166 -> 0: 0
seven-card hand_rank_value differences over 2000000: 0
EDGE five default(all blank) not_unique: PANIC      (before)
EDGE five default(all blank) not_unique: 0          (after)
test result: ok. 1917 passed; 0 failed; 0 ignored; 0 measured; 8122 filtered out; finished in 1.52s
```

### M-2. `select_unpredictable` (for RN-2)

- **Result:** seven 473.60 → 440.98 (473.60 to 491.54 before, 440.98 to 471.25 after); flop 4799375.00 → 4802084.00, no gain
- **Same answers:** the same dump, zero differences, edge cases identical

The diff is the RN-2 snippet.

```text
pass2 p2-1100 eval.seven.hand_rank_value min=440.98 median=456.17
pass2 p2-1100 equity.exact.hu_flop min=4802084.00 median=4886979.00
seven-card hand_rank_value differences over 2000000: 0
p2 edge cases identical
```

### M-3. rustc 1.100.1 against 1.101.0, no code change (for "free with the upgrade")

- **Result:** five 8.45 → 8.44; seven 473.60 → 478.16; flop 4799375.00 → 4832708.00. All inside the spread: no gain.
- **Same answers:** matching checksums; no test run on 1.101.0

```text
pass4 base-1101 eval.five.hand_rank_value min=8.44 median=8.76
pass2 base-1101 eval.seven.hand_rank_value min=478.16 median=491.00
pass2 base-1101 equity.exact.hu_flop min=4832708.00 median=4931896.00
```

## Coverage

360 Rust files and 7 manifests (survey), catalog through 1.101, plus the release notes for 1.99 to 1.101. Python: 3 files with no version pin (`scripts/link_diary.py`, `scripts/okf_validate.py`, `examples/retired/dealer_grpc_client.py`), one line only; declare `requires-python` if they matter. Not done: `deep` mode (clippy upgrade lints across all targets), `wasm32` builds, the Criterion bench `preflop_odds`, the full test suite.

## Notes (human)

