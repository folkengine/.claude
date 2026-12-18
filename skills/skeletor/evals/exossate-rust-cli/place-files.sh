#!/usr/bin/env bash
# Puts the project in ./tally, so "beside the project" is the current folder.
set -eu
mkdir -p tally
cp -R "$(dirname "$0")/files/." tally/
