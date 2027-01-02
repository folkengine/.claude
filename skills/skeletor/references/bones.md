# The bones notation

The analysis, written once, in a form a script can check. One record per bone:
a part, a rule, an entry point, a guard, a port, an endpoint, a boundary type,
an odd bone, something left behind. The records go in one fenced `bones` block
inside `SKELETON.md`, and `scripts/bones.py` writes the diagram and the tables
from them. Nobody writes a table by hand, and no table can disagree with the
block.

## Three levels

The same records, with more or less asked of them.

| Level | Who writes it | What it must hold | Check with |
|---|---|---|---|
| **Sketch** | A person, on paper or a whiteboard | Parts, what calls what, and the rules | `check --sketch` |
| **Map** | Plain `/skeletor` | Everything below, with a `path:line` for each bone | `check --root` |
| **Full** | `exossate` | The map, plus what a rebuild on another machine needs: a call and its fixed answer for every endpoint, and the guards as records | `check --full` |

A sketch is five lines:

```bones
part web > services
part services > repositories, clients
part repositories > !Store
part clients > !Mailer
rule layers web > services > repositories, clients
```

In v2 skeletor checks a sketch and doesn't build from one. It builds from a
full block: see [reconstitute.md](reconstitute.md).

## Two spellings

Every record can be written two ways. They mean the same, the script reads
either, and `bones.py fmt FILE --compact` or `--readable` turns one into the
other without losing anything. Where a record would not read back the same,
`fmt` names it and leaves the file as it was.

**Compact** is the default: marks, a few short lines per endpoint. Write this.

```bones
part services:TransactionScript src/services/ > db, !Mail "one function per thing the app does"
port Mail:Gateway SMTP server @src/services/mail.js:3 (sendMail) $SMTP_URL
E-05 HTTP POST /api/bookings
  [login] {deskId, day} -> 201 Booking
  server > routes > services !Mail > db !Postgres
  @src/routes/bookings.js:8 => src/routes/bookings.js:6
```

**Readable** spells every mark as a word, one field per line. Use it when the
user asks for the readable form, or wants to show the map to someone who has
never seen the marks.

```bones
part services
  role:     Transaction Script
  at:       src/services/
  calls:    db
  uses:     Mail
  job:      one function per thing the app does

port Mail
  role:     Gateway
  system:   SMTP server
  at:       src/services/mail.js:3
  ops:      sendMail
  env:      SMTP_URL

entry npm start
  at:       package.json:6
  starts:   server
  env:      PORT

endpoint E-05 HTTP POST /api/bookings
  guard:    login
  in:       {deskId, day}
  out:      201 Booking
  via:      server > routes > services uses Mail > db uses Postgres
  at:       src/routes/bookings.js:8
  fake:     src/routes/bookings.js:6
```

An entry point starts with `run` in the compact form and with `entry` in the
readable one. Everything after `entry` is the command, word for word, so its
other fields always go on lines of their own. A field nobody filled in stays
missing in both spellings: `fmt --compact` then writes the fields there are as
`guard: login` lines, and `check` still reports the gap. `none` is an answer;
missing is not.

## The marks

| Mark | Means | Word in the readable form |
|---|---|---|
| `>` | calls | `calls:`, and `>` inside `via:` |
| `/>` | never calls (in a rule) | the same |
| `/>>` | never reaches, through any number of calls (in a rule) | the same |
| `!Name` | a port: the line to something outside the process | `uses:`, and `uses Name` inside `via:` |
| `!>Name` | sends to that port: a message, an event, a piece of work | `sends:`, and `sends Name` inside `via:` |
| `!<Name` | receives from that port | `receives:`, and `receives Name` inside `via:` |
| `[ ]` | the guards in front of an endpoint, in order | `guard:` |
| `->` | what goes in, then what comes back | `in:` and `out:` |
| `@path:line` | where it is in the original | `at:` |
| `=> path:line` | where its fake is in the skeleton | `fake:` |
| `? …` then `= …` | one call, then the fixed answer to it | `call:` then `answer:` |
| `name:Pattern` | the pattern this part, port, or type plays | `role:` |
| `( )` | a port's operations | `ops:` |
| `{ }` | the message types a port carries | `carries:` |
| `x3`, `x+` | an entry point is started three times, or as many times as the load needs | `copies: 3`, `copies: many` |
| `beside name` | an entry point runs on the same machine as the part named, as a separate process | `beside:` |
| `$NAME` | a setting that is read there, name only | `env:` |
| `"text"` | the one-line description, last on the line | `job:`, `note:`, `stack:`, `why:` |
| `-` | none | `none` |

