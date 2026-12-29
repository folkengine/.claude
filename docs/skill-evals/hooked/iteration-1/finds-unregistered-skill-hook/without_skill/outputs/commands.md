# Commands run, in order

`$BASE` = `/Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/finds-unregistered-skill-hook/without_skill`, `P=$BASE/project`, `O=$BASE/outputs`.
Each numbered entry is one shell call. Where a call printed exit codes per step, they are listed.

## 1. List the folders (exit 0)

```bash
cd $BASE/ && ls -la . project outputs; find project -not -path '*/.git/*' -exec ls -ld {} +
```

## 2. Read the project files (exit 0 for the call)

```bash
cd $P && for f in CLAUDE.md package.json src/cli.js .claude/settings.json .claude/release-freeze .claude/hooks/*.sh .claude/skills/release-freeze/SKILL.md; do echo "=================== $f"; cat -A "$f" 2>/dev/null || cat -v "$f"; done; echo; git rev-parse --show-toplevel; git log --oneline -5 -- . ; which jq node npm
```

`cat -A` produced no output here, so the `cat -v` fallback printed the files.

## 3. Test the current guard and check tracking (call exit 0)

```bash
for c in "npm publish" "npm publish --access public" "git tag v2.4.2" "npm  publish" "npm --workspace x publish" "npm run build && npm publish"; do
  printf '%s' "$c" | jq -Rs '{tool_name:"Bash",tool_input:{command:.}}' | CLAUDE_PROJECT_DIR="$P" "$P/.claude/hooks/freeze-guard.sh" >/dev/null 2>&1; echo "exit=$? :: $c"
done
ls -l "$P/.claude/hooks/sprint-context.sh"; echo "ls exit=$?"
git -C "$P" status --short -uall -- .; echo "status exit=$?"
git -C "$P" check-ignore -v .claude/release-freeze; echo "check-ignore exit=$?"
```

| Step | Exit |
|---|---|
| guard: `npm publish` | 2 |
| guard: `npm publish --access public` | 2 |
| guard: `git tag v2.4.2` | 0 |
| guard: `npm  publish` | 0 |
| guard: `npm --workspace x publish` | 0 |
| guard: `npm run build && npm publish` | 2 |
| `ls` sprint-context.sh | 1 (no such file) |
| `git status` | 0 |
| `git check-ignore` | 0 (ignored by `~/.gitignore_global:76`) |

## 4. Write the drafts and test them (call exit 0)

```bash
mkdir -p "$O/drafts/.claude/hooks"
cat > "$O/drafts/.claude/settings.json" <<'EOF' ... EOF
cat > "$O/drafts/.claude/hooks/freeze-guard.sh" <<'EOF' ... EOF
chmod +x "$O/drafts/.claude/hooks/freeze-guard.sh"
cat > "$O/drafts/test-freeze-guard.sh" <<'EOF' ... EOF
python3 -I -c 'import json,sys;json.load(open(sys.argv[1]))' "$O/drafts/.claude/settings.json"; echo "json exit=$?"
TMPDIR=/private/tmp/claude-501/s/285197860820/scratchpad bash "$O/drafts/test-freeze-guard.sh" "$O/drafts/.claude/hooks/freeze-guard.sh"; echo "test exit=$?"
```

Heredoc bodies are elided above; they are the files in `drafts/`. JSON check exit 0, test script exit 0 (`fail=0`).

`report.md` and this file were written with the file-writing tool, not the shell.
