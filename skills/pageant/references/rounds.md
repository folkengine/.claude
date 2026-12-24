# Rounds, weights and anchors

Read this when you lock the scorecard (step 3) and when you score (step 4).

## The score ladder

Every round uses the same 0–10 ladder. The round's own anchors below say what
each rung looks like there. Use the rungs between when a repo sits between two
anchors.

| Score | Means |
|---|---|
| 0 | Absent. Nothing to judge. |
| 2 | Present but it fails its purpose, or it misleads. |
| 5 | Works. Ordinary. Gaps that a user will hit. |
| 8 | Good. A careful stranger finds little to fix. |
| 10 | A model of how to do it. You would show it to others. |

Score the repo against the ladder, not against the other repos. Most real
repos land between 3 and 8. A 10 is rare; a 0 means the thing is not there.

## Standard rounds

Default weights sum to 90. The ad hoc rounds take the last 10 (or more, if
you lower a standard round). The weights must sum to 100.

### 1. First impression (10)

Can a stranger tell in two minutes what this is, whether it is for them, and
how to start?

Look at: README top to bottom, license, the repo's top-level layout, the
install or quick-start lines, one front door for common jobs (Makefile,
justfile, npm scripts).

- **2:** No README, or one that is a template stub or describes another
  project. No license.
- **5:** README says what it is and how to install. The quick start has holes
  (missing prerequisite, no example output). License present.
- **8:** Clear aim, working quick start as far as you can check by reading
  (commands name targets and files that exist), an example, a license, a tidy
  top level.
- **10:** All that, plus it says what it is *not* for and where to go next.

### 2. Talent (25)

Does the code do the job the repo says it does, and how much of that job?

Look at: the stated aim against the entry points and public API; features
the README claims against code that implements them; stubs, `todo!()`,
`unimplemented`, `NotImplementedError`, empty functions; error paths; edge
cases the domain makes obvious.

- **2:** Mostly claims. Core paths are stubs, or the main feature is missing.
- **5:** The main path is there. Claimed features are missing or half done,
  or obvious edge cases are not handled.
- **8:** Every claimed feature has code behind it. Edge cases and errors are
  handled on purpose.
- **10:** Complete for its aim, and the hard parts of the domain are done
  right, with proof you can point at.

For an apples-and-oranges field, score each repo against its own aim.

### 3. Craft (20)

Is the code well made? Would you want to change it?

Look at: module boundaries and names; function and file size (the tape's
biggest file is a place to start, not a verdict); duplication; error handling
style; types that carry meaning; dead code; comments that explain why;
consistency with the language's idiom. Read at least three source files in
each repo.

- **2:** Hard to follow. Copy-paste, giant functions, swallowed errors, names
  that mislead.
- **5:** Readable in places. Uneven: some large tangled files, some
  duplication, errors handled loosely.
- **8:** Clear structure, small units, consistent idiom, errors handled with
  care. Little you would change.
- **10:** The design makes wrong use hard. You learn from reading it.

### 4. Proof (15)

How does the repo show that it works, and does a machine check it on every
change?

Look at: tests (including ones inside source files), what they assert, how
close they come to the risky code; CI workflows and what they run (tests,
lint, format, more than one platform or version); lint and format config;
type checking; coverage, fuzzing, property tests, benchmarks.

- **2:** No tests, or tests that assert nothing. No CI.
- **5:** Tests for the happy path. CI runs them. No lint, or the risky code
  is untested.
- **8:** Tests cover the core and its edges. CI runs tests, lint and format
  and would block a bad change.
- **10:** All that, plus proof beyond example tests where the domain needs
  it (property tests, fuzzing, golden vectors, a matrix of platforms).

You are not running the tests. Say "has tests", not "tests pass", unless the
host's CI status shows a result you can cite.

### 5. Docs (10)

Past the README: can a user or contributor find the answer without reading
the source?

Look at: API doc comments on public items; a docs folder, guides, examples
that match the current API; CHANGELOG; CONTRIBUTING; architecture or design
notes.

- **2:** No docs past the README, or docs for an older API.
- **5:** Some doc comments and an example or two. No changelog. Gaps on the
  main types.
- **8:** Public API documented, examples that match the code, a changelog
  that is kept up.
- **10:** All that, plus design notes that explain why, and docs a machine
  checks (doc tests, link checks).

### 6. Upkeep (10)

Is someone looking after it, and is it safe to depend on?

Look at: last commit and commits in the last twelve months; releases and
tags; a lockfile; dependency count and age; pinned toolchain; Dependabot or
Renovate; open issues and how old; an "archived" or "unmaintained" notice.

- **2:** Abandoned with known breakage, or archived.
- **5:** Quiet but whole: no recent work, nothing known broken. Or active but
  careless (no releases, no lockfile, stale dependencies).
- **8:** Regular commits or a finished and stable state that says so,
  tagged releases, dependencies kept current.
- **10:** All that, plus automation that keeps it so, and a clear policy
  (versions supported, security contact).

A finished small tool that needs no commits is not abandoned. Judge whether
it still works with today's toolchain as far as its files show, not how often
it changes. If one repo has no history you can see, mark this round not
judged for all.

## Ad hoc rounds

Add one to three. Take them from what this field's domain makes important and
the standard rounds do not reach. Examples (each holds for three or more
repos of the kind as well as for two):

| Field | Ad hoc round |
|---|---|
| Two parsers or codecs | Speed and allocation (read the hot loop; cite benchmarks if the repo ships results) |
| Two project templates | Time to start from it (how much must you delete or rename) |
| Two services | Operability (config, health checks, logging, graceful stop) |
| Two CLIs | Command-line manners (help text, exit codes, stdin/stdout use) |
| Two libraries | API shape (how hard is wrong use; how much must a caller know) |
| Two ports of one program in different languages | Faithfulness to the original and to the language's idiom |
| Anything a user will deploy | Security posture (input handling, secrets, unsafe code) |

For each ad hoc round, write three anchors (2, 5, 8) in the report before you
score, in the same style as above. An ad hoc round with no anchors is a
feeling with a number on it.

## Shifting weights for a focus

When the user gives a focus, move weight toward the rounds that serve it and
say what you moved. Keep every judged round at 5 or more, so that no round
becomes decoration. Example, focus "which one would I put in production":
Proof 25, Upkeep 20, Talent 20, Craft 15, Security posture (ad hoc) 10,
First impression 5, Docs 5.
