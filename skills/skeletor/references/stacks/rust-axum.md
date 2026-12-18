# Rust with axum

One crate, named after the folder. `src/lib.rs` lists the modules and `src/main.rs` starts
the server, because `tests/` can only call what's in the library. A second process
is `src/bin/worker.rs`, started with `cargo run --bin worker`. Then set `default-run` in
`Cargo.toml`, so that plain `cargo run` still works.

**Dependencies:** `axum`, `tokio` (features `macros`, `rt-multi-thread`, `net`),
`serde` (feature `derive`). For tests: `tower` (feature `util`),
`http-body-util`, `serde_json`. Add each with `cargo add`, so that the versions
are today's. Create the crate with `cargo init --vcs none`.

**Every function lives in an `impl` block.** Use the type it serves, or an empty
unit struct named for the job. Axum takes associated functions as handlers:

```rust
pub struct BooksApi;

impl BooksApi {
    pub fn routes() -> Router<App> {
        Router::new().route("/books", get(Self::list)).route("/books/{id}", get(Self::find))
    }

    async fn find(State(app): State<App>, Path(_id): Path<u32>) -> Json<Book> {
        Json(app.books.find())
    }
}
```

**A port** in the hexagonal pattern is a trait, held as `Arc<dyn Store>` with
`trait Store: Send + Sync`. In the other patterns it's a unit struct with associated
functions, called as `Store::book(id)`. A unit struct needs no `new`, no `Arc`, and no
state, and that's most of the size of a small axum app.

**State** is one `App` struct that is `Clone`, built at start-up. Only hexagonal needs one.

**Front doors** are real here. Keep `mod web;` and `mod store;` private in `mod.rs` and
`pub use` what others may see, and the compiler enforces the rule.

**Wire form:** `#[derive(Serialize)]` on the type that the web layer answers with.
When the core must stay free of serde, the http adapter has its own `BookBody` with a
`From<Book>`.

**Build the router in its own function** (`Server::router()`), apart from the
listening, so that the smoke test can call it with
`tower::ServiceExt::oneshot` and no port.

**Run:** `cargo run`. **Check:** `cargo test`, then `cargo build` with no warnings.
The port is the `PORT` environment variable, or 8000. `due_on` is a plain string here, which saves a date crate.

**Tests** are ordinary `#[test]` and `#[tokio::test]` functions. Rust accepts those only as free
functions, so they're the exception to the `impl` rule. Don't turn the test harness off to get around
it. Their helpers do go in an `impl` block.

**Shape test** (`tests/shape.rs`): walk `src/`, find each `crate::`, and compare the part after
it with the table. The test binary can't see private modules, so it reads files, not
types. Where a part may use no framework, look for `axum`, `serde`, and `tokio` in it too.

Ways to write an import, for breaking it on purpose: `use crate::a::B;`,
`use crate::{a::B, c::D};`, `use super::super::a::B;`, and a bare `crate::a::B::call()` with no
`use`. Keep `super` out of the code except as a single `super::` inside one folder, and have
the test fail on `super::super`.
