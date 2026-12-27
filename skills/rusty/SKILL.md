---
name: rusty
description: Audit how a repository uses its programming language version. Reads every version pin (rust-toolchain, rust-version / MSRV, edition, requires-python, .python-version, maven.compiler.release, Gradle toolchain, CI, Dockerfiles), looks up the latest stable release live, and finds the places in the code where a language or standard-library feature it does not use yet would make it faster, shorter, safer, or drop a dependency. Splits the findings into what the current version floor already allows and what a version bump would unlock, and says what that bump costs. Writes a re-runnable report to docs/analysis/ANALYSIS_Language_Version.md with file:line evidence, anchored ranks and a TODO checklist. Times its top speed findings before and after in a throwaway copy, so speed claims come with numbers. Covers Rust, Python and Java; Ruby and C++ are detected and listed as not covered yet. Use when the user types `/rusty`, `/rusty <path>`, `/rusty <language>`, `/rusty quick` or `/rusty deep`, or asks "are we on the latest Rust / Python / Java", "what would upgrading to Python 3.x / Java 25 / Rust 1.x get us", "is our MSRV holding us back", "should we bump the toolchain or the edition", "which newer language features could this code use", "modernize this code to the current language version", "what are we missing from recent releases", "is it worth moving off Java 11" — even if they never say rusty. Do NOT trigger for upgrading dependencies or libraries (that is /dev-playbook or /untangle), for doing the upgrade or applying the changes (regular coding), for SIMD or threading opportunities (that is /smimd), for a general code review (/code-review or /critique), or for a plain "which version is installed" question. Analysis only — never edits code or pins in the repo.
---

# /rusty

Find out how old the language is that a repo is written against, and where
the code would gain from features it does not use yet. The question the
report answers: **what does the language already give us, or would give us
one bump away, that this code does not use, and which of those are worth
doing?**

Five principles:

- **Look it up, never remember.** Rust ships every six weeks, Java every
  six months, Python every year. Any version number or "latest feature"
  from memory is stale by an unknown amount. The latest release and the
  release notes come from the network on every run. When a lookup fails,
  the report says so; it does not fill the gap from memory.
- **The floor decides.** The *floor* is the lowest version the code must
  work on (Rust `rust-version`, Python `requires-python`, Java `--release`).
  It is not the version on the developer's machine. A feature at or below
  the floor is **ready now**: free to use today. A feature above it **needs
  a bump**, and a bump has a cost. Every finding goes in one of these two
  buckets, and most of the value is usually in the first one.
- **Name the win, and how sure it is.** "Optimization" here means one of:
  `speed`, `less-code`, `safer`, `drops-dep`, `build`. Most language
  features are not speed wins. Never call a new spelling "faster". A speed
  claim carries its tier: *measured* (timed here, before and after, with
  the output kept in the report, or covered by a benchmark result already
  in the repo), *documented* (the release notes or the std docs state it),
  or *reasoned* (it follows from how the feature works, and nobody
  measured it here). The best speed findings get measured: a speed claim
  with no number is a guess, and the reader cannot tell a good guess from
  a bad one.
- **Anchored ranks, not gut feel.** Payoff and cost come from the fixed
  tables in `references/anchors.md`, and each finding carries the two
  numbers. That is what makes two runs comparable.
- **Restraint is a finding.** Newer is not better by itself. Features that
  were checked and rejected go in a required "Not worth it" section with
  the reason, so nobody re-litigates them next run.

Analysis only. The report is the one file this skill writes in the repo.
Never edit code, manifests, pins or CI there, and never build there.
Builds, trial patches and timing happen in a throwaway copy outside the
repo (step 6).

## Modes

| Invocation | Does |
|---|---|
| `/rusty` | Whole repo, every covered language → `<docs>/analysis/ANALYSIS_Language_Version.md` |
| `/rusty <language>` | Only `rust`, `python` or `java` |
| `/rusty <path>` | Only code under that folder; pins are still read from the whole repo |
| `/rusty quick` | Reads only: no scratch copy, no build, no timing. Speed claims stay *documented* or *reasoned* |
| `/rusty deep` | Also runs the language's own upgrade linter to turn candidates into exact counts (see the language reference), and measures every speed finding, not only the top three |

`<docs>` is the repo's docs folder (`docs/`, or wherever its design docs
live); create `analysis/` under it when missing.

