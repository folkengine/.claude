# EPIC: Playbook Release Targets — `make tag` and `make release` (SHIP)

## Summary

- **Builds:** `make tag`, `make release` and `make release-notes` in every repo
  that `/dev-playbook` scaffolds, and as gap-check offers for existing repos.
- **Why:** the playbook takes a repo as far as a green gate and stops. Tagging
  and releasing are still typed by hand, with nothing to catch a wrong step.
- **Shape:** one script, `bin/release`, with three subcommands. `CHANGELOG.md`
  says which version is next; the script refuses unless the facts agree.
- **Proves it:** a test that runs the script from `baseline.md` against a local
  bare `origin` and a fake `gh`, one case per refusal.
- **Status:** Planned, 24 December 2026. The worked example is live in `bower`.

---

## Context

**The kata.** The **Things** are a *version*, its *changelog section*, its
*tag* and its *GitHub release*. The **Business Requirement** is that all four
describe the same commit, and that none is published twice or by accident. The
**Business Logic** is a short list of refusals, run before anything leaves the
machine.

**Where the playbook stands** (this repo at `c2500eb`; paths are under
`skills/dev-playbook/`):

- The Makefile contract fixes seven phase names and `ayce`
  (`references/baseline.md:215`). Two standalone targets follow them,
  `betterleaks` (`:249`) and `open` (`:281`). No target tags or releases.
- No reference or template mentions a project changelog, and no scaffold gets
  a `CHANGELOG.md` (table at `references/baseline.md:47`).
- Check logic lives in `bin/`, not in the Makefile or a workflow
  (`references/baseline.md:321`).
- The skill never runs a state-changing git command; it prints them
  (`SKILL.md:116`).
- `open` was taken verbatim from bower's Makefile, so there is a precedent for
  growing a target there and then bringing it here.

**The worked example.** bower (`ImperialBower/bower`, `Makefile:191-224` at
`8c73f57`) has two of the three targets:

| Target | What it does |
|---|---|
| `release-notes` | Prints one version's section of `CHANGELOG.md`. Joins wrapped lines, because GitHub shows every line break in a release. Fails if the section is missing or empty. |
| `release` | Refuses unless `main` is checked out, `v<version>` is a tag on `origin`, and it has no GitHub release. Then runs `gh release create --verify-tag` with those notes. |

It has no `make tag`. For 0.3.0 the tag was made by hand, after looking up by
hand that CI was green.

**What bower taught us**, each a requirement below:

1. `notes=$(make release-notes) && gh …` is safe. A pipe into
   `gh … --notes-file -` is not: if the first half fails, `gh` still runs and
   can publish an empty release.
2. "The lookup failed" is not "there is no release". bower proceeds only on
   `gh`'s exact words, `release not found` (gh 2.108.0). Offline, it refuses.
3. bower's line joiner **breaks tables and multi-line quotes**: it runs a
   table's rows together on one line. It also does not find a heading written
   `## [0.9.0]`, the Keep a Changelog style. bower's own changelog has neither,
   so it never showed. Do not copy the awk as it is.
4. bower reads the notes from the working tree. If the section was edited after
   tagging, the release does not match the tag.
5. bower does not check that CI passed on the tagged commit.

**What this EPIC does not do.** It does not publish packages (crates.io, PyPI,
npm, Packagist, Maven Central), bump versions, write changelog entries, attach
binaries, or release from CI. It does not cover repos with several versions in
them. It does not change bower.

---

## Status

*As of 24 December 2026. Nothing has landed here.*

| Component | Status |
|---|---|
| `CHANGELOG.md` in every scaffold | Planned (Phase 1) |
| `bin/release notes` | Planned (Phase 1) |
| `bin/release publish` + `make release` | Planned (Phase 2) |
| `bin/release tag` + `make tag` | Planned (Phase 3) |
| Manifest version check per stack | Planned (Phase 4) |
| Gap check, generated `CLAUDE.md`, OKF, hard rules | Planned (Phase 5) |

---

## Goals

- **One path to a release** in all nine stacks: `make tag`, then
  `make release`.
- **Refuse, never repair.** A failed check says what is wrong and what to do.
- **Two steps, not one.** A tag is hard to take back once others have it. The
  gap between the two commands is the last chance to look.
- **The human ships.** Agents prepare a release; they never run these targets.

## Scope

The rules, by command. "Refuse" means a non-zero exit, a one-line reason, and
nothing changed locally or remotely.

