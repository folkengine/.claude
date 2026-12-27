# Analysis: Rust 1.101 and Newer-Std Optimization Opportunities

**Date:** 2026-12-27
**pkcore:** 0.27.0, commit `2e7c0ae0`
**Question:** which Rust is pkcore on, how far is that from stable, and where
would newer language or std features make the code faster?

## Summary

- pkcore pins **1.100.1**. The newest stable is **1.101.0** (2026-12-24). The
  gap is one minor release.
- **Upgrading to 1.101.0 gains no measurable speed.** None of its new features
  fits a hot path in `src/`.
- **Two std changes are worth making now, on 1.100.1.** Together they take
  `Seven::hand_rank_value` from about 700 ns to 210 ns.
- **The largest gain found has nothing to do with the Rust version.** The equity
  engine builds a best hand for every player in every runout and then drops it.
  Not building it takes a serial heads-up preflop enumeration from 9.0 s to
  2.2 s, and to 1.2 s with the two std changes as well.

None of the changes below is applied. They were tried in a scratch copy.

## 1. Versions

| | Version | Source |
|---|---|---|
| Pinned toolchain | 1.100.1 | `rust-toolchain.toml` |
| Declared MSRV | 1.100.1 | `Cargo.toml`, `perf/Cargo.toml` |
| Edition | 2024 | `Cargo.toml` |
| Newest stable | 1.101.0, 2026-12-24 | [release notes](https://github.com/rust-lang/rust/blob/1.101.0/RELEASES.md), [stable channel manifest](https://static.rust-lang.org/dist/channel-rust-stable.toml) |

`cargo clippy --features full --all-targets` succeeds on both toolchains, and
the most frequent warnings and their counts match.

## 2. What 1.101.0 offers pkcore

| 1.101.0 item | Where it could apply | Verdict |
|---|---|---|
| `#[optimize(speed / size)]` | evaluator functions | No case for it. Not measured. |
| `String::into_chars` | `.chars().collect()` in `rank.rs`, `suit.rs`, `nubibus.rs`, `gto/subgame.rs` | No. All four read a `&str`; none consumes an owned `String`. |
| `Vec::try_remove` | `games/leduc.rs:465` | No. The index comes from `position`, so it is always valid. |
| `<[T]>::split_once` / `rsplit_once` | `gto/subgame.rs:554` | No. The split is at a fixed offset. |
| `DebugStruct::field_with` | `JokerDecider`'s `Debug`, `bot/decider.rs:452` | Would save one `String` clone in debug output. Not worth an MSRV bump. |
| Funnel shifts | card bit packing | No matching shift pair found by reading the evaluator. |
| `profile.trim-paths` (Cargo) | release builds | Reproducibility and privacy, not speed. |
| `Vec::into_boxed_slice` in-place guarantee | none | Not used on a hot path. |

The compatibility notes need no code change: `from_elem` is not used, and the
crate builds. Cargo now fetches with the `git` CLI by default, which may matter
to a CI runner with unusual git settings.

CI already tests `stable`, so 1.101.0 is covered without moving the MSRV. Moving
the MSRV would force every consumer up a release and buy nothing today. **The
recommendation is to stay on 1.100.1.** If you move anyway, change
`rust-toolchain.toml`, `Cargo.toml`, `perf/Cargo.toml` and `Makefile:392`
together, then `README.md:54` and `.okf/decisions/toolchain.md`.

## 3. Std changes worth making on 1.100.1

### 3.1 Use std's binary search in `Five::find_in_products`

**Where:** `src/arrays/five.rs:137`. Every paired, non-flush five-card hand goes
through it, and so does every such subset inside `Seven::hand_rank_value`.

The hand-written loop branches on each probe. The std search in 1.100.1 picks
the next half with `hint::select_unpredictable` (`core/src/slice/mod.rs:3008`),
which avoids an unpredictable branch.

```rust
pub fn find_in_products(&self) -> usize {
    crate::lookups::products::PRODUCTS
        .binary_search_by_key(&self.multiply_primes(), |&product| product as usize)
        .unwrap_or(0)
}
```

| Measure | Before | After |
|---|---:|---:|
| `find_in_products`, paired non-flush hands | 51 ns | 10 ns |
| `Seven::hand_rank_value` | 700 ns | 295 ns |

It also fixes a panic. `find_in_products` is public, and
`Five::default().find_in_products()` panics in a debug build today with
`attempt to subtract with overflow` (`high = mid - 1` when `mid` is 0). The std
version returns `0`. `hand_rank_value` is not affected, because it checks
`is_dealt` first. Add a test for the blank hand with the change.

### 3.2 Branch-free best-of-21 in `Seven::hand_rank_value`

**Where:** `src/arrays/seven.rs:185`. Feature: `std::hint::select_unpredictable`,
stable since 1.88.

Zero means "no rank" and lower is better. Subtracting one with wrapping sends
zero to the top, which leaves a plain minimum.

```rust
fn hand_rank_value(&self) -> HandRankValue {
    if !self.is_dealt() {
        return NO_HAND_RANK_VALUE;
    }
    let mut best_key = HandRankValue::MAX;
    for perm in Seven::FIVE_CARD_PERMUTATIONS {
        let key = self.five_from_permutation(perm).hand_rank_value().wrapping_sub(1);
        best_key = std::hint::select_unpredictable(key < best_key, key, best_key);
    }
    best_key.wrapping_add(1)
}
```

| Measure | Before | After |
|---|---:|---:|
| On top of 3.1 | 295 ns | 210 ns |
| On its own | 700 ns | 665 to 678 ns |

Do 3.1 first. On its own this change gains little.

## 4. The larger finding: the engine builds hands it drops

This is not a version matter. It outweighs section 3 on the equity path, so it
is listed here.

`src/analysis/equity/engine.rs:231` and `:325` do this:

```rust
Eval::from(Seven::from_case_and_board(two, &board)).hand_rank
```

`Eval::from` finds the best five cards and calls `sort().clean()` on them.
`Five::sort` goes through `Cards::frequency_weighted`, which builds a `HashMap`
of `Cards`. The engine then keeps only `hand_rank`. The rank alone is enough:

```rust
HandRank::from(Seven::from_case_and_board(two, &board).hand_rank_value())
```

This needs `use crate::arrays::HandRanker;`. On 20,000 random hands both forms
gave the same `HandRank`. `gto/solver.rs` already uses `hand_rank_value` this
way.

| Measure | Time |
|---|---:|
| `Eval::from(seven).hand_rank` | 2.4 to 2.75 us |
| `HandRank::from(seven.hand_rank_value())` | 0.74 to 0.76 us |

`case_eval.rs:132` and `:157` also call `Eval::from`, but they keep the `Eval`,
so check what their callers read before changing them.

## 5. Whole-engine effect

Heads-up preflop, 6-6 against 5-5, exact enumeration. Every configuration
returned the same win and tie counts.

| Configuration | Serial (default features) | Parallel (`full`) |
|---|---:|---:|
| Today | 9.00 s | 2.3 to 3.3 s |
| 3.1 | 8.40 s | 2.4 to 2.7 s |
| 3.1 and 3.2 | 8.37 s | 2.35 to 2.42 s |
| Section 4 only | 2.22 s | 1.2 s |
| 3.1, 3.2 and section 4 | 1.17 s | 0.91 to 1.04 s |

Read this as: **section 4 goes first.** Until the unused hand is gone, the
evaluator gains in section 3 barely show in equity. The parallel figures are
noisy. One possible limit there is that `exact_enumerate` feeds rayon through
`par_bridge`; this was not profiled.

## 6. Looked at, not recommended

| Feature (stable since) | Where | Why not |
|---|---|---|
| `LazyLock` (1.80) | global tables | Already used. |
| `as_chunks` (1.88) | `arrays/hole_cards/twos.rs:348` | Readability only; not a hot path. |
| `is_multiple_of` (1.87) | a few `% n == 0` tests | Cosmetic. |
| `hint::cold_path` (1.95) | `is_dealt` guards | Gain unmeasured and likely within noise. |
| `algebraic_add` and friends (1.98) | float sums in `gto/solver.rs` | The sums seen run over one entry per action, so there is little to vectorize, and results could shift against recorded tolerances. |
| `get_disjoint_mut` (1.86) | table and seat updates | No borrow workaround found that it would remove in the hot paths read. |

## 7. Suggested order

1. Section 4, the engine. Largest gain, two lines and an import.
2. Section 3.1, with a blank-hand test.
3. Section 3.2.
4. Re-run `make perf-native`. The committed results in `docs/perf/results/` are
   from pkcore 0.3.2 and rustc 1.97.1.

Each is a code change, so each needs a version bump and a `CHANGELOG.md` entry.
With all of 3.1, 3.2 and 4 applied in the scratch copy,
`cargo test --features full --lib -- arrays:: analysis::equity analysis::eval`
passed: 2073 passed, 0 failed, 56 ignored. Doc tests and integration tests were
not run.

## Method and limits

- Apple M1, macOS, `aarch64-apple-darwin`, default release profile.
- Per-hand figures: 20,000 seeded random deals (9,923 paired non-flush hands for
  `find_in_products`), best of 15 passes. Measured on 1.100.1; an unchanged tree
  on 1.101.0 was within noise except `find_in_products` (61 ns against 51 ns in
  a single run).
- Equity figures: best of 3, from one to two runs per configuration.
- `wasm32` and x86-64 were not measured. Branch-free selection can behave
  differently there.
- The source search was by pattern and by reading the evaluator and equity
  paths. It was not a line-by-line review of all of `src/`.
