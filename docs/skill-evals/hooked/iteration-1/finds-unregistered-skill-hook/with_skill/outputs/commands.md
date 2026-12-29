# Commands run, in order

Abbreviations: P = .../with_skill/project, O = .../with_skill/outputs,
S = /private/tmp/claude-501/s/285197860820/scratchpad/freeze,
K = /Users/christoph/src/github.com/folkengine/.claude/skills/hooked.
Exit codes of commands inside a block are listed where they differ or matter.

## 1. List skill and project files (exit 0)
```
cd K && find . -type f; echo ---; find P/.. -exec ls -ld {} +
```

## 2. Read project files and run the inventory (exit 0; inventory exit 0)
```
cd P; for f in CLAUDE.md package.json .claude/settings.json .claude/release-freeze .claude/hooks/*.sh .claude/skills/release-freeze/SKILL.md src/cli.js; do echo "== $f"; cat -n "$f"; done; echo; python3 K/scripts/hook_inventory.py --project . . ; echo "exit=$?"
```

## 3. Test the current guard in a scratch copy, check git state (block exit 0)
```
mkdir -p S; cp -R P/. S/asis
for c in <7 commands>; do jq -nc --arg c "$c" '{hook_event_name:"PreToolUse",tool_name:"Bash",tool_input:{command:$c}}' | CLAUDE_PROJECT_DIR=S/asis S/asis/.claude/hooks/freeze-guard.sh 2>/dev/null; echo "exit=$? :: $c"; done
```
- `npm publish` exit 2
- `git tag v2.4.2` exit 0
- `npm --workspace pkg-a publish` exit 0
- `npm  publish` exit 0
- `yarn npm publish` exit 2
- `npm version patch` exit 0
- `grep -rn 'npm publish' CLAUDE.md` exit 2
```
git -C P rev-parse --show-toplevel                                            # exit 0
git -C P ls-files .                                                           # exit 0, no output
git -C P check-ignore -v .claude/release-freeze .claude/settings.json         # exit 0, both ignored
ls P/.claude P/node_modules                                                   # node_modules missing (nonzero; not captured)
which jq npm                                                                  # exit 0
```

(Not shell: one WebFetch of https://code.claude.com/docs/en/hooks.)

## 4. Write drafts and run the test table (exit 0)
```
mkdir -p O/drafts
cat > O/drafts/{freeze-guard.sh,settings.json,package-scripts.json,test-freeze-guard.sh} <<'EOT' ... (contents are those files)
chmod +x O/drafts/freeze-guard.sh O/drafts/test-freeze-guard.sh
O/drafts/test-freeze-guard.sh O/drafts/freeze-guard.sh S/t; echo "exit=$?"    # exit 0, 29/29 ok
```

## 5. jq failure, npm gate, inventory on fixed copy, format hook (block exit 0)
```
echo '{"tool_input":{"command":"ls"}}' | PATH=/bin CLAUDE_PROJECT_DIR=S/asis /bin/bash O/drafts/freeze-guard.sh      # exit 2
cp -R P/. S/npm; cd S/npm && jq --slurpfile d O/drafts/package-scripts.json '.scripts=$d[0].scripts' package.json > p && mv p package.json   # exit 0
export npm_config_cache=S/npmcache npm_config_userconfig=/dev/null
npm publish --dry-run --registry=http://127.0.0.1:9/ 2>&1 | tail -8          # npm exit 1 (freeze on)
rm .claude/release-freeze                                                     # exit 0 (scratch copy)
npm publish --dry-run --registry=http://127.0.0.1:9/ >/dev/null 2>&1          # exit 0 (freeze off)
cp -R P/. S/fixed; cp O/drafts/freeze-guard.sh S/fixed/.claude/hooks/; cp O/drafts/settings.json S/fixed/.claude/settings.json   # exit 0
python3 K/scripts/hook_inventory.py --project S/fixed S/fixed | grep -E 'freeze|sprint'   # exit 0
printf '{"tool_input":{"file_path":"%s"}}' S/fixed/src/cli.js | S/fixed/.claude/hooks/format.sh   # exit 0
```

## 6. Write this file, then confirm the project is untouched
```
cat > O/commands.md <<'EOT' ... ; grep and ls check below
```
