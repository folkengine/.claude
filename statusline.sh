#!/bin/bash
# Claude Code status line: repo: model/effort (N% ctx) owner/repo, linked to GitHub
input=$(cat)

dir=$(echo "$input" | jq -r '.workspace.current_dir // .cwd // empty' 2>/dev/null)
[ -z "$dir" ] && dir=$PWD

top=$(git --no-optional-locks -C "$dir" rev-parse --show-toplevel 2>/dev/null)
repo=$(basename "${top:-$dir}")

model=$(echo "$input" | jq -r '.model.display_name // empty' 2>/dev/null)
effort=$(echo "$input" | jq -r '.effort.level // empty' 2>/dev/null)
used=$(echo "$input" | jq -r '.context_window.used_percentage // empty' 2>/dev/null)

out="$repo:"
[ -n "$model" ] && out="$out $model"
[ -n "$effort" ] && out="$out/$effort"
if [ -n "$used" ]; then
  out="$out ($(printf '%.0f' "$used")% ctx)"
fi
# Clickable link (OSC 8) to the GitHub repo, when origin is on github.com.
url=$(git --no-optional-locks -C "$dir" remote get-url origin 2>/dev/null)
if [[ "$url" =~ ^(https://([^/@]+@)?|ssh://git@|git@)github\.com[:/]([A-Za-z0-9._-]+/[A-Za-z0-9._-]+)/?$ ]]; then
  slug=${BASH_REMATCH[3]%.git}
  out="$out "$'\e]8;;'"https://github.com/$slug"$'\e\\'"$slug"$'\e]8;;\e\\'
fi
printf '%s\n' "$out"
