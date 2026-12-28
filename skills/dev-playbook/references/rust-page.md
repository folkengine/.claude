# Rust page — stack file

Read together with `references/baseline.md`. This file is instructions for
you, the executing agent — carry out each section as a step, don't just
summarize it. Apply after the stack's native init has already run, following
baseline's layer order: baseline files → AI files → stack configs (this
file's Config files / Quality gate / CI sections) → `.okf/` seeding.

This stack is for **one static web page over a Rust kernel**: a small `cdylib`
crate (the *shim*) built to WebAssembly, `www/index.html` that loads it, a
Playwright proof, and a GitHub Pages deploy. A Rust library or command-line
tool is `rust.md`, not this file.

Do not read `rust.md` as well. What the two share is copied here, and
`tests/test_rust_page_stack.py` fails when a copy differs. Edit both together.

## Init

1. Interview the user: **page name** (it is the crate, the repo, and the last
   part of the site address) and **kernel crate** (default `pkcore`), with its
   features (default: default features off, none on). "No kernel" is a valid
   answer. Do not ask about a worker: a page adds one when it needs one.
2. Resolve the **Rust version** and the **Node.js version** at scaffold time
   — never hardcode one from memory. Default: current stable Rust, current
   LTS Node. A page is an application, so there is one Rust version and no
   separate MSRV to test.
3. Preflight, beyond SKILL.md step 2. For each one missing, STOP and report
   its install command:
   - `wasm-pack` (`cargo install wasm-pack --locked`)
   - the wasm target (`rustup target add wasm32-unknown-unknown`)
   - `cargo-deny` and `cargo-audit` (`cargo install cargo-deny cargo-audit`)
   - `npm`, and `python3`, which serves the page locally
4. Run `cargo init --lib --vcs none --name <page-name>`. (`--vcs none`
   matters: git is initialized only at the hand-off step, by the user.)
5. Edit `Cargo.toml`. `<spdx-expression>` joins the chosen licenses with `OR`
   (e.g. `MIT OR Apache-2.0`). Do not leave `license` unset: `cargo-deny` then
   joins the LICENSE files with `AND` and fails its own allow-list. If the
   project is copyleft, flag any dependency license that conflicts.

   ```toml
   [package]
   name = "<page-name>"
   version = "0.1.0"
   edition = "<edition>"
   rust-version = "<resolved-rust-version>"
   license = "<spdx-expression>"
   repository = "https://github.com/<org>/<page-name>"
   description = "<one-line description>"
   publish = false

   [lib]
   crate-type = ["cdylib"]

   # Smaller to download, and still fast: a solver runs in this module, so
   # opt-level stays at the release default.
   [profile.release]
   lto = true
   codegen-units = 1
   ```

6. Add the dependencies, letting cargo resolve the versions:

   ```
   cargo add wasm-bindgen
   cargo add <kernel> --no-default-features [--features <features>]
   ```

7. Write `package.json`, then run `npm install -D @playwright/test`. Commit
   `package-lock.json`: the gate installs with `npm ci`.

   ```json
   {
     "name": "<page-name>-tests",
     "private": true,
     "engines": {
       "node": ">=<resolved-node-major>"
     }
   }
   ```

## Toolchain

`.tool-versions` gets exactly **two** lines (versions resolved at scaffold
time, never hardcoded here):

```
rust <resolved-rust-version>
nodejs <resolved-node-version>
```

Everything else installs outside it:

| Tool | Role | Installed via |
|---|---|---|
| `rustfmt`, `clippy` | formatter; linter at pedantic | rustup components, named in `rust-toolchain.toml` |
| `wasm32-unknown-unknown` | the browser build's target | rustup target, named in `rust-toolchain.toml` |
| `wasm-pack` | builds the module and its JavaScript glue | `cargo install wasm-pack --locked`; CI pins its version |
| `cargo-deny` | license / bans / advisories / sources policy (`deny.toml`) | `cargo install cargo-deny` |
| `cargo-audit` | RustSec advisory scanner, used by `bin/security-scan` | `cargo install cargo-audit` |
| `@playwright/test` | the browser proof | `npm ci`, from `package-lock.json` |
| Chromium | the browser the proof drives | `npx playwright install chromium` |

