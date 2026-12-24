---
name: goal
description: Write and keep a GOALS.md for a project — one clear goal, plus a short list of deliverables that each have an exact "show" step (a command or action and what you must see), so the developer can point agents at the goal and check each deliverable with /showme. Use when the user types `/goal`, `/goal <what they want>`, `/goal check`, or `/goal brief <D-n>`, or asks to "set a goal for this project", "what are we actually trying to build here", "write down the goal and deliverables", "keep the agents on track / focused", "define done for this project", "the agents keep wandering off", "which deliverable is next", or "give me a brief I can hand to an agent" — even if they never say goal. Do NOT trigger for a design doc for one feature (that is /epic), an inventory of leftover work (that is /backlog), a plan for the task in this conversation (plan mode), or seeing the latest change run (that is /showme).
---

# /goal

Agents drift. They polish, refactor, and add things nobody asked for, because
nothing tells them what the project is **for** right now. `GOALS.md` is that
thing: one goal, and a few deliverables that a person can **look at**. A
deliverable that cannot be shown cannot be checked, so every deliverable
carries its own show step. That step is what `/showme` runs.

The file is short on purpose. An agent must be able to read it in a few
seconds at the start of every task.

## Modes

| The user types | Do this |
|---|---|
| `/goal <text>` | Write a new `GOALS.md` from `<text>`. |
| `/goal`, no `GOALS.md` yet | Propose a goal from the repo, then write `GOALS.md`. |
| `/goal`, `GOALS.md` exists | Print the status report. Change nothing. |
| `/goal check` | Run each show step, update the Status column, print the report. |
| `/goal brief <D-n>` | Print a brief the developer can paste into an agent prompt. |

The file is named `GOALS.md`. Its place depends on the project:

- The project has a `docs/epics/` folder → `docs/epics/GOALS.md`.
- It does not → `docs/GOALS.md`. Make the `docs/` folder if there is none.

Wherever this skill says `GOALS.md`, it means the file at that place. If the
developer names another place, use that.

An older version of this skill wrote `GOAL.md` in the repository root. If
there is no file at the place above, look for `GOALS.md` or `GOAL.md` in the
root, in `docs/` and in `docs/epics/`. If you find one, use it as it is, say
where it is, and offer to move and rename it. Do not move it without a yes.

There is one goal at a time. If a `GOALS.md` exists and the user gives a new
goal, show the old Goal line and ask before you replace it. The old file
stays in git history; do not keep copies.

## Write a new GOALS.md

### 1. Read the project first

Read enough to know what the project makes and how a person meets it: the
README, `CLAUDE.md` / `AGENTS.md`, the Makefile or package manifest, the docs
folder (EPICs, ROADMAP, BACKLOG), and the last ~20 commit subjects. Find the
**public surface**: the command, the page, the rendered file, or the API call
a user of this project sees. Show steps go through that surface.

Find out what already works. Run nothing risky for this; reading is enough.
A deliverable that is already true is not a deliverable. Leave it out, or
list it under "Already true" if it gives useful context.

### 2. Get the goal down to one sentence

The goal is an **outcome someone can see**, not an activity.

- Weak: "Improve the parser." "Clean up the codebase." "Add tests."
- Strong: "A person can turn a CSV of books into a printable HTML reading
  list with one command."

If `<text>` is already an outcome, use it; tighten the words only. If it is
vague ("make it better", "finish the app"), do not guess silently. Ask at
most **two** short questions (who uses it, and what they must be able to do
when it is done). If you cannot ask (no user to answer), pick the most
likely outcome from the repo, write it, and list each guess under
`## Assumptions` so the developer can correct it fast.

### 3. Cut it into deliverables

Three to seven deliverables. Each one must pass the **show test**:

1. **Someone can look at it.** Output of a command, a rendered file, a screen
   of the running app. Not "the code is cleaner".
2. **It has an exact show step.** `Run:` one command or one action that goes
   through the public surface. `See:` the exact thing that must appear: a
   line of output, a named part of a page, a number with its limit.
3. **It stands alone.** It can be shown without the later ones. Cut the work
   in thin slices from input to output ("one book shows as one HTML row"),
   not in layers ("build the data layer").
4. **It is small.** One to a few work sessions. If it is larger, split it.
5. **It moves the goal.** If you remove it and the goal is still met, it is
   not a deliverable.
6. **It fails today.** The See result must not appear before the work is
   done. Check the sample data: if the file is already in sorted order, a
   sort check on it passes with no sorting code. Then give the Run step its
   own input that makes the difference show (a shuffled file, a `9` and a
   `10` to catch text sorting).

