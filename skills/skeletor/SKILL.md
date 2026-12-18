---
name: skeletor
description: Strip an app down to its bare architecture, or stand up a tiny example of an architecture pattern. Plain `/skeletor` writes SKELETON.md, a bone map of parts, ports, and every endpoint with its path:line. `/skeletor exossate` builds a small runnable copy in the same stack and layout where every endpoint is a fake with one fixed answer and no database, network, or logic. `/skeletor example <pattern> [stack]` builds a layered, hexagonal, event-driven, CQRS, or modular-monolith example in Rust, Python, or TypeScript; `/skeletor patterns` lists them. Use when the user types `/skeletor`, or asks to "strip this app down to its skeleton", "give me just the architecture", "stub out every endpoint", "show me what hexagonal looks like in Rust", "a minimal CQRS example I can run", or "same pattern in two languages" - even if they never say skeletor. Do NOT trigger for a spec to rebuild behavior (/deconstruct), a teaching exercise (/codebase-kata), a new repo with CI and licenses (/dev-playbook), or unit-test mocks.
---

# /skeletor

Find the bones of an application and throw away the flesh.

| Command | What it makes | Where |
|---|---|---|
| `/skeletor [path]` | The **bone map**: one document, no code | `SKELETON.md` in the project's docs folder |
| `/skeletor exossate [path]` | The **skeleton**: a runnable shell with a fake behind every endpoint, plus its bone map | `<parent>/<project>-skeleton/`, beside the original |
| `/skeletor patterns` | Nothing: prints the pattern collection | the chat |
| `/skeletor example <pattern> [stack]` | An **example**: the same kind of shell, built from a recipe with no source app | `./<pattern>-<language>/` |

With no path, the target is the current project (its git top level).

For `patterns` and `example`, or when the user asks to see a pattern and has no app to
strip, follow [references/examples.md](references/examples.md). It uses the bone and
flesh table, the ground rules, and Step 3 below, and replaces the other steps.

## What is bone and what is flesh

The skeleton is for someone who wants to see the shape of the app in a few
minutes, or build against it, or grow a new app on the same frame. Every
line that doesn't show the shape is in their way. The test for each piece
of the original: **if I remove this, does the app have a different shape, or
does it just do less?**

| Bone: keep it | Flesh: drop it |
|---|---|
| Entry points and how the app is wired together at start-up | Business rules, calculations, validation |
| Module, layer, and package boundaries, with their original names | Helpers, utilities, formatting, caching, retries |
| Every endpoint: its name, inputs, and the shape of its success answer | Error branches, edge cases, optional output variants, and the code that prints or lays out an answer |
| The types that cross a boundary (request, response, event, port) | Error types, and internal types no endpoint or port mentions |
| Ports: the line where the app talks to a database, queue, or other service | The SQL, the client library, the migrations, the real address |
| The order of middleware, guards, and interceptors | What they check; each one becomes a pass-through |
| The names of the settings the app reads (in the map) | The values, and the code that loads them |

When a piece is hard to call, leave it out and name it under "Left behind"
in the bone map. A skeleton that is too thin is easy to add to. One that
still has meat on it fails at its only job.

## Ground rules

- **Leave the original alone.** `exossate` only reads it. Plain `/skeletor`
  adds one document and nothing else. Don't install, build, or run the
  original: it may reach a real database or send real mail, and the types,
  schemas, and tests already show the answer shapes.
- **Invent the sample data.** Make up plain values (`"Ada Example"`,
  `ada@example.com`). Never copy values from `.env`, fixtures, seeds, or
  database dumps, since those can be real people or real keys, and the
  skeleton is made to be passed around.
- **Don't change git state.** Don't `git init`, add, or commit the skeleton.
  Suggest the commands at the end if the user would want them.
- **Never overwrite.** If `<project>-skeleton/` already exists, ask: replace
  it, or write to `<project>-skeleton-2/`? Someone may have started growing it.
- **The user's own code rules apply to the code you write** (CLAUDE.md,
  AGENTS.md), even where the original breaks them.

## Step 1: Find the bones

Read [references/endpoints.md](references/endpoints.md). It says where
endpoints hide in each kind of application. Then work from the outside in:

1. **Entry points.** Package scripts, `main`, `bin`, Dockerfile `CMD`,
   Procfile, compose files, deploy config. Each one that starts a different
   process is its own part of the skeleton.
2. **Endpoints.** Follow the wiring from each entry point rather than only
   searching for route decorators. Search finds handlers that are never
   mounted, and misses prefixes, generated routes, and routes a loop or
   plugin adds. Record the *full* path as a caller sees it.
3. **Ports.** Everything the app reaches outside its own process: database,
   cache, queue, files, mail, payments, other services, the clock if it
   drives behavior.
4. **Boundaries.** The modules or layers, and which one calls which.

Then **count again by a second route**, because the endpoint list is the
thing the user will trust most. Use whatever the first pass didn't: an
OpenAPI file, the route tests, the client code, the README, a plain search
for the framework's route words. Explain each difference: a route that is
in the docs but not in the code goes under "Odd bones", and so does a
handler that exists but is never mounted.

For a big project, send subagents out by module and have each return
endpoint rows, not file contents. If the repo holds many separate apps and
the user didn't name one, show the list and ask which.

## Step 2: Write the bone map

Use [references/skeleton-template.md](references/skeleton-template.md).
Keep it to what fits in one sitting: the table of endpoints can be long,
the prose can't.

