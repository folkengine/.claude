---
name: release
description: Cut a release of this repo (folkengine/.claude). Works out the next version from the last `vX.Y.Z` tag, checks that the repo is ready, writes release notes that list everything that changed since that tag (new skills, updated skills, commands, hooks, EPICs, tooling) in the house style with links pinned to the new tag, then makes the tag, pushes it, and publishes the GitHub release. Use when the user types `/release`, `/release minor`, `/release major`, `/release 0.1.0`, or `/release notes vX.Y.Z` (rewrite the notes of a release that exists), or asks to "cut a release", "tag a new version", "bump the version", "publish the release", "write the release notes", or "what would go in the next release". Do NOT trigger for committing or pushing a branch (that is /ship or plain git), for a summary of the current branch (that is /debrief), or for release tooling in other repos (that is /dev-playbook). Local to this repo.
---

# release

Cut a release of this repo: next version, tag, GitHub release with notes.

This repo has no version file. **The version is the newest `vX.Y.Z` tag**,
so "bump the version" means "make the next tag". A release is three
things, in this order: an annotated tag on the pushed `HEAD` of `main`,
that tag pushed to `origin`, and a GitHub release on that tag whose notes
list what changed since the tag before it.

One script does the facts and the commands, so that the numbers are never
guessed: `.claude/skills/release/release.py`. Your part is the judgment:
which bump, and notes that a person wants to read.

## Who may run the last step

Making a tag and pushing it change git state. The user's global rule
forbids that for every skill that is not named under "Exceptions" in
`~/.claude/CLAUDE.md`. Look there now.

- **`release` is listed:** after the user approves the plan in step 4,
  run the publish command yourself.
- **`release` is not listed:** do steps 1 to 4, then stop and give the
  user the one publish command to run with the `!` prefix. Do not run
  it, and do not run the three commands inside it one by one: that is
  the same thing by another road.

Never edit `~/.claude/CLAUDE.md` to add the exception yourself.

Reading is always fine: `plan`, `publish` without `--yes` (it only
prints), `git log`, `git diff`, `gh release view`.

## Modes

| Invocation | Does |
|---|---|
| `/release` | Next patch version (0.0.4 → 0.0.5) |
| `/release minor`, `/release major` | That bump |
| `/release 0.1.0` | That exact version, if it is above every tag |
| `/release notes v0.0.4` | Rewrites the title and notes of a release that exists. No tag, no push |
| "what would go in the next release" | Steps 1 to 3 only: show the draft, publish nothing |

## Steps

### 1. Plan

```bash
python3 .claude/skills/release/release.py plan [patch|minor|major|X.Y.Z]
```

It prints the last tag, the next version, the checks, the commits since
the last tag, and the changed files sorted into the groups the notes use.
Exit code 2 means a check failed.

Every check must be `ok` before a release:

| Check | When it fails |
|---|---|
| on `main` | Say so and stop. A release is cut from `main` |
| working tree clean | List what is uncommitted and stop. The tag would not hold it |
| HEAD is pushed | The user pushes `main` first. A tag on a commit that `origin` does not have publishes work nobody reviewed on the branch |
| tag not on origin yet | The version is taken. Plan the next one |

Do not work around a failed check. Tell the user which one failed and
what puts it right.

**Which bump.** The default is patch. Propose minor when the release
removes or renames a skill or changes how an existing skill is called,
because people's habits break. Never pick major by yourself. When you
propose something other than what the user typed, say why in one
sentence and let them choose.

### 2. Read what changed

The plan gives names and commit subjects. That is not enough to write a
true sentence. For each item you will list:

- **New skill:** read its `SKILL.md`. The frontmatter description is
  written to trigger the skill, not to explain it to a person.
- **Updated skill:** read the diff, `git diff <last tag>..HEAD -- skills/<name>`.
  Say what a user of the skill will notice.
- **New doc or EPIC:** read its summary and its status line.
- **Tooling:** read the file or the diff.

### 3. Write the notes

Follow `references/notes-style.md`. Read it before you write: it holds
the shape, the rules, and the last release as a worked example. In
short: a title `vX.Y.Z: <a few words>`, one opening sentence, one
section per kind of change, one line per item with a link pinned to the
new tag, and the full-changelog link last.

List every change the plan shows. Leave a group's heading out when the
group is empty. Files of test evidence (`docs/skill-evals/`, a skill's
`evals/` and `tests/`) are counted by the plan and not listed.

Save the notes to a file outside the repo, in the session's scratch
folder, so that the working tree stays clean:
`<scratch>/release-vX.Y.Z.md`.

### 4. Show the plan and get a yes

Run the publish command without `--yes`. It checks the repo and the
notes again and prints the exact commands:

```bash
python3 .claude/skills/release/release.py publish X.Y.Z \
  --title "vX.Y.Z: <a few words>" --notes-file <scratch>/release-vX.Y.Z.md
```

It refuses when the notes still hold a placeholder, leave out a new
skill, link to `main` or an old tag, or miss the changelog link. Fix the
notes and run it again.

Then show the user, in this order: the version and the commit it tags,
the title, the full notes, and the commands. Ask for a yes. A release is
public and a pushed tag is hard to take back, so typing `/release` is a
request for this plan, not approval of it.

### 5. Publish

With the yes, and when the exception allows it (see above):

```bash
python3 .claude/skills/release/release.py publish X.Y.Z \
  --title "vX.Y.Z: <a few words>" --notes-file <scratch>/release-vX.Y.Z.md --yes
```

It runs three commands and stops at the first that fails:

1. `git tag -a vX.Y.Z -m "version X.Y.Z"`
2. `git push origin vX.Y.Z` (the tag only, never a branch)
3. `gh release create vX.Y.Z --verify-tag --title … --notes-file …`

When it stops part way, it prints what is left to run. Nothing is undone
for you. Do not delete a tag to "start clean": tell the user where it
stopped and why.

### 6. Check and report

```bash
gh release view vX.Y.Z
```

Tell the user: the version, the URL of the release, and that
`bin/push` is a separate step if they also want the skills in
`~/.claude`.

## Rewriting notes of a release that exists

`/release notes vX.Y.Z`. Read the current notes (`gh release view`),
build the change list for that tag against the tag before it
(`git diff --name-status <previous>..<tag>`), write the notes by the
same style, show the old and the new side by side, and after a yes:

```bash
python3 .claude/skills/release/release.py edit X.Y.Z --notes-file <file> [--title "…"] --yes
```

This changes no git state, so it needs no exception. It still needs the
yes: it replaces public text.

## Common mistakes

| Mistake | Fix |
|---|---|
| Naming the next version from memory or from the README | It comes from `release.py plan` |
| Notes written from commit subjects alone | Read the skill or the diff; say what a user will notice |
| Links to `blob/main/…` | Pin to the new tag, so the link still shows this release's file next year |
| Pasting a skill's frontmatter description as its line | Rewrite it for a person: what it does, in one or two sentences |
| Tagging with uncommitted or unpushed work | The checks stop this; do not go around them |
| Running `git tag` and `git push` by hand when the exception is missing | Hand the user the one `publish … --yes` command |
| Deleting or moving a tag after a failed step | Never. Report where it stopped |
| Pushing `main` as part of the release | The release pushes one tag and nothing else |
