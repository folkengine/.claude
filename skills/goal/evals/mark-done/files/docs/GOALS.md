# Goal

**A person can turn a CSV of books into a printable HTML reading list with one command.**

Why: Today the tool only prints titles to the terminal.

Set: 2026-12-20

## Deliverables

| ID | Deliverable | Show | Status |
|---|---|---|---|
| D-1 | Titles print with author and year | Run: `python3 booklist.py books.csv`<br>See: the line `Dune — Frank Herbert (1965)` | shown 2026-12-21 a1b2c3d |
| D-2 | One command writes an HTML file | Run (new): `python3 booklist.py books.csv --html out.html`<br>See: `out.html` opens with one table row for each book | todo |
| D-3 | Books sort by rating, best first | Run (new): `python3 booklist.py books.csv --html out.html`<br>See: Dune is the first row, Ubik is the last | todo |

Status is `todo`, `doing`, or `shown <YYYY-MM-DD> <short commit>`.

## Not goals

- A web UI or a server.
- A database.
- New dependencies. Standard library only.

## For agents

1. Before you start a task, name the deliverable it serves (`D-n`). If it serves none, say so and ask before you do it.
2. Unless told otherwise, work on the first deliverable that is not `shown`.
3. A deliverable is done only when its Run step gives its See result. Check it with `/showme D-n`. Passing tests are not enough.
4. Do not do things in "Not goals". If one of them blocks you, stop and say so.
5. Do not edit the Goal, the Deliverables text, or Not goals. Propose the change to the developer.
