# Skeleton: deskly

> Staff book a desk in the office: pick a floor, watch free desks live, book one.

| | |
|---|---|
| Original | `deskly/`, not a git repo |
| Stack | Node (ES modules), Express 5, ws 8 |
| Size | 19 endpoints · 3 ports · 7 parts · 412 lines |
| Skeleton | 156 lines, plus 27 of smoke test |
| Made | 2027-01-02 by /skeletor |

## Shape

One Express process answers HTTP and a websocket; a second, one-shot process
is run by cron. Handlers in `routes` call `services`, and `services` hold the
SQL and call the pool in `db`. Two things skip `routes`: `server` hands the
floor and desk services straight to a route generator, and `/ready` calls a
service itself.

<!-- bones:begin: bones.py render wrote this from the block above. Change the block, not this. -->

## Diagram

```mermaid
flowchart LR
  r1(["npm start"])
  r2(["npm run sweep"])
  p1["server"]
  p2["middleware"]
  p3["routes"]
  p4["live"]
  p5["services «Transaction Script»"]
  p6["db «Gateway»"]
  p7["sweep"]
  o1[/"Postgres"/]
  o2[/"Mail «Gateway»"/]
  o3[/"SSO «Gateway»"/]
  s1[("Postgres")]
  s2[("SMTP server")]
  s3[("OAuth identity provider")]
  r1 --> p1
  r2 --> p7
  p1 --> p2
  p1 --> p3
  p1 --> p4
  p1 ==>|breaks a rule| p5
  p3 --> p5
  p4 --> p5
  p5 --> p6
  p5 --> o2
  p5 --> o3
  p6 --> o1
  p7 --> p5
  p7 --> p6
  o1 -.-> s1
  o2 -.-> s2
  o3 -.-> s3
```

Legend: rounded: an entry point · box: a part · slanted box: a port · cylinder: an outside system · arrow: calls · dotted arrow: leaves the process · thick arrow: a call that breaks a rule.

## Parts

| Part | Pattern | Where | Job, in one line | Calls |
|---|---|---|---|---|
| server |  | `src/server.js` | builds the app, mounts every route, starts HTTP | middleware, routes, live, services |
| middleware |  | `src/middleware/` | the login and role guards | nothing |
| routes |  | `src/routes/` | handlers: request in, one service call, answer out | services |
| live |  | `src/live.js` | pushes desk changes to browsers over a websocket | services |
| services | Transaction Script | `src/services/` | one function per thing the app does; holds the SQL | db; ports: Mail, SSO |
| db | Gateway | `src/db/` | the connection pool | ports: Postgres |
| sweep |  | `src/sweep.js` | one-shot job: frees desks nobody checked in to | services, db |

## Rules

| Rule | Why | Kept |
|---|---|---|
| `layers server > routes > services > db` | calls go down one layer at a time | no: `server > services` |
| `only db > !Postgres` | the pool is the one way to the database | yes |
| `routes, middleware /> !*` | handlers reach the outside only through services | yes |
| `acyclic *` | no two parts call each other in a circle | yes |

## Entry points

| Command | Where | Starts | Settings it reads |
|---|---|---|---|
| `npm start` | `package.json:6` | server: the web server and the live socket | `PORT`, `SESSION_KEY` |
| `npm run sweep` | `package.json:7` | sweep: cron runs it every 15 minutes |  |

## Guards, in the order they run

| Guard | Where | What it checks |
|---|---|---|
| login | `src/middleware/guard.js:1` | needs a user in the session, else 401 |
| facilities | `src/middleware/guard.js:7` | needs the facilities role, else 403 |

## Endpoints

