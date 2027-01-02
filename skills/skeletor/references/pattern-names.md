# Pattern names for parts, ports, and types

A reader who knows the catalogs reads `services:TransactionScript` and knows
what is inside without opening the folder. That is the whole reason to name a
pattern in the bones.

## How to name

- **Name what the code does, not what the folder is called.** A folder called
  `services` that holds the SQL is a Transaction Script. It is a Service Layer
  only if it hands the deciding to something else.
- **Only when it's plain.** If you have to argue for the name, leave it off.
  Most parts in most apps get none, and a map where every part has one has
  been forced.
- **One name, from a catalog below, spelled as the catalog spells it.** Don't
  invent names and don't combine two.
- **A mismatch is an odd bone.** A class named `BookingRepository` that is an
  Active Record gets the role it plays, and one `odd` line saying so.

## Patterns of Enterprise Application Architecture (Fowler)

| Name | It's this when | Usually a |
|---|---|---|
| Transaction Script | One procedure per request; the rules and the data access sit together | part |
| Domain Model | Objects hold both the data and the rules about it | part |
| Table Module | One class handles every row of one table | part |
| Service Layer | A thin set of operations over a domain model; it coordinates and doesn't decide | part |
| Repository | Looks like a collection of domain objects; hides how they are stored | part |
| Data Mapper | Moves data between objects and the database so neither knows the other | part |
| Active Record | An object wraps one row and saves itself | part |
| Table Data Gateway | One object with the queries for one table, returning plain rows | part |
| Row Data Gateway | One object per row, no rules in it | part |
| Gateway | Wraps access to one outside system behind plain calls | part or port |
| Front Controller | One handler takes every request and sends it on | part |
| Page Controller | One handler per page or action | part |
| Remote Facade | A coarse front over fine-grained objects, for callers in another process | part |
| Unit of Work | Keeps track of what changed and writes it all at once | part |
| Data Transfer Object | Carries data between processes; no behavior | type |

A Service Stub is what every fake in a skeleton is. Don't write it as a role.

These are the ones met most often. All 51, with page numbers and the rules
behind the ones that have a shape, are in [catalogs/poeaa.md](catalogs/poeaa.md).

## Enterprise Integration Patterns (Hohpe and Woolf)

Use these where the app sends or receives messages. These are the ones met
most often. All 65, with the rules behind the ones that have a shape, are in
[catalogs/eip.md](catalogs/eip.md).

| Name | It's this when | Usually a |
|---|---|---|
| Point-to-Point Channel | Each message goes to exactly one receiver | port |
| Publish-Subscribe Channel | Each message goes to everyone who listens | port or part |
| Dead Letter Channel | Where messages go that couldn't be delivered or handled | port |
| Channel Adapter | Connects something that knows nothing of messaging to a channel | part |
| Messaging Gateway | Hides the messaging calls behind a plain interface | part |
| Service Activator | Takes a message and calls a service with it | part |
| Event-Driven Consumer | Is called when a message arrives | part |
| Polling Consumer | Asks for the next message when it is ready | part |
| Competing Consumers | Several receivers share one channel to spread the work | part |
| Message Router | Sends a message on to one of several channels, and doesn't change it | part |
| Message Translator | Changes a message's format and nothing else | part |
| Process Manager | Keeps the state of a multi-step flow and decides the next step | part |
| Command Message | Asks a receiver to do something | type |
| Event Message | Says that something happened | type |
| Document Message | Carries data and leaves the receiver to decide what to do | type |

## Domain-Driven Design (Evans) and ports-and-adapters (Cockburn)

| Name | It's this when | Usually a |
|---|---|---|
| Aggregate | A cluster of objects changed only through its root | type or part |
| Domain Service | A rule that belongs to no single object | part |
| Factory | Builds a whole aggregate in a valid state | part |
| Anti-Corruption Layer | Translates another system's model so it doesn't leak in | part |
| Adapter | In a hexagonal app: the code on the outside of a port, driving the core or driven by it | part |

## What this isn't

These name one part. The five shapes in `patterns/` (layered, hexagonal,
event-driven, CQRS, modular monolith) describe a whole app, and a whole app's
shape is said with `rule` lines, not with a name. Each pattern file ends with
its rules in bones.
