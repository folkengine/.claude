# Catalog: Patterns of Enterprise Application Architecture

Martin Fowler, with David Rice, Matthew Foemmel, Edward Hieatt, Robert Mee, and
Randy Stafford. Addison-Wesley, 2003. Page numbers are the printed ones.

The book has 51 patterns, in chapters 9 to 18. This file lists all of them by
the book's names, says what each shows up as in bones, and gives one line for
recognizing it in code. Chapters 1 to 8 are the narrative that ties them
together; the layering rule below comes from chapter 1.

How to read "Shows up as":

- **part**, **port**, **type**: write the name after it: `part mappers:DataMapper`.
- **left**: it lives inside one part, so it is flesh. If it matters to someone
  growing the skeleton back, name it in a `left` line:
  `left @app/mappers/ Single Table Inheritance for the three player classes`.
- **rules**: it is about who calls whom. See "Rules" below.

The usual cautions from [../pattern-names.md](../pattern-names.md) hold: name
what the code does, only when it's plain, and one name per bone.

## Domain logic (chapter 9)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Transaction Script | 110 | part | One procedure per request. Each does its own checks and calculations, and usually its own data access |
| Domain Model | 116 | part | A web of objects that each hold data and the rules about it. A request is answered by several of them working together |
| Table Module | 125 | part | One object per table. Its methods take an id or a set of rows, not an object per row |
| Service Layer | 133 | part, rules | A thin set of operations that every way in calls: screens, API, batch. It starts the work and hands the deciding to the domain |

## Data source architecture (chapter 10)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Table Data Gateway | 144 | part, rules | One object holds every query for one table and returns plain rows. No rules in it |
| Row Data Gateway | 152 | part, rules | One object per row, with that row's fields and its insert, update, and delete. No rules in it |
| Active Record | 160 | part, rules | The same as a row gateway, but the object also holds the rules about its row |
| Data Mapper | 165 | part, rules | A separate layer loads and saves the domain objects. The domain objects import nothing from it and nothing from the database |

## Object-relational behavior (chapter 11)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Unit of Work | 184 | part or left | Something collects what was created, changed, and removed during one piece of work, and writes it all at the end |
| Identity Map | 195 | left | Loaded objects are kept by id, so the same row is never loaded twice in one session |
| Lazy Load | 200 | left | An object stands in for data it hasn't fetched, and fetches it the first time it's asked |

## Object-relational structure (chapter 12)

All ten are about how objects are laid out in tables. None of them shows in
the bones; they are the part of the flesh a `left` line most often names.

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Identity Field | 216 | left | The object carries its row's key |
| Foreign Key Mapping | 236 | left | A reference from one object to another is stored as a key column |
| Association Table Mapping | 248 | left | A many-to-many link is stored as a table of key pairs |
| Dependent Mapping | 262 | left | A child object has no mapper of its own. Its owner's mapper loads and saves it |
| Embedded Value | 268 | left | A small object's fields are columns in its owner's table |
| Serialized LOB | 272 | left | A cluster of objects is stored as one serialized column |
| Single Table Inheritance | 278 | left | A whole class hierarchy is in one table, with a column saying which class |
| Class Table Inheritance | 285 | left | One table per class, abstract ones too, joined to load an object |
| Concrete Table Inheritance | 293 | left | One table per concrete class, each with every field |
| Inheritance Mappers | 302 | left | The mapper classes mirror the hierarchy they map, with the shared loading in a base mapper |

## Object-relational metadata (chapter 13)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Metadata Mapping | 306 | part or left | Which field goes to which column is written down as data, and generic or generated code does the loading |
| Query Object | 316 | type | A query is built as an object of criteria, and turned into SQL somewhere else |
| Repository | 322 | part, rules | Callers treat it as a collection of domain objects and ask it with criteria. It sits between the domain and the mappers |

## Web presentation (chapter 14)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Model View Controller | 330 | rules | Three parts: one holds the state and knows nothing of screens, one shows it, one takes the input |
| Page Controller | 333 | part | One handler for each page or action |
| Front Controller | 344 | part, rules | One handler receives every request and passes it to a command |
| Template View | 350 | part | A page with markers in it that are filled in when it is shown |
| Transform View | 361 | part | A transformation walks the data piece by piece and writes the output |
| Two Step View | 365 | part | The data first becomes a logical screen, then one shared step turns any logical screen into output |
| Application Controller | 379 | part | One place decides which logic to run next and which screen follows |

## Distribution (chapter 15)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Remote Facade | 388 | part, rules | A few coarse operations for callers in another process, in front of many fine-grained objects. No rules in it |
| Data Transfer Object | 401 | type | A bundle of data shaped for one call across a process boundary. All it can do is turn itself into bytes and back |

## Offline concurrency (chapter 16)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Optimistic Offline Lock | 416 | left | A version is checked when the work is saved, and the later writer is turned away. Often visible as a version field in an endpoint's in and out |
| Pessimistic Offline Lock | 426 | part, or port if the locks are stored outside | A lock is taken when the data is first read, and others wait or are refused |
| Coarse-Grained Lock | 438 | left | One lock covers a group of objects that are edited together |
| Implicit Lock | 449 | left | Shared base code takes the locks, so no caller can forget to |