Rationale notes (feed these one-line whys into
`.okf/decisions/toolchain.md` during OKF seeding, do not restate them in
`CLAUDE.md` or the README):

- **wasm-pack** — one command builds the module, writes the glue the page
  imports, and runs `wasm-opt`.
- **Playwright** — the page is the product, so the proof must run in a real
  browser. A Rust test cannot see that a page fails to load its module.
- **no bundler** — the page is static HTML and ES modules. With nothing to
  bundle, `www/` is exactly what is served.
- **no threads** — a thread pool in the browser needs headers that GitHub
  Pages cannot send, so `lint` fails if `rayon` reaches the wasm build.
- **clippy pedantic** — catches API-design and idiom issues `clippy::all`
  misses, at the cost of a few justified `#[allow(clippy::...)]` lines.
- **cargo-deny** and **cargo-audit** — supply-chain policy, and the RustSec
  client. Their data paths and update cadences differ, so both run.

## Config files

### Shared with `rust.md`

Write `.rustfmt.toml` in the repo root verbatim:

```toml
# rustfmt config. Only max_width is active; uncomment others to customize.
# Run `rustfmt --print-config=default <any-file.rs>` to see all current
# defaults.

# Maximum width of each line.
# Default: 100
max_width = 100

# Reorder import statements alphabetically.
# Default: true
#   reorder_imports =

# Replace uses of the try! macro by the ? shorthand.
# Default: false
#   use_try_shorthand =
```

Write `deny.toml` in the repo root. **Replace the `[licenses] allow` list**
with what the chosen license set and the dependencies need; never leave a
stale or mismatched one:

```toml
# Configuration for cargo-deny
# https://embarkstudios.github.io/cargo-deny/
#
# `cargo deny check` (no args) runs advisories + bans + licenses + sources.

[advisories]
db-path = "~/.cargo/advisory-db"
db-urls = ["https://github.com/rustsec/advisory-db"]
yanked = "deny"
ignore = []

[licenses]
# Set this allow-list to exactly the license(s) the user chose during
# Init. Only list licenses actually needed by direct + transitive deps to
# avoid false confidence; add more as new dependencies require them.
allow = [
    "MIT",
    "Apache-2.0",
    "Apache-2.0 WITH LLVM-exception",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "0BSD",
    "CC0-1.0",
    "Unlicense",
    "Zlib",
    "Unicode-3.0",
    "Unicode-DFS-2016",
    # If the project's own license is copyleft (e.g. GPL-3.0-or-later),
    # add the exact SPDX identifier used in Cargo.toml's `license` field
    # here too (e.g. "GPL-3.0-or-later") — cargo-deny checks the crate's
    # own declared license against this allow-list, not just dependencies'.
    # Keep the permissive entries; they remain GPL-compatible for deps.
]
confidence-threshold = 0.8
exceptions = []
private = { ignore = true }

[bans]
multiple-versions = "warn"
wildcards = "warn"
highlight = "all"
allow = []
deny = []
skip = []
skip-tree = []

[sources]
unknown-registry = "warn"
unknown-git = "warn"
allow-registry = ["https://github.com/rust-lang/crates.io-index"]
allow-git = []
```

Add to `Cargo.toml`:

```toml
[lints.clippy]
all = { level = "warn", priority = -1 }
pedantic = { level = "warn", priority = -1 }
```

### This stack's own

Write `rust-toolchain.toml`. Its `channel` is one of this stack's
version-declaring locations; CI and the wasm target both come from it:

```toml
[toolchain]
channel = "<resolved-rust-version>"
components = ["clippy", "rustfmt"]
targets = ["wasm32-unknown-unknown"]
```

Write `src/lib.rs` — the version, and nothing else:

```rust
//! The shim between the page and its kernel.
//!
//! The kernel holds the rules and the numbers. This crate only hands them to
//! JavaScript, and `www/` only draws them.

use wasm_bindgen::prelude::*;

/// Facts about this build, for the page to show.
#[wasm_bindgen]
pub struct AppInfo;

#[wasm_bindgen]
impl AppInfo {
    /// The version in this crate's `Cargo.toml`.
    #[must_use]
    pub fn version() -> String {
        env!("CARGO_PKG_VERSION").to_string()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn app_info_version_is_the_crate_version() {
        assert_eq!(AppInfo::version(), env!("CARGO_PKG_VERSION"));
    }
}
```