| ID | Kind | Endpoint | Guard | In | Out | Ports | Where | Skeleton |
|---|---|---|---|---|---|---|---|---|
| E-01 | HTTP | `GET /sso/login` | none | none | `302 to the identity provider` | none | `src/routes/sso.js:5` | `src/routes/sso.js:5` |
| E-02 | HTTP | `GET /sso/callback` | none | `?code` | `302 to /, session cookie set` | SSO | `src/routes/sso.js:6` | `src/routes/sso.js:6` |
| E-03 | HTTP | `POST /sso/logout` | none | none | `204` | none | `src/routes/sso.js:10` | `src/routes/sso.js:10` |
| E-04 | HTTP | `GET /api/bookings/mine` | login | none | `200 [Booking]` | Postgres | `src/routes/bookings.js:6` | `src/routes/bookings.js:6` |
| E-05 | HTTP | `POST /api/bookings` | login | `{deskId, day}` | `201 Booking` | Mail, Postgres | `src/routes/bookings.js:8` | `src/routes/bookings.js:7` |
| E-06 | HTTP | `POST /api/bookings/:id/checkin` | login | `id` | `200 Booking` | Postgres | `src/routes/bookings.js:15` | `src/routes/bookings.js:8` |
| E-07 | HTTP | `DELETE /api/bookings/:id` | login | `id` | `204` | Postgres | `src/routes/bookings.js:17` | `src/routes/bookings.js:9` |
| E-08 | HTTP | `GET /api/floors` | login | `?limit` | `200 [Floor]` | Postgres | `src/routes/resource.js:3` | `src/routes/resource.js:2` |
| E-09 | HTTP | `GET /api/floors/:id` | login | `id` | `200 Floor` | Postgres | `src/routes/resource.js:4` | `src/routes/resource.js:3` |
| E-10 | HTTP | `POST /api/floors` | login, facilities | `{name, floorId}` | `201 Floor` | Postgres | `src/routes/resource.js:8` | `src/routes/resource.js:4` |
| E-11 | HTTP | `DELETE /api/floors/:id` | login, facilities | `id` | `204` | Postgres | `src/routes/resource.js:9` | `src/routes/resource.js:5` |
| E-12 | HTTP | `GET /api/desks` | login | `?limit` | `200 [Desk]` | Postgres | `src/routes/resource.js:3` | `src/routes/resource.js:2` |
| E-13 | HTTP | `GET /api/desks/:id` | login | `id` | `200 Desk` | Postgres | `src/routes/resource.js:4` | `src/routes/resource.js:3` |
| E-14 | HTTP | `POST /api/desks` | login, facilities | `{name, floorId}` | `201 Desk` | Postgres | `src/routes/resource.js:8` | `src/routes/resource.js:4` |
| E-15 | HTTP | `DELETE /api/desks/:id` | login, facilities | `id` | `204` | Postgres | `src/routes/resource.js:9` | `src/routes/resource.js:5` |
| E-16 | HTTP | `GET /ready` | none | none | `200 "ok"` | Postgres | `src/server.js:23` | `src/server.js:21` |
| E-17 | WS | `/live` | none | `{watch: floorId}` | `{deskId, day, state}` | none | `src/live.js:6` | `src/live.js:5` |
| E-18 | Job | `npm run sweep` | none | none | `exit 0, prints "freed N desks"` | Postgres | `src/sweep.js:4` | `src/sweep.js:4` |
| E-19 | Static | `GET /* from public/` | none | none | `200 the file` | none | `src/server.js:15` | `src/server.js:13` |

## Ports

| Port | Pattern | Outside system | Operations | Where | Settings it needs (names only) |
|---|---|---|---|---|---|
| Postgres |  | Postgres | query, end | `src/db/pool.js:3` | `DATABASE_URL` |
| Mail | Gateway | SMTP server | sendMail | `src/services/mail.js:3` | `SMTP_URL` |
| SSO | Gateway | OAuth identity provider | token exchange | `src/services/identity.js:7` | `SSO_ISSUER`, `SSO_CLIENT_ID`, `SSO_CLIENT_SECRET`, `PUBLIC_URL` |

## Boundary types

- `Booking`: id, desk_id, day, checked_in_at
- `Floor`: id, name
- `Desk`: id, name, floor_id

## Fixed answers

| ID | Call | Answer |
|---|---|---|
| E-01 | `GET /sso/login` | `302` |
| E-02 | `GET /sso/callback?code=abc` | `302` |
| E-03 | `POST /sso/logout` | `204` |
| E-04 | `GET /api/bookings/mine` | `200 [{"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}]` |
| E-05 | `POST /api/bookings {"deskId": 1, "day": "2030-01-15"}` | `201 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}` |
| E-05 | `POST /api/bookings {"deskId": 9, "day": "2031-02-02"}` | `201 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}` |
| E-06 | `POST /api/bookings/1/checkin` | `200 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": "2030-01-15T09:00:00Z"}` |
| E-07 | `DELETE /api/bookings/1` | `204` |
| E-08 | `GET /api/floors` | `200 [{"id": 1, "name": "First floor"}]` |
| E-09 | `GET /api/floors/1` | `200 {"id": 1, "name": "First floor"}` |
| E-09 | `GET /api/floors/2` | `200 {"id": 1, "name": "First floor"}` |
| E-10 | `POST /api/floors {"name": "Second floor"}` | `201 {"id": 1, "name": "First floor"}` |
| E-11 | `DELETE /api/floors/1` | `204` |
| E-12 | `GET /api/desks?limit=5` | `200 [{"id": 1, "name": "Desk 1", "floor_id": 1}]` |
| E-13 | `GET /api/desks/1` | `200 {"id": 1, "name": "Desk 1", "floor_id": 1}` |
| E-14 | `POST /api/desks {"name": "Desk 2", "floorId": 1}` | `201 {"id": 1, "name": "Desk 1", "floor_id": 1}` |
| E-15 | `DELETE /api/desks/1` | `204` |
| E-16 | `GET /ready` | `200 "ok"` |
| E-17 | `connect to ws://127.0.0.1:3000/live` | `{"deskId": 1, "day": "2030-01-15", "state": "taken"}` |
| E-18 | `npm run sweep` | `exit 0, prints freed 1 desks` |
| E-19 | `GET /index.html` | `200, the page` |

