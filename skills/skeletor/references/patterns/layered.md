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
