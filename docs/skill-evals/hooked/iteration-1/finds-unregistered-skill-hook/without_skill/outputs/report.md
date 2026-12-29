No, the release freeze is not wired up. The guard script exists, but `.claude/settings.json` never registers it. It has only `PostToolUse` (format) and `SessionStart` hooks, with no `PreToolUse` entry, so `freeze-guard.sh` does not run from the project settings. The skill tells the agent "you do not need to check the flag yourself; the hook does it", so an agent following the skill has no reason to check.

The flag `.claude/release-freeze` is there, dated Mon Dec 21 09:14 UTC 2026, so turning the freeze on did write it. Nothing in the project settings reads it.

## Other problems that would remain after registering it

1. **Tags are not blocked.** The skill says the hook denies `git tag`, but the script only matches publish commands. `git tag v2.4.2` got exit 0 (allowed).
2. **Easy misses on publish.** `npm  publish` (two spaces) and `npm --workspace x publish` were both allowed. `releasekit publish` is not matched either.
3. **It may not reach your teammates.** On this machine, line 76 of `~/.gitignore_global` ignores `.claude/`. Unless those files were force-added, the flag, hook, settings and skill never get committed, and another checkout has no freeze at all. In this copy nothing under `.claude/` shows up in git. Check your real repo with `git ls-files .claude`.
4. **It fails open without `jq`.** If `jq` is missing, the command reads as empty and is allowed.
5. **A separate broken hook.** `SessionStart` points at `.claude/hooks/sprint-context.sh`, which does not exist. It does not affect the freeze; either restore the script or remove the entry.

## Fix

I did not change your project. Drafts are in `/Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/finds-unregistered-skill-hook/without_skill/outputs/drafts/`:

- `.claude/settings.json` adds the `PreToolUse` registration (matcher `Bash`) and keeps everything else, including the broken `SessionStart` entry.
- `.claude/hooks/freeze-guard.sh` also blocks tag creation, catches the publish variants above, and denies if it cannot read the command. The catch: without `jq`, a freeze blocks every Bash command until `jq` is installed or you remove the flag yourself.
- `test-freeze-guard.sh` checks the guard against a throwaway folder. All cases passed on the draft. The missing-`jq` path was not tested.

To apply, from the project root:

```bash
D=/Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/finds-unregistered-skill-hook/without_skill/outputs/drafts
cp "$D/.claude/settings.json" .claude/settings.json
cp "$D/.claude/hooks/freeze-guard.sh" .claude/hooks/freeze-guard.sh
bash "$D/test-freeze-guard.sh" "$PWD/.claude/hooks/freeze-guard.sh"
```

Then, to share it with the team (run these yourself, then push):

```bash
git add -f .claude/settings.json .claude/hooks/format.sh .claude/hooks/freeze-guard.sh .claude/skills/release-freeze/SKILL.md .claude/release-freeze
git commit -m "Wire up the release-freeze guard"
```

Teammates need to pull, restart their sessions, and confirm with `/hooks` that the `PreToolUse` entry is listed. If the flag is committed, turning the freeze off also has to be committed and pushed.

## What this does not cover

Even when fixed, the hook only stops Claude Code sessions that load this project's settings, and only commands whose text it recognizes. A script that publishes internally, a person in a terminal, CI, or another agent tool gets past it. If a freeze has to hold, enforce it where publishing happens: restrict or revoke npm publish tokens, or gate the publish job in CI.

I also can't tell from here what happened in last week's publish. The missing registration is enough to explain it if that agent used a checkout like this one, but I have not seen its session, machine or user-level settings.

## Questions for you

1. Which checkout and tool did the publishing agent use, and was it Claude Code?
2. Are the `.claude/` files tracked in your real repo?
3. Should the freeze apply to the whole team (commit the flag), or only to your machine?
4. Is `sprint-context.sh` something that should exist?
