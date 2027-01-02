# Catalog: Enterprise Integration Patterns

Gregor Hohpe and Bobby Woolf. Addison-Wesley, 2003. The electronic edition has
no fixed page numbers, so entries point at chapters.

The book has 65 patterns for connecting applications by sending messages: four
integration styles in chapter 2, and 61 messaging patterns in chapters 3 to 5,
7, 8, 10, and 11. Chapters 6, 9, and 12 are worked examples. This file lists
all 65 by the book's names, says what each shows up as in bones, and gives one
line for recognizing it in code.

How to read "Shows up as":

- **port**: a channel is outside the process, so it is a port:
  `port Orders:PointToPointChannel`. A part says which way it uses one:
  `!>Orders` sends to it, `!<Orders` receives from it.
- **part**: code that sits on a channel. A router, a translator, a consumer:
  `part pricing_router:ContentBasedRouter`.
- **type**: a message is a boundary type: `type LoanStarted:EventMessage`.
- **field**: it is one field of a message. Write the field in the type
  (`reply_to`, `correlation_id`) and the pattern's name in a `left` line if it
  matters.
- **guard**: a step in front of a handler.
- **run**: it shows in the entry points.
- **left**: a setting or a behavior inside one part. Name it in a `left` line
  at most.
- **rules**: it is about who calls whom. See "Rules" below.

In a skeleton every channel is a fake: sending does nothing, and a consumer
waits on a channel that is always empty, or is handed one fixed message when
it starts so that its handler can be seen to run.

## How applications are joined (chapter 2)

These four name the way this app reaches another one. Each is a role for the
port that leads there.

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| File Transfer | 2 | port | One app writes files to a place the other reads them from, on a schedule |
| Shared Database | 2 | port | Two or more apps read and write the same tables |
| Remote Procedure Invocation | 2 | port | This app calls a function the other app exposes, and waits for the answer |
| Messaging | 2 | port | The apps put messages on a channel that both can reach, and neither waits for the other |

## The parts of a messaging system (chapter 3)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Message Channel | 3 | port | A named queue or topic that a sender writes to and a receiver reads from. Use a more exact name from chapter 4 when one fits |
| Message | 3 | type | A header the messaging system reads and a body the apps read. Every message type is one, so the name alone says little |
| Pipes and Filters | 3 | rules | A chain of small steps joined by channels. Each step reads one channel and writes the next, and knows no other step |
| Message Router | 3 | part | A step that sends each message on to one of several channels and doesn't change it |
| Message Translator | 3 | part | A step that changes a message's format and nothing else |
| Message Endpoint | 3 | part | The code in an app that knows how to send to or receive from a channel. The rest of the app doesn't |

## Channels (chapter 4)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Point-to-Point Channel | 4 | port | Each message goes to exactly one receiver, however many are listening |
| Publish-Subscribe Channel | 4 | port, rules | Each message goes to every subscriber, and the sender doesn't know who they are |
| Datatype Channel | 4 | port | The channel carries one kind of message only, so a receiver knows what it has by where it came from. Its `{ }` holds exactly one type |
| Invalid Message Channel | 4 | port | Where a receiver puts a message it can't make sense of |
| Dead Letter Channel | 4 | port | Where the messaging system puts a message it couldn't deliver |
| Guaranteed Delivery | 4 | left | Messages are written to disk on the way, so a crash doesn't lose them. A setting on the channel or the send |
| Channel Adapter | 4 | part | Code that joins an app that knows nothing of messaging to a channel, through its screens, its API, or its database |
| Messaging Bridge | 4 | part | A set of adapters that copies messages between two different messaging systems |
| Message Bus | 4 | port, rules | One shared set of channels, one shared message format, and one shared set of commands that every app plugs into |

## What a message says (chapter 5)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Command Message | 5 | type | It asks the receiver to do something. Named as an order: `StartLoan` |
| Document Message | 5 | type | It hands over data and leaves the receiver to decide what to do with it |
| Event Message | 5 | type | It says something happened. Named in the past: `LoanStarted` |
| Request-Reply | 5 | rules | Two messages on two channels: a request one way and a reply back the other |
| Return Address | 5 | field | The request names the channel the reply should go to |
| Correlation Identifier | 5 | field | The reply carries an id taken from the request, so the requestor can match them |
| Message Sequence | 5 | field | A large piece of data is sent as several messages, each carrying its position and a sign of the last one |
| Message Expiration | 5 | field | The message carries a time after which nobody should act on it |
| Format Indicator | 5 | field | The message says which version or format it is in |

