# Where endpoints hide

An **endpoint** is any place where something outside the app can make it do
something. A web route is one kind. Read the rows that match the project.

| Kind of app | What counts as an endpoint | Fake answer |
|---|---|---|
| HTTP API | Each method + full path | The success status and one fixed body |
| Server-rendered or single-page web app | Each page route, and each action or loader | A page with its name and its main regions as labelled empty boxes |
| GraphQL | Each query, mutation, and subscription field | One fixed object; a subscription sends one event |
| gRPC, tRPC, JSON-RPC, MCP | Each method, tool, resource, or prompt | One fixed message; a stream sends one item and ends |
| WebSocket or SSE | Each channel and each inbound message type | One fixed message |
| CLI | Each command and subcommand that does work | Prints one fixed result and exits 0 |
| Worker or consumer | Each queue, topic, or event it handles | Logs one line and acknowledges |
| Scheduled job | Each schedule entry | Logs one line; the schedule stays registered |
| Webhook receiver | Each inbound hook | The success status the sender expects |
| Library | Each item in the public interface | Returns one fixed value of the right type |
| Desktop, mobile, or terminal UI | Each screen and each menu action | A screen with its name; actions do nothing |

Options, flags, query parameters, headers, and settings are **inputs** of an
endpoint, never endpoints themselves. A global `--home` option goes in the In
column or the Ports table, and doesn't add to the count.

An app is often several of these at once. A web service with a management
command, a nightly job, and a payment webhook has four kinds.

## Easy to miss

- **Prefixes.** A router mounted at `/api/v1`, a blueprint prefix, a reverse
  proxy or framework base path. The map shows the whole path.
- **Routes nobody wrote out.** Framework resources (`resources :users`,
  ViewSets, admin sites), file-based routing, routes built in a loop or from
  config, auth packages that mount their own routes, static file mounts.
- **Routes that come and go.** Debug-only or behind a feature flag. List
  them with the condition. Build them if they are on by default.
- **Operational routes.** Health, readiness, metrics, version, docs pages.
- **Same path, several methods.** Each pair is its own row.
- **Handlers that are never mounted.** Not endpoints. They go under "Odd
  bones", and no fake is built.
- **More than one process.** A compose file or Procfile with `web` and
  `worker` is two entry points that share modules.

## Where to learn the answer shape

In order of trust: the declared response type or schema, an OpenAPI or proto
file, what the handler's code actually returns, the tests that check it, the
client that reads it. When the declared type and the code disagree, follow
the code and record it under "Odd bones".

Some answers aren't data: a file download, a redirect, an empty 204. Keep the
kind (a tiny valid file of the same type, a redirect to a harmless local
path, an empty body).

## Libraries

The public interface is what the package exports, not every public item in
every file. Keep names, parameters, and return types. If a generic or trait
bound is part of how callers use it, it's bone. If there are more than about
a hundred items, group the map's rows by module, but still build every one,
or list what you left out under "Not built".