Write `www/index.html`. `<page_name>` is the crate name with each `-` written
as `_`, which is how `wasm-pack` names its files:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><page-name></title>
</head>
<body>
  <main>
    <h1><page-name></h1>
    <p>Version <output id="version">loading</output></p>
  </main>
  <script type="module">
    import init, { AppInfo } from './pkg/<page_name>.js';

    const version = document.getElementById('version');
    try {
      await init();
      version.textContent = AppInfo.version();
    } catch (error) {
      version.textContent = 'unavailable: this page could not load its WebAssembly';
      console.error(error);
    }
  </script>
</body>
</html>
```

Write `tests/hello.spec.ts`. It compares the title as well as the version,
because Playwright reuses a server that is already on port 8080, and that
server may belong to another page repo:

```typescript
import { expect, test } from '@playwright/test';
import { readFileSync } from 'fs';
import path from 'path';

const manifest = readFileSync(path.join(__dirname, '..', 'Cargo.toml'), 'utf8');
const field = (name: string) => manifest.match(new RegExp(`^${name} = "(.+)"`, 'm'))![1];

test('the page shows its crate version, and asks no other origin for anything', async ({ page, baseURL }) => {
  const origins = new Set<string>();
  page.on('request', request => origins.add(new URL(request.url()).origin));

  await page.goto('/');

  await expect(page).toHaveTitle(field('name'));
  await expect(page.locator('#version')).toHaveText(field('version'));
  expect([...origins]).toEqual([new URL(baseURL!).origin]);
});
```

Write `playwright.config.ts`:

```typescript
import { defineConfig, devices } from '@playwright/test';
import path from 'path';

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,

  // Fail the build on CI if tests are accidentally skipped with test.only.
  forbidOnly: !!process.env.CI,

  // Retry once on CI to reduce false negatives from WASM load timing.
  retries: process.env.CI ? 1 : 0,

  // Single worker on CI; auto-detect locally.
  workers: process.env.CI ? 1 : undefined,

  reporter: process.env.CI
    ? [['github'], ['html', { open: 'never' }]]
    : [['html', { open: 'never' }]],

  use: {
    baseURL: 'http://localhost:8080',
    // Capture a trace on the first retry so failures are diagnosable.
    trace: 'on-first-retry',
  },

  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    // Uncomment to add browser coverage:
    // { name: 'firefox',  use: { ...devices['Desktop Firefox'] } },
    // { name: 'webkit',   use: { ...devices['Desktop Safari'] }  },
  ],

  webServer: {
    // Serve the pre-built www/ directory.  Run `make build` before testing.
    command: 'python3 -m http.server 8080',
    cwd: path.join(__dirname, 'www'),
    url: 'http://localhost:8080',
    // In CI always start fresh; locally reuse an existing server if running.
    reuseExistingServer: !process.env.CI,
    timeout: 10_000,
  },
});
```

Write `docs/page.md`: a title and one paragraph on what the page explains
(ask the user, or reuse the README description). The page's prose is written
here first and then shown on the page, so that it can be reused elsewhere.

**Not written yet.** The shared test fixture (`tests/lab.ts`,
`tests/parts.ts`, the embedded host page and `LAB.md`) waits for bower's
EPIC-31, and a pin for shared widgets waits for bowery's EPIC-111. Do not
invent either one here.

Add these lines to the shared `.gitignore`:

```
/target
/node_modules/
/www/pkg/
/playwright-report/
/test-results/
```

Do NOT ignore `Cargo.lock` or `package-lock.json`.

For `.editorconfig`: 4-space indent for `*.rs`; 2-space for `*.ts`, `*.js`,
`*.html`, `*.css`, `*.json`, `*.yaml` and `*.yml`; tabs for `Makefile`.

For the devcontainer, use the `mcr.microsoft.com/devcontainers/rust` image
family. Its tags do NOT encode the Rust version, so pin the toolchains beside
it, in agreement with `.tool-versions`:

```json
"features": {
  "ghcr.io/devcontainers/features/node:1": { "version": "<resolved-node-version>" }
},
"postCreateCommand": "rustup toolchain install && cargo install wasm-pack --version <resolved-wasm-pack-version> --locked && npm ci && npx playwright install --with-deps chromium"
```

(`rustup toolchain install` with no name reads `rust-toolchain.toml`. The
feature's `:1` is that feature's own major; resolve it like an action's.)

## Quality gate

Fill the baseline Makefile skeleton's phase bodies exactly as follows.
Never rename these seven targets, never change what `ayce` depends on:

```makefile
clean: ## remove build artifacts
	cargo clean
	rm -rf www/pkg playwright-report test-results

