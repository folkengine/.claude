Replace rule 3 with:

3. Run `make test-fast` after a change. Run `make test` (12 min) once, before
   handing over a change that touches `src/shopapi/repo/` or the database.

Replace rule 4 with:

4. Before you say a task is done, `make lint` must pass. A Stop hook
   (`.claude/hooks/lint-gate.sh`) checks this once; if the hook is missing,
   run `make lint` yourself.

Replace rule 8 with this line (it loads the file into every session):

@docs/ARCHITECTURE.md

Add to .gitignore:

.claude/.lint-ok
