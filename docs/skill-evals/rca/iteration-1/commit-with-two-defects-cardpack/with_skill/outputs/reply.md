I wrote the RCA for the duplicate reveal defect only: `docs/defects/RCA_2026-08-25-crypt_duplicate_reveal.md`. I made `docs/defects/` for it and changed nothing else.

**Root cause:** the EPIC-04a design never said what `reveal` does on a repeat call, although it did for `commit`, and the tests and mutation check were built from that design, so nothing asked about the missing case.

The fault was confirmed by run. At `16dbbe8^` an adapted regression test failed with `repeat reveal accepted: Ok(())`, and both new tests pass at `16dbbe8`. It was introduced by `ec2f116` and fixed about 3 hours later; no tagged release has it without the fix.

**Live sibling (not fixed):** deserializing `Revealed` accepts the same slot twice and silently keeps the last card (`src/seal/revealed.rs:38-42`). I confirmed this by run at `95ee243`.

**Open prevention actions:**
- A property test that drives `ShuffleRound` with random `commit` and `reveal` sequences.
- Reject a repeated slot when deserializing `Revealed`, with a test.
- Have each design doc state what a repeat call does for every state-changing method.

**Not known:**
- Why the design left the repeat error out (my explanation is marked "Likely:").
- Whether 0.11.0 reached crates.io from a commit before the fix (I checked git tags only).
- Whether CI ran on `ec2f116` by itself.

If you want the defect doc to link to the RCA, add this line under "Defect 1" in `docs/DEFECT-2026-08-25-crypt.md`:

```markdown
**RCA:** [RCA_2026-08-25-crypt_duplicate_reveal](defects/RCA_2026-08-25-crypt_duplicate_reveal.md)
```
