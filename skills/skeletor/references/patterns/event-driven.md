# Event-driven

The web process records what happened and says so. Other processes listen and
do the slow or unrelated work. Nobody waits for them.

**The one rule:** the side that publishes doesn't know who listens. `web` and
`worker` never import each other; they share only `events` and the queue.

**Pick it when** some work is slow, may fail, or belongs to someone else, and
the caller doesn't need its result.
**Skip it when** the caller needs the answer now, or one process does the job.
You pay with harder debugging and answers that arrive later.

## Shape

```
types            Book, Loan, and the request body
events           LoanStarted, LoanReturned: names and fields, no behavior
queue            the Queue port: publish(event), take() -> list of events, often empty
store            the Store port
mailer           the Mailer port; only the worker uses it
web/             handlers: call the store, publish an event, answer
worker/
  handlers       one per event
  main           take an event, find its handler, run it, repeat
main             starts the web process
```

| Folder | May use |
|---|---|
| types, events | nothing |
| queue | events |
| store, mailer | types |
| web | types, events, queue, store |
| worker | types, events, queue, store, mailer |
| main | web, queue, store |

**Extra port:** Queue. **Two processes**, each with its own start command.

Mail moves: `POST /loans` no longer sends it. It publishes `LoanStarted`, and the
worker's handler sends the note.

The two processes share no memory, so nothing the web side publishes can reach
the worker here. To let people see the flow anyway, the fake queue hands the
worker one fixed `LoanStarted` when it starts, and then stays empty while the
worker waits. `LoanReturned` has a handler too, which sends a thank-you note, so
that each event has someone listening.

## Follow one request

`POST /loans` → `web` → `store` add loan → `queue` publish `LoanStarted` → answer.
Later, in the other process: `worker/main` take → `worker/handlers`
loan started → `mailer`.

## What makes it look wrong

- `web` calling a worker handler directly, or importing it "for now".
- An event named like an order, `SendMail`. Events say what happened.
- The handler's result finding its way back into the web answer.

## In bones

The shape and the rule above, as a sketch in the notation from [bones.md](../bones.md).
`types` and `events` hold names and fields, not calls, so they aren't parts here.

```bones
part web > queue, store
part worker > queue, store, mailer
part queue > !Queue
part store > !Store
part mailer > !Mailer
part main > web, queue, store

port Queue
port Store
port Mailer

rule web, main /> worker "the side that publishes doesn't know who listens"
rule worker /> web
rule only worker > mailer "only the worker sends mail"
rule queue, store, mailer /> * "a port calls nothing in the app"
rule * /> main
rule only queue > !Queue
rule only store > !Store
rule only mailer > !Mailer
```

Check it with `bones.py check --sketch`. The example's shape test enforces the same
rules on the real imports.
