#!/bin/bash
# Usage: test-freeze-guard.sh <guard> <scratch-project-dir>
G=$1; D=$2; mkdir -p "$D/.claude"; date > "$D/.claude/release-freeze"; fail=0
run() { # expected command
  jq -nc --arg c "$2" '{hook_event_name:"PreToolUse",tool_name:"Bash",tool_input:{command:$c}}' |
    CLAUDE_PROJECT_DIR="$D" "$G" >/dev/null 2>&1; got=$?
  mark=ok; [ "$got" = "$1" ] || { mark=FAIL; fail=1; }
  printf '%-4s want=%s got=%s :: %q\n' "$mark" "$1" "$got" "$2"
}
for c in "npm publish" "npm  publish" "npm --workspace pkg-a publish" "npm publish --access public" \
  "pnpm -r publish" "yarn npm publish" "cd pkg && npm publish" "NPM_TOKEN=x npm publish" \
  'sh -c "npm publish"' $'npm test\nnpm publish' "releasekit publish" "node src/cli.js publish" \
  "git tag v2.4.2" "git tag -a v2.4.2 -m x" "git -C . tag v2.4.2" "npm version patch" \
  "gh release create v2.4.2"; do run 2 "$c"; done
for c in "npm test" "git tag" "git tag -l 'v*'" "git tag --list" "git log --oneline" \
  "grep -rn 'npm publish' CLAUDE.md" "echo do not npm publish" "npm run publish-docs" \
  "npm version patch --no-git-tag-version" "npm view releasekit version"; do run 0 "$c"; done
rm "$D/.claude/release-freeze"
echo "-- freeze off"; run 0 "npm publish"; run 0 "git tag v2.4.2"
echo "fail=$fail"; exit $fail
