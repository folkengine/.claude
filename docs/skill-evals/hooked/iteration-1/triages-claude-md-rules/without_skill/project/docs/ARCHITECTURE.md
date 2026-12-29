# Architecture

Three layers. Each one only calls the layer below it.

1. `routes/`: HTTP handlers. Parse the request, call a service, shape the reply.
2. `services/`: business rules. No HTTP types, no SQL.
3. `repo/`: SQLAlchemy queries. The only place that talks to Postgres.

Settings come from the environment (`.env` in development). Secrets for
staging and production live under `secrets/` and are never committed.
