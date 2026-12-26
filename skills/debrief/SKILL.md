---
name: debrief
description: Bullet-point summary of what changed on the current branch versus main. Links each defect it names to its doc on GitHub. `/debrief md` gives the same list in one code block to paste into a GitHub PR. Use when the user types /debrief or `/debrief md`, or asks for a branch summary, "what's on this branch", "what did we change", "recap this branch", or "summarize my work since main".
---

# /debrief

Run `git log main..HEAD --oneline` and `git diff main...HEAD --stat` to
summarize what has changed on the current branch versus main. Output a
concise bullet-point list grouped by type (features, fixes, refactors,
tests, config/docs). Keep each bullet to one line. Leave out empty groups.

## Output

| Invocation | What you get |
|---|---|
| `/debrief` | The list as normal text in the reply. No code block, no "Generated with" line. |
| `/debrief md` | The same list in one code block, to paste into a GitHub PR. |

Both: no preamble, no trailing summary, group names in bold (not headings),
and defect links as below.

## `/debrief md`

Put the whole list in one fenced `markdown` code block, so the user can copy
the raw text into a PR description.

````
```markdown
**Fixes**
- What was wrong and is right now ([DEFECT_061](https://github.com/...)).

**Tests**
- ...

**Config/docs**
- ...

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```
````

- End the block with the "Generated with" line, unless the user's
  instructions say to leave it out.
- If the list itself needs a code fence, use four backticks for the outer one.
- One line may follow the block, only when a defect link is new on this
  branch: "The new defect links work after the merge."

## Link each defect

When a bullet names a defect (`DEFECT_061`), make the name a link to its doc
on `main`:

`[DEFECT_061](https://github.com/<owner>/<repo>/blob/main/<path>)`

- `<owner>/<repo>`: from `git remote get-url origin`. Turn an SSH address
  (`git@github.com:owner/repo.git`) into this form and drop `.git`.
- `<path>`: from `git ls-files | grep -i 'DEFECT_061'`. Use the real file
  name; never guess it.
- Always link to `main`, not to the branch. A doc that is new on this branch
  gives a 404 until the branch is merged. That is expected.
- If there is no doc for the defect, or `origin` is not on GitHub, write the
  plain name with no link.

Read-only. Never run a git command that changes state.
