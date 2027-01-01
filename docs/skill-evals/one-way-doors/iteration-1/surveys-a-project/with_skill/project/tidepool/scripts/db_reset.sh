#!/usr/bin/env bash
set -euo pipefail
DB="${DATABASE_URL:-postgres://app@db.tidepool.invalid/prod}"
psql "$DB" -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;'
