# The example app: a lending desk

Every example in the collection is the same app, so that when two are put
side by side the only difference is the architecture. A small library lends
books. That's all it does.

If the user names their own domain ("hexagonal, but for invoices"), use it at
the same size: two kinds of thing, about six endpoints, two ports. Then
`scripts/rattle.py` doesn't apply, and the smoke test stands in for it.

## Outside: the same in every example

| Endpoint | In | Out | Ports |
|---|---|---|---|
| `GET /health` | none | `200 {"status": "ok"}` | none |
| `GET /books` | none | `200 [Book]` | Store |
| `GET /books/{id}` | id | `200 Book` | Store |
| `POST /loans` | `{book_id, member}` | `201 Loan` | Store, Mailer |
| `GET /loans/{id}` | id | `200 Loan` | Store |
| `POST /loans/{id}/return` | id | `200 Loan`, with `returned: true` | Store |

- `Book`: `id`, `title`, `author`, `available`
- `Loan`: `id`, `book_id`, `member`, `due_on`, `returned`

Field names are `snake_case` on the wire in every language. The exact fixed
answers are in `assets/lending-desk.json`. Copy the values from there.

## Ports

- **Store**: keeps books and loans. The fake returns the one book and the one
  loan.
- **Mailer**: sends the member a note when a loan starts. The fake logs one
  line, the same one each time.

A pattern file may split these or add one (a queue, a second store). It says
so when it does.
