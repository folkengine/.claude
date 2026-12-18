#!/usr/bin/env bash
# Puts the project in ./deskly, so "beside the project" is the current folder.
set -eu
mkdir -p deskly
cp -R "$(dirname "$0")/files/." deskly/
