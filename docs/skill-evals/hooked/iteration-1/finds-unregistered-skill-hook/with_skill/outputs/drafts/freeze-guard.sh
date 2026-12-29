#!/bin/bash
# PreToolUse (Bash) guard for the release freeze (the /release-freeze skill).
# While <project>/.claude/release-freeze exists, deny publishing and release tags.
# Exit 0 = allow; exit 2 = deny (stderr is shown to Claude).
# A seatbelt, not a sandbox: a script or alias that publishes gets past it.

FLAG="${CLAUDE_PROJECT_DIR:-.}/.claude/release-freeze"
[ -f "$FLAG" ] || exit 0

deny() {
  echo "Release freeze is on (.claude/release-freeze): $1 Do not look for another way. Tell the user the freeze blocked it; they turn it off with /release-freeze off." >&2
  exit 2
}

INPUT=$(cat)
# Freeze is on: if the command cannot be read, block rather than allow.
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty') ||
  deny "the guard could not read this command (is jq installed?)."

# One simple command per line; also look inside sh -c "..." and $(...).
SEGMENTS=$(printf '%s\n' "$CMD" |
  sed -E "s/-l?c[[:space:]]+[\"']/;/g; s/\\\$\(/;/g" |
  tr ';&|()`' '\n\n\n\n\n\n')

PREFIX='^[[:space:]]*(([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*|sudo|env|time|command|exec|npx|then|do)[[:space:]]+)*([^[:space:]]*/)?'
END="([[:space:]\"']|\$)"
PUBLISH="${PREFIX}(npm|pnpm|yarn|lerna)([[:space:]]+[^[:space:]]+)*[[:space:]]+publish${END}"
CLI="${PREFIX}(releasekit|node[[:space:]]+[^[:space:]]*cli\.js)[[:space:]]+publish${END}"
VERSION="${PREFIX}(npm|pnpm|yarn)[[:space:]]+version[[:space:]]+[^-]"
RELEASE="${PREFIX}gh[[:space:]]+release[[:space:]]+create${END}"
TAG="${PREFIX}git([[:space:]]+(-[Cc][[:space:]]+[^[:space:]]+|--[^[:space:]]+))*[[:space:]]+tag[[:space:]]+(.*)\$"

while IFS= read -r seg; do
  [[ $seg =~ $PUBLISH ]] && deny "do not publish."
  [[ $seg =~ $CLI ]] && deny "do not publish."
  [[ $seg =~ $RELEASE ]] && deny "gh release create makes a release tag."
  if [[ $seg =~ $VERSION && $seg != *--no-git-tag-version* && $seg != *--git-tag-version=false* ]]; then
    deny "'version' creates a git tag. To only bump, add --no-git-tag-version."
  fi
  if [[ $seg =~ $TAG ]]; then
    args=${BASH_REMATCH[${#BASH_REMATCH[@]}-1]}
    case "$args" in
      -l*|--list*|-n*|-v*|--verify*|-d*|--delete*|--contains*|--points-at*|--sort*|--merged*|[0-9]*\>*|\>*) ;;
      *) deny "do not create a release tag." ;;
    esac
  fi
done <<< "$SEGMENTS"

exit 0
