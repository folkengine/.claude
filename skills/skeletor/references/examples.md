# Examples: stand up an architecture pattern

There's no source application here. The bones come from a recipe in
`patterns/`, and the language from a note in `stacks/`. The result is the same
kind of thing `exossate` makes: a tiny app that runs, with a fake at the bottom
of every path.

## The collection

| Pattern | The one rule | Pick it when |
|---|---|---|
| [layered](patterns/layered.md) | Calls go down, one layer at a time | Mostly requests that read or write rows, one team |
| [hexagonal](patterns/hexagonal.md) | Everything points inward; the core knows no framework | The rules are the hard part, or there are several ways in |
| [event-driven](patterns/event-driven.md) | Who publishes doesn't know who listens | Some work is slow, or belongs to someone else |
| [cqrs](patterns/cqrs.md) | A command changes, a query only looks | Reading and writing need very different shapes |
| [modular-monolith](patterns/modular-monolith.md) | A module is used only through its front door | Several subjects, one deployment |

| Stack | Also called |
|---|---|
| [rust-axum](stacks/rust-axum.md) | rust, axum |
| [python-fastapi](stacks/python-fastapi.md) | python, fastapi |
| [ts-fastify](stacks/ts-fastify.md) | ts, typescript, node, fastify |

`/skeletor patterns` prints these two tables and the command to build one, and
makes nothing.

## Build one

1. **Choose.** Take the pattern and stack from what the user typed. With no
   stack, use the language of the current project if it's in the collection, and
   otherwise ask. If the user describes a problem and not a pattern, name the
   one that fits and say why in a sentence, then build it.
2. **Read** [example-app.md](example-app.md), the one pattern file, and the one
   stack file. The other files aren't needed.
3. **Place it** in `./<pattern>-<language>/`, where the language is always `rust`, `python`,
   or `ts`, whatever the user typed: `hexagonal-rust/`, `layered-ts/`. If the
   current folder is inside a project, put it beside that project. Inside, tools like
   cargo would sign it up as a member of the project. Never overwrite: if the
   folder exists, ask.
4. **Build it.** The pattern file decides the folders and who may call whom. The
   stack file decides how that's written. Use the names in the pattern file,
   in the language's own style, so two examples of one pattern can be read side
   by side. SKILL.md's ground rules and Step 3 hold here too: one fixed answer,
   no `if`, nothing nobody calls. Mark each fake with what it stands for:
   `FAKE: the Store port`. A few things the files leave to you:
   - Only the hexagonal pattern puts an interface in front of its ports. In the
     others a port is a plain module or struct, because the interface would be a
     piece of hexagonal showing up in the wrong example.
   - Where a pattern's table says `main`, it means the start-up code, in however many files
     the language likes (`main`, `app`, and `lib` in Rust). The shape test treats them as one part.
   - Listen on `127.0.0.1:8000`, with the port changeable from outside. That's the only setting.
   - Add a `.gitignore` for the build output and installed packages.
   - Init tools can write the user's name or email into the manifest. Take it out.
5. **Two tests.**
   - *Smoke:* copy `assets/lending-desk.json` into the test folder, loop over it, and
     compare status and body. Add one check for whatever the pattern has that
     isn't HTTP: a worker's handlers, a command.
   - *Shape:* check the "may use" table against the real imports. The table, with the
     sentences under it, decides what is allowed. The `rule` lines under "In bones" at the end of
     the pattern file say the same about the sketch's parts, and add who may touch each port. The
     sketch leaves out folders that only hold types, so take those from the table. The test must
     fail on every import that the table or a rule forbids. This is what makes
     the example worth keeping. When someone breaks the pattern, a test says
     so and names the file. It must fail with a list of `file → forbidden part`, catch every
     way the language can write an import, and fail on a folder that isn't in the table.
6. **One document,** `README.md`, at most one screen:
   - the pattern and its one rule
   - how to run it and how to check it
   - the folders, one line each
   - one request followed through the code, with real `path:line` for each step
   - when to pick this pattern and when to skip it
   - that everything in it is fake, so it listens on `127.0.0.1` only

## Rattle it

1. Run the two tests and the stack's other checks. `<skill-dir>` below is the folder that
   holds SKILL.md.
2. Start it for real and run `python3 <skill-dir>/scripts/rattle.py http://127.0.0.1:8000`.
   If the port is taken, use another one for the check. Start the second process too, if the
   pattern has one, and watch that it does its one job and then stays up. Stop
   what you started.
3. Break the rule on purpose: add a forbidden import, see the shape test fail, and take
   it out again. Do this once for each way to write an import that the stack file names. Then add one
   legal import and see the test pass. A shape test that can't fail is decoration, and one that
   fails on good code gets deleted.
4. Open each `path:line` in the README. Then remove build output and
   installed packages, keeping the lock file.

## Report, and offer the playbook

Say where it is, the command to run it, the line count, and what you checked. Then
offer the next step in one sentence: `/dev-playbook update` inside the new folder adds
CI, licenses, security scans, and a Makefile. Don't do it unasked, because the extra
files bury the shape that the example is there to show. Its linters are strict, so it also adds things like
docstrings to the example's own files. Say these only when they apply:

- For a TypeScript example: the playbook has no stack for a TypeScript server. `ts-lib` is the nearest, and its
  packaging parts (`exports`, `tsup`) don't fit.
- If the user wants a real project and not an example, `/dev-playbook` comes first, and
  the pattern's folders go into what it makes.

## Not in the collection

Asked for a pattern or stack that has no file here, say so, and name the nearest one that does.
If the user still wants it, write it in the same form, build it, and say in the report
that there was no recipe behind it.

To add one for good, write one file with the same headings as its neighbors, add its row
to the table above, and build it once in each stack (or each pattern, for a new stack)
before calling it done.
