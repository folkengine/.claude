#!/usr/bin/env bash
set -euo pipefail
for f in migrations/*.sql; do psql "$DATABASE_URL" -f "$f"; done
