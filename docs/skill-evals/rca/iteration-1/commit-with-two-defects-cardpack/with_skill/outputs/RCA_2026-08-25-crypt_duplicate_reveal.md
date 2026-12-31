# RCA: `ShuffleRound::reveal` accepted a repeat reveal

**Defect:** [DEFECT-2026-08-25-crypt](../DEFECT-2026-08-25-crypt.md), Defect 1 only. Defect 2 (the truncated length field) is not analyzed here.
**Date:** 2026-12-30
**Fixed by:** `16dbbe8` fix: reject duplicate reveals and overlong length fields instead of truncating (PR #100, 0.11.0)
**Introduced by:** `ec2f116` EPIC-04a: commit-reveal shuffle, 2026-08-25
**Lived:** 0 days (about 3 hours between the two commits). No tagged release has the fault without the fix.
**Found by:** code review of the `crypt` branch
**Cause check:** confirmed by run

## Root cause

The design never said what `reveal` does on a repeat call, although it did for `commit`. The tests and the mutation check were built from that design, so nothing asked about the missing case.

## What happened

A participant who had revealed could call `reveal` again with the same contribution and get `Ok(())`. `commit` and `Revealed::reveal` both refuse a repeat.

The seed did not change. A *different* contribution returned `CommitmentMismatch`, and the first reveal stood. The impact was an inconsistent API, not a broken binding. The defect report's Resolution section lowers the severity from High to Low for this reason.

## Timeline

| Date | Commit | Event |
|---|---|---|
| 2026-08-24 | `bf95e85` | EPIC-04a design lists the errors of `commit` and `reveal`. Only `commit` has a repeat error. |
| 2026-08-24 | `a6914db` | `Revealed::reveal` ships with a repeat guard and a test for it. |
| 2026-08-25 08:46 | `ec2f116` | `ShuffleRound` is written. `reveal` has no repeat guard. |
| 2026-08-25 10:06 | `f7c346d` | A doctest is added to `reveal`. It does not repeat a reveal. |
| 2026-08-25 11:44 | `16dbbe8` | Review finding fixed, guard and tests added. |
| 2026-08-25 11:48 | `313255a` | PR #100 merged and tagged `v0.11.0`, with the fix in it. |

The review found the fault on the day it was written, before the merge.

## Why it was made

1. Why was a repeat accepted? `reveal` checked the participant, the phase and the commitment, then called `self.reveals.insert(who, c)` without looking for an existing entry (`src/seal/commit/round.rs:239-252` at `ec2f116`).
2. Why was there no check, when `commit` in the same type has one (`AlreadyCommitted`)? The code matches the design. EPIC-04a gives `commit` the errors `UnknownParticipant, AlreadyCommitted`, and gives `reveal` only `RevealBeforeAllCommitted, CommitmentMismatch` (`docs/EPIC-04a_Commit_Reveal_Shuffle.md:157-159` at `ec2f116^`). The doc comment says "First commitment per participant wins" for `commit` and says nothing of the kind for `reveal`.
3. Why did the design leave it out? Its stated requirement is binding: "a participant cannot change their contribution after committing" (same file, line 84). SHA-256 already gives that, so a repeat reveal cannot break the requirement. Likely: for that reason the repeat case was never considered. "Each participant acts once per phase" was not written down as a rule of its own.

Origin kind: never specified.

## Why nothing caught it

| Guard | What it checked then | Why it missed |
|---|---|---|
| EPIC-04a task and test list (lines 278-279, 307-323 at `ec2f116`) | Named tests for each listed error, including `round__double_commit_errors` | No repeat-reveal error was listed, so no test was planned for one. |
| Unit tests in `round.rs` at `16dbbe8^` | Each successful `reveal` happens once per participant. The bad-contribution test reveals before any good reveal. | No test revealed twice for one participant. |
| Property tests (`tests/commit_reveal.rs` at `16dbbe8^`) | `complete_round` commits and reveals each participant once | They generate contributions, not sequences of calls. |
| Mutation check (EPIC-04a line 323) | Delete an existing guard and see a test fail | It can only test guards that exist. It cannot show that one is missing. |
| Compiler and clippy | `BTreeMap::insert` returns the old value | Likely: dropping that value raises no warning, because `insert` is not marked `must_use`. I did not run clippy on the old code. |
| Doctest on `reveal` (`f7c346d`) | Early reveal, one good reveal, one mismatch | It documents the listed errors only. |

Review did catch it, by reading `reveal` for what it did on a second call.

## Contributing factors

- The same project wrote the rule for `Revealed::reveal` the evening before: "a value is never silently replaced" (`src/seal/revealed.rs` at `a6914db`). It was a rule of that type only, and nothing carried it to `ShuffleRound`.
- The repeat was harmless to the seed, so no seed, golden vector or verifier test could show a difference.

## Same fault in other places

Searched at `95ee243`: every `.insert(` under `src/`, and each `reveal`, `commit` and `from_pairs` function under `src/seal/`.

| Where I looked | Result |
|---|---|
| `ShuffleRound::commit` (`src/seal/commit/round.rs:196-203`) | Guarded. |
| `Revealed::reveal`, `reveal_with` (`src/seal/revealed.rs`) | Guarded. |
| `Custody::insert`, `from_pairs` (`src/seal/aead/sealed_bytes.rs:112-131`) | Guarded. |
| `ShuffleRound::new`, `SlotPile` (`round.rs:174`, `slot_pile.rs:87`) | Guarded with a `seen` set. |
| `EffectRegistry::register` (`src/funky/types/effect.rs:91-94`) | Replaces on purpose, and the doc comment says so. Not this fault. |
| **`Revealed` deserialization** (`src/seal/revealed.rs:38-42`) | **Live sibling.** The derived `Deserialize` fills the `BTreeMap` directly. JSON with slot `3` twice (A♠, then K♥) returns `Ok` and keeps K♥. Confirmed by run with `serde_json`. This breaks the type's own rule that a value is never silently replaced. |

The other `.insert(` hits fill colour tables, sets or card piles, or are in tests. They have no once-only rule.

## The fix against the cause

`16dbbe8` removes this fault only. It adds the guard after the commitment check, `CardError::AlreadyRevealed`, a doc line, and two tests: `round__double_reveal_errors` and `round__double_reveal_of_a_bad_contribution_is_a_mismatch`.

The cause stays. A new state-changing method can still be designed with no answer for a repeat call, and no automatic check would ask. The `Revealed` sibling shows that the once-only rule is still held one method at a time.

Proof: at `16dbbe8^`, an adapted version of the regression test failed with `repeat reveal accepted: Ok(())`. It was adapted because `AlreadyRevealed` does not exist there, so it asserts `is_err()`. It also confirmed that a different contribution returned `CommitmentMismatch(1)` and left the first reveal in place. At `16dbbe8`, both new tests pass. The run used `--features commit-reveal`.

## Prevention

| Action | Cause it stops | Kind | Status |
|---|---|---|---|
| Reject a repeat in `reveal`, with `round__double_reveal_errors` | This fault | Guard and test | Done (`16dbbe8`) |
| Property test that runs random sequences of `commit` and `reveal` on `ShuffleRound` against a small model: a second successful call by one participant in one phase fails the test, and a rejected call leaves the round unchanged | Tests only cover the errors the design lists | Test | Open |
| Reject a repeated slot when deserializing `Revealed`, with a test | The once-only rule is held per method, not per type | Guard and test | Open |
| In each design doc, state for every state-changing method what a repeat call does, and list its test | Behavior never specified | Design rule (relies on memory) | Open |

No earlier defect doc in `docs/` covers this class.

## Not known

- Why the design gave `reveal` no repeat error. No commit message or doc says. The "Likely:" above is an inference.
- Whether a 0.11.0 package was published to crates.io from a commit before `16dbbe8`. `1a2d95d` cut the 0.11.0 changelog before the fix. I checked git tags only, not the registry.
- Whether CI ran on `ec2f116` by itself. I read the workflow file, not the run history.
