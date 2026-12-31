# RCA: `ShuffleRound::reveal` accepted a repeated reveal

| | |
|---|---|
| Fix commit | `16dbbe8` (2026-08-25) |
| Introduced by | `ec2f116`, EPIC-04a commit–reveal shuffle (2026-08-25) |
| Component | `src/seal/commit/round.rs`, feature `commit-reveal` |
| Severity | Low (reported as High) |
| Released | No tagged release contains the defect. `v0.11.0` already includes the fix. |
| Source report | [DEFECT-2026-08-25-crypt](../DEFECT-2026-08-25-crypt.md), Defect 1 |

This analysis covers only the duplicate reveal. The same commit also fixed the
truncated length fields, which are not analyzed here.

## Summary

`ShuffleRound::reveal` did not check whether a participant had already
revealed. Sending the same contribution again returned `Ok(())` instead of an
error. The seed could not change, so no game outcome was affected. The fault
was an inconsistent API: `commit` and `Revealed::reveal` both refuse a repeat.

The design for `reveal` named two reasons to reject a call, and a repeat was
not one of them. The code and the tests followed the design.

## Behavior

Measured on the parent of the fix (`16dbbe8^`) with a two-party round:

| Call, after participant 1 has revealed | Result before the fix |
|---|---|
| Same contribution, round incomplete | `Ok(())` |
| Different contribution | `Err(CommitmentMismatch(1))` |
| Same contribution, round complete | `Ok(())`, seed unchanged |

After the fix, a repeat of the accepted contribution returns
`Err(AlreadyRevealed(1))`.

## Direct cause

`reveal` checked three things (known participant, all commitments in,
contribution opens the commitment) and then called
`self.reveals.insert(who, c)`. `BTreeMap::insert` replaces an existing value
without complaint.

The replacement value always equaled the old one. To pass the commitment check
with different bytes, a participant would need a SHA-256 collision.

## Root cause

**The rule "each participant reveals once" was never written down.**

In [EPIC-04a](../EPIC-04a_Commit_Reveal_Shuffle.md) as written for `ec2f116`:

- The invariant for `reveal` lists two rejections:
  `RevealBeforeAllCommitted` and `CommitmentMismatch`.
- The signature sketch annotates `commit` with `AlreadyCommitted`, and
  annotates `reveal` with only those same two errors.
- The `CardError` additions have no variant for a repeated reveal.

The implementation matches that design. So the defect is a gap in the
specification, not a slip while coding.

A likely reason for the gap, though nothing in the history records it: the
stated requirements are security properties (binding, hiding, unbiasable,
reproducible), and a repeated reveal violates none of them. The hash already
provides binding, so no requirement asked for a guard. The consistency rule
that would have asked for one existed only as examples in other methods.

## Why it was not caught earlier

- **Tests followed the design's list.** Story 3 names
  `round__double_commit_errors` and no reveal counterpart.
- **The mutation check could not find it.** The "Gold Standard check" deletes
  guards that exist and expects a test to fail. It says nothing about a guard
  that was never written.
- **Later documentation work covered other cases.** `f7c346d` added a doctest
  to `reveal` showing an early reveal and a wrong contribution, not a repeat.

A code review of the branch found it the same day, about three hours after
`ec2f116` was committed.

## Impact

- No effect on the seed, the shuffle, or any verifier's result.
- A caller was not told about a duplicated or replayed reveal message.
- No tagged release was affected.

The source report said a participant could overwrite their contribution with a
different one and so move the seed. That is false, as the second row of the
behavior table shows. The missing guard it pointed to was real.

## Fix

A guard after the commitment check returns the new
`CardError::AlreadyRevealed(u16)`:

```rust
if self.reveals.contains_key(&who) {
    return Err(CardError::AlreadyRevealed(who.0));
}
```

The order matters. A wrong contribution still reports `CommitmentMismatch`,
even from a participant who has already revealed.

A caller that resends reveals and expects `Ok(())` now gets an error and must
treat `AlreadyRevealed` as harmless or deduplicate first.

## Verification

Two tests were added: `round__double_reveal_errors` and
`round__double_reveal_of_a_bad_contribution_is_a_mismatch`.

Checked for this analysis on exported copies of the source, with
`--features commit-reveal`:

- The behavior table above was reproduced on `16dbbe8^` with a temporary test.
- Removing the guard from `16dbbe8` makes `round__double_reveal_errors` fail.
- Restoring it makes both tests pass.

The full test suite was not rerun.

## Follow-up actions

None of these are done.

1. **Update the EPIC-04a design body.** The corrigendum records the fix, but
   the `reveal` invariant, the signature sketch, and the `CardError` list still
   omit `AlreadyRevealed`.
2. **List the rejected calls for every state transition when designing a state
   machine**, including "the same call twice", and name a test for each. This
   addresses the root cause; a mutation check does not.