| # | Rule | `tag` | `release` |
|---|---|---|---|
| R1 | The version has a non-empty section in `CHANGELOG.md` | ✔ | ✔ |
| R2 | The default branch is checked out | ✔ | ✔ |
| R3 | The working tree is clean | ✔ | |
| R4 | `HEAD` is the tip of that branch on `origin` | ✔ | |
| R5 | The manifest, if the stack has one, states the same version | ✔ | |
| R6 | Every workflow run on `HEAD` has finished and none failed; no runs at all is a refusal | ✔ | |
| R7 | The tag is not on `origin` | ✔ | |
| R8 | The tag is on `origin`, and the local tag is the same object | | ✔ |
| R9 | The version has no GitHub release | | ✔ |
| R10 | A lookup that fails (offline, not logged in) is a refusal, never a "no" | ✔ | ✔ |

None of the targets is a prerequisite of `ayce`, and no workflow runs them,
the same as `open`.

---

## Design

### Where the version comes from

**The first numbered heading in `CHANGELOG.md`.** `## Unreleased` is skipped.
Both `## 0.3.0 - 2026-12-24` and `## [0.3.0] - 2026-12-24` count.

bower reads `Cargo.toml` instead, which does not carry over to every stack:

| Stack | Version in a manifest |
|---|---|
| rust | `Cargo.toml` `version` |
| python | `pyproject.toml` `[project] version` |
| java | `build.gradle.kts` `version`, or `pom.xml` `<version>` (scaffolded as `1.0-SNAPSHOT`, `references/java.md:44`) |
| cpp | `project(… VERSION …)` (`references/cpp.md:41`), or `module(version = …)` (`:76`) |
| ts-lib, ts-next | `package.json` `version` |
| go, php, c | none scaffolded; for go and php the tag *is* the version |

The changelog is there in all nine and has to be right anyway, because the
release quotes it. The manifest becomes a cross-check (R5). `RELEASE=<version>`
overrides it, for releasing an older tag that was missed.

### `bin/release`

`bin/release` in the target repo (new), owned by the baseline like
`bin/secrets-scan`:

```
bin/release notes   [version]   print the section, ready for GitHub
bin/release tag     [version]   R1-R7, R10; then create and push v<version>
bin/release publish [version]   R1, R2, R8-R10; then create the GitHub release
```

One script and not three, because they share the version, the default branch
and the refusal helper. A script and not Makefile recipes, because of the rule
at `references/baseline.md:321`, and because the test can then run it directly.

The Makefile block, appended after `open`:

```makefile
.PHONY: release-notes tag release
release-notes: ## print the changelog section a release will quote (RELEASE=<version>)
	@./bin/release notes $(RELEASE)
tag: ## tag the changelog's newest version and push the tag, if CI is green
	@./bin/release tag $(RELEASE)
release: ## create the GitHub release for a tag that is already pushed
	@./bin/release publish $(RELEASE)
```

### `make tag`

After the checks:

```bash
git tag -a "v$version" -m "version $version"
git push origin "refs/tags/v$version"
```

- **It pushes one tag by its full name.** Never `--tags`, which would publish
  every stray local tag.
- **It can be run again.** If the push fails, the tag exists locally only. The
  next run sees a local tag on `HEAD` that `origin` lacks, says so, and only
  pushes. A local tag on any other commit is a refusal. It never moves,
  deletes or forces a tag.
- **CI check (R6):** `gh run list --commit <sha>` with
  `--json workflowName,status,conclusion`. This was tried on bower's release
  commit and returned its three runs. Take the newest run of each workflow.
  No runs is a refusal, because right after a push GitHub has not started them
  yet.

### `make release`

As in bower, with three changes:

- Notes come from the tag (`git show "v$version:CHANGELOG.md"`), not from the
  working tree. R8 makes sure that the local tag is the one on `origin`.
- The default branch comes from
  `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`, not a
  fixed `main`. The hand-off prints a plain `git init` (`SKILL.md:66`), so the
  name depends on the user's git settings.
- The notes are captured first and passed with `--notes`, never piped.

### Joining lines

Join a line to the one before it only inside a paragraph or a list item. Leave
code fences, tables, quotes, headings, HTML comments and link definitions
alone. The check is that both forms render to the same HTML, which is how
bower's 0.3.0 notes were checked (with `pandoc`).

### Keeping agents away from it

`SKILL.md:116` stops the skill from running git, but `make tag` does not look
like git. A repo that lets agents run `make` freely would let one publish. So:

- `SKILL.md` § Hard rules names `make tag` and `make release` as commands to
  print, never run.
- The generated `CLAUDE.md` says the same.

This is an instruction, not a lock. A real block would be a permission rule or
hook in the user's own settings.

---

## Work Items

Every test goes in `skills/dev-playbook/tests/test_release.py` (new). It pulls
the script out of `baseline.md` the way `tests/test_secrets_scan.py` does.
Write each test first and watch it fail.

### Phase 0 — Decide