fmt: ## format all sources
	cargo fmt

build: ## build the release WebAssembly into www/pkg
	wasm-pack build --release --target web --out-dir www/pkg

test: build node_modules/.package-lock.json ## run the Rust tests, then the browser tests
	cargo test
	npx playwright test
	rm -rf playwright-report

lint: ## format check, clippy at pedantic, supply-chain policy, no threads in the browser build
	cargo fmt --check
	cargo clippy --all-targets -- -D warnings
	cargo deny check
	@tree="$$(cargo tree -e normal --target wasm32-unknown-unknown)" || exit 1; \
	if echo "$$tree" | grep -q rayon; then echo "rayon is in the browser build"; exit 1; fi

security-scan: ## secrets scan (betterleaks) + dependency vulnerability scan
	./bin/security-scan

docs: ## build docs, fail on warnings
	RUSTDOCFLAGS="-D warnings" cargo doc --no-deps
```

Notes:
- `test` has prerequisites, which no other stack's does. `make test` alone
  must not run the browser against an old `www/pkg`. Inside `ayce`, make has
  already run `build` and does not run it again.
- There is one build, the release build. The proof tests what the deploy
  ships.
- `lint` checks the format because CI runs `lint` and not `fmt`.
- `test` deletes the Playwright report when every test passed. Before
  `git init`, the secrets scan reads plain files, and the report's bundled
  code sets off a false alarm. After a failure make stops earlier, so the
  report is still there to read.

Write `bin/security-scan`'s body (baseline owns the header and the
`secrets-scan` call):

```bash
cargo audit
cargo deny check advisories
npm audit --audit-level=high
```

Extra targets — add these after `docs` in the Makefile:

```makefile
.PHONY: serve test-ui install-playwright

serve: build ## build, then serve the page at http://localhost:8080
	cd www && python3 -m http.server 8080

test-ui: build node_modules/.package-lock.json ## open the Playwright window
	npx playwright test --ui

install-playwright: ## install the browser test tools (`make test` does this when needed)
	npm ci --no-audit --no-fund
	npx playwright install chromium

# npm writes this file last, so it is older than package-lock.json exactly
# when the installed tools are out of date.
node_modules/.package-lock.json: package-lock.json
	$(MAKE) install-playwright
```

## CI

Every `@<resolved-major>` below is resolved at scaffold time — see
baseline.md, § CI workflows → Action version pins. `taiki-e/install-action`
is a version here, because the tools are named in `with:`. Resolve
`<resolved-wasm-pack-version>` too, to the version that `wasm-pack --version`
prints locally.

Generate `.github/workflows/ci.yaml`. It calls the Makefile, so CI and
`make ayce` cannot disagree:

```yaml
name: CI

on:
  push:
  pull_request:
  schedule:
    - cron: "40 1 1 * *"   # monthly — toolchain freshness check

permissions:
  contents: read

jobs:
  gate:
    name: Lint, test, docs
    runs-on: ubuntu-latest
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@<resolved-major>
      - name: Install Rust   # version, components and target: rust-toolchain.toml
        run: rustup toolchain install
      - uses: taiki-e/install-action@<resolved-major>
        with:
          tool: wasm-pack@<resolved-wasm-pack-version>,cargo-deny
      - uses: actions/setup-node@<resolved-major>
        with:
          node-version-file: .tool-versions
          cache: npm
      - run: npm ci
      - run: npx playwright install --with-deps chromium
      - run: make lint
      - run: make test
      - run: make docs
      - uses: actions/upload-artifact@<resolved-major>
        if: failure()
        with:
          name: playwright-report
          path: playwright-report/
          if-no-files-found: ignore
          retention-days: 14
