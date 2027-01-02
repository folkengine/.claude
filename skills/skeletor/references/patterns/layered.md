# Layered

Each layer talks only to the one below it. The oldest shape, and the one most
frameworks' tutorials grow into.

**The one rule:** calls go down, one layer at a time. `web` never reaches
`repositories`, and nothing calls up.

**Pick it when** the app is mostly "take a request, read or write rows, answer",
and one team owns all of it.
**Skip it when** the rules are the hard part. They end up leaning on the
database's types, because that's the layer below them.

## Shape

```
web/            handlers: turn a request into a call, and the result into an answer
services/       one function per thing the app can do
repositories/   the Store port
clients/        the Mailer port
schemas         Book, Loan, and the request body; every layer may use these
main            builds the app and starts the server
```

| Folder | May use |
|---|---|
| web | services, schemas |
| services | repositories, clients, schemas |
| repositories, clients | schemas |
| schemas | nothing |
| main | everything |

## Follow one request

`POST /loans` → `web` loans handler → `services` lend → `repositories` add loan
→ back in `services`, `clients` mailer → answer.

## What makes it look wrong

- Interfaces in front of the repositories. That's a step towards hexagonal.
  Here the service names the repository directly.
- A layer that's skipped "because it only passes the call along". Passing it
  along is the pattern.

## In bones

The shape and the rule above, as a sketch in the notation from [bones.md](../bones.md).
`schemas` holds types, not calls, so it isn't a part here.

```bones
part web > services
part services > repositories, clients
part repositories > !Store
part clients > !Mailer
part main > web, services, repositories, clients

port Store
port Mailer

rule layers web > services > repositories, clients "calls go down, one layer at a time"
rule * /> main "nothing calls the start-up code"
rule only repositories > !Store
rule only clients > !Mailer
```

Check it with `bones.py check --sketch`. The example's shape test enforces the same
rules on the real imports.
