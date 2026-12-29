# Shell commands, in order

`B` = `/Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/triages-claude-md-rules/without_skill`

## 1. Exit 0

```bash
cd B/project && find . -type f -not -path './.git/*' | head -200; echo ---; ls -la . .claude 2>/dev/null
```

(`B` was written out in full when run.)

## 2. Exit 0

```bash
cd B/project && for f in CLAUDE.md .claude/settings.json Makefile pyproject.toml .gitignore docs/ARCHITECTURE.md src/shopapi/*.py tests/*.py; do echo "=== $f"; cat "$f"; done; echo; git rev-parse --show-toplevel; which python3 jq ruff black pytest uv; python3 --version
```

`which` reported `ruff`, `black` and `pytest` as not found; the command as a whole exited 0.

## 3. Exit 0

```bash
grep -niE 'import|200 lines|adheren|compact|enforce|hook' /Users/christoph/.claude/projects/-Users-christoph-src-github-com-folkengine--claude/4e151e3b-0587-48a0-bb64-113588f16729/tool-results/toolu_01MBLX9H4CcqTNaYsdA4gTSS.txt | cut -c1-600
```

This read a fetched docs page that the harness had saved there. Nothing under `~/.claude` was changed by me.

## 4. Exit 0

Wrote the drafts. The heredoc bodies are left out here; they are exactly the files under `B/outputs/drafts/`.

```bash
O=B/outputs
mkdir -p $O/drafts/.claude/hooks $O/drafts/.githooks
cat > $O/drafts/.claude/settings.json <<'EOF' ... EOF
cat > $O/drafts/.claude/hooks/format-python.sh <<'EOF' ... EOF
cat > $O/drafts/.claude/hooks/lint-gate.sh <<'EOF' ... EOF
cat > $O/drafts/.githooks/commit-msg <<'EOF' ... EOF
chmod +x $O/drafts/.githooks/commit-msg $O/drafts/.claude/hooks/*.sh
cat > $O/drafts/pyproject.additions.toml <<'EOF' ... EOF
printf '# Append to .gitignore\n.claude/.lint-ok\n' > $O/drafts/gitignore.additions
cat > $O/drafts/CLAUDE.md <<'EOF' ... EOF
echo written
```

## 5. Exit 0

Trial run on a copy in the session scratchpad, including the uv cache.

```bash
B=/Users/christoph/src/github.com/folkengine/.claude/docs/skill-evals/hooked/iteration-1/triages-claude-md-rules/without_skill
S=/private/tmp/claude-501/s/285197860820/scratchpad/trial
rm -rf $S; mkdir -p $S && cp -R $B/project $S/p && cp -R $B/outputs/drafts/.claude/. $S/p/.claude/ && cat $B/outputs/drafts/pyproject.additions.toml >> $S/p/pyproject.toml
export UV_CACHE_DIR=$S/uvcache CLAUDE_PROJECT_DIR=$S/p
cd $S/p && uv sync -q; echo "sync=$?"
jq . .claude/settings.json >/dev/null; echo "json=$?"
t(){ /usr/bin/time -p bash "$@"; echo "exit=$?"; }
echo '## gate clean'; echo '{"stop_hook_active":false}' | t .claude/hooks/lint-gate.sh
echo '## gate unchanged'; echo '{"stop_hook_active":false}' | t .claude/hooks/lint-gate.sh
mkdir -p src/shopapi/routes src/shopapi/repo
printf 'import sqlalchemy\n\nx=sqlalchemy.text( "select 1" )\n' > src/shopapi/routes/bad.py
printf 'import sqlalchemy\n\nx=sqlalchemy.text( "select 1" )\n' > src/shopapi/repo/ok.py
echo '## format'; echo "{\"tool_input\":{\"file_path\":\"$S/p/src/shopapi/repo/ok.py\"}}" | t .claude/hooks/format-python.sh; cat src/shopapi/repo/ok.py
echo '## gate bad'; echo '{"stop_hook_active":false}' | t .claude/hooks/lint-gate.sh
echo '## gate bad again'; echo '{"stop_hook_active":true}' | t .claude/hooks/lint-gate.sh
for m in 'fix: handle empty cart' 'feat(api)!: drop v1' 'updated stuff' 'Merge branch x'; do printf '%s\n' "$m" > $S/msg; bash $B/outputs/drafts/.githooks/commit-msg $S/msg; echo "$m => $?"; done
```

Exit codes inside the run: `uv sync` 0, `jq` 0; lint gate clean 0, unchanged 0, bad 2, bad again 0; format 0; commit-msg 0, 0, 1 (expected rejection), 0.