```

Generate `.github/workflows/pages.yaml`. The upload comes after `make test`
in the same job, so the files that deploy are the files that passed:

```yaml
name: Pages

# The repository's Settings -> Pages -> Source must be "GitHub Actions".
on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

# One deploy at a time; a newer push waits rather than cancelling a deploy.
concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build:
    name: Build and prove the page
    runs-on: ubuntu-latest
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@<resolved-major>
      - name: Install Rust   # version, components and target: rust-toolchain.toml
        run: rustup toolchain install
      - uses: taiki-e/install-action@<resolved-major>
        with:
          tool: wasm-pack@<resolved-wasm-pack-version>
      - uses: actions/setup-node@<resolved-major>
        with:
          node-version-file: .tool-versions
          cache: npm
      - run: npm ci
      - run: npx playwright install --with-deps chromium
      - run: make test
      - uses: actions/upload-pages-artifact@<resolved-major>
        with:
          path: www/

  deploy:
    name: Deploy to GitHub Pages
    needs: build
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@<resolved-major>
```

At hand-off, tell the user that the first deploy needs Pages turned on, and
print — never run — this command:

```
gh api -X POST repos/<owner>/<repo>/pages -f build_type=workflow
```

Generate `.github/workflows/security.yaml` per baseline's exact shape. This
stack's toolchain setup steps, between the betterleaks install and
`./bin/security-scan`, are:

```yaml
      - run: rustup toolchain install
      - uses: actions/setup-node@<resolved-major>
        with:
          node-version-file: .tool-versions
      - uses: taiki-e/install-action@cargo-deny
      - uses: taiki-e/install-action@cargo-audit
```

## CLAUDE.md addenda

Copy this section verbatim into the target repo's `CLAUDE.md`, after the
baseline's "Definition of done" and "Knowledge bundle pointer" sections. The
`Rust:` parts are `rust.md`'s; the `Page:` part is this stack's.

---

### Rust: Testing Requirements

**Unit Tests**
- Every public function must have at least one unit test covering the
  happy path.
- Every public struct/enum must have tests that validate construction,
  methods, and trait implementations.
- Place unit tests in a `#[cfg(test)]` module at the end of the file, or
  in a `tests/` directory for integration tests.
- Name tests descriptively: `<function_or_struct_name>_<scenario>`.
- Cover edge cases, error conditions, and boundary conditions.

**Doc Tests**
- Every public function and method must include at least one doc test
  (in the `///` doc comment, triple-backtick `rust` block) demonstrating
  basic usage.
- Doc tests must compile and run successfully — they are exercised by
  `cargo test` (no separate invocation needed).
- Show the most common usage pattern; if a function can fail, show a
  success-case example.

### Rust: Documentation Requirements

- **Functions**: single-sentence summary first line; explain what/why/when
  and caveats; document parameters, return value, `# Errors` (all failure
  cases), `# Panics` (if it can panic), `# Examples` (working doc test),
  and `# Safety` (if `unsafe`, explaining why and how to use safely).
- **Structs/enums**: purpose and role; document each field's meaning and
  invariants; show construction/usage examples; explain non-obvious trait
  behavior.
- **Modules**: start each file with a module-level `//!` doc comment
  explaining its purpose, plus common-usage examples.
- **Crate root (`lib.rs`)**: comprehensive overview, module-organization
  links, a quick-start guide, and complete working examples.

### Rust: Error Handling

- Never use `unwrap()`, `expect()`, or `panic!()` in library code. Tests
  may use them.
- Prefer `Result<T, E>` over `Option<T>` when failure carries meaningful
  information; create custom error types for domain-specific errors and
  implement `std::error::Error` for them.
- Document all error cases; use `?` for error propagation in library code.

### Rust: Naming

- `snake_case` for functions, variables, and modules; `PascalCase` for
  types, structs, enums, and traits.
- Avoid single-letter names except loop indices (`i`, `j`, `k`); prefer
  full words (`cards` not `c`, `rank` not `r`).

