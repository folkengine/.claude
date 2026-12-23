---
name: plastic
description: Audit how easy a repository is to install and use — its plasticity. Checks for one obvious front door (a self-documenting Makefile whose targets do the basic jobs), docs and Makefile that agree in both directions, a short clone-to-first-success path whose prerequisites match the version pins, a clear first real use, and knobs (Make variables, env vars, flags) instead of source edits. Writes a re-runnable docs/PLASTIC_AUDIT.md with anchored scores, then offers each fix one at a time. Use when the user types `/plastic`, `/plastic run`, or `/plastic <path>`, or asks "how easy is this to install", "can a newcomer get this running", "is the README still right", "do the make targets match the docs", "check the Makefile", "is this simple to set up and use", "audit onboarding / getting started / developer experience", or "what would trip up a new contributor", even if they never say plastic. Do NOT trigger for scaffolding a repo or adding missing playbook files (that is /dev-playbook), for "is this repo safe to install" (that is /trustmebro), for running the app to see a change (that is /showme or /run), or for public API design (that is /reusability).
---

# /plastic

A repo is **plastic** when it bends easily to the person using it. A newcomer
can install it and use it without guessing. A regular can change how it runs
without editing source. The audit answers one question:

> **How far does a newcomer get by following only what the repo tells them,
> and where do they have to guess?**

Four principles:

- **Docs and implementation agree in both directions.** A documented command
  that does not work is a *broken promise*, the worst finding, because the
  reader trusted the docs and lost. A target that works but that no doc
  mentions is a *hidden feature*: nobody can use what they cannot find.
- **The Makefile is the front door.** Each basic job has one target, and
  `make help` lists every target with a one-line purpose. A repo that uses
  another runner (just, npm scripts) can keep it; the Makefile wraps it.
- **Anchored scores, prose verdict.** Six dimensions, each scored 1–5 against
  the fixed anchors in `references/anchors.md`. Never average them into one
  number. The headline is the newcomer walk: steps, guesses, broken promises.
- **Evidence, not opinion.** Every finding cites `file:line` or the output of a
  command. "The README is unclear" is not a finding. "README.md:40 says
  `make run`, and there is no `run` target" is.

## Modes

| Invocation | Does |
|---|---|
| `/plastic` | **Read mode.** Read the files, run the inventory script (which runs only `make help` and `make -n`, a dry run that prints steps without doing them), reason through the newcomer walk. Write the report, then offer fixes. |
| `/plastic run` | Everything above, plus the **real newcomer walk** in a scratch copy: the documented install, build and test steps run for real. Slower, but proves the steps work. |
| `/plastic <path>` / `/plastic run <path>` | The same, for another repo or one member of a workspace. |

Read mode is the default because it is fast and changes nothing. Suggest run
mode in the report when read mode could not settle a question (for example, a
step whose success depends on a tool version).

## Method

### 1. Orient

Read the newcomer's docs: `README*`, `INSTALL*`, `CONTRIBUTING*`, and
`CLAUDE.md` / `AGENTS.md` (they often hold the real commands). Then read the
Makefile, the manifests (`Cargo.toml`, `package.json`, `pyproject.toml`, …),
and the CI workflow. CI is the ground truth for what actually builds; when CI
and the README disagree, the README is usually the stale one.

Classify the repo's **kind**. The kind decides what "first real use" means
and which basic jobs it needs:

| Kind | First real use | Basic jobs it needs |
|---|---|---|
| Library | The install line (`cargo add x`, `pip install x`, `npm i x`) and the shortest example that runs | help, build, test, lint, fmt, docs, clean |
| Binary (CLI / TUI) | Run it from a clone and from an install; `--help` works and matches the README | the above plus run, install |
| Service | Start it, with required config and env vars and their defaults; how to tell it is up (port, health check) | the above plus run |
| Web app | Serve it locally and open the URL; build it for deploy | the above plus run (serve) |
| Workspace | One front door at the root; what each member is for | the above, at the root |

Every kind is better with a `install-tools` or `doctor` target that installs or
checks the prerequisites, and one target that runs the full gate.

If the Makefile has `default: ayce`, the repo follows the dev-playbook Makefile
contract. Its target names are fixed: never propose renaming them. Missing
playbook files (licenses, CI, Dependabot) belong to `/dev-playbook update`, not
to this audit; mention it in one line if they are missing.

### 2. Run the inventory script

```bash
python3 <skill-dir>/scripts/inventory.py <repo>            # markdown
python3 <skill-dir>/scripts/inventory.py <repo> --json     # same data as JSON
```

It never writes to the repo and never builds. It checks:

- **Make, both directions:** every target with its purpose line, `make help`,
  a dry run of each target, `make` commands and `./bin` / `scripts/` paths
  named in the docs, and Make variables the docs set that the Makefile never
  reads.