## Routing (chapter 7)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Content-Based Router | 7 | part | It reads something in the message and picks the one channel to send it to |
| Message Filter | 7 | part | It passes on the messages that match and drops the rest. One channel out |
| Dynamic Router | 7 | part | A router whose list of destinations is built at run time from messages the destinations send it |
| Recipient List | 7 | part | It works out a list of receivers for each message and sends a copy to each |
| Splitter | 7 | part | It breaks one message into several, one for each item inside |
| Aggregator | 7 | part | It holds related messages until it has enough, then sends one combined message. It keeps state |
| Resequencer | 7 | part | It holds messages that arrive out of order and sends them on in order |
| Composed Message Processor | 7 | part | A splitter, a router, and an aggregator in a row: break up, handle each piece in its own place, put back together |
| Scatter-Gather | 7 | part | It sends one request to several receivers and combines their replies into one |
| Routing Slip | 7 | field | The message carries the list of steps it still has to visit, and each step sends it to the next |
| Process Manager | 7 | part, rules | One central part holds where each piece of work has got to and decides its next step |
| Message Broker | 7 | part, rules | A hub that takes messages from every app and routes them, so no app addresses another |

## Changing a message (chapter 8)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Envelope Wrapper | 8 | part | It wraps a message in what the messaging system needs, and another step unwraps it at the far end |
| Content Enricher | 8 | part, rules | It looks up data the message lacks and adds it. It has a port of its own for the lookup |
| Content Filter | 8 | part | It removes the fields the receiver doesn't need |
| Claim Check | 8 | part, rules | It stores the bulk of a message somewhere and sends on only a key. A later step uses the key to fetch it back |
| Normalizer | 8 | part | It takes messages that mean the same but arrive in different formats, and sends each through the right translator to one common format |
| Canonical Data Model | 8 | type | One format that belongs to no app, which every app translates to and from |

## The app's end of a channel (chapter 10)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Messaging Gateway | 10 | part, rules | One class hides every messaging call behind methods that read like the domain. Nothing else in the app imports the messaging library |
| Messaging Mapper | 10 | part | It copies data between domain objects and messages, and neither knows about the other |
| Transactional Client | 10 | left | The app decides where a transaction with the messaging system starts and ends, so that receiving and sending succeed or fail together |
| Polling Consumer | 10 | part | The app asks for the next message when it is ready for one |
| Event-Driven Consumer | 10 | part | The messaging system calls the app's handler when a message arrives |
| Competing Consumers | 10 | run | Several copies of the same consumer read one channel to share the work: `x3` or `x+` on the worker's `run` line |
| Message Dispatcher | 10 | part | One consumer reads the channel and hands each message to one of several workers inside the app |
| Selective Consumer | 10 | left | The consumer tells the channel which messages it wants, and never sees the others |
| Durable Subscriber | 10 | left | The messaging system keeps a subscriber's messages while it is disconnected. A setting on the subscription |
| Idempotent Receiver | 10 | guard | A check in front of the handler makes a message that arrives twice have the effect of one |
| Service Activator | 10 | part, rules | A thin part takes a message and calls an ordinary service with it. The service can also be called directly, and knows nothing of messaging |

## Watching and running it (chapter 11)

| Pattern | Ch. | Shows up as | It's this when |
|---|---|---|---|
| Control Bus | 11 | port | A second set of channels, used to configure and watch the parts and not to carry the work |
| Detour | 11 | part | A router that sends messages through extra steps when a switch is on, and straight past them when it is off |
| Wire Tap | 11 | part, rules | It passes each message on unchanged and sends a copy to a second channel |
| Message History | 11 | field | Each step adds its name to a list the message carries |
| Message Store | 11 | port | A copy of every message is saved in one place, for reports |
| Smart Proxy | 11 | part | It stands in front of a service, swaps the reply address for its own, and forwards each reply to the real one |
| Test Message | 11 | left | Made-up messages are put into the live flow and their results checked, to see that a step is still working |
| Channel Purger | 11 | run | A tool that empties a channel of leftover messages |

