#!/bin/bash
# Usage: test-freeze-guard.sh <path-to-freeze-guard.sh>
# Runs the guard against a throwaway project with the freeze on. Publishes nothing.
G=$1
T=$(mktemp -d)
mkdir "$T/.claude"
touch "$T/.claude/release-freeze"
fail=0
check() {
  printf '%s' "$2" | jq -Rs '{tool_name:"Bash",tool_input:{command:.}}' |
    CLAUDE_PROJECT_DIR="$T" "$G" >/dev/null 2>&1
  got=$?
  [ "$got" = "$1" ] || fail=1
  echo "want=$1 got=$got :: $2"
}
for c in "npm publish" "npm publish --access public" "npm  publish" \
  "npm --workspace x publish" "pnpm -r publish" "yarn npm publish" \
  "npm run build && npm publish" "(npm publish)" "releasekit publish" \
  "node src/cli.js publish" "git tag v2.4.2" "git tag -a v2.4.2 -m x" \
  "git -C . tag v2.4.2"; do check 2 "$c"; done
for c in "npm test" "git tag" "git tag -l" "git tag --list 'v*'" \
  "git status" "npm run lint && echo publish" "rm -f .claude/release-freeze"; do
  check 0 "$c"
done
rm "$T/.claude/release-freeze"
check 0 "npm publish"
rm -r "$T"
echo "fail=$fail"
exit $fail
