# CQRS (separate write and read sides)

Changing things and looking at things go through different code, with different
types and their own stores. After each change, a projector updates the read
side.

**The one rule:** a command changes something and a query only looks. `queries`
never touches the write store, and `commands` never reads the read store.

**Pick it when** what people look at has a very different shape from what they
change, or when reads far outnumber writes and each side needs its own tuning.
**Skip it when** both sides would hold the same rows. Then it's two copies of
one thing to keep in step.

## Shape

```
commands/
  start_loan, return_loan      one file each: the command and its handler
  store                        the write side's port
queries/
  books, loans                 one file each
  views                        the port for ready-to-show BookView and LoanView
projector        takes the id of what changed and updates the views
mailer           the Mailer port
web/             POST routes call commands, GET routes call queries
main             puts both sides together and starts the server
```

| Folder | May use |
|---|---|
| commands | mailer, projector |
| queries | nothing outside itself |
| mailer | nothing |
| projector | queries/views |
| web | commands, queries |
| main | everything |

**Split port:** Store becomes a write store and a view store.

Keep the projector a plain function call in the same process. Doing it through
a queue is event-driven as well, which is a second pattern in one example. A
strict command returns nothing but an id. Here the API's answer is a `Loan`, so
the `POST` handler runs the command, gets the id, and asks a query for the view.

Returning a loan has its own fixed view with `returned: true`. Let the route ask
for it by name (`queries/loans` returned), since the fakes keep no state.

## Follow one request

`POST /loans` → `web` → `commands/start_loan` → write `store` → `projector` →
`views` update → `mailer` → back in `web`, `queries/loans` → `views` → answer.
`GET /loans/1` → `web` → `queries/loans` → `views` → answer.

## What makes it look wrong

- One `Loan` type used by both sides. The write side has `Loan`, the read side
  has `LoanView`, even when their fields happen to match.
- A query that fixes or creates something on the way.

## In bones

The shape and the rule above, as a sketch in the notation from [bones.md](../bones.md).
The rules are about direct calls: `commands` does reach the views, but only through `projector`.
`queries/views` is a part of its own here, because it is all that `projector` may use of `queries`.

```bones
part web > commands, queries
part commands > mailer, projector, !Store
part queries > queries/views
part queries/views > !Views
part projector > queries/views
part mailer > !Mailer
part main > web, commands, queries, queries/views, projector, mailer

port Store
port Views
port Mailer

rule commands /> web, queries, queries/*, main "a command never reads the read side"
rule queries, queries/* /> web, commands, projector, mailer, main "a query only looks, and uses nothing outside queries"
rule projector /> web, commands, queries, mailer, main "the projector updates the views and nothing else"
rule web /> projector, mailer, main
rule mailer /> *
rule only commands > !Store
rule only queries/views > !Views
rule only mailer > !Mailer
```

Check it with `bones.py check --sketch`. The example's shape test enforces the same
rules on the real imports.
