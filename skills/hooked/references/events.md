# Hook events: a map

Checked on 2026-12-29 against `https://code.claude.com/docs/en/hooks` and
`https://code.claude.com/docs/en/hooks-guide`, with Claude Code 2.1.358.

**This is a map, not the source.** Hooks change between versions. Before you
write config, confirm the event name, the matcher values and the output fields
in the docs. Where this file says "not confirmed", the docs were silent or not
read; do not build on it without checking.

## Contents

1. Which event for which job
2. Matchers
3. Handler types
4. What a hook receives
5. How a hook answers
6. Where hooks live
7. Limits worth knowing

## 1. Which event for which job

The events most audits need:

| Job | Event | Matcher matches | Can it block? |
|---|---|---|---|
| Stop or change a tool call before it runs | `PreToolUse` | tool name | Yes |
| React after a tool call worked (format, lint, log) | `PostToolUse` | tool name | No. It can feed text back. |
| React after a tool call failed | `PostToolUseFailure` | tool name | No |
| Decide a permission prompt in the human's place | `PermissionRequest` | tool name | By a decision object. Exit 2 is not read here. |
| Add context to a turn, or refuse a prompt | `UserPromptSubmit` | no matcher | Yes |
| Add context at the start, or after `/clear` or compaction | `SessionStart` | source: `startup`, `resume`, `clear`, `compact`, `fork` | No |
| Check the work before Claude stops | `Stop` | no matcher | Yes: it keeps Claude working |
| Check a subagent's result | `SubagentStop` | agent type | Yes |
| Tell the human something | `Notification` | type: `permission_prompt`, `idle_prompt`, … | No |
| Save state before compaction | `PreCompact` | `manual`, `auto` | Yes |
| Clean up at the end | `SessionEnd` | `clear`, `resume`, `logout`, `prompt_input_exit`, `other` | No |

