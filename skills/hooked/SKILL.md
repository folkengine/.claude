---
name: hooked
description: Evaluate where Claude Code hooks would help a workflow or a skill, and where they would not. Reads a skill, a CLAUDE.md, a command file, a way of working described in words, or the whole project; checks which hooks are really registered and whether the hooks a skill says it relies on are running; then sorts every rule into ADD a hook, FIX a broken one, OK, ELSEWHERE (permission rule, git hook, CI) or LEAVE as text, each with the event, matcher, cost, and a draft that was tested by hand. Use when the user types `/hooked`, `/hooked <skill|path>`, or `/hooked check`, or asks "should this be a hook", "could a hook do this", "where could I use hooks here", "which of my CLAUDE.md rules should be hooks", "Claude keeps forgetting to do X", "make sure X always happens", "audit my hooks", "is this hook even running", "why does my skill's hook not fire", or "add hooks to this skill", even if they never say hooked. Do NOT trigger for writing one hook the user has already specified, or for other settings.json edits (that is /update-config), for hooks inside a Claude Code mod (that is /plugin-authoring), for git pre-commit setup alone, or for React hooks.
---

# /hooked

A line in a skill or a CLAUDE.md is a **request**: it works when the model
reads it, remembers it, and chooses to follow it. A hook is a **mechanism**:
Claude Code runs it at a fixed moment, whether or not the model remembers.
This skill answers one question about a workflow or a skill:

> **Which of these rules must hold even when the model forgets, and is a hook
> the right mechanism for each one?**

Four principles:

- **Saying no is half the job.** Most rules should stay as text. A hook that
  fires on every tool call to enforce a matter of taste costs time on every
  call and blocks honest work. Report the rules you turned down, and why: that
  is what makes the rest of the report believable.
- **A hook that is not registered is worse than no hook.** A skill that says
  "a hook enforces this" makes the user stop watching. If the hook is not
  registered, nothing enforces it. Check before you believe any claim.
- **Evidence, not opinion.** Every finding quotes the rule with `file:line`,
  or cites the inventory. Every draft is run against sample input before you
  show it.
- **Nothing is registered without a yes.** A hook runs a command with the
  user's full permissions, on every matching event, in every session it
  covers. A bad one can block all work. You propose; the user decides, one
  hook at a time.

## Modes

| Invocation | Target |
|---|---|
| `/hooked` | The project: its instruction files (`CLAUDE.md`, `AGENTS.md`), its settings, and every hook claim in its skills. |
| `/hooked <skill or path>` | One skill folder, command file, or instruction file. |
| `/hooked <workflow in words>` | A way of working the user describes, or "this session": the corrections they had to repeat in this conversation. |
| `/hooked check` | Health only: what is registered, what is broken, what is claimed but not running. No new candidates. |

A skill name resolves to its folder. Look in the project first (`skills/`,
`.claude/skills/`), then `~/.claude/skills/`. If the source and the installed
copy both exist, audit the source and say which copy is installed.

## Method

### 1. Read the target

Read all of it, not just the top: the SKILL.md, its bundled scripts, and the
files it points to. For a project, read each instruction file. For a workflow
in words, restate it as a numbered list of steps and rules, and use that list
as the target.

### 2. Run the inventory

```bash
python3 <skill-dir>/scripts/hook_inventory.py <target ...>            # markdown
python3 <skill-dir>/scripts/hook_inventory.py --json <target ...>     # same data as JSON
```

Add `--project <dir>` to audit another project. The script never writes and
never runs a hook. It reports:

1. **Registered hooks** from user, project, local and managed settings, and
   from enabled plugins: event, matcher, command, and whether the command's
   file exists and can run.
2. **Hooks declared in skill or agent frontmatter.**
3. **Hook scripts on disk**, and whether anything registers each one. A copy
   in the repo and a copy in `~/.claude/hooks` are compared: `DIFFERENT
   (drift)` means the installed one is not the one in the repo.
4. **Hook claims**: lines in skills and instruction files that name a hook
   script, and whether that script is registered, and on the event the file
   says.
5. **Problems it can see**: a missing or non-executable file, an event name
   it does not know (a typo never fires and never errors), a hot event with no
   matcher, and a project hook whose files git does not track (a global
   gitignore that hides `.claude/` means a "shared" hook reaches nobody else).
6. **Rule signals**: lines in the target whose wording often marks a rule a
   hook could carry (`never`, `after you edit`, `before you finish`, `every
   turn`). These are leads. Most will stay as text.