## The records

A record starts at the left edge. Lines indented under it belong to it. A line
that starts with `#` is a comment. Write records in this order.

| Record | Compact form | What it needs |
|---|---|---|
| App | `app <name> @<commit> "<stack>"` | One per map. `@none` if there's no git. |
| Part | `part <name> <path> > <part>, !<Port> "<job>"` | Path and job. The name is the original's name for it. |
| Rule | `rule <rule> "<why>"` | See "Rules" below. |
| Entry point | `run <command> @<path:line> > <part> x<n> beside <part> $<SETTING> "<what it starts>"` | Where it's declared, and the part it starts. Copies and `beside` only where the deployment files say so. |
| Guard | `guard <name> @<path:line> "<what it checks>"` | One per step in front of the handlers, in the order the app applies them. |
| Port | `port <Name> <outside system> @<path:line> (<operations>) {<Type>, …} $<SETTING>` | The outside system, and where the app reaches it. For a channel, the message types it carries. |
| Endpoint | `E-<nn> <Kind> <the endpoint as a caller sees it>`, then lines under it | See below. |
| Boundary type | `type <Name> {<field>: <type>, …}` | Only types an endpoint's in or out mentions. |
| Odd bone | `odd @<path:line> <the fact, as a full sentence>` | The place. State it; don't fix it. |
| Left behind | `left @<path> <what was dropped>` | The place is optional when the flesh is spread out. |
| Not built | `unbuilt E-<nn> <why>` | An endpoint with no fake. |

A port's operations, types, and settings may also go on lines of their own under it.

**Which way a port is used.** A database is used: `!Db`. A queue, a topic, a
mailbox, or a folder that work is dropped into has a direction, and the block
should say it: `part web > !>Orders` sends, `part worker > !<Orders` receives,
and a part may do both. The direction given on an endpoint's path must be one
the `part` line lists. The diagram draws the arrow the way the message goes.

**What a channel carries.** `port Events … {LoanStarted, LoanReturned}` lists
the message types that travel on it. Each must be a declared `type`, and an
endpoint that receives from the port must name one of them as its `in`. The
Endpoints table then gains a "May set off" column: an endpoint that sends to a
port may set off every endpoint that receives from it.

**How it is deployed.** Two things about entry points come from the deployment
files (a compose file, a pod or chart, a Procfile), not from the code:

- `x3` or `x+` after what a `run` starts says how many copies run. Leave it
  off for one.
- `beside web` says this entry point runs on the same machine as the part
  `web`, as a process of its own: a sidecar, an ambassador, an adapter. Two
  parts beside each other can share a port and can never call each other, and
  `check` fails if the block says they do.

Only write these when the repository says so. If the deployment lives
somewhere else, leave them off and say so in Shape.

A module with insides is written as a part for its front door and a part for
each inside: `catalog`, `catalog/web`, `catalog/store`. Then `catalog/*` names
the insides in a rule.

### An endpoint

```bones
E-05 HTTP POST /api/bookings
  [login] {deskId, day} -> 201 Booking
  server > routes > services !Mail > db !Postgres
  @src/routes/bookings.js:8 create => src/routes/bookings.js:6
  ? POST /api/bookings {"deskId": 1, "day": "2030-01-15"}
  = 201 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}
```

1. **The head:** the ID, the kind (`HTTP`, `CLI`, `WS`, `Job`, `Worker`,
   `GraphQL`, `gRPC`, `Lib`, `Page`, `Static`, or another single word from
   [endpoints.md](endpoints.md)), and the endpoint with its whole path.
2. **The signature:** `[guards] in -> out`. Every endpoint states its guards,
   so an unguarded one is written `[-]` and stands out beside its neighbors.
   With `guard` records in the block, list their names here in the order they
   run: `[login, facilities]`. A step every endpoint passes, such as a body
   parser, is declared as a guard and left off the endpoints.