## Session state (chapter 17)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Client Session State | 456 | type | The state travels with every request: a cookie, a hidden field, the URL. Look for it in the endpoints' inputs |
| Server Session State | 458 | part, or port if it's kept out of process | The server holds it between requests, in memory or serialized |
| Database Session State | 462 | port | It is saved as ordinary rows between requests |

## Base patterns (chapter 18)

| Pattern | Page | Shows up as | It's this when |
|---|---|---|---|
| Gateway | 466 | part or port, rules | One object wraps access to one outside system behind plain calls |
| Mapper | 473 | part | It sits between two sides and moves things across, and neither side knows about it or the other |
| Layer Supertype | 475 | left | Every class in one layer shares a base class |
| Separated Interface | 476 | rules | The interface is declared in one part and implemented in another, so the implementer points at the owner |
| Registry | 480 | part | A well-known object that others ask when they need to find a shared object or service |
| Value Object | 486 | type | Small, and two of them are equal when their values are, whichever instance they are |
| Money | 488 | type | An amount together with its currency, with its own arithmetic |
| Special Case | 496 | type | A subclass that stands in for the missing or unknown case, so callers needn't test for it |
| Plugin | 499 | part, rules | Which implementation is used is decided by configuration at start-up, not in the code that uses it |
| Service Stub | 504 | never a role | A stand-in for a service that is awkward to test against. Every fake in a skeleton is one, so the name says nothing |
| Record Set | 508 | type | Rows and columns held in memory, in the shape a query returns them |

## Rules

Each sketch below says a pattern's shape in bones. The part names are plain
ones: write the rules with the app's own names. Each passes
`bones.py check --sketch`, and each rule fails when the call it forbids is
added.

**The three layers** (chapter 1). Whatever else varies, nothing below the
presentation calls back up into it.

```bones
part presentation > domain
part domain > datasource
part datasource > !Database

rule domain, datasource /> presentation "nothing in the domain or the data source calls the presentation"
```

**Service Layer.** The strict form. Relax it where screens read domain objects
directly, and say so in an `odd` line.

```bones
part presentation > services
part batch > services
part services > domain
part domain

rule only services > domain "every way in goes through the service layer"
```

**Table Data Gateway or Row Data Gateway, under Transaction Script.**

```bones
part scripts > gateways
part gateways > !Database

rule only gateways > !Database "all the SQL sits in the gateways"
```

**Active Record.** The objects with the rules reach the database themselves,
and nothing else does.

```bones
part presentation > records
part records > !Database

rule only records > !Database "a record saves itself"
```

**Data Mapper, with a Repository in front.**

```bones
part services > repositories, domain
part repositories > mappers, domain
part mappers > domain, !Database
part domain

rule domain /> * "the domain objects know nothing of how they are stored"
rule domain /> !*
rule only mappers > !Database
rule only repositories > mappers "callers ask the repository, never a mapper"
```

**Model View Controller.**

```bones
part controller > model, view
part view > model
part model

rule model /> view, controller "the model knows nothing of the screens"
```

**Front Controller.** Every HTTP endpoint's path also starts at `front`.

```bones
part front > commands
part commands > domain, views

rule only front > commands "every request comes in through one handler"
```

**Remote Facade.**

```bones
part remote > facade
part facade > domain
part domain

rule remote /> domain "a caller in another process reaches the domain only through the facade"
```

**Gateway.**

```bones
part domain > pricing
part pricing > !PricingService

rule only pricing > !PricingService "one part wraps the outside system"
```

**Separated Interface and Plugin.** The domain declares what it needs; the
implementation points at the domain; only start-up code knows which
implementation is in use.

```bones
part domain
part mappers > domain, !Database
part main > domain, mappers

rule domain /> mappers "the domain owns the interface and never names the implementation"
rule only main > mappers "only start-up code knows what is plugged in"
```

## What usually goes together

Chapter 8 pairs the domain logic patterns with data source patterns. A part
named one way with a neighbor from the wrong row is worth a second look before
you name either.

| Domain logic | Data source that usually sits under it |
|---|---|
| Transaction Script | Table Data Gateway or Row Data Gateway |
| Table Module | Table Data Gateway, passing a Record Set |
| Domain Model, simple | Active Record |
| Domain Model, rich | Data Mapper |

## What bones can't say yet

- **Who implements whose interface.** Separated Interface and Plugin are
  written above as plain calls (`mappers > domain`), which is what the imports
  show. The notation has no mark for "fits an interface that part owns".
- **Which calls cross a process.** Remote Facade and Data Transfer Object only
  mean something at a process boundary. `check` notes a call between the
  parts two different `run` lines start, and that is as far as it goes: a
  call to another app is a port, and nothing marks a port as "the same
  objects, far away".
- **Where state is kept between requests.** The three session state patterns
  show only by their side effects: an input on every endpoint, a part, or a
  port.
