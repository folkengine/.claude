# Shell commands, in order

Paths: `$W` = `/Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/triages-claude-md-rules/with_skill`,
`P=$W/project`, `D=$W/outputs/drafts`, `K=/Users/christoph/src/github.com/folkengine/.claude/skills/hooked`,
`S=/private/tmp/claude-501/s/285197860820/scratchpad/copy`. The variables shorten the paths for reading.

## 1. List files (exit 0)

```bash
cd $P && find . -type f -not -path './.git/*' | head -200; echo ---; ls -R $K; ls -R ../outputs
```

## 2. Read the project and check tools (exit 1: the last command, `which`, did not find ruff or pytest)

```bash
cd $P; for f in CLAUDE.md .claude/settings.json Makefile pyproject.toml .gitignore docs/ARCHITECTURE.md src/shopapi/__init__.py src/shopapi/app.py tests/test_health.py; do echo "=== $f"; cat -n $f; done; echo; git rev-parse --show-toplevel; ls -la . .claude; which ruff pytest python3 jq uv
```

## 3. Hook inventory (exit 0). Reads user and plugin settings; writes nothing.

```bash
python3 $K/scripts/hook_inventory.py $P/CLAUDE.md --project $P
```

## 4. Write the drafts (exit 0)

`mkdir -p $D/.claude/hooks $D/.githooks`, then one `cat > <file> <<'EOF' ... EOF` for each of
`.claude/hooks/ruff-format.sh`, `.claude/hooks/lint-gate.sh`, `settings.json`, `.githooks/commit-msg`,
`pyproject-additions.toml` and `CLAUDE.md.proposed-edits.md` (the heredoc bodies are those files;
`settings.json` was changed afterwards by the `sed` in step 6), then:

```bash
chmod +x $D/.claude/hooks/*.sh $D/.githooks/commit-msg
jq -e . $D/settings.json >/dev/null && echo json-ok
```

## 5. Scratch copy, install, lint (exit 0; `uv sync` exit 0; `make lint` passed)

```bash
rm -rf $S; cp -R $P $S; cd $S && uv sync 2>&1 | tail -15; echo "exit=${pipestatus[1]}"; time make lint 2>&1 | tail -15
```

## 6. Format and lint-gate tests (exit 0)

```bash
sed -i '' 's#"Read(/.env)"#"Read(.env)"#; s#"Edit(/.env)"#"Edit(.env)"#' $D/settings.json
mkdir -p $S/.claude/hooks && cp $D/.claude/hooks/*.sh $S/.claude/hooks/
export CLAUDE_PROJECT_DIR=$S
cd $S
fmt() { printf '{"hook_event_name":"PostToolUse","tool_name":"Edit","tool_input":{"file_path":"%s"}}' "$1" | ./.claude/hooks/ruff-format.sh; echo "exit=$?"; }
stop() { printf '{"hook_event_name":"Stop","stop_hook_active":%s}' "$1" | ./.claude/hooks/lint-gate.sh; echo "exit=$?"; }
echo "## T1 format: messy py"; printf 'x = {  "a":1 }\n' > src/shopapi/messy.py; time fmt $S/src/shopapi/messy.py; cat src/shopapi/messy.py
echo "## T2 format: already clean"; time fmt $S/src/shopapi/messy.py
echo "## T3 format: non-py"; fmt $S/CLAUDE.md
echo "## T4 format: syntax error"; printf 'def (:\n' > src/shopapi/bad.py; fmt $S/src/shopapi/bad.py; rm src/shopapi/bad.py
echo "## T5 gate: first run, clean"; time stop false
echo "## T6 gate: unchanged"; time stop false
echo "## T7 gate: lint error"; printf 'import os\n' > src/shopapi/messy.py; stop false
echo "## T8 gate: same error, stop_hook_active"; stop true
echo "## T9 gate: still failing next turn"; stop false 2>&1 | tail -4
rm src/shopapi/messy.py
echo "## T10 gate: reverted to passing state"; stop false
```

Hook exit codes: T1 0 (reformatted, told Claude), T2 0, T3 0, T4 0 (error reported), T5 0, T6 0, T7 2, T8 0, T9 2, T10 0.

## 7. Commit-message and routes-rule tests (exit 0)

```bash
cd $S
printf 'feat: add cart\n' > m1; printf 'fix(repo)!: null total\n' > m2; printf 'updated stuff\n' > m3
for f in m1 m2 m3; do $D/.githooks/commit-msg $f; echo "$f exit=$?"; done
cp pyproject.toml pyproject.orig; printf '\n' >> pyproject.toml; cat $D/pyproject-additions.toml >> pyproject.toml
mkdir -p src/shopapi/routes src/shopapi/repo
printf 'from sqlalchemy import text\n\nQ = text("select 1")\n' > src/shopapi/routes/orders.py
cp src/shopapi/routes/orders.py src/shopapi/repo/orders.py
echo "## ruff with routes rule"; uv run --no-sync ruff check . ; echo "exit=$?"
rm -rf src/shopapi/routes src/shopapi/repo m1 m2 m3
echo "## clean tree"; uv run --no-sync ruff check . ; echo "exit=$?"
mv pyproject.orig pyproject.toml
```

Results: m1 0, m2 0, m3 1; ruff with a `routes/` import 1 (TID251, only the `routes/` file); clean tree 0.

## 8. Timing (exit 0)

```bash
export CLAUDE_PROJECT_DIR=$S; cd $S
python3 - <<'EOF'
import subprocess,time,json,os
def run(script,payload):
    t=time.perf_counter()
    r=subprocess.run(['./.claude/hooks/'+script],input=json.dumps(payload),text=True,capture_output=True)
    print(f"{script:16} {payload.get('tool_input',{}).get('file_path','stop')[-22:]:24} exit={r.returncode} {1000*(time.perf_counter()-t):.0f} ms")
S=os.environ['CLAUDE_PROJECT_DIR']
edit=lambda p:{"tool_input":{"file_path":p}}
for i in range(2): run('ruff-format.sh',edit(S+'/src/shopapi/app.py'))
run('ruff-format.sh',edit(S+'/CLAUDE.md'))
if os.path.exists('.claude/.lint-ok'): os.remove('.claude/.lint-ok')
run('lint-gate.sh',{"stop_hook_active":False})
run('lint-gate.sh',{"stop_hook_active":False})
EOF
```

Results: all exit 0; format 71, 52, 16 ms; gate 231 ms, then 22 ms.
