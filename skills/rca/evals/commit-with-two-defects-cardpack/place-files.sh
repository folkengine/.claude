#!/usr/bin/env bash
# Copies a cardpack.rs checkout (tracked files and git history) into the run folder.
# The RCA needs the history, so .git comes along. The source repo is only read.
set -eu
src="${CARDPACK:-$HOME/src/github.com/ImperialBower/cardpack.rs}"
(cd "$src" && git ls-files -z | rsync -a -0 --files-from=- ./ "$OLDPWD/")
rsync -a "$src/.git" ./
