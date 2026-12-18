# TypeScript with Fastify

Node runs TypeScript files directly from version 22.18, so there is no build step, no
bundler, and no `dist/`. Check `node --version` first. If it's older, say so and ask.

**Dependencies:** `fastify`, then `npm install --save-dev typescript @types/node`. Add them
with npm, so that the versions are today's. Write `package.json` by hand: `"type": "module"`,
`"private": true`, and the scripts below.

```json
{
  "start": "node src/main.ts",
  "check": "tsc --noEmit",
  "test": "node --test"
}
```

`tsconfig.json` has `target` `esnext`, `module` `nodenext`, `strict`, `noEmit`,
`allowImportingTsExtensions`, `erasableSyntaxOnly`, `verbatimModuleSyntax`, and
`"types": ["node"]`.

**What that means for the code:** imports end in `.ts`, types are imported with
`import type`, and there are no `enum`s, no `namespace`s, and no `constructor(private x)`.

**Routes** are one function per subject that takes the app and what it needs:

```ts
export function booksRoutes(app: FastifyInstance, lending: Lending): void {
  app.get("/books", async () => lending.books());
}
```

**A port** that needs an interface is an `interface`. The adapter is a class or a plain
object that fits it. A pattern with no interfaces exports plain functions.

**Types** are `type` aliases in `snake_case` where they cross the wire (`book_id`, `due_on`).
Don't add a schema library. The fakes don't look at the body, and a path id is handed on as
the string it is.

**Front doors** are `index.ts`, which only re-exports. The functions live in `service.ts`, and
the module's own `web.ts` imports from there. TypeScript doesn't enforce them, so the shape test does.

**Build the app in its own function** (`buildApp()` in `src/app.ts`), apart from the
listening in `src/main.ts`, so that the smoke test can call `app.inject()` and no port.

**A second process** has its own script (`"worker": "node src/worker/main.ts"`). Node exits when
nothing is left to wait for, and a promise that never settles doesn't count. The empty
fake queue needs a timer to keep the worker up.

**Run:** `npm start`. **Check:** `npm run check && npm test`. The port is
`Number(process.env.PORT ?? 8000)`.

**Shape test** (`test/shape.test.ts`): read each file under `src/`, take the `from "./…"`
paths with a regular expression, resolve them, and compare the folders with the table.
Match all the forms, with either quote:

```ts
/(?:\bfrom|\bimport)\s*\(?\s*["'](\.[^"']+)["']/g
```

Ways to write an import, for breaking it on purpose: `import { a } from "./x.ts"`,
`import "./x.ts"`, `export { a } from "./x.ts"`, `await import("./x.ts")`.
