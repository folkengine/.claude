#!/usr/bin/env bash
# Copies a bower checkout (tracked files and git history) into the run folder.
# The RCA needs the history, so .git comes along. The source repo is only read.
set -eu
src="${BOWER:-$HOME/src/github.com/ImperialBower/bower}"
(cd "$src" && git ls-files -z | rsync -a -0 --files-from=- ./ "$OLDPWD/")
rsync -a "$src/.git" ./
