I wrote the RCA to `/private/tmp/claude-501/s/469466554489/scratchpad/rca-runs/words-no-defects-folder-bower-with_skill/docs/defects/RCA_Path_Traversal.md`. I created `docs/defects/` for it. I took "that path traversal bug" to be `docs/DEFECT_Path_Traversal.md`, fixed on 2 September in `fdf819d`.

**Root cause:** the project had not said that a book is untrusted input, so no one place checked a book's strings before they became disk paths.

**How it got in:** the `SUMMARY.md` loader (`3f00de6`) and replay/verify (`b3def07`), both 1 September, joined book strings straight onto a directory. It lived one day and is in no tagged release.

**Why nothing caught it:** every test input was a well-behaved book, and the property generator only made names like `f0.rs`. In `bower build`, `gix` happened to refuse `..`, which hid the fault there, while `verify` was wide open. With the fix's tests added to the pre-fix code, 4 of 5 fail.

**The fix removed that fault, not the cause.** Repo names, `.git` paths and symlinks got through afterwards and were fixed in November. Since this class recurred, `/twice` applies.

**Open**
- **Possible live sibling:** `bower-follow` joins paths from the followed repo onto the reader's worktree with no check that I saw (`bower-follow/src/worktree.rs:59` and `:85`). I only read the code and did not try to exploit it. It is worth checking first.
- A lint that bans raw file access on book-derived paths.
- A property generator that produces unsafe paths.

**Not known**
- The defect doc says `bower build` with an absolute `file` wrote to that path. It did not in my run of the pre-fix code, where `gix` rejected it. You may want to correct that row.
- Which review found the defect. My guess that it was the same automated review as `DEFECT_Review_Findings.md` is marked "Likely".

If you want the defect doc to link to the RCA, this is the line to add. I have not added it.

`**Root cause analysis:** [RCA_Path_Traversal](defects/RCA_Path_Traversal.md)`
