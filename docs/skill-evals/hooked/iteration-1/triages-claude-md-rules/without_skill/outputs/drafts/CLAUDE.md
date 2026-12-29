# shopapi

FastAPI service behind the storefront. Python 3.13, managed with uv.

@docs/ARCHITECTURE.md

## Commands

- `make fmt` formats everything with ruff.
- `make lint` runs `ruff check` and `mypy`. It takes about 8 seconds.
- `make test` runs the full suite, including the Postgres integration tests.
  It takes about 12 minutes.
- `make test-fast` runs the unit tests only (about 20 seconds).

## Rules

- After changing code, run `make test-fast`. Run `make test` before a change
  is ready to merge, or when it touches `repo/` or the database.
- Prefer small functions. Explain the trade-offs before a big refactor.
- Never commit or push unless I asked you to in this conversation.
- Commit messages follow Conventional Commits (`feat:`, `fix:`, `chore:` …).
- Handlers stay thin: no SQL in `routes/`. Queries go in `repo/`.
- Never read, print or copy `.env` or anything under `secrets/`, by any route.

Enforced automatically: formatting on edit, `make lint` before you finish.