## Rules

Each sketch says a pattern's shape in bones, with plain part names. `!>Orders`
is "sends to the Orders channel" and `!<Orders` is "receives from it". Each
sketch passes `bones.py check --sketch`, and each rule fails when the call it
forbids is added.

**Messaging Gateway.** One part touches the channels.

```bones
part orders > gateway
part billing > gateway
part gateway > !>Orders, !<Invoices

rule only gateway > !* "nothing but the gateway knows there is a messaging system"
```

**Service Activator.** The service can be reached two ways and can't tell which.

```bones
part web > service
part activator > service, !<Requests
part service

rule service /> activator, web "the service doesn't know who called it"
rule service /> !* "the service knows nothing of messaging"
```

**Messaging Mapper.**

```bones
part gateway > mapper, !>Orders
part mapper > domain
part domain

rule domain /> mapper, gateway "the domain objects don't know they are sent as messages"
```

**Pipes and Filters.** No step calls another. Each receives from one channel
and sends to the next, so the order of the chain can be read off the block.

```bones
part filters/validate > !<Received, !>Valid
part filters/enrich > !<Valid, !>Enriched
part filters/price > !<Enriched, !>Priced

rule filters/* /> filters/* "a step knows its channels and no other step"
rule only filters/validate > !<Received "the chain has one way in"
```

**Publish-Subscribe Channel.** One side sends, the others receive, and neither
names the other.

```bones
part orders > !>OrderEvents
part billing > !<OrderEvents
part shipping > !<OrderEvents

rule only orders > !>OrderEvents "one part publishes"
rule orders /> billing, shipping "the side that publishes doesn't know who listens"
rule billing, shipping /> orders
rule billing /> shipping
```

**Request-Reply with a Return Address.** The replier sends to whatever channel
the request names, so nothing in its code names the reply channel.

```bones
part requestor > !>Requests, !<Replies
part replier > !<Requests

rule replier /> !Replies "the replier sends where the request tells it to"
rule only requestor > !>Requests
```

**Message Broker and Message Bus.** The apps reach the hub and never each other.

```bones
part inventory > !>Bus, !<Bus
part billing > !>Bus, !<Bus
part shipping > !<Bus

rule inventory, billing, shipping /> inventory, billing, shipping "no app addresses another; all of them go through the hub"
```

**Process Manager.** Only the manager starts a step, and no step starts another.

```bones
part manager > steps/credit, steps/quote, steps/notify, !<Work
part steps/credit
part steps/quote
part steps/notify

rule only manager > steps/* "one part decides what happens next"
rule steps/* /> steps/*
```

**Content Enricher.**

```bones
part enricher > !<Orders, !Customers, !>Enriched
part pricing > !<Enriched

rule only enricher > !Customers "only the enricher goes and fetches what the message lacks"
```

**Claim Check.** One step puts the bulk away, one step takes it back, and the
steps between carry only the key.

```bones
part check_in > !<Received, !>Baggage, !>Light
part work > !<Light, !>Done
part check_out > !<Done, !<Baggage, !>Complete

rule only check_in > !>Baggage "one step puts the bulk away"
rule only check_out > !<Baggage "one step takes it back"
```

**Wire Tap and Message Store.**

```bones
part tap > !<Orders, !>OrdersOut, !>Audit
part pricing > !<OrdersOut

rule only tap > !>Audit "the copy is taken in one place"
```

## Where these meet skeletor's own recipes

`patterns/event-driven.md` is a small messaging app. In this book's words its
`queue` is a Message Channel, its `events` are Event Messages, the worker's
main loop is a Polling Consumer that hands each event to its handler much as a
Message Dispatcher does, and its one rule is the Publish-Subscribe rule above.

`patterns/cqrs.md` names its commands the way a Command Message is named, but
sends them by a plain call. Don't give them this book's names unless they
travel on a channel.

## What bones can't say yet

Which way a message goes is said with `!>` and `!<`, what a channel carries
with `{ }`, and how many copies of a consumer run with `x3`. This is still out
of reach:

- **Which message an endpoint sends.** A path says `!>Events`, not which of
  the channel's types it puts there. So "May set off" lists every endpoint
  that receives from the channel, not only the one that takes that message.
