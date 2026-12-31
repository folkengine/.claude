I wrote the root cause analysis for the duplicate reveal defect to `docs/defects/RCA-2026-08-25-duplicate-reveal.md`. The truncated length fields fixed in the same commit are left out.

**Root cause:** the rule "each participant reveals once" was never written down. EPIC-04a listed only two reasons for `reveal` to reject a call, and the code and tests followed it. The mutation check could not catch this, because it only deletes guards that already exist.

**Impact:** low. A repeat of the same contribution returned `Ok(())` and left the seed unchanged, and a different contribution was already rejected. `v0.11.0` includes the fix, so no tagged release had the defect.

I reproduced the old behavior on an exported copy of `16dbbe8^`. I also confirmed that `round__double_reveal_errors` fails when the guard is removed. I did not rerun the full test suite.

**Choices I made:**
- `docs/defects/` did not exist, so I created it. Your existing defect report stays at `docs/DEFECT-2026-08-25-crypt.md`.
- The explanation of why the design missed the rule is my inference, and the document says so.
- I did not update `.okf/`.

**Still open:** the body of EPIC-04a (the `reveal` invariant, signature sketch and `CardError` list) still omits `AlreadyRevealed`. Only its corrigendum mentions it. I can update it if you like.

To commit the document:

```
git add docs/defects/RCA-2026-08-25-duplicate-reveal.md
git commit -m "docs: RCA for the duplicate reveal defect (16dbbe8)" -m "Co-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>"
```