Internal work (refactors, tests, setup) is never a deliverable by itself. It
is part of the deliverable that needs it. The one exception is a quality
target with a number that a command can show, e.g. `Run: make bench` /
`See: "parse 10k rows" under 50 ms`.

Order the deliverables so the first is the smallest thing that shows the
goal from end to end. Each later one adds one visible thing.

Write the `Run:` line with the project's real commands (check the Makefile
and manifest; do not invent a target). If the command does not exist yet
because the deliverable will create it, say so in the row: `Run (new):`.

### 4. Write "Not goals"

Three to six lines of things an agent is likely to do here that the
developer does **not** want now: tempting refactors, extra features, new
dependencies, other platforms. Take them from what you saw in the repo and
from what the user said. This list does as much focusing as the goal does.

### 5. Write the file

Use this exact shape. Keep the whole file under about 60 lines.

```markdown
# Goal

**<one sentence: who can do what, and how it shows>**

Why: <one or two lines. What this is for, or what is wrong today.>

Set: <YYYY-MM-DD>

## Deliverables

| ID | Deliverable | Show | Status |
|---|---|---|---|
| D-1 | <what a person can now do or see> | Run: `<command or action>`<br>See: <exact thing that appears> | todo |
| D-2 | … | Run (new): `…`<br>See: … | todo |

Status is `todo`, `doing`, or `shown <YYYY-MM-DD> <short commit>`.

## Not goals

- <thing not to do now>

## Assumptions

- <a guess the developer must confirm; leave this section out if there are none>

## For agents

1. Before you start a task, name the deliverable it serves (`D-n`). If it
   serves none, say so and ask before you do it.
2. Unless told otherwise, work on the first deliverable that is not `shown`.
3. A deliverable is done only when its Run step gives its See result. Check
   it with `/showme D-n`. Passing tests are not enough.
4. Do not do things in "Not goals". If one of them blocks you, stop and say so.
5. Do not edit the Goal, the Deliverables text, or Not goals. Propose the
   change to the developer.
```

### 6. Point the agents at it

A goal file nobody loads does nothing. Look for the project's agent
instruction file (`CLAUDE.md`, else `AGENTS.md`). If it does not mention
`GOALS.md`, **ask** the developer if you may add this block, and add it only
on a yes:

```markdown
## Goal

The project goal and its deliverables are in @GOALS.md. Name the deliverable
(`D-n`) a task serves before you start it.
```

In place of `@GOALS.md`, write the file's real path from the repository
root: `@docs/GOALS.md` or `@docs/epics/GOALS.md`. If the instruction file
names a goal file where no file is, say so and offer the corrected line.

If there is no instruction file, say so in the report and give the block for
the developer to place.

### 7. Report

Short. Give the Goal line, the deliverables as `D-n — name` lines, and what
to do next: `/showme D-1` when D-1 is built, `/goal brief D-1` to hand it to
an agent, `/goal check` to update the statuses. Do not repeat the whole file.

## Status report (`/goal` with a GOALS.md)

Read `GOALS.md`. Print the Goal line, then one line for each deliverable with
its status, then **Next:** the first one that is not `shown`. Change no
files. If the file does not have the shape above (no IDs, no show steps),
say which parts are missing and offer to rewrite it.

## `/goal check`

For each deliverable, run its `Run:` step and compare with `See:`.

- Run it the way `/showme` does: outputs go in the session scratch folder,
  not in the project. Install nothing. Stop any server you start.
- Result matches → `shown <today> <short HEAD commit>`. If the work tree has
  uncommitted changes, write `shown <today> uncommitted`.
- A `shown` deliverable that no longer matches → set it back to `doing` and
  say so loudly in the report. This is the most useful thing check can find.
- The command does not exist yet → leave `todo`.
- You could not run it (missing tool, needs a person to click) → do not
  change the status; say why.

Change **only** the Status column. Never mark `shown` from reading code or
from passing tests; only the show step itself counts. Then print the status
report.

## `/goal brief <D-n>`

Print this block, filled in from `GOALS.md`, for the developer to paste into
an agent prompt. An agent that gets only this block must be able to stay on
target, so include every part.

```
Project goal: <Goal line>
Your deliverable: <D-n — text>
Done when: Run `<command>` and see <See text>.
Already shown (do not rework): <IDs, or "none">
Out of scope: <the Not goals, on one line>
If the work needs something outside this deliverable, stop and report it. Do not do it.
```

## Rules

- Write only `GOALS.md` (and the instruction-file block, on a yes). Create no
  other files in the project. A new `docs/` folder for it is allowed.
- Run no git command that changes state. Do not commit `GOALS.md`; leave
  that to the developer.
- Use the project's own words for its things. Do not rename them.
- Plain words and short sentences in `GOALS.md`. Agents and tired people both
  read it.