- **Cargo commands in the docs**, against `cargo metadata`: a missing
  example, binary or feature; an example whose `required-features` the
  command does not turn on; a bare `cargo run` with no binary; `cargo make`
  with no `Makefile.toml`; a documented `cargo test` that runs fewer features
  than `make test`; and third-party subcommands (`cargo deny`) the docs assume.
- **Env vars:** ones the docs set that nothing reads, and ones the code reads
  that no primary doc names (hidden knobs).
- **What a fresh clone gets:** doc links to missing files, setup files on disk
  that git ignores (often through a *global* gitignore, so they exist only on
  the author's machine), and whether each lockfile is tracked.
- **Paths that leave the repo:** `../sibling` paths in the Makefile, scripts
  and manifests, which work only where that sibling is checked out.
- Tool pins, `$(shell …)` calls, absolute paths, other task runners, and the
  README's install and usage sections.

Read all of it. Then close its gaps yourself:

- **It refuses commands that might write.** Even a dry run makes `make` start
  commands (`$(shell …)`, `+` lines, `$(MAKE)` lines), so the script gives make
  a shell that runs only commands known to read. The report lists each refused
  command. Read it. If it only reads, re-run with `--allow-shell '<command>'`,
  copied exactly. A dry run marked `unclear` failed after a refusal: that is
  not evidence that the target is broken.
- **It will not start make** if the Makefile could get around that shell
  (`$(eval …)`, `$(file …)`, `override SHELL`, an include named by a variable).
  Read the lines it names. If they are harmless, re-run with
  `--trust-makefile`. If not, leave make unrun and say so in the report.
- **That shell is a guard, not a sandbox.** For a repo the user does not trust,
  use `--no-run` and suggest `/trustmebro` first.
- **Commands outside make and cargo are yours to check:** `npm run z` needs
  script `z`, `python -m x` needs module `x`, and an app flag the docs show
  (`--variant plo`) must exist in the CLI definition.
- **One problem often sits in several files.** When you find one (a feature that
  is gone, an old command), search the whole repo for it (`git grep`) and read
  the neighbours of the file, such as the other guides with the same name
  prefix. List every file in the finding, so the fix covers all of them.
- **"Other docs" hits are leads, not findings.** An EPIC or plan that names a
  target it intends to add is not a broken promise. A how-to or quick-start
  guide under `docs/` that a reader would follow is. Open each hit before you
  decide.
- **A purpose line can be wrong.** Compare each documented purpose with what
  `make -n` shows the target doing.

### Look for the silent gaps

The worst problems do not fail loudly. Look for each of these on purpose:

- **A documented feature that does nothing.** A config file, env var or flag
  that the docs describe, but that nothing reads. Find where the code loads it
  (`Config::load`, the clap definition, `env::var`). No caller means the docs
  promise a knob that is not there.
- **A command that silently does less.** A test command that runs 0 tests and
  still says ok (a filter that matches nothing, a feature-gated module). A
  plain `cargo test` that skips most of the suite. A gate (`make ayce`) that
  is weaker than CI, so it passes locally and fails in CI.
- **Files that exist only on the author's machine.** Setup files ignored by
  git, an untracked lockfile in an app (a fresh clone resolves newer, untested
  versions, worst with git dependencies on a branch), a sibling checkout.
- **Docs written for the author.** A step that assumes a tool, a folder layout
  or an env var the author has and a newcomer does not.
- **A default target with side effects.** A bare `make` that runs
  `cargo clean`, rewrites files with a formatter, or needs network or secrets.

### 3. Walk the newcomer path

This is the core evidence. Pretend you have just cloned the repo and know
nothing else. Follow the primary docs top to bottom, doing only what they say.
For each step, record:

- the command, and where it is documented (`file:line`);
- what happens: in read mode, what the dry run and the recipe show; in run
  mode, the exit code, the wall time, and the first error line;
- the **guess** you needed, if any. A guess is anything the docs do not say
  but you needed: an unlisted tool, a version that is only in a pin file,
  which of two commands to use, the order of steps, an env var, or what
  success looks like.

Stop at the first real use for the repo's kind. The headline numbers are
**steps**, **guesses**, and **broken promises**.

Then do a short second walk as a **regular who wants a variation**. Pick 2–3
variations that are normal for the kind: other features, a release build, one
test only, a different port or config path, a different toolchain. For each,
is there a documented knob, an undocumented knob, or only a source edit?

### 4. Run mode only: the real walk

Copy the repo to a scratch folder and work only there. Leave out build output
(`target/`, `node_modules/`, `.venv/`, `dist/`) so the walk starts clean, the
way a fresh clone does.

Before each step, read what it will do (`make -n`, the script source). Run the
steps that stay inside the scratch copy. Dependency downloads are fine. **Do
not run** a step that writes outside the scratch copy (`cargo install`, global
npm or pip, brew, sudo, anything under `~`), publishes, pushes, deploys, tags,
opens a browser, or sends data off the machine. Record such a step as "not
run: writes outside the copy" and judge it from its source.

Read the output of each step, not just its exit code. A test step that runs 0
tests and exits 0 is a broken promise. A step that passes only because of
something on this machine (a tool, a sibling folder, a global config) is a
guess the docs owe the reader.

Put a timeout on each step. If a step runs over 10 minutes, stop it and record
that. Slowness the docs do not warn about is itself a finding. Delete the
scratch copy when done.

### 5. Score

Read `references/anchors.md`. Score each of the six dimensions (Front door,
Agreement, Install path, Use path, Simplicity, Flexibility) with an integer.
If the repo sits between two anchors, take the lower one and say why. Quote
the matched anchor next to the score and cite the evidence. If a previous
audit exists, add a one-line `Δ` note to each score that changed.

### 6. Write the report

Write `<docs>/PLASTIC_AUDIT.md`, where `<docs>` is the repo's docs folder
(`docs/` if it exists, otherwise the repo root). Fill every slot of
`references/report-template.md`. The file is refreshed in place on each run so
that its history diffs cleanly: write a fresh header, and keep any
`## Notes (human)` section exactly as it was.

**The first screen answers the question.** The verdict, then the blockers in
the order a newcomer hits them, each with what happens, where, and its fix.
Scores come after. The long tables (the walk, the target inventory) go last,
as evidence. A reader who stops after the blockers should know what to fix
first.

Give every finding an ID (`P-1`, `P-2`, …), a dimension, the evidence, the
smallest fix, and whether it can be fixed here.

Your message to the user follows the same order: answer their question in
plain words first, then the top blockers, then the scores in one line.

### 7. Offer the fixes

Read `references/fixes.md`: it says what each kind of fix looks like. List the
fixable findings in one short block, so the user sees how many questions will
come. Then ask with AskUserQuestion, one question per finding, up to four
questions per call. Each question names the file, the change, and the reason.
The options are "Fix (Recommended)" and "Skip". Where there are two honest
fixes (correct the doc, or add the target the doc promises), offer those two
instead.

Rules for fixing:

- **Make the smallest change that closes the finding.** Fix only the findings
  the user picked.
- **Never rename or remove an existing target, and never change what a target
  does.** Scripts, CI and muscle memory depend on them. A misleading target is
  fixed in its docs. A target that looks dead is reported, not deleted.
- **Edit README lines; do not rewrite README sections.** The prose belongs to
  the author.
- **Fix every copy.** Before you mark a finding Fixed, search the repo for the
  same problem again. Fix each copy the finding covers, and name any you leave
  and why.
- **Take versions from the repo's pins, never from memory.**
- **Follow the repo's own change rules.** If its `CLAUDE.md` asks for a version
  bump or a changelog entry for this kind of change, do it. Docs-only edits are
  often exempt; say which rule you applied.

After fixing, re-run the inventory script, `make help`, and `make -n` on each
changed target. Update the report: mark each finding Fixed or Skipped, and
fill `## Fixes applied`. Then print the git commands for the user to run.
Never run a state-changing git command yourself.

## Common mistakes

| Mistake | Fix |
|---|---|
| Treating every "other docs" hit as a broken promise | Plans and history name future targets. Open each hit; only a guide a reader would follow counts |
| Fixing two of four guides that name the same dead feature | Search the repo for the problem first; list every file in the finding |
| Checking only what the script checks | The script covers make, cargo, env vars and tracked files. You check other commands, app flags, and config files the code must load |
| Trusting that a documented config file works | Find the code that loads it. No caller means a broken promise |
| Reading only exit codes in run mode | "0 tests, ok" is a failure. Read the output |
| Opening the report with the score table | Verdict and blockers first; tables last |
| Calling the README "unclear" | Name the step, the line, and the guess it forces |
| Running steps in the real repo during `/plastic run` | Always a scratch copy, without build output |
| Running a step that installs globally | Read it first; record it as "not run" and judge it from source |
| Averaging the six scores | No overall number. The verdict is the newcomer walk, in prose |
| Renaming a target to match the docs | Never. Fix the doc, or add an alias target if the user picks that |
| Proposing a Makefile rewrite | Small, separate fixes the user can pick one by one |
| Losing `## Notes (human)` on refresh | Keep it exactly, every time |
| Demanding targets the kind does not need | A library needs no `run`; judge basic jobs by the kind table |