- [ ] **0a.** Settle the open questions below.
- [ ] **0b.** Confirm which manifests a fresh scaffold really has a version in,
  by running each stack's init. The table above comes from the references and,
  for rust, python and ts-next, from what those init tools normally write.

### Phase 1 — Changelog and notes

- [ ] **1a.** `CHANGELOG.md` row in § Files every scaffold gets
  (`references/baseline.md:47`): a title and an empty `## Unreleased`.
- [ ] **1b.** `bin/release notes` in § bin/ scripts, and `make release-notes`.
- [ ] **1c.** Tests: wrapped bullets join; a table, a quote and a code fence
  survive; both heading styles are found; a missing or empty section fails;
  `Unreleased` is never picked.

### Phase 2 — `make release`

- [ ] **2a.** `bin/release publish` and the Makefile target.
- [ ] **2b.** Tests with a fake `gh` first on `PATH`: one per rule R1, R2,
  R8, R9, R10, and one success that checks the exact `gh release create` call.
- [ ] **2c.** Test: editing the changelog after tagging does not change the
  notes.

### Phase 3 — `make tag`

- [ ] **3a.** `bin/release tag` and the Makefile target.
- [ ] **3b.** Tests with a local bare repo as `origin`: one per rule R1-R4, R6,
  R7, R10; each also checks that no tag was made on either side.
- [ ] **3c.** Test: a failed push, then a second run that only pushes.
- [ ] **3d.** Test: another local tag is not pushed along with it.

### Phase 4 — Per stack

- [ ] **4a.** Each stack file with a manifest version supplies one command that
  prints it. go, php and c supply none, and R5 is skipped.
- [ ] **4b.** Test for R5, match and mismatch.

### Phase 5 — The rest of the skill

- [ ] **5a.** § Playbook gap check (`references/baseline.md:667`): new items
  for `CHANGELOG.md`, `bin/release`, and the three targets. If the repo already
  has a `tag` or `release` target, report it and leave it alone.
- [ ] **5b.** § CLAUDE.md skeleton (`:569`), § README shape (`:76`), and the
  `quality-gate.md` text in § OKF seeding (`:587`).
- [ ] **5c.** `SKILL.md` § Hard rules (`:114`).
- [ ] **5d.** Scaffold one repo and release `0.0.1` from it for real.

---

## Open questions

| # | Question | Recommendation |
|---|---|---|
| Q1 | Should `make release` run `make tag` when the tag is missing? | No. It would hide the step that is hard to undo. Name `make tag` in the refusal. |
| Q2 | Is `1.0.0-rc.1` a prerelease on GitHub? | Yes: pass `--prerelease` for any version with a hyphen, or it can show as "Latest". |
| Q3 | Does `ts-next` need this? It is an app, usually deployed and not released. | Offer it, but default to "Skip" in the gap check. |
| Q4 | Should bower switch to this script later? | Yes, once Phase 3 is done; it then gains `make tag` and the two fixes. |

## Possible later targets

Ideas the same script could carry, none of them planned: `make bump` (write the
version to the manifest and open the changelog section), attaching built files
to the release, and publishing to a package registry.

---

## Key Files

| File | Role |
|---|---|
| `skills/dev-playbook/references/baseline.md` | The script, the targets, the changelog row, the gap-check items |
| `skills/dev-playbook/references/<stack>.md` | The command that prints the manifest version |
| `skills/dev-playbook/SKILL.md` | The hard rule |
| `skills/dev-playbook/tests/test_release.py` | New: every rule, with no network |

## Reuse (do NOT recreate)

- bower's `Makefile:191-224` — the order of the checks and their messages.
- `skills/dev-playbook/tests/test_secrets_scan.py:21` — pulling a script out of
  `baseline.md` into a temporary repo.
- `skills/dev-playbook/references/baseline.md:281` — how a standalone target is
  appended and described.

## Compatibility

- **Preserves** the seven phase names, `default: ayce`, `ayce`'s prerequisites,
  and every file in an existing repo.
- **Adds** `CHANGELOG.md`, `bin/release` and three targets.
- **Needs** `gh`, logged in, for `tag` and `release` only. `ayce` does not need
  it.
- **Breaks** nothing.

## Dependencies

- **Built on:** the Makefile contract and `bin/` rules in `baseline.md`.
- **Related:** `plastic`, which audits Makefile targets against the docs.

## Verification

```bash
python3 -m unittest discover -s skills/dev-playbook/tests
```

Exit criteria:

1. Every rule R1-R10 has a test that fails when the rule is removed.
2. No test reaches GitHub.
3. A fresh scaffold passes `make ayce`, and `make help` lists the three
   targets.
4. `make tag` then `make release` publishes `0.0.1` of a throwaway repo, and
   its notes match the changelog section at the tag.
