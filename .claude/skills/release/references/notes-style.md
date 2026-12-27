# Release notes: house style

The notes are for a person who uses these skills and wants to know what
is new. They are not a commit log.

## Shape

```markdown
<One opening sentence: how many of what, and the dates the work spans.>

## New skills

- [name](https://github.com/folkengine/.claude/blob/vX.Y.Z/skills/name/SKILL.md) — <what it does, one or two sentences.>

## Updated skills

- [name](https://github.com/folkengine/.claude/blob/vX.Y.Z/skills/name/SKILL.md) — <what a user of the skill will notice.>

## New commands

## New hooks

## New EPIC

- [EPIC: Title](https://github.com/folkengine/.claude/blob/vX.Y.Z/docs/EPIC_Title.md) — <what it plans, one or two sentences.> Status: <its status line>.

## Tooling

- [`file`](https://github.com/folkengine/.claude/blob/vX.Y.Z/file) — <what it is for.>

**Full changelog:** https://github.com/folkengine/.claude/compare/vA.B.C...vX.Y.Z
```

The title is separate: `vX.Y.Z: <a few words>`. Name the main thing
("v0.0.4: eight new skills", "v0.0.5: rusty, and a status line"). No
full stop.

## Rules

- **One line per item.** A dash, the linked name, an em dash, the
  sentence.
- **Pin every link to the new tag** (`/blob/vX.Y.Z/…`), never to `main`.
  The link must still show this release's file after the file changes.
  `release.py plan` prints the link base.
- **Say what it does, not when to trigger it.** A skill's frontmatter
  description lists trigger phrases. Leave those out. Write what the
  skill does for the person who runs it, and name the file it writes
  when it writes one.
- **Updated skills: say what changed for the user.** "Adds an `md` mode
  that prints the summary in one block to paste into a pull request",
  not "updated SKILL.md".
- **Plain words, short sentences, active voice.** Present tense.
- **A link to a real run is welcome** when one exists and is public
  ("Here's a run of it on pkcore"). Never invent one, and never link to
  something private.
- **Headings only for groups that have items.** Use the singular when
  there is one ("New skill", "New EPIC").
- **Order:** new skills, updated skills, removed skills, new commands,
  new hooks, new EPICs and docs, tooling. Inside a group, the order of
  the commits, oldest first.
- **Leave out** the README's own skill list, files of test evidence, and
  anything that changes nothing for a reader.
- **Removed or renamed skills get their own line**, with what to use in
  its place. That line is the reason a release is a minor bump.
- **The full-changelog line is last**, in bold, with the compare link
  that the plan prints.

## Worked example: v0.0.4

Title: `v0.0.4: eight new skills`

```markdown
Eight new skills and one new EPIC, all added between 24 November and 24 December 2026.

## New skills

- [algocide](https://github.com/folkengine/.claude/blob/v0.0.4/skills/algocide/SKILL.md) — Finds the algorithms and data structures that hide in a codebase and turns them into practice exercises, with links to matching Exercism problems.
- [trustmebro](https://github.com/folkengine/.claude/blob/v0.0.4/skills/trustmebro/SKILL.md) — Answers "can I trust this repo?" before you clone, install, or run it. Scans for malware, install hooks, AI-agent traps, leaked secrets, and bad dependencies inside a throwaway locked-down container, then writes `SECURITY_AUDIT.md` with a plain verdict.
- [showme](https://github.com/folkengine/.claude/blob/v0.0.4/skills/showme/SKILL.md) — Shows the latest change by running it: rendered output, a running app, or a tiny demo for library code. Also accepts a `GOALS.md` deliverable ID such as `D-1`.
- [plastic](https://github.com/folkengine/.claude/blob/v0.0.4/skills/plastic/SKILL.md) — Audits how easy a repo is to install and use. Checks the Makefile front door, that docs and Makefile agree, the clone-to-first-success path, and the knobs. Writes `docs/PLASTIC_AUDIT.md` with scores, then offers each fix one at a time. Here's a [run of it on pkcore](https://github.com/ImperialBower/pkcore/blob/main/docs/PLASTIC_AUDIT.md).

## New EPIC

- [EPIC: Playbook Release Targets](https://github.com/folkengine/.claude/blob/v0.0.4/docs/EPIC_Playbook_Release_Targets.md) — Plans `make tag`, `make release`, and `make release-notes` for every repo that `/dev-playbook` scaffolds, driven by one `bin/release` script that refuses unless `CHANGELOG.md` and the repo state agree. Status: Planned.

**Full changelog:** https://github.com/folkengine/.claude/compare/v0.0.3...v0.0.4
```

(Four of the eight skill lines are shown. The real release lists all
eight.)