## Odd bones

- server > services skips routes: the floor and desk services go straight to a route generator, and /ready calls a service itself (`src/server.js:20`)
- GET /admin/export.csv has a handler that is never mounted; README.md:8 advertises it (`src/routes/export.js:5`)
- says server-sent events; the code uses a websocket (src/live.js:6) (`docs/architecture.md:3`)
- POST /api/bookings answers with floor_id and no checked_in_at, unlike the other Booking answers (`src/services/bookings.js:13`)
- creating a floor writes a floor_id column into floors, copied from desks (`src/services/floors.js:7`)

## Left behind

- the SQL, the 45-minute no-show rule, the limit clamp (`src/services/`)
- input checks and the 400, 404, 409 answers (`src/routes/bookings.js:10`)
- the error handler (`src/server.js:28`)

<!-- bones:end -->

## Bones

`>` calls · `/>` never calls · `!` port · `[ ]` guards · `->` answers · `@` where in the original · `:` the pattern it plays

```bones
app deskly @none "Node (ES modules), Express 5, ws 8"

part server src/server.js > middleware, routes, live, services "builds the app, mounts every route, starts HTTP"
part middleware src/middleware/ "the login and role guards"
part routes src/routes/ > services "handlers: request in, one service call, answer out"
part live src/live.js > services "pushes desk changes to browsers over a websocket"
part services:TransactionScript src/services/ > db, !Mail, !SSO "one function per thing the app does; holds the SQL"
part db:Gateway src/db/ > !Postgres "the connection pool"
part sweep src/sweep.js > services, db "one-shot job: frees desks nobody checked in to"

rule layers server > routes > services > db "calls go down one layer at a time"
rule only db > !Postgres "the pool is the one way to the database"
rule routes, middleware /> !* "handlers reach the outside only through services"
rule acyclic * "no two parts call each other in a circle"

run npm start @package.json:6 > server $PORT $SESSION_KEY "the web server and the live socket"
run npm run sweep @package.json:7 > sweep "cron runs it every 15 minutes"

guard login @src/middleware/guard.js:1 "needs a user in the session, else 401"
guard facilities @src/middleware/guard.js:7 "needs the facilities role, else 403"

port Postgres Postgres @src/db/pool.js:3 (query, end) $DATABASE_URL
port Mail:Gateway SMTP server @src/services/mail.js:3 (sendMail) $SMTP_URL
port SSO:Gateway OAuth identity provider @src/services/identity.js:7 (token exchange) $SSO_ISSUER $SSO_CLIENT_ID $SSO_CLIENT_SECRET $PUBLIC_URL

E-01 HTTP GET /sso/login
  [-] - -> 302 to the identity provider
  server > routes > services
  @src/routes/sso.js:5 => src/routes/sso.js:5
  ? GET /sso/login
  = 302
E-02 HTTP GET /sso/callback
  [-] ?code -> 302 to /, session cookie set
  server > routes > services !SSO
  @src/routes/sso.js:6 => src/routes/sso.js:6
  ? GET /sso/callback?code=abc
  = 302
E-03 HTTP POST /sso/logout
  [-] - -> 204
  server > routes
  @src/routes/sso.js:10 => src/routes/sso.js:10
  ? POST /sso/logout
  = 204
E-04 HTTP GET /api/bookings/mine
  [login] - -> 200 [Booking]
  server > routes > services > db !Postgres
  @src/routes/bookings.js:6 => src/routes/bookings.js:6
  ? GET /api/bookings/mine
  = 200 [{"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}]
E-05 HTTP POST /api/bookings
  [login] {deskId, day} -> 201 Booking
  server > routes > services !Mail > db !Postgres
  @src/routes/bookings.js:8 => src/routes/bookings.js:7
  ? POST /api/bookings {"deskId": 1, "day": "2030-01-15"}
  = 201 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}
  ? POST /api/bookings {"deskId": 9, "day": "2031-02-02"}
  = 201 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": null}
E-06 HTTP POST /api/bookings/:id/checkin
  [login] id -> 200 Booking
  server > routes > services > db !Postgres
  @src/routes/bookings.js:15 => src/routes/bookings.js:8
  ? POST /api/bookings/1/checkin
  = 200 {"id": 1, "desk_id": 1, "day": "2030-01-15", "checked_in_at": "2030-01-15T09:00:00Z"}
E-07 HTTP DELETE /api/bookings/:id
  [login] id -> 204
  server > routes > services > db !Postgres
  @src/routes/bookings.js:17 => src/routes/bookings.js:9
  ? DELETE /api/bookings/1
  = 204
E-08 HTTP GET /api/floors
  [login] ?limit -> 200 [Floor]
  server > routes > services > db !Postgres
  @src/routes/resource.js:3 => src/routes/resource.js:2
  ? GET /api/floors
  = 200 [{"id": 1, "name": "First floor"}]
E-09 HTTP GET /api/floors/:id
  [login] id -> 200 Floor
  server > routes > services > db !Postgres
  @src/routes/resource.js:4 => src/routes/resource.js:3
  ? GET /api/floors/1
  = 200 {"id": 1, "name": "First floor"}
  ? GET /api/floors/2
  = 200 {"id": 1, "name": "First floor"}
E-10 HTTP POST /api/floors
  [login, facilities] {name, floorId} -> 201 Floor
  server > routes > services > db !Postgres
  @src/routes/resource.js:8 => src/routes/resource.js:4
  ? POST /api/floors {"name": "Second floor"}
  = 201 {"id": 1, "name": "First floor"}
E-11 HTTP DELETE /api/floors/:id
  [login, facilities] id -> 204
  server > routes > services > db !Postgres
  @src/routes/resource.js:9 => src/routes/resource.js:5
  ? DELETE /api/floors/1
  = 204
E-12 HTTP GET /api/desks
  [login] ?limit -> 200 [Desk]
  server > routes > services > db !Postgres
  @src/routes/resource.js:3 => src/routes/resource.js:2
  ? GET /api/desks?limit=5
  = 200 [{"id": 1, "name": "Desk 1", "floor_id": 1}]
E-13 HTTP GET /api/desks/:id
  [login] id -> 200 Desk
  server > routes > services > db !Postgres
  @src/routes/resource.js:4 => src/routes/resource.js:3
  ? GET /api/desks/1
  = 200 {"id": 1, "name": "Desk 1", "floor_id": 1}
E-14 HTTP POST /api/desks
  [login, facilities] {name, floorId} -> 201 Desk
  server > routes > services > db !Postgres
  @src/routes/resource.js:8 => src/routes/resource.js:4
  ? POST /api/desks {"name": "Desk 2", "floorId": 1}
  = 201 {"id": 1, "name": "Desk 1", "floor_id": 1}
E-15 HTTP DELETE /api/desks/:id
  [login, facilities] id -> 204
  server > routes > services > db !Postgres
  @src/routes/resource.js:9 => src/routes/resource.js:5
  ? DELETE /api/desks/1
  = 204
E-16 HTTP GET /ready
  [-] - -> 200 "ok"
  server > services > db !Postgres
  @src/server.js:23 => src/server.js:21
  ? GET /ready
  = 200 "ok"
E-17 WS /live
  [-] {watch: floorId} -> {deskId, day, state}
  server > live > services
  @src/live.js:6 => src/live.js:5
  ? connect to ws://127.0.0.1:3000/live
  = {"deskId": 1, "day": "2030-01-15", "state": "taken"}
E-18 Job npm run sweep
  [-] - -> exit 0, prints "freed N desks"
  sweep > services > db !Postgres
  @src/sweep.js:4 => src/sweep.js:4
  ? npm run sweep
  = exit 0, prints freed 1 desks
E-19 Static GET /* from public/
  [-] - -> 200 the file
  server
  @src/server.js:15 => src/server.js:13
  ? GET /index.html
  = 200, the page

type Booking {id, desk_id, day, checked_in_at}
type Floor {id, name}
type Desk {id, name, floor_id}

odd @src/server.js:20 server > services skips routes: the floor and desk services go straight to a route generator, and /ready calls a service itself
odd @src/routes/export.js:5 GET /admin/export.csv has a handler that is never mounted; README.md:8 advertises it
odd @docs/architecture.md:3 says server-sent events; the code uses a websocket (src/live.js:6)
odd @src/services/bookings.js:13 POST /api/bookings answers with floor_id and no checked_in_at, unlike the other Booking answers
odd @src/services/floors.js:7 creating a floor writes a floor_id column into floors, copied from desks

left @src/services/ the SQL, the 45-minute no-show rule, the limit clamp
left @src/routes/bookings.js:10 input checks and the 400, 404, 409 answers
left @src/server.js:28 the error handler
```

## Notes (human)