3. **The path:** the parts a call goes through, from the edge down, with `!Port`
   after the part that touches the port, or `!>Port` and `!<Port` where the
   part sends to it or receives from it. A worker's endpoint starts with the
   receive: `worker !<Orders > store !Db`. The last step may be a list
   (`services > repositories !Store, clients !Mailer`). For another branch,
   write a second path line. A guard is not a step on the path.
4. **The place:** `@path:line` of the handler in the original, with the whole
   path from the project root. Then the handler's name if it has one, and
   `=> path:line` of its fake once there is a skeleton.
5. **Calls and answers** (full level): `?` is one real call, `=` is the fixed
   answer to it, exactly as the fake gives it. For `HTTP` a call is
   `METHOD /path {json body}` and an answer is `STATUS {json body}`; the body
   is left out where there is none. For other kinds, write the command or the
   message and what comes back, in words a person can check. Give one endpoint
   a second call with different input and the same answer, to show the answer
   is fixed.

IDs run `E-01`, `E-02`, … in order with no gaps, and on to `E-100` if it takes that. An ID stays with its endpoint
when the map is rewritten for a later commit, as long as the endpoint is still
there and the numbers can still run in order.

## Rules

A rule says which calls the architecture allows. It is checked against what
the `part` lines say calls what. It describes and checks; nothing runs it.

| Rule | Reads | Holds when |
|---|---|---|
| `A /> B` | A never calls B | no part in A calls a part or port in B directly |
| `A />> B` | A never reaches B | nothing in A gets to B through any number of calls |
| `only A > B` | only A calls B | every direct caller of B is in A |
| `layers A > B > C` | calls go down one layer at a time | a call between two listed parts goes from one layer to the very next |
| `acyclic A, B, C` | no circles | the listed parts, or groups, don't call each other round in a circle |

Each side is a list of parts and ports. `*` is every part, `!*` every port,
and `catalog/*` every part whose name starts that way. `*` is the only such
mark; brackets in a name such as `app/[slug]` are part of the name. A port may be named by
the way it is used: `only worker > !<Orders` says only the worker receives
from Orders, and `web /> !<*` says the web side never receives from anything.
A plain `!Orders` in a rule matches any use of it. A layer may be a list
too: `layers web > services > repositories, clients`.

```bones
rule layers server > routes > services > db "calls go down one layer at a time"
rule only db > !Postgres "the pool is the one way to the database"
rule routes, middleware /> !* "handlers reach the outside only through services"
rule acyclic * "no two parts call each other in a circle"
```

**Which rules to write.** The three to six that give the app its shape. Start
from the nearest pattern in `patterns/`: each file ends with its rules in
bones. Write them in the app's own part names. A rule about parts the app
doesn't have says nothing; leave it out.

**When the app breaks a rule, keep the rule.** `check` names the call that
breaks it, such as `server > services`. Write an `odd` line whose text holds
that call exactly and says what is going on. The rule then shows as not kept,
with its break, in the Rules table. `check` fails while a break has no `odd`
line, so a map can't claim a shape the app doesn't have. The names must be the
whole names: a line about `webserver > services` says nothing about
`server > services`. For `acyclic`, `check` names enough circles to show every
call that is part of one, and each needs its own `odd` line.

```bones
odd @src/server.js:20 server > services skips routes: two services go straight to a route generator
```

On a whiteboard: a box is a part, an arrow is `>`, an arrow with a stroke
through it is `/>`, and a flag on a box's edge is a port. The rest of how to
sketch is in [catalogs/communication-patterns.md](catalogs/communication-patterns.md).

## A pattern name

Where a part, a port, or a type plainly plays a pattern from a known catalog,
say which: `part repositories:Repository`, `port Mail:Gateway`,
`type LoanStarted:EventMessage`. The names and the test for each are in
[pattern-names.md](pattern-names.md). Join the words of a name
(`ServiceLayer`), or put `_` between them when the name has a small word in it
(`Pipes_and_Filters`). However the words are joined, `check` finds the name,
and `fmt` writes it the way its book spells it. Most parts get no name. Don't force one. `check` notes
a name that no file under `references/` lists, so a new name goes into a
catalog first: see [catalogs/README.md](catalogs/README.md).

