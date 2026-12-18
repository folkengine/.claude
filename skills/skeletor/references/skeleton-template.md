# SKELETON.md template

Copy the structure below. Leave out a section that would be empty, except
**Endpoints**, **Ports**, and **Left behind**, where "none" is a useful answer.
In plain mode, leave out the Skeleton row and column, "Not built", and "Grow
it back".

Paths in "Where" columns point at the **original**, as `path:line`, with the
whole path from the project root (`crates/cli/src/main.rs:74`, not
`main.rs:74`), so that each one can be opened as it stands. The Skeleton
column does the same for the skeleton folder.

A port leads **outside the process**. An in-memory event bus or a scheduler
inside the app is a part, not a port.

````markdown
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

```mermaid
flowchart LR
  <callers> --> <parts, by their real names> --> <ports> --> <outside systems>
```

<At most five sentences: how a request travels from the edge to the bottom
and back, and the one or two decisions that give the app its shape.>

## Parts

| Part | Where | Job, in one line | Calls |
|---|---|---|---|

## Entry points

| Command | Where | Starts |
|---|---|---|

## Endpoints

| ID | Kind | Endpoint | Guard | In | Out | Ports | Where | Skeleton |
|---|---|---|---|---|---|---|---|---|
| E-01 | HTTP | `GET /api/v1/users/{id}` | user token | `id: int` | `200 User` | Database | `app/api/users.py:41` | `app/api/users.py:12` |

## Ports

| Port | Outside system | Operations | Where | Settings it needs (names only) |
|---|---|---|---|---|

## Boundary types

<The types in the In and Out columns, as short field lists. One line each.>

## Odd bones

<Things that don't fit: handlers never mounted, routes in the docs but not
in the code, two parts that do the same job, a layer that is skipped, an
endpoint with no guard where its neighbors have one. State the fact and the
path:line. Don't fix them.>

## Left behind

<The flesh, one line per group, with where it lives, so a reader knows what
the app does that the skeleton doesn't.>

## Not built

<Endpoints with no fake, and why.>

## Grow it back

<Three to five steps: which fake to replace first and why, in dependency
order. Each names the `FAKE:` mark to look for.>

## Notes (human)
````
