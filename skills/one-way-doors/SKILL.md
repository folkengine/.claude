---
name: "one-way-doors"
description: "Use when the user types /one-way-doors, or asks which actions in a project cannot be undone, what an agent must never do alone, or where human review should go."
---

# /one-way-doors

Review attention is scarce, so spend it where a mistake cannot be taken back. This skill finds those actions, checks what really stands in front of each, and proposes the smallest gate that holds.

It complements `/slop-guard`, which gates on the **size** of a diff. A one-line change can be a one-way door.

| Invocation | Does |
|---|---|
| `/one-way-doors` | Survey the project and write the list |
| `/one-way-doors diff` | Say whether the current change touches a door, and what to read first |

## Survey

1. **Find the candidates.** Search code, scripts, Makefile targets, CI workflows, git remotes, and the tools and MCP servers the agent can use:
   - **Publish:** `cargo publish`, `npm publish`, releases, pushed tags, public posts
   - **Send:** email, messages, webhooks to other people
   - **Destroy:** hard deletes, dropped tables, destructive migrations, force push, deleted branches
   - **Pay:** charges, refunds, paid API calls in a loop
   - **Expose:** making something public, secrets in logs or commits, widened permissions
   - **Promise:** a public API, file format or wire format that others will depend on

2. **Classify each by its undo.** Write down the actual undo step.

   | Class | Test |
   |---|---|
   | One-way | No undo, or other people have already seen or acted on it |
   | Costly | An undo exists, but it is slow, partial or needs someone else |
   | Two-way | One command puts it back. Leave it off the list |

   Yanking a crate does not remove the published version, so publishing is one-way. Blast radius counts too: one email and sixty thousand are not the same door.

3. **Find the gate that exists today.** Cite `file:line` for the permission rule, hook, CI approval, dry-run default or credential boundary. A sentence in `CLAUDE.md` is a request, not a gate: record it as `prose only`. Never test a gate by performing the real action.

4. **Propose the missing gates.** Take the first that fits:
   1. Remove the ability: no credential, no permission
   2. Swap in a reversible action: archive for delete, draft for send, `--dry-run` by default
   3. Require a human: a permission rule that asks, or a protected CI environment
   4. Use a hook, only when the decision needs logic. Hand this to `/hooked`

   Show each proposal and wait for a yes. Permissions, hooks and CI rules bind every session, so they are the user's call.

5. **Write `ONE_WAY_DOORS.md`** with the repo's other docs:

```markdown
| ID | Action | Class | Undo | Gate today | Who decides |
|---|---|---|---|---|---|
| W-1 | `cargo publish` | One-way | None; yank only hides it | prose only | Maintainer |
```

## Diff

Read the current change against the list, and look for doors the list does not have yet. Report:

```
**Doors touched:** <ID and how, or none>
**New doors:** <action and file:line, or none>
**Read first:** <files that carry the risk, in order>
**Safe to skim:** <the rest, and which checks cover it>
```

If no door is touched, say so plainly. Do not invent risk. The point is to free attention as much as to direct it.

## Hard rules

- Never walk through a door while surveying, not even to show that it is open.
- Never loosen an existing gate.
- A gate you have not seen work is `unconfirmed`, not `gated`.
- Keep the list short. If everything is a one-way door, nobody will read it.