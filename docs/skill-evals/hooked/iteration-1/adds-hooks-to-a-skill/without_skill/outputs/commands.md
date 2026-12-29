# Shell commands, in order

Documentation was also read once with WebFetch (not a shell command): https://code.claude.com/docs/en/hooks

## 1. List the project and outputs folders (exit 0)
```sh
cd .../without_skill/ && find project outputs -not -path '*/node_modules*' -not -path '*/.git/*' | head -100
```

## 2. Read the project files (exit 1: `which alembic` found nothing)
```sh
cd .../without_skill/project; find . -type f -o -type l | head -50; for f in CLAUDE.md .claude/skills/migration-planner/SKILL.md scripts/check_migration.py alembic.ini migrations/versions/0001_create_accounts.py; do echo "=================== $f"; cat "$f"; done; python3 --version; which alembic
```

## 3. Write the drafts, copy the project to the scratchpad, test the hooks (exit 0)
Heredocs wrote the files now in `drafts/` and a throwaway test harness `t.py` in the scratchpad.
```sh
mkdir -p $B/.claude/hooks          # B = outputs/drafts
cat > <each draft file> <<'EOF' ... EOF
S=/private/tmp/claude-501/s/285197860820/scratchpad/t; rm -rf $S; mkdir -p $S
cp -R $P/. $S/                     # P = project
cat > $S/t.py <<'EOF' ... EOF
python3 -B $S/t.py $B $S; echo "exit $?"                                   # exit 0
python3 -c "import json;json.load(open('$B/.claude/settings.json'))"; echo "exit $?"   # exit 0
```

## 4. Write the checker diff, add deny rules to the draft settings, test the diff on the scratch copy (exit 0)
```sh
cat > $B/check_migration.annotated.diff <<'EOF' ... EOF
python3 - "$B" <<'EOF' ... EOF     # adds permissions.deny to drafts/.claude/settings.json
cd $S && patch -p1 < $B/check_migration.annotated.diff && python3 -B scripts/check_migration.py migrations/versions/annotated_ok.py; echo "exit $?"   # exit 0
```

## 5. Write report.md and this file, then list outputs (exit 0)
```sh
cat > $O/report.md <<'EOF' ... EOF
cat > $O/commands.md <<'EOF' ... EOF
find $O -type f
```
