#!/bin/bash
# PostToolUse hook (Edit|Write): format the one file that was just edited.
f=$(jq -r '.tool_input.file_path // empty')
[ -n "$f" ] || exit 0
case "$f" in
  *.js|*.ts|*.json|*.md) npx --no-install prettier --write --ignore-unknown "$f" >/dev/null 2>&1 ;;
esac
exit 0