The report is **refreshed in place**: one file, regenerated each run.
Keep any `## Notes (human)` section word for word. Keep `TODO-LANG-N` IDs
stable across runs: a finding that is still open keeps its number and its
checked state, a new one takes the next free number, and one that no
longer applies moves to the Superseded list. Add a `Δ` line to the header
when the floor, the latest release, or a finding's rank changed since the
last run. A scoped run refreshes only its language or path and leaves the
rest of the file as it was.

## Method

### 1. Run the survey

```bash
python3 <skill-dir>/scripts/rusty.py survey <repo>                 # everything, as markdown
python3 <skill-dir>/scripts/rusty.py survey <repo> --lang rust     # one language
python3 <skill-dir>/scripts/rusty.py survey <repo> --path src/core # one folder
python3 <skill-dir>/scripts/rusty.py survey <repo> --json          # every site, as JSON
```

It needs Python 3.11 or later. It only reads the repo, and its network
requests carry nothing about the repo. It asks which release is the
latest on every run, and keeps the release notes for twelve hours in the
user's own cache folder (`~/.cache/rusty`, or under `$XDG_CACHE_HOME`),
which it uses only when nobody else can write to it. The "Lookups" list
at the end of its output says, per URL, `live`, `cache`, or `failed`:
copy that into the report header. It prints, per language:

- **Pins:** every place a version is stated, with `file:line` and a role
  (`floor`, `toolchain`, `ci`, `lint`, `image`, `edition`).
- **Standing:** the floor, what developers build with, the latest stable
  release and where that came from, the gap, and the end-of-life date of
  the floor when the source gives one. For Java, the newest LTS as well.
- **Remarks on the pins:** pins that disagree, a floor no CI job tests, a
  missing floor, floating channels.
- **Release notes for the gap:** saved to files outside the repo, with an
  outline. These are the source of truth for the "needs a bump" bucket.
- **Candidate sites:** hits of the feature catalog (`catalog/<lang>.toml`),
  sorted into `ready`, `bump`, and the other buckets, with example sites,
  the count of places that already use the new form, and the linter rule
  that finds the idiom exactly.
- **Breaks or warns:** code that newer releases remove or deprecate.
- **Free with the upgrade:** runtime and compiler gains that need no code
  change.

If the script cannot run, do its job by hand: the language reference
lists the pin files and the lookup URLs.

### 2. Settle the floor

Read the pins table and the remarks before anything else.

- **No floor declared:** that is finding number one. Work out the real
  floor from CI's lowest version, the container image, or the toolchain
  pin, say which you used, and recommend declaring it.
- **Pins disagree:** each disagreement is a finding of its own. A lint
  target below the floor hides the linter's upgrade hints; one above it
  lets in code the floor rejects.
- **Who is on the floor:** decide if the repo is an application (the team
  picks the version, so a bump costs a few config lines) or a library with
  outside users (a bump cuts some of them off). The cost of every bump
  finding hangs on this. Look for a stated support policy in the README,
  CONTRIBUTING, or the CI matrix.
- **A minor language:** a few script files with no pin of their own get
  one line under Coverage, not a section, unless the user asked about that
  language.

Then read `references/<language>.md` for each covered language. It says
what the floor means there, what a bump costs, and which "modern" rewrites
are traps.

### 3. Read the notes for the gap

The catalog is a seed, not the limit. Open the saved release notes and
read them with this repo's domain in mind: a bit-twiddling engine cares
about new integer methods, a service about concurrency and I/O, a CLI
about start-up time. Add findings for features the catalog does not know.
When the survey says the catalog stops before the latest release, this
step is the only cover for the newest versions: do it fully.

Read the compatibility and deprecation sections too. Anything there that
touches this code goes under "What the bump costs".

### 4. Find where speed matters

A speed finding needs a hot path. Look for benchmark targets, perf
folders, profiles, an existing performance or parallelism audit, and
numbers quoted in docs. Read the results that are already there first:
they say where to look, and they are the numbers the team already
trusts. A candidate that sits on a hot path with a `speed` win moves up.
The same candidate in cold code is a `less-code` finding at best, and
the report says so.

### 5. Check the candidates

Pattern hits are candidates, not findings. For each feature with hits:

1. Open enough sites to judge: all of them when there are few, a spread
   across the top files when there are many.
2. Drop the false hits, and say in the finding how many of the hits are
   real ("7 of the 12 hits qualify").
