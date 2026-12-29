# Commands run, in order

Non-shell tool calls (file reads, two documentation fetches from code.claude.com) are not listed.
`O` is this outputs folder, `P` the project folder, `S` the hooked skill folder,
`T` is /private/tmp/claude-501/s/285197860820/scratchpad/hk.

1. exit 0 - `cd .../with_skill; find . -type f -not -path '*/node_modules/*' | head -100; ls -la project S S/*`
2. exit 0 - `cd P; for f in <5 project files>; do cat -n "$f"; done; ls -la . scripts .claude .claude/skills/migration-planner; git rev-parse --show-toplevel; git status --short . | head; cat S/references/{events,patterns,report-template}.md`
3. exit 0 - `cd P; python3 S/scripts/hook_inventory.py --project . .claude/skills/migration-planner; which python3 alembic jq; python3 --version` (inventory exit 0; `which` reported alembic not found)
4. exit 0 - `mkdir -p O/drafts` and four heredocs writing the draft files
5. exit 0 - test setup: `mkdir -p T/proj/scripts T/proj/migrations/versions T/bin`, `cp` the checker and 0001 into T/proj, `printf` 0002_bad.py and 0003_typed.py, write a stand-in `T/bin/git`, `chmod +x` it. Then, in the same call, the test commands below, with this helper:
   `j() { printf '{"hook_event_name":"%s","tool_name":"Edit","tool_input":{"file_path":"%s"}}' $1 $2; }`

## Test commands (exit code of each)

```
j PostToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/migrations/versions/0001_create_accounts.py | CLAUDE_PROJECT_DIR=/private/tmp/claude-501/s/285197860820/scratchpad/hk/proj python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/check-migration-hook.py
# exit=0
j PostToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/migrations/versions/0002_bad.py | CLAUDE_PROJECT_DIR=/private/tmp/claude-501/s/285197860820/scratchpad/hk/proj python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/check-migration-hook.py
# exit=2
j PostToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/migrations/versions/0003_typed.py | CLAUDE_PROJECT_DIR=/private/tmp/claude-501/s/285197860820/scratchpad/hk/proj python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/check-migration-hook.py
# exit=2
j PostToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/scripts/check_migration.py | CLAUDE_PROJECT_DIR=/private/tmp/claude-501/s/285197860820/scratchpad/hk/proj python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/check-migration-hook.py
# exit=0
j PreToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/migrations/versions/0001_create_accounts.py | PATH=/private/tmp/claude-501/s/285197860820/scratchpad/hk/bin:$PATH python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/merged-migration-guard.py
# exit=0
j PreToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/migrations/versions/0002_bad.py | PATH=/private/tmp/claude-501/s/285197860820/scratchpad/hk/bin:$PATH python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/merged-migration-guard.py
# exit=0
j PreToolUse /private/tmp/claude-501/s/285197860820/scratchpad/hk/proj/migrations/versions/0009_new.py | PATH=/private/tmp/claude-501/s/285197860820/scratchpad/hk/bin:$PATH python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/merged-migration-guard.py
# exit=0
git -C /Users/christoph/src/github.com/folkengine/.claude cat-file -e main:./README.md
# exit=0
git -C /Users/christoph/src/github.com/folkengine/.claude cat-file -e main:./no-such-file.py
# exit=128
j PreToolUse /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/project/migrations/versions/0001_create_accounts.py | python3 /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/merged-migration-guard.py
# exit=0
python3 -c 'import json,sys; json.load(open(sys.argv[1]))' /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/settings.json
# exit=0
ruby -ryaml -e 'YAML.load_file(ARGV[0])' /Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/adds-hooks-to-a-skill/with_skill/outputs/drafts/SKILL-frontmatter.yaml
# exit=0
```

6. exit 0 - `git -C /Users/christoph/src/github.com/folkengine/.claude diff --diff-filter=a --name-only main...HEAD -- migrations/versions`
7. The call that wrote report.md and this file.
