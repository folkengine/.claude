# Report template

Fill every slot. Leave out a section only when it has no rows, and then say
so in the first line's counts (`0 to fix`). Keep the IDs stable within a run:
`H-1`, `H-2`, … in the order the items appear.

```markdown
# Hooked: <target>

**<n> to fix · <n> to add · <n> belong elsewhere · <n> stay as text · <n> already fine**

<Two or three plain sentences. What is broken today, if anything. What is
worth adding. What the user should not bother with.>

## Fix first

### H-1 · FIX · <short name>
- **Claim:** "<the line that says a hook does this>" (`file:line`)
- **Reality:** <what the inventory shows: not registered / file missing /
  wrong event / drifted copy>
- **Effect today:** <what is not being enforced right now>
- **Fix:** <the exact change: the settings file, the block to add>

## Add

### H-2 · ADD · <short name>
- **Rule:** "<quoted rule>" (`file:line`)
- **Moment:** <event> · matcher `<matcher>`
- **Decidable:** <what the script reads to decide>
- **Miss cost:** <what breaks when the model forgets>
- **Fire cost:** <how often it fires, how long it runs>
- **Misfire cost:** <what a wrong fire does; fail open or closed; the way out>
- **Lives in:** <settings file, or skill frontmatter> (<who it reaches>)
- **Draft:**
  <config block, and the script if there is one>
- **Tested:** <the commands you ran and the exit codes, or "not tested: why">

## Belongs elsewhere

| ID | Rule | Where | Put it in | Why not a hook |
|---|---|---|---|---|
| H-3 | "<rule>" (`file:line`) | permission rule | `"deny": ["Read(/.env)"]` in `.claude/settings.json` | fixed path, no logic |

## Stays as text

| ID | Rule | Why |
|---|---|---|
| H-4 | "<rule>" (`file:line`) | judgment; a script cannot decide it |

## Already fine

| ID | Rule | Hook |
|---|---|---|
| H-5 | "<rule>" (`file:line`) | user `UserPromptSubmit` → `~/.claude/hooks/lang-mode.sh` |

## What is registered now

<The registered-hooks table from the inventory, cut to what matters for this
target. Note anything odd: a hot event with no matcher, a plugin hook that
overlaps a proposed one.>

## Not checked

<What you could not verify: a hook you did not run, a docs fact you could not
confirm, another machine's settings.>
```

For `/hooked check`, use only: the first line, the summary, **Fix first**,
**Already fine**, **What is registered now**, and **Not checked**.
