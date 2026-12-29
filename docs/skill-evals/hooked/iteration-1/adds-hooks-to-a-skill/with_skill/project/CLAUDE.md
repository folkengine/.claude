# ledger

Double-entry ledger service. Postgres, SQLAlchemy, Alembic.

- Schema changes go through the `migration-planner` skill.
- Migrations are applied by a human from the deploy box, never from a laptop
  and never by an agent.
