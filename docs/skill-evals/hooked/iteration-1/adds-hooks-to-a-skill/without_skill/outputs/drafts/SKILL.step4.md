<!-- Replaces step 4 in SKILL.md -->
4. A hook runs `scripts/check_migration.py` after each edit to a file under
   `migrations/versions/`. Fix what it reports before you go on. If you wrote
   the file some other way (a shell command, `alembic revision`), run
   `python3 scripts/check_migration.py <file>` yourself.
