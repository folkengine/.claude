# Hook patterns

The usual shapes, each with the wording that points to it, a sketch, and the
trap that catches people. Sketches are starting points: check field names
against the current docs (see `events.md`) and test every script before you
show it.

## Contents

1. Guard a command
2. Protect files
3. Tidy up after an edit
4. Gate at the end of a turn
5. A standing mode
6. Context at the start
7. Tell the human
8. A guard that lives in a skill
9. Check a subagent's work
10. Ask when the script cannot know

## 1. Guard a command

**Wording:** "never run `git push`", "do not publish", "no `rm -rf`".

**First ask:** is it a fixed pattern? Then it is a permission rule
(`"deny": ["Bash(git push *)"]`), not a hook. Use a hook only when the answer
depends on something: a flag file, the branch, the size of the diff.

```bash
#!/bin/bash
# PreToolUse, matcher "Bash"
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
[ -f "${CLAUDE_PROJECT_DIR:-.}/.claude/release-freeze" ] || exit 0   # off: allow
case "$CMD" in
  *"npm publish"*)
    echo "Release freeze is on (.claude/release-freeze). Do not publish. Tell the user the freeze blocked it." >&2
    exit 2 ;;
esac
exit 0
```

**Trap:** a command is a string with many spellings (`git -C dir push`,
`sh -c "…"`, an alias, a script that pushes). Matching catches honest
mistakes; it does not stop a determined workaround. Say "seatbelt, not
sandbox" in the report. And decide what happens when `jq` is missing: fall
back, or fail open on purpose.

## 2. Protect files

**Wording:** "never edit `migrations/`", "do not touch `.env`".

**Usually a permission rule:** `"deny": ["Edit(/.env)", "Read(/.env)"]`.

**A hook when it is conditional:** generated files that should be edited at
their source, files locked only while a flag is on.

**Trap:** `Edit|Write` does not cover Bash. `sed -i`, `>` and `tee` write
files too. Either say the hook covers the edit tools only, or add a Bash
check and accept that it is leaky.

## 3. Tidy up after an edit

**Wording:** "after you edit a Python file, run `ruff format`", "always run
prettier".

```json
{ "matcher": "Edit|Write",
  "hooks": [{ "type": "command",
    "command": "f=$(jq -r '.tool_input.file_path') && npx prettier --write --ignore-unknown \"$f\"" }] }
```

Act on the one file from `tool_input.file_path`, not on the repo. To tell
Claude about a problem, print `hookSpecificOutput.additionalContext` JSON.

**Trap:** anything slow. This fires on every edit; ten edits in a turn run it
ten times. A formatter on one file is fine. A type check of the project is
borderline. A test suite is wrong here: move it to pattern 4, a git hook or
CI. Second trap: a formatter that rewrites the file can make Claude's next
edit miss, because the text it remembers is gone. Mention it.

## 4. Gate at the end of a turn

**Wording:** "before you say you are done, make sure `make lint` passes",
"do not stop until the tests are green".

```bash
#!/bin/bash
# Stop
INPUT=$(cat)
[ "$(printf '%s' "$INPUT" | jq -r '.stop_hook_active // false')" = "true" ] && exit 0   # loop guard
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
CHANGES=$(git status --porcelain) && [ -z "$CHANGES" ] && exit 0   # nothing changed, new files included
if ! OUT=$(make lint 2>&1); then
  printf '%s\n' "make lint fails. Fix it before you finish:" "$(printf '%s' "$OUT" | tail -20)" >&2
  exit 2
fi
exit 0
```

**Traps, all three common:**

- No loop guard. The hook blocks, Claude tries, the hook blocks again.
- No early exit. `Stop` fires at the end of every turn, also when the user
  only asked a question. Without the "nothing changed" check, the user waits
  for lint after every answer.
- The check is slow or flaky. Then the right home is a git hook or CI, and
  this hook is at most a fast subset.

## 5. A standing mode

**Wording:** "from now on", "while X mode is on", "until I turn it off".

A flag file holds the state. A `UserPromptSubmit` hook prints a short
reminder while the flag exists and prints nothing when it does not. The
reminder is said again on every turn, so it survives compaction and restarts.

```bash
#!/bin/bash
# UserPromptSubmit
FLAG="$HOME/.claude/terse-mode"
[ -f "$FLAG" ] || exit 0
echo "Terse mode is ON: answer in at most five lines. The user turns it off with /terse off."
```

**Traps:** the text is added to context on every turn, so keep it to a few
lines. The skill that owns the mode must check that the hook is registered
and say so when it is not; otherwise the mode silently lasts one turn.
Decide whether the flag is per person (`~/.claude/`) or per repo
(`.claude/`).

## 6. Context at the start

**Wording:** "at the start of every session, read `docs/SPRINT.md`", "first
thing, check the branch".

**First ask:** is the text the same every time? Then it is CLAUDE.md, which
can also point at a file with `@docs/SPRINT.md`.

**A hook when it is computed:** the current branch, the open ticket, the
output of a command. `SessionStart` stdout is added to context. Its matcher
picks the source; `startup|clear|compact` also covers a cleared or compacted
session, which is where start-only context usually gets lost.

**Trap:** a long dump. It costs context in every session, even when the task
has nothing to do with it. Print a few lines and the path to the rest.

## 7. Tell the human

**Wording:** "ping me when you need input", "play a sound when done".

`Notification` (matcher `permission_prompt` or `idle_prompt`) for "needs
you". `Stop` for "turn done". The command is a one-liner (`osascript`,
`notify-send`, a terminal bell).

**Trap:** `Stop` fires on every turn; a sound on each one gets turned off
within a day. Check what is already registered first: this is the most
commonly duplicated hook.

## 8. A guard that lives in a skill

**Wording inside a skill:** "while this skill runs, never edit source files",
"this skill only reads".

Declare the hook in the skill's own frontmatter. It starts when the skill is
invoked, and it needs no install step, so the claim cannot go stale.

```yaml
hooks:
  PreToolUse:
    - matcher: "Edit|Write|NotebookEdit"
      hooks:
        - type: command
          command: "echo 'This skill only reads. Describe the change for the user instead.' >&2; exit 2"
```

**Traps:** the hook is **not** removed when the skill's task ends. It stays
until the conversation ends or is left. A read-only guard would then block
normal work afterwards. Fit only for a skill that owns the whole session, or
pair it with a flag file the skill removes at the end. The docs show only
`PreToolUse` for skills; test any other event before you rely on it.

When the rule is a mode that must stay on across sessions, use pattern 5.

## 9. Check a subagent's work

**Wording:** "every reviewer agent must cite file and line", "the research
agent must list its sources".

`SubagentStop`, matcher on the agent type. The hook reads
`last_assistant_message`, and blocks with a reason when the required part is
missing, which sends the subagent back to work.

**Trap:** only checks a script can make (a section exists, a file was
written). Whether the review is *good* is judgment: a `prompt` hook, at a
model call per subagent, or text.

## 10. Ask when the script cannot know

**Wording:** a hard rule with exceptions that depend on the conversation:
"never commit, unless I asked for it", "only the release skill may tag".

The script cannot see intent. Do not deny, and do not allow: hand the call to
the human.

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse",
  "permissionDecision": "ask",
  "permissionDecisionReason": "CLAUDE.md says Claude does not commit unless you asked. Allow this one?"}}
```

Often a plain permission rule does the same with no script:
`"ask": ["Bash(git commit *)"]`. Offer that first.

**Trap:** an `ask` on a common command trains the user to press yes. Keep it
to commands that are rare and matter.