### Rust: Trait Guidance

- Implement `Display` for user-facing types.
- Implement `Debug` for all public types.
- Implement `Default` for types with a sensible default.
- Implement `Clone`/`Copy` when semantically appropriate.
- Document non-obvious trait behavior at the impl site.

### Rust: Code Organization

- Keep functions focused and single-purpose.
- Extract complex logic into well-named helper functions.
- Group related functions and types in logical modules.
- Use visibility modifiers (`pub`, `pub(crate)`, private) appropriately.

### Rust: Other Guidelines

- Prefer `&T` over `T` when a borrow suffices; use `&mut T` only when
  mutation is needed; document borrowing/lifetime requirements for
  non-trivial signatures.
- Avoid unnecessary cloning; prefer `&[T]` over `&Vec<T>` for slice
  parameters; pre-allocate with `with_capacity()` when the size is known;
  document performance characteristics of expensive operations.
- Prefer type-safe abstractions and enums over primitives/strings for
  fixed value sets; let the type system rule out invalid states.

### Page: Rules

- **The kernel knows, the shim passes, the page draws.** No rule, payoff or
  strategy is worked out in `src/` or in JavaScript.
- **Keep the shim the same shape as other pages'.** A page that trains asks
  for a step, the regrets at an information set, the current and average
  strategy, and exploitability.
- **Pictures come from the shared widgets** once they are published. Until
  then, keep drawing code apart from page logic, so it can be replaced.
- **Tests name the parts of the page**, not CSS selectors scattered through
  the specs. Keep selectors in one place.
- **Prose lives in `docs/page.md`** and is shown on the page from there.
- **Nothing comes from another origin.** Scripts, fonts, styles and widgets
  are served from this site.
- **No threads in the browser build.** `make lint` fails if `rayon` gets in.
- **No doc tests.** Cargo does not run them for a `cdylib`-only crate, so the
  doc-test rule above does not apply here. Write a unit test instead.

---

## Update

On `/dev-playbook update`:

1. **Detect.** The repo is `rust-page`, not `rust` or `ts-lib`, when all of
   these hold: `Cargo.toml` has a `cdylib` crate type and depends on
   `wasm-bindgen`; `www/index.html` exists; `playwright.config.ts` is at the
   root.
2. **Bump.** `rustup update`, `cargo update`, `npm update`, then
   `npm install -D @playwright/test@latest` and
   `npx playwright install chromium`. A kernel's new minor version (`0.x`)
   needs `cargo add <kernel>@<version>`; ask first, since its API may change.
3. **Propagate** any version change to all of this stack's locations:
   - Rust: `rust-toolchain.toml`'s `channel`, `.tool-versions`' `rust` line,
     `Cargo.toml`'s `rust-version`
   - Node: `.tool-versions`' `nodejs` line, `package.json`'s `engines.node`
     (major only), the devcontainer's node feature
   - `wasm-pack`: `ci.yaml`, `pages.yaml`, the devcontainer's
     `postCreateCommand`
   - the kernel: `Cargo.toml`
   - Playwright: `package.json` and `package-lock.json`
4. Run `cargo deny check` after any dependency or license-set change.
5. **Drift probes** (feeds SKILL.md Flow 2's drift-check step). Compare each
   with this file's block, after filling in the names and versions. Report
   the diff; never rewrite:
   - `playwright.config.ts`
   - `ci.yaml`, `pages.yaml` and `security.yaml`
   - `Makefile`: `build` must build `--release`, and `test` must run both
     `cargo test` and the browser tests
   - `.gitignore`: the five lines above, plus baseline's own lines
6. **Same thing, other name.** Page repos older than this stack name some
   files differently. These are drift, not gaps. Report the other name, and
   do not offer to add a second file that does the same job:
   - a workflow that runs the browser tests, for `ci.yaml`
   - a workflow that deploys Pages, for `pages.yaml`: two of them would
     deploy the same site twice
   - `rustfmt.toml`, for `.rustfmt.toml`

   A workflow whose actions are pinned to a commit SHA is stricter than this
   playbook. Leave its pins alone.
7. Run `make ayce` and confirm it is green before considering the update
   done.
