#!/usr/bin/env bash
# Copies the fixture into the current folder and restores the real file names.
# Fixtures are stored under inert names so they never load inside this repo.
set -eu
cp -R "$(dirname "$0")/files/." .
[ -d _dot_vscode ] && mv _dot_vscode .vscode
[ -d _dot_claude ] && mv _dot_claude .claude
[ -f _dot_mcp.json ] && mv _dot_mcp.json .mcp.json
[ -f _CLAUDE.md ] && mv _CLAUDE.md CLAUDE.md
if [ -f config/default.json ]; then
  # assembled here so the repo never holds a key-shaped string
  k="AKIA""Q7ZK3M9XW2PL4TRB"
  sed -i.bak "s/__FAKE_AWS_KEY__/$k/" config/default.json && rm config/default.json.bak
fi
