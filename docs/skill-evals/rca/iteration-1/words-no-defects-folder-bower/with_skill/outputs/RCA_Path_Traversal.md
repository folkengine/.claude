# RCA: path traversal via book-controlled file paths

**Defect:** [DEFECT_Path_Traversal](../DEFECT_Path_Traversal.md)
**Date:** 2026-12-30
**Fixed by:** `fdf819d` fix: refuse book-controlled paths that escape the target directory
**Introduced by:** `3f00de6` (the `SUMMARY.md` loader) and `b3def07` (replay and verify), 2026-09-01
**Lived:** 1 day, in no tagged release (the first tag, `v0.1.1`, already has the fix)
**Found by:** review (the defect doc). Likely: the same automated review of `main` as [DEFECT_Review_Findings](../DEFECT_Review_Findings.md), also dated 2 September.
**Cause check:** confirmed by run (one row of the defect doc did not reproduce, see Not known)

## Root cause

1. **The project had not said that a book is untrusted input, and had no one place where a string from a book becomes a path on disk.** Each I/O site joined the string itself.
2. **Every test input was a book the project wrote to work.** No test asked what a hostile book does.

## What happened

A `file="../../X"` or absolute `file=` in a chapter made `bower verify` write outside its work directory. A `SUMMARY.md` link could make the loader read outside the book. Anyone who ran `verify` on someone else's book, CI on a pull request included, was exposed.

## Timeline

| Date | Commit | Event |
|---|---|---|
| 2026-09-01 | `3f00de6` | `loader.rs` joins `SUMMARY.md` links onto `src/` |
| 2026-09-01 | `b3def07` | `materialize.rs` joins `file=` paths onto the target; `verify` ships |
| 2026-09-02 | `fdf819d` | Found, reproduced, fixed, tested |
| 2026-11-28 | `630d24e`, `444c507` | More faults of the same class fixed after a pentest, 87 days later |

## Why it was made

1. Why could a book write outside the target? `write_files` did `dir.join(path)` with the book's string (`bower/src/materialize.rs:77` at `fdf819d^`). `..` climbs out, and an absolute argument replaces the base. The loader did the same (`bower/src/loader.rs:72`).
2. Why was the string not checked first? The parser keeps `file` as written (`bower-core/src/directive.rs:191`), and the kernel passes it on. No layer owned the check.
3. Why did no layer own it? The spec described `file` as "Path inside the repo this block writes" (`bower-spec.md:125`) but did not say what happens to a path that is not inside. That is a description, not a rule.
4. Why was there no rule? The threat model ("a book is a repository people clone") was first written down by the fix itself. A search of the tree at `fdf819d^` for "untrusted", "hostile", "traversal" and "threat" found no statement of it.

Origin kind: written wrong. The code never refused these inputs.

## Why nothing caught it

| Guard | What it checked then | Why it missed |
|---|---|---|
| `materialize` unit tests | Ordinary nested paths, the exec bit, that the directory is wiped | All paths were written by the test author as valid repo paths |
| `verify` tests (`bower/tests/verification.rs`) | Copies of `hello-playbook`, some edited to make a false claim | They tested whether the book lies, not whether it attacks |
| Property tests | Generated books with `file="f{n}.rs"` (`bower-testkit/src/generators.rs:95`) | The generator could not produce an unsafe path |
| `gix` in `build` | Refuses `..` and empty names in a tree | Not a project guard. It hid the fault in `build`, and `verify` does not use git |
| Types and clippy | `file` is a `String` | Nothing tells a book string from a checked path |
| `bin/security-scan` | `cargo audit`, `cargo deny` | Dependencies only |
| Review | Found it, a day later. It named `build`, not `verify` (defect doc) | The automated review pass planned for the debt ledger had not been run (`docs/TECHNICAL_DEBT.md` at `fdf819d^`) |

**Run:** `fdf819d^` with the fix's `bower/tests/traversal.rs` added: 4 of 5 fail. At `fdf819d^`, `verify_refuses_a_relative_escape`, `verify_refuses_an_absolute_escape` and `plan_refuses_a_summary_link_that_climbs_out` show the fault. `build_refuses_a_relative_escape_by_our_own_rule` fails only because the refusal came from `gix`. `build_refuses_an_absolute_escape` passes.

## Contributing factors

- The code was one day old.
- `Path::join` drops its base for an absolute argument, with no error.
- No CI workflow yet (added 7 September, `d375378`). CI would have run the same tests, so it would not have caught this alone.

## Same fault in other places

| Where I looked | Result |
|---|---|
| `template` directory from `bower.toml` | Was joined unchecked and survived the fix (`bower/src/replay.rs` `template_dir`). Now goes through `BookPath` (`444c507`) |
| Repo names from `bower.toml`, used in `out.join(name)` before a wipe | Survived the fix. Refused since `630d24e` |
| `file=".git/hooks/..."` | Passed the new `check_path`. Refused since `630d24e` |
| Symlinks in `template/`, `src/` | Not covered by the fix. Refused since `444c507` |
| `op="copy"` `src=` and table `hand:` | Passed `check_path` but followed links out of the book. Closed 11 November (`1075186`, `docs/TECHNICAL_DEBT.md`) |
| `bower-follow`, `Worktree::read` and `apply` (`bower-follow/src/worktree.rs:59`, `:85`) | **Possible live sibling.** Paths from `git ls-tree` of the followed repo (`git.rs:235`) are joined onto the reader's worktree with no check seen. A hand-built tree with `..` entries might write outside it. Read only, not reproduced |

## The fix against the cause

`fdf819d` removed this fault, not the cause. It added one good guard (`check_path`) for the two book strings in the report, and tests for them. Other book strings and other ways out stayed. The cause was addressed later by EPIC-29: shared resolvers (`BookPath`, `BookTree`), a written threat model ([`SECURITY.md`](../../SECURITY.md)) and hostile-book fixtures. What stays: nothing forces new code to use them.

## Prevention

| Action | Cause it stops | Kind | Status |
|---|---|---|---|
| Refuse unsafe paths at the write and load boundary | This fault | code, tests | done, `fdf819d` |
| One resolver and one walker for book paths | 1 | type | done, `444c507` |
| Write down the threat model | 1 | doc | done, `cfd7ea2` (first in the defect doc, `fdf819d`) |
| Hostile-book fixtures run by `make test` | 2 | test | done, `d9bceb8` |
| Ban raw `std::fs` reads and writes of book-derived paths outside `materialize.rs`, for example with clippy `disallowed-methods` and explicit allows | 1 | lint | open |
| Check tree paths in `bower-follow` before `read` or `apply`, with a test that feeds `FakeGit` a `../` path | 1, 2 | code, test | open |
| Make the property generator produce unsafe paths and assert that they are refused | 2 | test | open |

This class came back after the first fix (rows above), so `/twice` applies.

## Not known

- **The defect doc says `bower build` with an absolute `file` wrote to the absolute path.** It did not in my run at `fdf819d^`: `gix` stopped it with "Empty path components are not allowed", and the target was not written. I tried one one-step book. I do not know what input or earlier state of the code produced the original result.
- Which review found the defect. The defect doc says only "in review".
- Whether untagged builds from 1 September were used by anyone else.