Then close its gaps yourself:

- **It does not run hooks.** "Registered and the file exists" does not mean
  "works". For a hook the target depends on, read the script, and test it the
  way step 6 tests a draft.
- **It matches claims by script name.** A skill can rely on a hook without
  naming a file ("the guard blocks this"). Read for those.
- **It reads wording, not meaning.** A rule stated softly ("we format with
  ruff") is still a rule. A line with `never` in it can be a description.
- **Sections 1 to 5 describe this machine.** A skill that ships to other
  people has to say how its hook gets registered there.

In `/hooked check`, stop after this step and report sections 1 to 5 as
findings (see step 7).

### 3. List the rules

Write down each rule and each fixed step the target depends on, with its
`file:line`. Use the signals as a start, then add what they missed. Merge
copies of the same rule. Leave out description, examples and background.

Every rule on the list gets a verdict in the report. A rule you drop without
saying so is a rule the user will assume you checked.

### 4. Decide where each rule belongs

Take each rule down this ladder. The first rung that fits wins.

| # | The rule is… | It belongs in | Why not a hook |
|---|---|---|---|
| 1 | A fixed tool, path or command pattern to allow, deny or ask about | A **permission rule** in settings | Simpler, visible in `/permissions`, and it is the documented way to enforce allow and deny. A hook earns its place only when the decision needs logic: a flag file, the size of a diff, the content of a file. |
| 2 | A rule that binds humans too (commit format, tests before merge) | A **git hook or CI** | A Claude hook covers only Claude. You may add one as an early warning. It is not the gate. |
| 3 | The same context in every session | **CLAUDE.md** | It is loaded anyway. A hook fits only when the content is computed (today's branch, a file that changes) or must be said again to survive a long session. |
| 4 | A check or action a script can decide, tied to a moment Claude Code knows | A **hook** | |
| 5 | A judgment that must not be skipped | A **prompt or agent hook**, or a Stop hook that asks for evidence | It costs a model call each time it fires. Say so, and offer rung 6 as the cheap choice. |
| 6 | Taste, advice, how to think | **Text**, where it is | A script cannot judge it. |

For each rule that reaches rung 4 or 5, answer five questions. Write the
answers in the report; they are the evidence for the verdict.

1. **Moment.** Which event fires at the right time, and what matcher narrows
   it? Read `references/events.md`. If no event fits, it is not a hook.
2. **Decidable.** Can a script decide from the event's input alone (the tool
   name, the command, the file path, the prompt)? If the answer depends on
   intent or on what was said earlier, a command hook cannot know it. The
   honest options are: ask the human instead of denying, record the state in a
   flag file that the hook reads, or leave the rule as text.
3. **Miss cost.** What breaks when the model forgets once? "A push went out
   unread" is a reason for a hook. "One reply was a little long" is not.
4. **Fire cost.** How often does the event fire, times how long the handler
   runs? `PreToolUse` and `PostToolUse` fire on every tool call, and
   `UserPromptSubmit` on every turn. A twelve-minute test suite does not
   belong on an edit; it belongs on Stop, on a git hook, or in CI.
5. **Misfire cost.** What happens when it fires wrongly? Who can get past a
   wrong block, and how? Decide the direction on purpose: *fail open* (on doubt,
   allow) for convenience hooks, *fail closed* (on doubt, block) only for the
   few rules where a miss is worse than a stall.

**ADD** only when questions 1 and 2 are a clear yes and the miss cost is
larger than the fire cost plus the misfire cost. When it is close, the verdict
is LEAVE, with the reason.

### 5. Design each ADD

Read `references/patterns.md` for the usual shapes and their traps. Then fix:

- **Event and matcher.** As narrow as the rule allows.
- **Handler.** A `command` handler unless the rule needs judgment.
- **Where it lives.** This decides who it affects:

  | Place | Reaches | Use for |
  |---|---|---|
  | `~/.claude/settings.json` | every project of this user | personal habits and modes |
  | `.claude/settings.json` | everyone who uses the repo, if git tracks the file | team rules |
  | `.claude/settings.local.json` | this user, this repo | trying a hook out |
  | Skill or subagent frontmatter | only while that skill or subagent is active | a rule that belongs to the skill; it travels with the skill, so there is no install step to forget |
  | Plugin `hooks/hooks.json` | wherever the plugin is on | a skill that ships in a plugin |

- **What it says.** A block must tell the model why, and what to do instead.
  A bare "denied" makes the model try a way around it.
- **The way out.** How the human turns it off or lets one action through.

**For a skill, prefer frontmatter hooks** when the rule holds only while the
skill runs. Use a flag file plus a hook in settings when the rule is a *mode*
that must outlive the session (it is on until the user turns it off). That
second shape needs an install step, so the skill must check its own
registration and say plainly when the hook is missing.

Hooks change between Claude Code versions. Before you write config, confirm
the event name, the matcher and the output fields in the current docs
(`https://code.claude.com/docs/en/hooks`), or ask the `claude-code-guide`
agent. `references/events.md` is a map with a date on it, not the source.

### 6. Draft and test

Write each draft hook script to a scratch folder, not to its final place. Run
it by hand with sample input on stdin, at least twice: once with input that
must trigger it, once with input that must not.

```bash
printf '%s' '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git push origin main"}}' \
  | ./draft-hook.sh; echo "exit=$?"
```

Show the commands and what came back. A draft you did not run is a guess;
label it "not tested" and say why. For a hook that reads state (a flag file, a
git diff), test it in a scratch copy, never against the user's real repo
state.

### 7. Report

Fill `references/report-template.md`. Report in the chat. Write a file
(`<docs>/HOOKED.md`) only when the user asks for one.

Each rule gets one verdict:

| Verdict | Meaning |
|---|---|
| **FIX** | A hook exists or is claimed, and it is not doing its job: not registered, file missing, wrong event or matcher, drifted copy, typo in the event name. |
| **ADD** | A new hook is worth its cost. Comes with the five answers and a tested draft. |
| **OK** | A hook already covers this, and it is registered and sound. |
| **ELSEWHERE** | It should be enforced, but not by a Claude hook. Name the place (permission rule, git hook, CI, CLAUDE.md) and give the line to add. |
| **LEAVE** | It stays as text. Give the reason in a few words. |

Order: FIX first (the user is unprotected right now), then ADD, then
ELSEWHERE, then the short table of LEAVE and OK. The first line of the report
is the count of each verdict. A reader who stops after the FIX block knows
what is broken today.

### 8. Offer the changes

List the FIX and ADD items in one short block, so the user sees how many
questions will come. Then ask with AskUserQuestion, one question per item, up
to four per call. Each question names the hook, the file it goes into, and
what it will do. The options are "Add it (Recommended)" and "Skip". Where two
honest choices exist (a hook, or a permission rule), offer those two.

Rules for changing things:

- **Register only what the user picked.** Use the `update-config` skill to
  edit a settings file: merge into the existing `hooks` block, and never
  replace another hook.
- **Put the script in place before you register it,** and make it executable.
  A registered command with no file fails on every event.
- **Do not rewrite the skill's prose.** When a hook takes over a rule, change
  the one line that states it, so the text says the hook enforces it and what
  to do when the hook is missing.
- **Tell the user how to check it took.** `/hooks` lists what is loaded. An
  open session normally picks up a settings edit by itself; if `/hooks` does
  not show the new hook, start a new session.
- **Never register a hook in a shared file (`.claude/settings.json`) without
  saying that it will run for everyone on the repo.**

After the changes, run the inventory again and show that each FIX is gone.
Print any git commands for the user to run; do not run them.

## Common mistakes

| Mistake | Fix |
|---|---|
| Recommending a hook for every `never` and `always` | Take each rule down the ladder. Most land on LEAVE or ELSEWHERE |
| Believing a skill that says "a hook enforces this" | Check section 4 of the inventory. Not registered means not enforced |
| A PreToolUse hook to block a fixed command or path | That is a permission rule. Hook only when the decision needs logic |
| A slow command on PostToolUse | Per-file and fast on the edit; the slow check goes to Stop, a git hook or CI |
| A Stop hook that blocks with no loop guard | Read `stop_hook_active` from stdin and exit 0 when it is true |
| A Stop hook that runs a check on every turn, even a question | Exit early when nothing changed (no diff, no flag) |
| Denying what the script cannot decide | Ask the human instead, or leave it as text |
| A block message that only says no | Say why, and what to do instead |
| Treating Bash matching as a wall | A command string has many spellings. A guard is a seatbelt, not a sandbox; say so |
| Static text injected by a SessionStart hook | That is CLAUDE.md |
| Registering the hook, then reporting | Report, ask, then register only what was picked |
| Showing a draft that was never run | Pipe sample input into it; show the exit code |
| Dropping the rules that got a no | Every rule gets a verdict, with a reason |
| Writing config from memory | Check the event and fields against the current docs first |
