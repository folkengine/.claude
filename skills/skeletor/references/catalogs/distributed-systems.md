# Catalog: Designing Distributed Systems

Brendan Burns. O'Reilly, second edition, 2024. The electronic edition has no
fixed page numbers, so entries point at chapters.

The book's patterns are about how programs are **deployed and arranged**:
which containers run beside each other, how many copies there are, how work is
shared out between them. Bones describes one app's code. So most of these
patterns show up at the edges of a block: in the `run` lines, in the ports,
and in a few operational endpoints. Several don't show at all from inside one
repository, and "What bones can't say yet" says which.

How to read "Shows up as":

- **run**: it shows in the entry points. The name goes on the part that entry
  point starts.
- **port**: from this app's side, it is something outside the process.
- **part**: code in this repository that plays the role.
- **endpoint**: look for it in the endpoint list.
- **left**: a loop or a setting inside one part.
- **outside**: it is set up where the app is deployed. If the repository holds
  the deployment files, say so in Shape; it is not a bone.
- **rules**: see "Rules" below.

## Containers that run beside the app (chapters 3 to 5)

All three are a second container on the same machine as the app, sharing its
disk or its network. If the repository builds that second container, it is a
part with a `run` line of its own that ends `beside` the app's part.

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Sidecar | 3 | run, part, rules | A helper that adds something to the app without changing it: HTTPS in front of it, a config file kept in step, a debug page. The app doesn't know it is there |
| Ambassador | 4 | port or part, rules | The app talks to a fixed local address, and the ambassador decides where the call really goes: which shard, which environment, which of two versions |
| Adapter | 5 | run, part, rules | A helper that reads what the app already puts out (logs, metrics, health) and offers it in the form the platform expects |

## Serving (chapters 6 to 10)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Replicated Load-Balanced Service | 6 | run, endpoint, outside | Several identical copies of one server behind a load balancer: `x+` on its `run` line. Look for a readiness endpoint that the balancer polls |
| Stateless Service | 6 | part | No copy keeps anything between requests, so any copy can take any request. Nothing in the part holds state outside a port |
| Session Tracked Service | 6 | outside | The balancer sends one user's requests to the same copy each time, because a copy keeps something for that user |
| Caching Layer | 6 | port or outside | A cache sits between the callers and the app and answers repeats itself. The same layer often does rate limiting and ends HTTPS |
| Sharded Service | 7 | part or outside | Each copy holds a different slice of the data, and a function of the request picks the copy |
| Scatter/Gather | 8 | part, rules | A root sends one request to many leaves at once and merges what comes back |
| Decorator | 9 | part | A small function that changes a request on its way in, or an answer on its way out, and passes it to the real service |
| Event-Based Pipeline | 9 | rules | Functions joined by events: each finishes and raises the event that starts the next |
| Ownership Election | 10 | port, left | Copies compete for a lock or a lease in a shared store, and only the holder does the work |

## Batch work (chapters 11 to 13)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Work Queue | 11 | port, run, rules | A source lists pieces of work that don't depend on each other, and workers take them one at a time |
| Multiworker | 11 | run | One worker is made of several containers run in order, each doing one step on the same piece of work |
| Copier | 12 | part | Takes one stream of work and sends every item down two or more streams |
| Filter | 12 | part | Passes on the items that meet a test and drops the rest |
| Splitter | 12 | part | Sends each item to one of two queues by a test, and drops none |
| Sharder | 12 | part | Spreads one queue evenly over several by a function of the item |
| Merger | 12 | part | Takes two or more queues and makes one |
| Join | 13 | part | Holds the results of work done in parallel until all of them are in, then passes them on together. The book also calls it barrier synchronization |
| Reduce | 13 | part | Folds many results into one: a count, a sum, a histogram |

## Names that clash

Three names here mean something else in another catalog. When you use one,
make the part's job line say which is meant.

