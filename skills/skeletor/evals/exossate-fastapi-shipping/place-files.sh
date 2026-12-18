#!/usr/bin/env bash
# Puts the project in ./parcelo, so "beside the project" is the current folder.
set -eu
mkdir -p parcelo
cp -R "$(dirname "$0")/files/." parcelo/
[ -f parcelo/_dot_env ] && mv parcelo/_dot_env parcelo/.env
