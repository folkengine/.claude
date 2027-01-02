# Modular monolith

One program, one deployment, split inside by subject. Each module owns its
types and its store, and shows the others a small front door.

**The one rule:** a module is used only through its front door. Nothing outside
`catalog` may touch `catalog`'s insides, and above all not its store.

**Pick it when** the app has several subjects that change for different reasons,
but nobody needs them deployed apart. It's also the cheapest way to find out
where microservices would split.
**Skip it when** there's one subject. One module is just a folder.

## Shape

```
modules/
  catalog/       books
    (front door) Book, list, find, mark_lent, mark_returned
    web          GET /books, GET /books/{id}
    store        catalog's own Store port
  lending/       loans
    (front door) Loan, start, find, give_back
    web          the three /loans routes
    store        lending's own Store port
  notices/       messages to members
    (front door) loan_started
    mailer       the Mailer port
main             mounts each module's routes and starts the server
```

The front door is whatever the language uses for one: `mod.rs`, `__init__.py`,
`index.ts`.

| Module | May use the front door of |
|---|---|
| catalog | none |
| notices | none |
| lending | catalog, notices |
| main | all three, including their routes |

Inside a module, `web` calls the module's own functions, and only those functions
call its `store` or `mailer`. Modules must not use each other in a circle. **Split port:** each module has its
own store. A loan holds a `book_id`, never a `Book`.

## Follow one request

`POST /loans` → `lending/web` → `lending` start → `catalog` front door mark_lent →
`catalog/store` → back in `lending`, `lending/store` add loan → `notices` front door
loan_started → `notices/mailer` → answer.

## What makes it look wrong

- Folders named `web`, `services`, and `stores` at the top. That's layered. Here
  the first split is by subject.
- A `shared` or `common` module that grows. If two modules need the same type,
  one of them owns it.
- One store that both modules use.

## In bones

The shape and the rule above, as a sketch in the notation from [bones.md](../bones.md).
A module's front door is the part named for the module, and its insides are `module/inside`.

```bones
part catalog > catalog/store
part catalog/web > catalog
part catalog/store > !CatalogStore
part lending > lending/store, catalog, notices
part lending/web > lending
part lending/store > !LendingStore
part notices > notices/mailer
part notices/mailer > !Mailer
part main > catalog, lending, notices, catalog/web, lending/web

port CatalogStore
port LendingStore
port Mailer

rule only catalog > catalog/store "a module is used only through its front door, and above all not its store"
rule only lending > lending/store
rule only notices > notices/mailer
rule only main > catalog/web, lending/web "only main mounts a module's routes"
rule acyclic catalog, lending, notices "modules don't use each other in a circle"
rule catalog, catalog/* /> lending, notices, main "catalog uses no other module"
rule notices, notices/* /> catalog, lending, main "notices uses no other module"
rule lending, lending/* /> main
rule lending/web /> catalog, notices "a route calls only its own module's functions"
rule only catalog/store > !CatalogStore
rule only lending/store > !LendingStore
rule only notices/mailer > !Mailer
```

Check it with `bones.py check --sketch`. The example's shape test enforces the same
rules on the real imports.