3. Read the catalog's note: it names the usual reason a site does not
   qualify (a changed meaning, a missing trait, an API that only looks
   the same).
4. For `drops-dep`, prove the dependency can really go: no other use in
   the code, and no other dependency that pulls it in anyway.
5. Note what is already adopted. "Used 33 times, 6 old sites left" is a
   clean-up; "never used" is a decision.
6. Count again before you quote a number. The survey matches one line at
   a time, so a call that the formatter split over two lines can be
   missed. A count in the report is either re-counted with a multi-line
   search (`rg -U`) or written as "at least N". A reader who finds site
   N+1 stops trusting the other numbers.

Then walk the "look by hand" list from the survey against the hot paths
from step 4.

### 6. Measure the top speed findings

Time the best speed candidates before and after: at most three, the ones
on the hottest paths. (`quick` skips this step. `deep` measures them
all.) Pick the three before you start, and write them down. An idea that
comes up while timing does not get a fourth measurement: it gets a line
under "Not worth it" or "Seen on the way" that says it was not measured.
Without that cap one measurement breeds the next, and the run takes half
an hour. Make the copy first:

```bash
python3 <skill-dir>/scripts/rusty.py scratch <repo>   # prints the path of a private throwaway copy
```

- **Work only in the copy.** The user's tree is not built, patched or
  timed. They may have a build running there, and a half-applied patch
  is the one thing an analysis must never leave behind.
- **Use the version the finding is about.** A ready-now finding is timed
  on the floor or the pinned toolchain, because that is what the code
  runs on. A needs-a-bump finding is timed on the old and the new
  version when both are installed. Do not install a toolchain to make a
  measurement possible.
- **Time the real thing.** Use the repo's own benchmark when it covers
  the site: it is the harness the team trusts. If none does, write a
  small harness in the copy that calls the real function with realistic
  inputs. A toy loop that only looks like the code proves nothing about
  the code.
- **Before and after, same session, several passes.** Give the best or
  the median and the spread. A gain inside the spread is "no gain", and
  that is a result: the finding drops to `less-code` or to "Not worth
  it", with the numbers.
- **Time the code you recommend.** The patch in the finding and the
  patch behind the number are the same patch. If you settle on another
  form after timing, time that form, or say that the number belongs to a
  variant.
