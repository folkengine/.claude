# SKELETON.md template

The map runs from the whole to the detail, and has three hand-written pieces
and one written by a script:

1. **The top:** the title, one sentence, the facts table, and Shape. You write these.
2. **Everything between the `bones:begin` and `bones:end` marks:** the diagram
   and the tables. `scripts/bones.py render` writes these from the block. Don't
   type them and don't edit them.
3. **"Grow it back"** (`exossate` only). You write this.
4. **The bones block:** the whole analysis in the notation from
   [bones.md](bones.md). You write this first, and it is the only place a fact
   about a part, a port, or an endpoint is written down. It sits near the end
   because a person reads the picture and the tables first; the block is what
   skeletor reads, here or on another machine.
5. **The human's notes,** kept word for word.

In plain mode, leave out the Skeleton row and "Grow it back", and write no
`=>`, `?`, `=`, or `unbuilt` in the block. `exossate` writes all of them: its
block is at the full level, enough to rebuild from on another machine.

Every `@path:line` points at the **original**, with the whole path from the
project root (`crates/cli/src/main.rs:74`, not `main.rs:74`), so that each one
can be opened as it stands. Every `=> path:line` does the same for the
skeleton folder.

A port leads **outside the process**. An in-memory event bus or a scheduler
inside the app is a part, not a port.

## What you write

`````markdown
# Skeleton: <project>

> <One sentence: what this app does and for whom.>

| | |
|---|---|
| Original | <path or URL> at commit <short hash> (or "not a git repo") |
| Stack | <language, framework, major versions> |
| Size | <n> endpoints · <n> ports · <n> parts · <lines of code> lines |
| Skeleton | <lines> lines, plus <lines> of smoke test |
| Made | <date> by /skeletor |

## Shape

<At most five sentences: how a request travels from the edge to the bottom
and back, and the one or two decisions that give the app its shape.>

<!-- bones:begin -->
<!-- bones:end -->

## Grow it back

<Three to five steps: which fake to replace first and why, in dependency
order. Each names the `FAKE:` mark to look for.>

## Bones

`>` calls · `/>` never calls · `!` port · `!>` sends to · `!<` receives from · `[ ]` guards · `->` answers · `@` where in the original · `=>` where in the skeleton · `?` a call · `=` its fixed answer · `:` the pattern it plays

```bones
app <project> @<short hash or none> "<stack>"

part <name> <path> > <part>, !<Port> "<its job, in one line>"

rule layers api > services > repositories "<why the app keeps this rule>"

run <command> @<path:line> > <part> "<what it starts>"
run <worker command> @<path:line> > <part> x3 "<only if the deployment files say how many copies>"

guard token @<path:line> "<what it checks>"

port <Name> <outside system> @<path:line> (<operations>) $<SETTING>

E-01 HTTP GET /api/v1/users/{id}
  [token] id: int -> 200 User
  api > services > repositories !Database
  @app/api/users.py:41 get_user => app/api/users.py:12
  ? GET /api/v1/users/7
  = 200 {"id": 1, "name": "Ada Example", "email": "ada@example.com"}

type User {id: int, name: str, email: str}

odd @<path:line> <a thing that doesn't fit, as a full sentence>

left @<path> <a group of flesh, so a reader knows what the app does that the skeleton doesn't>

unbuilt E-<nn> <why this endpoint has no fake>
```

## Notes (human)
`````

Take the counts for the Size row from what `bones.py check` prints.

## What the script adds

`render` fills the space between the two marks. (With no marks in the file it
puts the tables just above the `## Bones` heading.) A section with nothing in
it is left out, except **Endpoints**, **Ports**, and **Left behind**, where "none" is
a useful answer.

| Section | From | Holds |
|---|---|---|
| Diagram | `run`, `part`, `port`, `rule` | A mermaid flowchart, left to right: entry points, parts, ports, outside systems. A dotted arrow leaves the process, and a thick one breaks a rule. Past twelve parts it draws modules. A one-line legend follows it |
| Parts | `part` | Part, Pattern (if any part has one), Where, Job, Calls |
| Rules | `rule` | The rule, why, and whether the app keeps it. A broken rule lists the calls that break it |
| Entry points | `run` | Command, Where, Starts, then Copies, Runs beside, and the settings it reads, if any are given |
| Guards | `guard` | Guard, Where, What it checks, in the order they run |
| Endpoints | `E-nn` | ID, Kind, Endpoint, Guard, In, Out, Ports, Where, then Handler and Skeleton if any are given. "May set off" lists the endpoints that receive what this one sends |
| Ports | `port` | Port, Pattern (if any), Outside system, Operations, Where, Settings it needs (names only) |
| Boundary types | `type` | One line each |
| Fixed answers | `?` and `=` | ID, Call, Answer |
| Odd bones | `odd` | The fact and its `path:line` |
| Left behind | `left` | One line per group |
| Not built | `unbuilt` | The endpoint and why |

## What goes in `odd`

Things that don't fit: handlers never mounted, routes in the docs but not in
the code, two parts that do the same job, a layer that is skipped, an endpoint
with no guard where its neighbors have one, a name that promises one pattern
over code that is another, and every call that breaks a rule, written exactly
as `check` names it (`server > services`). State the fact as a full sentence, since the line
is read on its own. Don't fix it.
