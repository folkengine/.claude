#!/usr/bin/env bash
# Copies a clean pkcore checkout (tracked files only) into the run folder.
set -eu
src="${PKCORE:-$HOME/src/github.com/ImperialBower/pkcore}"
(cd "$src" && git ls-files -z | rsync -a -0 --files-from=- ./ "$OLDPWD/")