Less common, and worth knowing they exist: `UserPromptExpansion` (a typed
command expands; matcher is the command name), `PreSkillShellCommand` (before
a skill's injected shell command; `PreToolUse` does **not** fire for those),
`PostToolBatch`, `SubagentStart`, `TaskCreated` / `TaskCompleted`,
`TeammateIdle`, `StopFailure` (turn ended on an API error), `PermissionDenied`,
`InstructionsLoaded`, `ConfigChange`, `CwdChanged`, `FileChanged`,
`WorktreeCreate` / `WorktreeRemove`, `PostCompact`, `Setup`, `Elicitation` /
`ElicitationResult`, `PreModelSwitch` / `PostModelSwitch`.

**Hot events.** `PreToolUse`, `PostToolUse` and `PermissionRequest` fire on
every tool call, many times per turn. `UserPromptSubmit` and `Stop` fire once
per turn, including turns that are only a question. Price a handler by how
often its event fires.

## 2. Matchers

- `"*"`, `""` or no matcher: everything.
- Only letters, digits, `_`, `-`, space, `,` and `|`: an exact name, or a
  list (`Edit|Write`).
- Any other character makes it a JavaScript regex, **unanchored**. Use
  `^…$` to match the whole name.
- MCP tools are named `mcp__<server>__<tool>`; `mcp__memory__.*` matches one
  server.
- Case sensitivity: not confirmed. Write names exactly as the tool spells them.
- `if` narrows a handler further with one permission rule, such as
  `"Bash(git push *)"` or `"Edit(*.ts)"`. It works only on the tool events. It
  is a best-effort filter, not enforcement.

An event name with a typo never fires and never errors. Check spelling.

## 3. Handler types

| Type | Does | Cost |
|---|---|---|
| `command` | Runs a shell command; input JSON on stdin | Your script's runtime |
| `http` | POSTs the input JSON to a URL | A network call |
| `mcp_tool` | Calls a tool on an MCP server | That tool's runtime |
| `prompt` | Asks a model one question; answers `ok` true or false with a reason | A model call each time it fires |
| `agent` | Starts a subagent that can use tools to check something (experimental) | Many model calls |

Fields on any handler: `type`, `if`, `timeout`, `statusMessage`, `once`
(skill frontmatter only: remove the hook after its first successful run). A
`command` handler also takes `async` (do not wait for it), `args`, `shell`
and `onFailure`.

Default timeouts: 600 s for `command`; 30 s for `prompt`; 60 s for `agent`.
`UserPromptSubmit` handlers get 30 s. `SessionEnd` handlers share 1.5 s.

## 4. What a hook receives

JSON on stdin. Every event has `session_id`, `transcript_path`, `cwd`,
`permission_mode` and `hook_event_name`. Then, per event:

- `PreToolUse`: `tool_name`, `tool_input`, `tool_use_id`. For Edit, Write and
  Read, `tool_input.file_path` is absolute. For Bash, the command is
  `tool_input.command`.
- `PostToolUse`: the same, plus `tool_response`.
- `UserPromptSubmit`: `prompt`.
- `SessionStart`: `source`.
- `Stop` and `SubagentStop`: `stop_hook_active`, `last_assistant_message`.

Environment: `CLAUDE_PROJECT_DIR` (where the session started),
`CLAUDE_PLUGIN_ROOT` (in plugin hooks), `CLAUDE_ENV_FILE` (in `SessionStart`
and a few others: append `export` lines to set variables for later Bash
calls). `CLAUDE_SKILL_DIR` exists for skills, but its use inside a hook
`command` is not confirmed; use `CLAUDE_PROJECT_DIR` or an absolute path.

## 5. How a hook answers

**Exit codes.**

- `0`: fine. On `UserPromptSubmit` and `SessionStart`, plain stdout is added
  to Claude's context. On `PreToolUse`, exit 0 with no JSON means "no
  decision": the normal permission flow goes on.
- `2`: block, on events that can block. Stderr is the reason Claude sees. On
  `Stop`, it keeps Claude working. `PermissionRequest` ignores it.
- Anything else: an error that does not block.

**JSON on stdout** gives finer control. The forms most audits need:

```json
{"hookSpecificOutput": {"hookEventName": "PreToolUse",
  "permissionDecision": "deny",
  "permissionDecisionReason": "Why, and what to do instead."}}
```

`permissionDecision` is `allow`, `deny` or `ask`. `ask` hands the decision
to the human: the right answer when the script cannot decide. A `deny` holds
in every permission mode. An `allow` does not get past a permission deny
rule.

```json
{"hookSpecificOutput": {"hookEventName": "PostToolUse",
  "additionalContext": "Text for Claude about what just happened."}}
```

```json
{"decision": "block", "reason": "make lint fails: …"}
```

The last form is for `Stop`, `SubagentStop` and `PostToolUse`. On `Stop`, the
reason goes back to Claude and it keeps working.

`additionalContext` is capped at 10,000 characters.

**The Stop loop.** A `Stop` hook that always blocks never lets the turn end.
Read `stop_hook_active` from stdin and exit 0 when it is true. Claude Code
also overrides a Stop hook after eight blocks in a row with no tool call
between them.

## 6. Where hooks live

| Place | Reaches |
|---|---|
| `~/.claude/settings.json` | every project of this user |
| `.claude/settings.json` | everyone on the repo (committed) |
| `.claude/settings.local.json` | this user, this repo (not committed) |
| Managed policy settings | the organization |
| Plugin `hooks/hooks.json` | wherever the plugin is enabled |
| Skill frontmatter | from when the skill is invoked until the conversation ends or is left (`/clear`, `/resume`) |
| Subagent frontmatter | only while that subagent runs; a `Stop` hook there becomes `SubagentStop` |

Settings shape:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command",
            "if": "Bash(git push *)",
            "command": "\"${CLAUDE_PROJECT_DIR}\"/.claude/hooks/push-gate.sh" }
        ]
      }
    ]
  }
}
```

Skill frontmatter shape:

```yaml
hooks:
  PreToolUse:
    - matcher: "Bash"
      hooks:
        - type: command
          command: '"${CLAUDE_PROJECT_DIR}"/scripts/security-check.sh'
```

Which events skill frontmatter accepts is not stated in the docs; the example
is `PreToolUse`. Test any other event before you rely on it. A skill hook
starts when the skill is invoked, not before, and it is not removed when the
skill's task is done: it stays for the rest of the conversation. Design for
that, or use `once: true`.

Hooks from settings and plugins also run inside subagents.

## 7. Limits worth knowing

- Hooks on one event run **in parallel**. Do not rely on order.
- Entries merge across settings files. The same handler in two settings files
  runs once.
- Edits to hooks in a settings file are normally picked up by the open
  session. `/hooks` shows what is loaded.
- `disableAllHooks: true` in settings turns all of them off.
- A hook cannot loosen permissions: a deny rule still wins over a hook's
  `allow`.
- Under a managed `strictPluginOnlyCustomization` that lists `hooks`, a
  personal skill's frontmatter hooks do not run.
