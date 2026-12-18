# Hexagonal (ports and adapters)

The app's own logic sits in the middle and knows nothing about the web, the
database, or mail. It says what it needs as an interface (a port). Code at the
edge fits the port (an adapter).

**The one rule:** everything points inward. `core` imports nothing from
`adapters`, and no framework.

**Pick it when** the rules matter more than the plumbing, when you want to test
them with no database, or when the same logic has several ways in.
**Skip it when** the core would be empty pass-through code. Layered is cheaper.

## Shape

```
core/
  model          Book, Loan: plain types, no framework
  ports          Store and Mailer, as interfaces the core owns
  lending        the use cases; takes a Store and a Mailer when it's built
adapters/
  inbound/
    http         routes, the request body, and the wire form of the answers
    cli          a second way in: prints the books
  outbound/
    memory_store fits the Store port
    log_mailer   fits the Mailer port
main             the only place that knows both sides: builds the adapters, hands
                 them to the core, hands the core to http or cli
```

| Folder | May use |
|---|---|
| core | itself and the standard library |
| adapters/inbound | core |
| adapters/outbound | core |
| main | everything |

The second way in is the point of the pattern: `http` and `cli` call the same
use case, and the core can't tell which. `main` with the argument `books`
runs the cli, and with no argument it starts the server.

## Follow one request

`POST /loans` → `adapters/inbound/http` → `core/lending` lend → the `Store` port
(answered by `memory_store`) → the `Mailer` port (answered by `log_mailer`) →
answer.

## What makes it look wrong

- Ports next to the adapters. The core owns them, because they're written in
  the core's words.
- Web or serialization attributes on the core's types, where the language lets
  you avoid it. The adapter owns the wire form.
- The core building its own adapter, even as a default.

If the user wants the core's purity proved and enforced, that's
`/domain-kernel`.