- **Check that the answers stay the same.** Run the tests that cover the
  changed code, and compare old and new over many inputs, the edge ones
  included (empty, zero, the largest value, the type's default). Report
  any difference in the finding. Sometimes the difference is the fix;
  sometimes it is the trap. Watch most for a crash that turns into a
  quiet value: if the old code panicked on a bad input and the new code
  returns something, follow that value to the public caller. When it
  looks like a real answer there (a rank, a price, an index of a real
  entry), say so in plain words and recommend the form that keeps the
  bad input visible (`None`, an error). A quiet wrong answer is worse
  than the crash it replaced.
- **Keep the receipts.** Each measurement gets a block under
  "Measurements" in the report: machine and toolchain, the trial patch
  as a diff, the exact command, and the raw output lines that the
  numbers come from. Copy each number into the findings digit for digit
  from such a line. A number with no saved output behind it is
  *reasoned*, not *measured*: the next reader cannot check it. The same
  goes for any count that a trial run produced ("all 2,598,960 hands
  agree", "39 warnings"): it is a result, so it shows its command and
  its output line. So save
  the output of every timing command to a file in the scratch copy as
  you go; you cannot quote later what you did not keep.
- **Stay inside ten minutes on the clock** for building and timing in
  all. Note the time when the first build starts. When ten minutes are
  gone, stop and write up what you have. When the toolchain is missing,
  the first build will not fit, or the project does not build in the
  copy, write "not measured: <reason>" with the command that would
  measure it. That line is worth more than a number from a rushed
  harness.
- **Look at the load first** (`uptime`). On a busy machine take the
  fastest pass, not the median, and say so in the setup line.
- **Building runs the repo's own build scripts.** That is fine in the
  user's own project. In a repo they have only just cloned from someone
  else, do not build: work as in `quick` and say why.

While timing you may see a larger speed gain that has nothing to do with
the language version: work whose result is thrown away, a slow algorithm,
a crash on an edge input. Do not hide it, and do not dress it up as a
version finding. Give it a few lines under "Seen on the way", at most
three items, each with its `file:line` and its number when you have one.

Delete the scratch copy when you are done.

### 7. Cost the bump

Write one "What the bump costs" block per language that has bump
findings:

- the lowest version that unlocks the findings worth having (bump to
  that, not to "latest" by reflex; for Java, land on an LTS unless the
  team already tracks every release),
- every pin that has to change, from the survey's table: this is the
  checklist of files to touch,
- who gets cut off, from step 2,
- what breaks or warns on the way, from the survey and the notes,
- what the dependencies need: their own floors, wheels for the new
  version, the framework's minimum.

A bump that only buys taste findings is not worth recommending. Say so.
Separate the two dials where the language has two: raising the toolchain
or runtime (free gains, nobody cut off) is not the same as raising the
floor.

### 8. Rank and write

Rank with `references/anchors.md`: payoff 3 to 1, cost 1 to 3, both
quoted. Order by payoff, then by cost. Payoff-1 findings go to "Not worth
it", or into one bundled "turn on lint X" TODO when a linter can fix them
all automatically.

When the user names what they care about ("speed first, then cleanup"),
that order rules the TL;DR and the order inside each bucket: their first
question gets the first answer. The two buckets stay, because "can I do
this today" is still the fact that decides the work.

Give each finding the lowest version that it needs, and keep that apart
from the floor you recommend. "Needs 3.10; I recommend a floor of 3.11
because production already runs it" is two facts. "Needs 3.11" would be
wrong, and the reader who checks it will see that.

Fill `references/report-template.md`, every required slot. Then check
the form of what you wrote:

```bash
python3 <skill-dir>/scripts/rusty.py check-report <repo> <path of the report>
```

It lists a code sample that would not parse when pasted, a `file:line`
that points nowhere, a missing section, a measurement block with no
output or no patch, a fourth measurement, and a report that grew too
long. Fix what it lists and run it again until it is clean. It checks
form only: whether a finding is true and worth doing is still yours to
judge.

Then tell the user in a few lines: where the repo stands, the top three
moves, and the path of the report.

## Languages

| Language | Reference | State |
|---|---|---|
| Rust | `references/rust.md` | covered |
| Python | `references/python.md` | covered |
| Java | `references/java.md` | covered |
| Ruby | `references/todo-languages.md` | TODO: detected, pins and latest release shown, no analysis |
| C++ | `references/todo-languages.md` | TODO: detected, pins shown, no analysis |

When the repo holds Ruby or C++, list it under Coverage as not covered
yet, with the pins the survey found. Do not improvise findings for it: a
half-checked language reads as a checked one.

## Common mistakes

| Mistake | Fix |
|---|---|
| Naming the latest version from memory | It comes from the survey's lookup, with the source and the date in the header |
| Treating the developer's toolchain as the floor | The floor is the declared minimum; the toolchain is a separate row |
| Calling a syntax feature an "optimization" without naming the win | Every finding names its win kind, and a speed claim names its tier |
| Counting pattern hits as findings | Open the sites; report how many qualify |
| A speed number with no command and output behind it | Put the receipts under "Measurements", or call the claim *reasoned* |
| A fourth and fifth measurement because the first three were interesting | Three, picked up front; the rest get one line that says "not measured" |
| A 500-line report | Aim for 300 lines; cut code for minor findings and output that carries no number |
| A fix that turns a crash on bad input into a real-looking value | Follow the value to the public caller; recommend the form that returns `None` or an error |
| A bundled "small cleanups" finding with no win named | A bundle is a finding: it names its win like any other |
| Building or patching inside the user's repo to measure | `rusty.py scratch` makes the copy; the repo gets the report and nothing else |
| A faster replacement that answers differently on an edge input | Compare old and new on edge inputs before you recommend it; report the difference |
| Recommending "bump to latest" | Recommend the lowest version that unlocks the findings worth having, with its cost |
| Listing preview, incubator or nightly features as findings | Stable and final only; the rest is one line under "Not worth it" |
| Claiming a dependency can go without checking who else pulls it in | Check the dependency tree before `drops-dep` |
| Inventing findings for Ruby or C++ | Coverage line only, until those languages are built out |
| New filename per run, or dropped human notes | Always `ANALYSIS_Language_Version.md`, refreshed in place, `## Notes (human)` kept |
| Editing the code "since it is trivial" | Analysis only; the TODO list is the hand-off |
