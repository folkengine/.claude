# Root cause analysis: path traversal via book-controlled file paths

Written 30 December 2026. Covers the defect fixed at `fdf819d` on 2 September
2026. What was wrong and how it was fixed is in
[`DEFECT_Path_Traversal.md`](DEFECT_Path_Traversal.md); this document is about
how it got in and why nothing caught it.

## Summary

Strings taken from a book (`file="…"` in a directive, and links in
`SUMMARY.md`) were passed to `Path::join` without any check. A hostile book
could make `bower verify` write anywhere the user could write, and report
`every claim holds` while doing it.

**Root cause.** The design said where filesystem code lives, but never said that
a book is untrusted input. The kernel passed paths through verbatim, the I/O
crate treated them as already good, and no step between the two owned the check.
"Path inside the repo" was a description in the spec, not a rule in the code.

**Why nothing caught it.** Every automated check asked whether bower did the
right thing with a well-formed book, or whether its dependencies were safe. None
gave it a hostile book.

**Exposure.** About a day, on the branch `docs/epic-01`. The vulnerable code and
the fix reached `main` in the same merge (PR #2, `3f41e51`), and the first tag in
the repository, `v0.1.1`, is later.

## Timeline

All times Pacific, from commit dates.

| When | Commit | What happened |
|---|---|---|
| 31 Aug 17:36 | `700b246` | Kernel lands. It carries `file` as an unchecked string. |
| 1 Sep 05:32 | `3f00de6` | `loader.rs` adds `root.join("src").join(&link)`. First sink: a read. |
| 1 Sep 14:22 | `b3def07` | `materialize.rs` and `verify.rs` add `dir.join(path)`. Second sink: a write. One commit delivering EPIC-01, 02 and 03, 27 files, 5,174 insertions. |
| 1 Sep 14:27 | `87aadcf` | Technical-debt inventory records that the automated code-review pass was **not run**. |
| 2 Sep 04:38 | `b6ad457` | `make ayce` and `make security-scan` added. |
| 2 Sep 05:19 | `fdf819d` | Found in review, fixed, 12 tests added (the defect document says eleven). |
| 2 Sep 05:30 | `3f41e51` | Merged to `main`. |

## How it got in

1. **The spec described the path and did not constrain it.** `bower-spec.md`
   defines `file` as "Path inside the repo this block writes".
   `EPIC-02_Verification.md` calls the map keys "relative path". Neither says
   what happens when they are not, so there was no requirement to implement or
   to test.

2. **The kernel/I/O split left the check with no owner.** EPIC-01 puts "all
   filesystem, git, and configuration concerns" in the `bower` crate and keeps
   `bower-core` pure. That is why the kernel copies `file` into `TreeState`
   unchanged, which is reasonable. But the plan did not say the I/O crate must
   validate what it receives. `Blobs` is a `BTreeMap<String, …>`: a checked path
   and an unchecked one have the same type.

3. **The threat model was about the output, not the input.** The same branch
   took destructive actions seriously: `write_tree_to_disk` carries a warning
   about wiping a `.git`, and EPIC-05 gives `bower push` a guard with no
   override. That care went to what bower might destroy by its own operation.
   The first written statement that a book is a repository other people send
   you is in the defect document, after the fact.

4. **The sink arrived inside a very large change.** `materialize.rs` was
   extracted from `replay.rs` and `verify.rs` was added in the same 5,174-line
   commit. The extraction turned code serving the git path, where `gix`
   validates names, into a general disk writer that `verify` calls with no git
   involved. This probably made the gap harder to see. The history does not
   show whether anyone reviewed that commit on its own.

## Why nothing caught it

I rebuilt the parent of the fix (`fdf819d^`) and ran it. The whole suite passes,
**194 tests, 0 failures** (ignored tests not run), with the vulnerability
present. Against the same code, four of the five end-to-end tests that the fix
added fail.

| Check | Why it missed |
|---|---|
| Unit and integration tests | Every book and tree used ordinary relative paths. Tests covered correct output and determinism, not refusal of bad input. |
| Property tests (`bower-testkit`) | The generator builds only *valid* books, with file names fixed as `f{n}.rs`. It exercises the kernel, which touches no filesystem. |
| `hello-playbook` sample book | A real, friendly book. EPIC-01 chose it to avoid a flattering fixture, but it is not a hostile one. |
| Clippy, pedantic, `-D warnings` | A lint gate has no notion of which strings are untrusted; `dir.join(path)` is ordinary Rust. |
| `make security-scan` | Runs `cargo audit` and `cargo deny` only. Both look at dependencies, not at this code. It also did not exist until after the sinks did. |
| Kernel purity gate | Checks that `bower-core` has no dependencies. It enforces the split, not what crosses it. |
| CI | None. `.github/workflows/ci.yml` came later (`d375378`, 7 September). |
| Automated code review | Skipped on 1 September. `TECHNICAL_DEBT.md` says it needed a subagent the session was not set to spawn. Whether it would have found this is unknown. |
| `gix` | Rejected `..` and empty path components, so `bower build` failed safely. That hid the problem on the most obvious command; `verify` never goes through `gix`. |

## What the old code actually did

Reproduced on 30 December with the binary built from `fdf819d^`, targets kept
inside a scratch directory:

| Input | Command | Result |
|---|---|---|
| `file="../../ESCAPED.txt"` | `verify` | File written outside the work directory, exit 0 |
| Absolute `file` | `verify` | File written to the absolute path, exit 0 |
| `file="../../ESCAPED.txt"` | `build` | Refused by `gix`: invalid filename `..` |
| Absolute `file` | `build` | Refused by `gix`: `Empty path components are not allowed` |
| `SUMMARY.md` link to a `.md` file outside the book | `plan` | Outside file read, `bower.lock` written, exit 0 |

**This disagrees with the defect document in one place.** It says `bower build`
with an absolute path wrote to that path, and a comment in
`bower/tests/traversal.rs` says `gix` never protected against it. I could not
reproduce that: `gix` rejects the leading `/` before `write_files` is reached,
and `build_refuses_an_absolute_escape` passes against the unfixed code. So that
test does not show that our guard works for `build`; it would pass without it.
The read through `SUMMARY.md` was also more than "attempted": it succeeds when
the target exists.

## What the September fix did not cover

The fix closed path *spelling* at the sinks it knew about. Two related holes
stayed open until the Aikido pentest of 28 November:

- `.git` paths. `file=".git/hooks/pre-commit"` passed `check_path`. Fixed at
  `630d24e`.
- Symbolic links. The defect document put them out of scope on the grounds that
  "a book cannot create one". The kernel cannot, but a book is a repository and
  can contain them. Fixed at `444c507` (EPIC-29 Phase 1).

Both have the same root cause as the original: a book-controlled value treated
as trustworthy because of how an honest author would write it.

## Prevention

Already in place:

- `Materialize::check_path` at the I/O boundary, with regression tests. The
  eight tests in `bower/tests/traversal.rs` pass on current `main`.
- CI runs `make test`.
- A written threat model in [`SECURITY.md`](../SECURITY.md), and EPIC-29's
  shared guards (`BookPath`, `BookTree`) and hostile-book fixture.

Proposed, not done:

1. **Make the check a type.** A checked repo-path type as the only key `Blobs`
   accepts would turn a forgotten check into a compile error. Today each new
   sink has to remember to call `check_path`.
2. **Ask one question in every EPIC:** which new inputs come from a book or a
   remote, and where is each one checked?
3. **Give `build`'s absolute-path test teeth** by asserting the error text is
   ours (`unsafe path in book`), as the relative-path test already does.
4. **Correct the defect document** and the test comment on the absolute-path
   case.
5. **Do not let a review pass lapse silently.** If it is skipped, leave an open
   item in `BACKLOG.md`, not a note under an empty heading.

## Limits of this analysis

- Built from git history, the repository's documents and the reproduction above.
  Nobody was interviewed, and the review that found the defect left no record
  beyond the defect document.
- The reproduction ran on macOS with the lockfile and toolchain of the old
  commit. The defect document may have seen the absolute-path `build` result
  under conditions I did not recreate.
- I did not audit current `main` for other unchecked sinks.
