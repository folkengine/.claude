---
name: showme
description: Use when the user types /showme or /showme <thing> (a function, file, commit, or a GOALS.md deliverable ID such as D-1), or says "show me how it looks", "let me see it working", "what does it look like now", "show me the result" about the latest change — even if they never say showme. Shows the change by actually running it (rendered output, a running app, or a tiny demo for library code) as a quick personal check. Do NOT trigger for showing the diff or the code itself, a summary of changes (that is /debrief), slides (/presentation), or a test run or code review.
---

# /showme

The user wants to **see the result** of the latest change — real output, a
rendered file, a running app — not an explanation of the code and not a test
run. It is a personal check. Keep it quick and keep the report short.

**Workspace:** the session scratchpad folder the environment names; if there
is none, `mktemp -d`. Use a fresh `showme-<n>/` subfolder per run. Below,
`<ws>` means that subfolder.

## 1. Find the change

In this order, first hit wins:

1. `/showme D-n` — a deliverable ID from `GOALS.md` (written by `/goal`).
   Look at `docs/epics/GOALS.md`, then `docs/GOALS.md`; first hit wins. If
   neither is there, an older file may be: `GOALS.md` or `GOAL.md` in the
   root, in `docs/` or in `docs/epics/`. Go to "Show a deliverable" below.
2. `/showme <thing>` — the function, file, or commit the user named.
3. Uncommitted changes: `git status --porcelain` and `git diff HEAD`,
   **including untracked files**. If they touch only docs or config, show
   the rendered doc or the short diff and stop.
4. The latest commit **that changes code**. Walk back past commits that
   touch only docs, backlog, changelog, or config — at most 10 commits. If
   none of those changes code, follow "Nothing to run" below.

Read the diff only far enough to know what behavior changed and who would
see it.

## 2. Pick the view

Show the change **through the public surface**, the way a user of the
code would meet it. **Always prefer something the user can look at.**
Pick the first that fits:

- **The project can produce something visual** (PDF, SVG, PNG, HTML, a
  chart) — even when the change itself is in logic, not in the renderer:
  render through it. Design the input so the difference is **visible on the
  page** (e.g. number each item, so a swap or overwrite shows), and render
  **before and after** as two files side by side (`<ws>/out/before.pdf`,
  `<ws>/out/after.pdf`). Output goes in `<ws>` (e.g. `lilypond -o
  <ws>/out/after after.ly`). **Look at the files yourself** (read the PDF
  or image) to confirm the difference shows before you report. Then open
  them: `open` on macOS, `xdg-open` on Linux; in a headless or remote
  session, only give the paths. In the report, say in one line where on
  the page to look.
- **It is an app** (web, CLI, TUI, desktop): hand off to the built-in
  `run` skill, point it at the changed behavior, and restate the Rules
  below to it. Report in the showme shape, not `run`'s. Stop any server
  you started once it has been shown.
- **It is a library or logic change with no visual output anywhere in the
  project**: write a tiny throwaway demo in `<ws>`
  that calls the public API with an input that hits the change, run it,
  and show the output. Pick the input that makes the change obvious (the
  edge case the fix is about). Show **before → after** when that is
  clearer: `mkdir -p <ws>/before && git archive <base> | tar -x -C <ws>/before`,
  where `<base>` is `<commit>^` for a shown commit and `HEAD` for
  uncommitted changes. Never check out, and never `git worktree add`.

Rust: a scratch crate in `<ws>` with a `path =` dependency on the project
crate and `CARGO_TARGET_DIR` inside `<ws>`. Follow the user's Rust rules in
demo code too (e.g. helpers in an `impl` block). Private functions are not
reachable, and that is the point: show what the public API now does.

**Re-running the existing tests is not a view.** Tests say "it passes";
the user asked "how does it look". Use them only if there is truly
nothing else to show, and say so.

## Show a deliverable (`/showme D-n`)

If the row in `GOALS.md` has a Show step, it says what to run and what to
look for, so there is no view to pick. Read the row for that ID. If its Show
cell is `—`, take the deliverable text as `<thing>` and pick a view as in
step 2.

- **Run:** do its `Run:` step as written. It goes through the public
  surface on purpose; do not swap in a different command or a test run.
- **Keep the project clean.** If the step writes files (`make html`, an
  `--out` flag), send the output to `<ws>` with the project's own knob. If
  it has none, copy the work tree to `<ws>` (tracked and untracked files,
  not `.git`) and run it there.
- **See:** compare what appeared with the `See:` text. Look at rendered
  files yourself before you report. If the step needs a person (a print
  preview, a click), do the part you can, open the file, and say what is
  left for the user to look at.
- **Report** in the shape below. The Showing line is
  `D-n — <deliverable text>`. `Looks right: yes` only if the `See:` result
  appeared; quote the part that did or did not.
- The Run command does not exist yet → say the deliverable is not built,
  and stop. No goal file in any of those places, or no such ID → say so, and stop.
- Do not edit `GOALS.md`. If it looks right, mention `/goal done D-n`.

## 3. Report

Exactly this shape, nothing more:

```
**Showing:** <what changed, at most ~12 words> (<commit or "uncommitted">)
_(skipped <n> non-code commit(s))_        ← only if step 1.4 walked back
<the opened files' absolute paths + one line on where to look — or the output, trimmed to the part that shows the change>
**Looks right:** yes / no — <one line why>
_Also changed: <one line>_                ← only if there were unrelated changes
```

Keep the **Showing** line short: no setup details, no input description.
If the shown commit is not HEAD because you walked back in step 1.4,
always add the skipped line; `<n>` counts only the commits newer than the
shown one. When the user named the thing, mention no skipped commits.

No code walkthrough, no list of commands you ran, no test summary, and **no
commit commands** — showme changes no project files, even where a project's
instructions ask for a commit block after every change.

## Rules

- **Never edit project files.** Demo code, inputs, and outputs go only in
  `<ws>`. Run tools with their working folder in `<ws>` or with an explicit
  output flag, so nothing lands in the project. Never run commands in the
  project root that can rewrite lockfiles (`cargo update`, `npm install`).
- **Never run a git command that changes state** (no checkout, stash,
  switch, reset, commit, worktree). Read-only git only.
- **`git status` at the end must match the start.** If it does not, say so.
- **Install nothing without asking** — no system tools, no pip/npm/cargo
  install. (A scratch crate fetching its registry dependencies is fine.)
- No commits, no docs, no new tests. This is a look, not a check-in.
- **Nothing to run** (docs or config only, within the walk-back): say so,
  show the rendered doc or the short diff, stop.
- **A tool is missing** (e.g. LilyPond, a browser): say which one, and show
  the closest thing you can without it (e.g. the source text it would
  render).
- **Several unrelated changes**: show the main one; list the others in the
  `_Also changed_` line.
- **The demo fails or looks wrong**: report it as `**Looks right:** no`
  with the output. Do not fix project code — that is the user's next call.
