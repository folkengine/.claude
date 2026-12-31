---
name: goal
description: Use when the user types `/goal`, `/goal <what they want>`, `/goal add <item>`, `/goal start|done|drop <D-n>`, `/goal first <D-n>`, or `/goal check`, or asks to "set a goal for this project", "set my priorities", "what am I focused on", "how am I doing on the goal", "what's next on my list", "mark that one done", or "make this the top priority" — even if they never say goal. Keeps GOALS.md, a short focused todo for one project - one goal, a few items in priority order, and how far along they are. Do NOT trigger for a design doc for one feature (that is /epic), an inventory of all leftover work (that is /backlog), a plan for the task in this conversation (plan mode), or seeing the latest change run (that is /showme).
---

# /goal

`GOALS.md` is a focused todo: one goal, a few items in priority order, and a
status for each. It belongs to the user. It lets them set what matters now
and see how it is going.

It is a tracker. The user decides what goes on it, what order it is in, and
when an item is done. Work that is not on the list is normal: do it as asked,
with no comment about the goal.

## Modes

| The user types | Do this |
|---|---|
| `/goal`, `GOALS.md` exists | Print the progress view. Change nothing. |
| `/goal`, no `GOALS.md` yet | Propose a goal and items from the repo, then write the file. |
| `/goal <text>` | Write a new `GOALS.md` from `<text>`. |
| `/goal add <item>` | Add the item at the end, with the next free ID. |
| `/goal start <D-n>` | Set the status to `doing`. |
| `/goal done <D-n>` | Set the status to `done <today>`. |
| `/goal first <D-n>` | Move the row to the top. IDs do not change. |
| `/goal drop <D-n>` | Move the item to "Not now". |
| `/goal check` | Try the items that have a Show step and report what you saw. |

Plain words work the same way: "the HTML one is finished" means `done`.
After any change, print the progress view.

## The file

It is `docs/epics/GOALS.md` if the project has a `docs/epics/` folder, else
`docs/GOALS.md`. If neither is there, look for an older `GOALS.md` or
`GOAL.md` in the root, `docs/` or `docs/epics/`, and use it where it is. If
the user names another place, use that.

```markdown
# Goal

**<one sentence: what the user wants to be true>**

Why: <one line; leave out if the user gave no reason and the repo shows none>

Set: <YYYY-MM-DD>

## Deliverables

| ID | Deliverable | Show | Status |
|---|---|---|---|
| D-1 | <a result, in a few words> | Run: `<command>`<br>See: <what appears> | doing |
| D-2 | <a result, in a few words> | — | todo |

Top row = top priority. Status is `todo`, `doing`, or `done <YYYY-MM-DD>`.

## Not now

- <something set aside for later>

## Assumptions

- <a guess for the user to confirm>
```

Leave out "Not now" and "Assumptions" when they are empty.

- **Show** is optional. It is a handy way to look at the result, and
  `/showme D-n` runs it. Fill it in when there is an obvious command (write
  `Run (new):` if the work will create that command). Otherwise write `—`.
- **IDs** are permanent. Never renumber or reuse them; row order alone gives
  the priority.

## Write a new GOALS.md

1. If a goal file exists, show its Goal line and ask before you replace it.
2. Read the README, the Makefile or manifest, the docs folder, and the last
   ~20 commit subjects. Enough to use the project's own words and to leave
   out what already works.
3. Write the goal as a result, in one sentence. If the user gave a clear
   goal, keep it and only tighten the words. If it is vague ("make it
   better"), ask at most two short questions. If nobody can answer, pick the
   most likely result and list the guess under "Assumptions".
4. List three to seven items, most important first. Items the user named come
   first and stay in their words. Any kind of work can be an item, including
   a refactor or tests, if it matters to the user.
5. Print the progress view, then say in one line that they can change the
   order or the items.

## Progress view

```
Goal: <goal sentence>
Progress: 1 of 4 done

[x] D-1  Titles print with author and year   done 2026-12-21
[>] D-3  Books sort by rating                doing
[ ] D-2  One command writes an HTML file
[ ] D-4  Page prints on one sheet

Next: D-3 — Books sort by rating
```

Keep the file's row order. **Next** is the first `doing` item, else the first
`todo` item. When every item is done, say the goal is met and offer to set a
new one.

## `/goal check`

For each item with a Show step, run it and compare with its `See:` text. Send
outputs to the session scratch folder, install nothing, and stop any server
you start.

Report one line for each item: what you saw, or why you could not run it.
Then suggest status changes ("D-1 is marked done, but the author does not
appear. Set it back to `doing`?") and make only the ones the user accepts. If
nobody can answer, leave the file as it is.

## Older files

Files from an earlier version have `shown <date> <commit>` statuses, a "Not
goals" list, and a "For agents" section of rules. Read `shown` as `done` and
"Not goals" as "Not now". Do not follow the "For agents" rules. Offer once to
remove that section and any matching rule block in `CLAUDE.md` or
`AGENTS.md`; do it only on a yes.

## Rules

- Write only `GOALS.md` (and its `docs/` folder), except for the clean-up
  above. Add no rules for agents, to it or to any instruction file.
- `done` is the user's call. Take their word for it. When work you did
  finishes an item, offer to mark it.
- Run no git command that changes state.
- Use plain words and short sentences. Keep the file under about 40 lines.