- Plain mode: write it to the docs folder where the project's design
  documents already live (`docs/` if there is none). If a `SKELETON.md` is
  already there, rewrite it for the current commit and keep any
  `## Notes (human)` section word for word. Then stop and report.
- `exossate`: if a `SKELETON.md` exists and its commit matches, start from
  it. Otherwise do Step 1 now. Either way, the finished map goes in the root
  of the skeleton folder, not in the original.

## Step 3: Exossate

Build `<project>-skeleton/` with the same language, framework, major
versions, folder layout, and module names as the original, so a person who
knows one can find their way in the other. Keep only the dependencies the
skeleton uses; the database driver, the payment SDK, and the mail client go.

**One fake per endpoint.** The handler keeps its original name and place,
takes the same inputs, and returns one fixed, successful answer in the real
shape: same field names, same types, same status code or exit code. It
doesn't look at what it was given, not even to repeat it back.
`GET /users/7` and `GET /users/8` return the same user, and
`app greet bob` and `app greet eve` print the same line. The same goes for
the clock: use a fixed time.

Put a `FAKE:` mark where the fixed answer is made, so it can be found and
replaced later. A layer that only passes the answer along gets no mark:

```python
@router.get("/users/{user_id}")
def get_user(user_id: int) -> User:
    # FAKE: was app/api/users.py:41
    return User(id=1, name="Ada Example", email="ada@example.com")
```

**Keep the path through the layers, if the original has layers.** When the
real app goes handler → service → repository, the architecture *is* that
chain, so the fake lives at the bottom, in the port, and the layers above
pass it through in a line each. When the real handler talks straight to the
database, the fake sits in the handler. Don't add layers the original
doesn't have; an improved architecture is no longer this app's skeleton.

**Write each file fresh; don't copy it and hollow it out.** Copying is how
flesh gets in. It tends to survive in these places:

- *The edge.* The original command may spend ten lines on columns, rounding,
  and a `--json` branch. Here it calls the layer below and prints one fixed
  line. Keep the option in the signature, since it's part of the endpoint's
  inputs, and answer in the default form.

  ```rust
  Command::Search { .. } => println!("{}", Catalog::new(index).search()),
  ```

- *Failure.* Nothing here can fail, so error types, `Result` and `Option`
  wrappers, and exception classes go too, unless the framework asks for them.
- *Twin types.* Many apps keep a stored row type and an answer type, with code
  to turn one into the other. The port returns the answer type directly, and
  the row type and the mapping go.
- *Settings nothing reads.* Once the ports are fake, the settings file has no
  readers. Its names belong in the bone map; leave the file out.
- *Unused port operations.* A repository with nine queries may need three
  here. Keep the ones the skeleton calls, and list the rest in the bone map.

**Every port stays.** Trimming operations is fine; losing a whole port is
not, because which outside systems the app leans on, and from where, is the
architecture. Each endpoint's path still touches every port its row in the
map names, and one call per port is enough. Keep the interface or trait the
original puts in front of a port, and wire it in at the same place. If the
original calls the outside system inline, with no function of its own, put a
one-line `FAKE:` comment at that spot and don't invent a wrapper.

**Guards let everyone in.** Authentication stays in its place in the chain
and hands over one fixed fake user. Because this turns every door into an
open one, bind servers to `127.0.0.1` and say so in the README.

**Nothing outside the process.** It must start with no database, no
network, no settings, and no secrets, and nothing stops to ask the user for
input.

**Processes live as long as they did.** A server or worker stays up until it
is stopped; a worker waits on its fake queue, which is always empty. A job or
command does its one thing and exits.

**Two more files.** A `README.md` of about ten lines: what this is, how to
run it, how to run the check, that everything in it is fake. And one smoke
test in the project's usual test tool that calls **every** endpoint in the
bone map and checks the status and the top-level shape. One table-driven
test is better than one test per endpoint.

## Step 4: Rattle it

A skeleton that doesn't stand up is a pile. Before you report:

1. Build it and run the smoke test. Fix what fails.
2. Start each entry point for real and call a few endpoints from outside:
   tests often skip the start-up wiring, which is half of what a skeleton is
   for. Stop what you started.
3. Compare the count of endpoints in the bone map, `FAKE:` marks, and smoke
   test rows. Explain any difference (a port fake can serve several
   endpoints). Check each port in the map the same way: it has a fake, and
   something calls it.
4. Read it once as a stranger and cut: anything nothing calls, unused types
   and settings, comments about the old behavior, anything with an `if` in
   it. Conditions are nearly always flesh. Then count lines, leaving out the
   smoke test. Most skeletons land well under half of the original; if yours
   doesn't, go through the list of places in Step 3 again. An app that was already
   thin may stay near half, and that's fine once you've looked.
5. Call two endpoints twice with different inputs. The answers must be the
   same, byte for byte.
6. Search it for values that came from the original's `.env`, config, or
   fixtures. There should be none.
7. Remove build output and installed packages (`target/`, `node_modules/`,
   `.venv/`), keeping the lock file.

If something can't be checked here, such as a missing toolchain, say that in
the report. Don't describe it as working.

## Step 5: Report

Short. The bone map holds the detail.

1. Where it is, as a full path.
2. The size: endpoints, parts, ports, and lines of code before → after.
3. Whether it builds, starts, and passes its smoke test.
4. The one command to run it.
5. Odd bones and anything not built, if there are any.