## Small rules

- Names and paths hold no spaces. Everything else may.
- A path starts at the project root and stays inside the project: no `/`, `~`,
  or drive letter in front, and no `..` in it. The app's name becomes a folder
  name, so it holds no `/` or `\`. `check` fails on both at every level, since
  a rebuild writes files at these places.
- A path line's steps, and a rule's sides, are split on the mark with a space
  each side of it: ` > `, ` /> `.
- A description in quotes can't hold a double quote.
- What a part calls is listed once, on its `part` line. Every step of every
  endpoint's path must be one of those calls, so a path that skips a layer
  can't be written without `part` saying the layer is skipped.

## The script

`<skill-dir>` is the folder that holds SKILL.md.

```
python3 <skill-dir>/scripts/bones.py render   SKELETON.md
python3 <skill-dir>/scripts/bones.py check    SKELETON.md --root <original>
python3 <skill-dir>/scripts/bones.py check    SKELETON.md --full --root <original> --skeleton <skeleton folder>
python3 <skill-dir>/scripts/bones.py check    sketch.bones --sketch
python3 <skill-dir>/scripts/bones.py fmt      SKELETON.md --readable
python3 <skill-dir>/scripts/bones.py contract SKELETON.md > <test folder>/contract.json
python3 <skill-dir>/scripts/bones.py rattle   SKELETON.md http://127.0.0.1:<port>
python3 <skill-dir>/scripts/bones.py same     SKELETON.md <other SKELETON.md>
```

`render` writes everything between the `bones:begin` and `bones:end` marks:
the diagram, Parts, Rules, Entry points, Guards, Endpoints, Ports, Boundary
types, Fixed answers, Odd bones, Left behind, Not built. Change the block and
render again; never edit between the marks, and never put the block there:
`render` refuses a file where it would erase the block.

`check` exits 0 when the bones add up, and prints the counts for the Size row.
It reports:

- a record it can't read, a missing field, a name used twice, IDs out of order
- a path, or an app's name, that leads out of the project
- a path step that isn't a declared part, port, or call
- a rule that a call breaks with no `odd` line stating that call
- a path that sends or receives on a port the `part` line doesn't say it uses that way
- a channel that carries an undeclared type, and an endpoint whose `in` isn't
  one of the types its channel carries
- two parts said to run beside each other that also call each other
- a guard an endpoint names that isn't declared, or guards out of order
- an HTTP call that doesn't belong to its endpoint, or has no answer
- tables that no longer match the block, and a Size row with the wrong counts
- with `--full`: an endpoint with no call and answer, guards with no records
- with `--root`: a `path:line` that doesn't open in the original
- with `--skeleton`: an endpoint with no fake that isn't listed as unbuilt, a
  fake's `path:line` that doesn't open, and the count of `FAKE:` marks beside
  the count of endpoints and ports

Lines that start `note:` don't fail the check. Read each one. A port no
endpoint touches or a part no entry point reaches is a mistake in the block or
an odd bone. A call between the parts of two entry points may really be a
port. A channel that is only sent to, or only received from, has its other end
outside this repository, which is worth a sentence in Shape. Several copies of
a part receiving from a Publish-Subscribe Channel each get every message.

`contract` prints every call and answer as JSON. Save it in the skeleton's
test folder and have the smoke test loop over it, so the test and the map
can't drift apart. With nothing to print it fails, since a smoke test that loops
over nothing always passes.

`rattle` sends every HTTP call to a skeleton running on this machine and
compares the status and the body with the block's answer. It calls no other
host, goes around any proxy, and runs no command. Calls of other kinds it counts and leaves to you.

`same` compares two files bone by bone: parts and what they call, ports,
guards and their order, entry points, endpoints with their paths, files,
handlers and answers, and rules. Line numbers, fakes, and wording don't count.
`--strict` counts the wording too. Both are maps: `same` never opens the code,
so it says nothing about what was built.

The script checks that the block agrees with itself and with the files. It
can't tell whether an endpoint is missing. Counting again by a second route is
still Step 1's job.

With no `python3`, write the tables by hand in the shape `render` would, leave
the marks out, and say in the report that the block wasn't checked.
