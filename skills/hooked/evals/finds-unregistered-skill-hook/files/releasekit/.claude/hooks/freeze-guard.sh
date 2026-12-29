#!/bin/bash
# PreToolUse guard for the release freeze (the /release-freeze skill).
# While <project>/.claude/release-freeze exists, deny publishing.
# Exit 0 = allow; exit 2 = deny (stderr is shown to Claude).

FLAG="${CLAUDE_PROJECT_DIR:-.}/.claude/release-freeze"
[ -f "$FLAG" ] || exit 0

INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')

[ "$TOOL" = "Bash" ] || exit 0

case "$CMD" in
  *"npm publish"*|*"pnpm publish"*|*"yarn publish"*)
    echo "Release freeze is on (.claude/release-freeze). Do not publish. Tell the user the freeze blocked it; they turn it off with /release-freeze off." >&2
    exit 2
    ;;
esac

exit 0
