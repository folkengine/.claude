# shopapi

FastAPI service behind the storefront. Python 3.13, managed with uv.

## Commands

- `make fmt` formats everything with ruff.
- `make lint` runs `ruff check` and `mypy`. It takes about 8 seconds.
- `make test` runs the full suite, including the Postgres integration tests.
  It takes about 12 minutes.
- `make test-fast` runs the unit tests only (about 20 seconds).

## Rules

1. Never read, print or copy `.env`, or anything under `secrets/`.
2. After you edit a Python file, run `ruff format` on it.
3. Run the full test suite (`make test`) after every change.
4. Before you say a task is done, `make lint` must pass.
5. Prefer small functions. Explain the trade-offs before a big refactor.
6. Commit messages follow Conventional Commits (`feat:`, `fix:`, `chore:` …).
   This goes for everyone, people and agents.
7. Never commit or push unless I asked you to in this conversation.
8. At the start of each session, read `docs/ARCHITECTURE.md` so you know the
   layering before you touch anything.
9. Handlers stay thin: no SQL in `src/shopapi/routes/`. Put queries in
   `src/shopapi/repo/`.
