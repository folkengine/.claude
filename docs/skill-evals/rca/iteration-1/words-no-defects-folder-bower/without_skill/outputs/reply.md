I wrote the root cause analysis to `docs/RCA_Path_Traversal.md`. It sits next to your existing `DEFECT_Path_Traversal.md`, which covers what broke and how it was fixed, so the new one sticks to your two questions. I took "that path traversal bug" to be the one fixed on 2 September (`fdf819d`).

**How it got in.** The spec called `file` a "path inside the repo" but nothing required that to be checked. The kernel passed the string through unchanged, as designed, and nobody had said the I/O crate must validate it. The two sinks landed on 1 September (`3f00de6` for the `SUMMARY.md` read, `b3def07` for the write), the second inside a 5,174-line commit.

**Why nothing caught it.** I rebuilt the commit before the fix: all 194 tests pass with the hole open. Tests and generators only used well-formed books, `security-scan` only checks dependencies, there was no CI yet, the automated review pass had been skipped, and `gix` rejecting bad paths made `build` look safe while `verify` was wide open.

It was exposed for about a day on a branch; the bug and the fix reached `main` in the same merge.

**Your defect document has an error.** It says `bower build` with an absolute path wrote to that path. On the old code, `gix` refused it (`Empty path components are not allowed`). That also means the test `build_refuses_an_absolute_escape` passes without the fix, so it doesn't prove the guard works there. It also says eleven tests were added; I count twelve. I left that document and the test unchanged. Correcting them, and tightening the test's assertion, are listed as proposed actions in the new write-up.

Nothing is committed. To commit it:

```
git add docs/RCA_Path_Traversal.md && git commit -m "docs: root cause analysis for the path traversal defect"
```