| Name | Here | Elsewhere |
|---|---|---|
| Adapter | A container beside the app that reshapes its logs, metrics, or health | In ports-and-adapters, the code on the outside of a port ([../pattern-names.md](../pattern-names.md)) |
| Splitter | Sends each item to one of two queues | In [eip.md](eip.md), breaks one message into several. This book's Splitter is that book's Content-Based Router |
| Scatter/Gather | A root and its leaves answering one request | In [eip.md](eip.md), Scatter-Gather is the same idea over message channels |

This book's Copier, Filter, Join, and Reduce also have near relatives in
[eip.md](eip.md): Recipient List, Message Filter, and Aggregator. For an app
built on a messaging system, prefer that book's names.

## Rules

`!>Queue` is "sends to the queue" and `!<Queue` is "receives from it". Each
sketch passes `bones.py check --sketch`, and each rule fails when the call it
forbids is added.

**Sidecar.** `beside` says the two are separate processes on one machine, and
`check` then refuses any call between them. What is left to write is what the
helper alone touches.

```bones
part app > !SharedDisk
part sidecar > !SharedDisk, !ConfigService

run app-server > app
run config-sync > sidecar beside app

rule only sidecar > !ConfigService "the app doesn't know where its config comes from"
```

**Ambassador.** The app names one local address and nothing beyond it.

```bones
part app > !Local
part ambassador > !ShardA, !ShardB

run app-server > app
run shard-proxy > ambassador beside app

rule only ambassador > !ShardA, !ShardB "only the ambassador knows where the call really goes"
```

**Adapter.** The app keeps its own format, and one helper speaks the standard one.

```bones
part app > !>Logs
part adapter > !<Logs, !>Monitoring

run app-server > app
run log-adapter > adapter beside app

rule only adapter > !>Monitoring "the app never talks to the monitoring system itself"
```

**Scatter/Gather.**

```bones
part root > leaves/east, leaves/west
part leaves/east > !IndexEast
part leaves/west > !IndexWest

rule only root > leaves/* "every request enters at the root"
rule leaves/* /> leaves/* "a leaf answers for its own slice and asks no other leaf"
```

**Work Queue.** The source and the workers meet only at the queue.

```bones
part source > !>Queue
part worker > !<Queue, !Store

run list-work > source
run do-work > worker x+

rule only source > !>Queue "one side fills the queue"
rule only worker > !<Queue "the other side drains it"
rule source /> worker "whoever lists the work doesn't know who does it"
rule worker /> source
```

**Event-Based Pipeline, and the batch steps of chapter 12.** The same shape as
Pipes and Filters in [eip.md](eip.md).

```bones
part steps/copier > !<Uploads, !>ToThumbnail, !>ToTranscode
part steps/thumbnail > !<ToThumbnail, !>Done
part steps/transcode > !<ToTranscode, !>Done

rule steps/* /> steps/* "a step knows its queues and no other step"
```

**Ownership Election.**

```bones
part scheduler > election
part election > !Locks

rule only election > !Locks "one part competes for the lock, and the rest ask it who holds it"
```

## What the book covers that isn't used

- **Chapter 2** explains ideas the patterns lean on. Two of them do show in
  bones under other names: a health check is an endpoint, and idempotency is
  the Idempotent Receiver guard in [eip.md](eip.md).
- **Chapter 14**, monitoring and observability: where logs, metrics, and
  traces go is a port, and what reshapes them is an Adapter. The practices
  themselves are about running the system.
- **Chapter 15**, AI inference: a hosted model is a port like any other
  outside system.
- **Chapter 16**, common failures: these are things that go wrong while a
  system runs. None is a shape, so none is a name or a rule.

## What bones can't say yet

How many copies run is said with `x3` or `x+` on a `run` line, and what runs
beside what with `beside`. It can say that copies exist, not whether each one
holds a different slice of the data, so a Sharded Service still reads like a
replicated one. This is still out of reach:

- **What stands in front.** A load balancer, a cache, and the place HTTPS
  ends are usually not in the repository, so they are not in the block, yet
  they decide what the endpoints' guards can assume.
