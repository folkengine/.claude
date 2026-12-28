# EPIC: Playbook Page Stack — a Rust-to-wasm page with a browser proof (PAGE)

*For `folkengine/.claude`, `docs/`. Unnumbered, as that repo's EPICs are.*

*Names: pkkuhn-web and pkleduc-web were renamed `pktoy-kuhn` (`7393c5c`) and
`pktoy-leduc` (`243eb06`) on 26 December 2026, and new page repositories are
`pktoy-<game>` (pkdocs
[`theory-book-concept.md`](https://github.com/ImperialBower/pkdocs/blob/main/concepts/theory-book-concept.md)
§ 0). § Context cites the two by the names they had at the commits it read;
the work items use the new names. The stack key stays technical.*

## Summary

- **Builds:** a tenth `/dev-playbook` stack, `rust-page`: a Rust shim built
  to wasm, one static page, a Playwright proof and a Pages deploy, scaffolded
  green and kept in step by the update flow.
- **Why:** each algorithm page is to be its own repo. The two that exist
  were built by hand and have already drifted apart, and neither is a
  playbook repo.
- **Shape:** one stack file, `references/rust-page.md`, with the seven
  headings every stack uses. The wasm build goes inside `build` and the
  browser proof inside `test`, so `ayce` is untouched.
- **Proves it:** a scaffold reaches a green `make ayce` with one browser
  test; `/dev-playbook update` on pktoy-leduc and pktoy-kuhn lists their
  gaps and their drift without rewriting a file.
- **Status:** Phases 1, 2, 3, 5 and 6 built, 27 December 2026. Phase 4 waits
  for bower EPIC-31. Phase 7 is partly proven (§ As built).

---

## Context

**The kata.** The **Things** are a *page* (static HTML that loads a wasm
module), its *shim* (a `cdylib` crate over a kernel), its *proof* (browser
tests that reach the page through a fixture) and its *pins* (toolchain,
tools, kernel, widgets). The **Business Requirement** is that every page
repo answers the same commands and is proven the same way, so that a
difference between two of them is either a decision or drift. The
**Business Logic** is one stack file, read by the scaffold flow to write a
repo and by the update flow to compare one.

**Where the playbook stands** (`folkengine/.claude` at `859ddb3`; paths are
under `skills/dev-playbook/`):

- Nine stacks (`SKILL.md:21-33`). None builds wasm, runs a browser test or
  deploys a site. The Rust stack asks "lib vs bin" (`SKILL.md:25`).
- A stack file has seven headings in a fixed order, and its quality gate
  uses seven phase names and no others (`references/baseline.md:9-14`).
- `ayce`'s prerequisite list never changes; a stack may add targets after
  `docs` (`references/baseline.md:215-222`).
- A scaffold holds no application code beyond hello-world, and its gate is
  green before the first commit (`SKILL.md:10`).
- The update flow detects the stack from manifests (`SKILL.md:74`), reports
  drift in generated files without rewriting them (`SKILL.md:94`), and
  offers each missing playbook item one by one (`SKILL.md:100`). Item 22 of
  the gap check is "any file the stack file's config section tells Scaffold
  to write" (`references/baseline.md:697`).

**Where the two page repos stand** (pkkuhn-web `64c4b2d`, pkleduc-web
`eea9582`). What they share:

- A `cdylib` crate on `wasm-bindgen` 0.2, edition 2024, `rust-version`
  1.100.1, pkcore 0.26.0 with default features off.
- `wasm-pack build --release --target web --out-dir www/pkg`
  (`pkkuhn-web/Makefile:14`, `pkleduc-web/Makefile:11`).
- `www/index.html`, an `AppInfo::version()` the page shows
  (`pkkuhn-web/src/lib.rs:14-20`, `pkleduc-web/src/lib.rs:30-36`), a
  byte-identical `playwright.config.ts`, MIT and Apache licences, and a
  `deploy.yml`.

Where they differ:

| | pkkuhn-web | pkleduc-web |
|---|---|---|
| Makefile targets | `build`, `serve`, `build-release`, `clean`, `install-playwright`, `test`, `test-ui` | The same, plus `help`, `lint`, `test-rust`, `check-deps` |
| Lint in CI | None | `cargo fmt --check`, clippy with warnings denied (`Makefile:17-19`, `test.yml:33`) |
| Rust tests in CI | None | `make test-rust` (`test.yml:36`) |
| Threads kept out of the browser build | Not checked | `check-deps` fails if rayon is in the wasm tree (`Makefile:24-27`) |
| What CI tests | A debug build (`playwright.yml:37`); the deploy ships a release build (`deploy.yml:44`) | The release build (`test.yml:67`) |
| npm install in CI | `npm install` (`playwright.yml:46`) | `npm ci` (`test.yml:76`) |
| `@playwright/test` | `^1.48.0` | `^1.59.1` |
| `rust-toolchain.toml`, `rustfmt.toml`, `clippy.toml`, `[lints.clippy]` | None | All four |
| Test workflow | `playwright.yml` | `test.yml` |

Neither has `ayce` or the seven phases, a `.tool-versions`, a security or
secrets scan, `deny.toml`, Dependabot, a devcontainer, `CLAUDE.md`, an OKF
bundle or `AI-BOM.md`.

**The nearest playbook repo.** bowery (`0400b2b`) is a playbook repo with a
wasm build and a browser proof. It put them in `ayce`'s prerequisites:
`ayce: clean fmt build wasm test lint security-scan docs size e2e`
(`bowery/Makefile:26`). That is the thing the contract forbids. This stack
does not copy it.

**What this EPIC does not do**

- **It does not change the nine stacks.** `rust.md` is read, not edited.
- **It does not write an algorithm.** A scaffold shows its version and
  nothing else.
- **It does not design the lab fixture.** That is bower EPIC-31; this stack
  ships what EPIC-31 defines.
- **It does not build widgets.** That is bowery EPIC-111, which is planned
  but not yet on bowery's `main` (checked 26 December 2026); this stack only
  holds the pin.
- **It does not convert the two repos.** It proves the update flow reports
  on them. Accepting each offer is the owner's call, item by item.

---

## Status

| Component | Status |
|---|---|
| Phase 0 — Decisions: key, shared Rust blocks, pins | 0a, 0b decided; 0c waits for bowery EPIC-111 |
| Phase 1 — `rust-page.md`: Init, Toolchain, Config files | **Complete** (27 December 2026) |
| Phase 2 — Quality gate | **Complete** (27 December 2026) |
| Phase 3 — CI and the Pages deploy | **Complete** (27 December 2026) |
| Phase 4 — The proof layer (EPIC-31's files) | Waits for bower EPIC-31 |
| Phase 5 — Update: detect, propagate, drift probes | **Complete** (27 December 2026) |
| Phase 6 — The rest of the skill | **Complete** (27 December 2026) |
| Phase 7 — Proof: one scaffold, two update runs | Partial: gate green on a throwaway page; both repos probed |

---

## Goals

- Make **a new algorithm page one command**: scaffolded, green, deployable.
- Make **drift visible**: the update flow says where a page repo differs
  from the stack, with the diff.
- Keep the **Makefile contract** whole: seven phases, `ayce` unchanged.
- Carry the **four habits** in the scaffold, so a page starts with them:
  one shim shape, pictures from a shared widget, tests that name parts, and
  prose in markdown beside the page.

## Scope

- The stack key is `rust-page`. Its file uses the seven headings in order.
- `build` builds the release wasm. `test` runs `cargo test`, then the
  browser tests against that same build. Nothing is tested that is not
  shipped.
- The page asks nothing of another origin: the wasm, the script and any
  widget are served from the repo's own site.
- No thread pool reaches the browser build: the gate fails if rayon is in
  the wasm dependency tree.
- Every version comes from the interview or from current stable at run
  time. The stack names its version-declaring locations; it does not count
  them.
- The Rust configuration this stack writes is `rust.md`'s, byte for byte,
  and a test holds the two together.
- A generated file belongs to the user after the first commit. The update
  flow reports; it never rewrites.

---

## Design

### What a scaffold holds

```
Cargo.toml            cdylib, kernel pin, wasm size profile
src/lib.rs            AppInfo::version(), nothing else
www/index.html        loads the module, shows the version
tests/lab.ts          the fixture and the Driver interface   (EPIC-31)
tests/parts.ts        part name → selector                   (EPIC-31)
tests/hello.spec.ts   one test: the page shows the crate's version
tests/host/embedded.html                                     (EPIC-31)
playwright.config.ts  two projects: page, embedded           (EPIC-31)
LAB.md                the page's contract                    (EPIC-31)
docs/page.md          the explanation, kept out of the HTML
package.json          @playwright/test only
.github/workflows/    ci.yaml, security.yaml, pages.yaml
```

plus every baseline file (`references/baseline.md:47`).

### The stack's questions

Page name; the kernel crate and its features (default pkcore, default
features off); whether the page trains in a worker; whether it pins shared
widgets, and at which version.

### The quality gate

| Phase | Body |
|---|---|
| `clean` | `cargo clean`; remove `www/pkg`, `test-results`, `playwright-report` |
| `fmt` | `cargo fmt` |
| `build` | `wasm-pack build --release --target web --out-dir www/pkg` |
| `test` | `cargo test`; the count guard; `npx playwright test`, both projects |
| `lint` | `cargo fmt --check`; clippy at pedantic, warnings denied; the rayon check |
| `security-scan` | `bin/security-scan`: secrets, `cargo audit`, `cargo deny`, `npm audit` |
| `docs` | `cargo doc`, warnings denied; `LAB.md` and `parts.ts` name the same parts |

Extra targets, after `docs`: `serve`, `test-ui`, `test-count`,
`install-playwright`.

### Versions this stack declares

Beyond the baseline set: `rust-toolchain.toml`, `package.json`'s
`@playwright/test`, the `wasm-pack` version CI installs, the kernel's
version in `Cargo.toml`, and the widget pin.

### CI

`ci.yaml` runs the gate. `security.yaml` is the baseline's. `pages.yaml`
deploys `www/` from `main`, and only after the browser tests pass, as
bowery's does.

### Update

- **Detect:** `Cargo.toml` with `crate-type = ["cdylib"]` and
  `wasm-bindgen`, `www/index.html`, and `playwright.config.ts`.
- **Drift probes:** `playwright.config.ts`, `tests/lab.ts`,
  `tests/host/embedded.html` and the three workflows.
- **Propagate:** the locations above; `wasm-pack` and Playwright move with
  everything else.

---

## Work Items

### Phase 0 — Decide

- [x] **0a.** The key: `rust-page`. Decided 26 December 2026: it stays
  technical, since nothing in the stack is about poker
  ([`theory-book-concept.md`](https://github.com/ImperialBower/pkdocs/blob/main/concepts/theory-book-concept.md) § 0).
- [x] **0b.** How `rust-page.md` shares `rust.md`'s blocks: copied with a
  test that holds them equal, or one stack file with a second shape. The
  rule "never read more than one stack file per run" (`SKILL.md:18-19`)
  argues for the copy. Decided 27 December 2026: the copy, held equal by
  `test_rust_page_stack.py`.
- [ ] **0c.** Where the widget pin lives: vendored files with digests, as a
  bower book vendors bowery, or a version in a script tag. Depends on what
  bowery EPIC-111 ships, and that is not published yet.

### Phase 1 — Init, Toolchain, Config files

- [x] **1a.** `## Init`: `cargo init --lib --vcs none`; the `cdylib` line;
  `npm` with `@playwright/test`.
- [x] **1b.** `## Toolchain`: `.tool-versions` lines for rust and node; the
  wasm target, `wasm-pack` and the browser installed outside it.
- [x] **1c.** `## Config files`: the Rust files from `rust.md`; the
  hello-world shim, page and spec.

### Phase 2 — Quality gate

- [x] **2a.** The seven bodies of § The quality gate.
- [x] **2b.** `bin/security-scan`'s stack body.
- [x] **2c.** The rayon check, from `pktoy-leduc/Makefile:24-27`.

### Phase 3 — CI

- [x] **3a.** `## CI`: `ci.yaml`'s jobs, actions written `@<resolved-major>`.
- [x] **3b.** `pages.yaml`, gated on the browser tests.
- [x] **3c.** Dependabot rows: `cargo` and `npm`
  (`references/baseline.md:521`).

### Phase 4 — The proof layer

- [ ] **4a.** `tests/lab.ts`, `tests/parts.ts`, the embedded host and the
  two-project config, as EPIC-31 defines them.
- [ ] **4b.** `LAB.md` and the check that it names the same parts.
- [ ] **4c.** `make test-count` and its committed number (1).

### Phase 5 — Update

- [x] **5a.** `## Update`: detection, the drift probes, the propagation set.
- [x] **5b.** Bump commands for cargo and npm.
- [x] **5c.** `## CLAUDE.md addenda`: `rust.md`'s Rust sections, then the
  page's own rules: the four habits, no other origin, no thread pool in
  the browser build.

### Phase 6 — The rest of the skill

- [x] **6a.** `SKILL.md`: the roster row and the description line.
- [x] **6b.** `README.md`'s copy of the description.
- [x] **6c.** `references/baseline.md`: Dependabot and devcontainer rows.
- [x] **6d.** `tests/test_rust_page_stack.py` (§ Test Plan).

### Phase 7 — Proof

- [ ] **7a.** Scaffold `pktoy-cycle`; `make ayce` green; the page deploys.
- [ ] **7b.** `/dev-playbook update` in pktoy-leduc: record the gap list
  and the drift report.
- [ ] **7c.** The same in pktoy-kuhn.

---

## Test Plan

- `test_headings` — `rust-page.md` has the seven headings, in order.
- `test_phases` — its quality gate names the seven phases and no others.
- `test_rust_blocks` — every Rust config block equals `rust.md`'s.
- `test_no_pinned_versions` — no exact tool or action version in the file.
- `test_ayce_untouched` — the Makefile the stack produces has the
  baseline's `ayce` line.
- The scaffold run of 7a, by hand: green gate, one passing browser test in
  each project.

## Key Files

| File | Role |
|---|---|
| `skills/dev-playbook/references/rust-page.md` | New: the stack |
| `skills/dev-playbook/SKILL.md` | Roster row, description |
| `skills/dev-playbook/references/baseline.md` | Dependabot and devcontainer rows |
| `skills/dev-playbook/tests/test_rust_page_stack.py` | New |
| `README.md` | The description's copy |

## Reuse (do NOT recreate)

- `references/rust.md` — the Rust toolchain, `deny.toml`, clippy and
  rustfmt configuration.
- `references/baseline.md:215` — the Makefile skeleton.
- `references/baseline.md:667` — the gap check; item 22 covers this
  stack's files with no new rule.
- pktoy-leduc — `check-deps` (`Makefile:24-27`), `test.yml`'s job order,
  `rust-toolchain.toml`.
- bowery — `pages.yaml`'s "deploy once the browser proof passes".
- bower EPIC-31 — the fixture, the parts table, the embedded target and
  `LAB.md`.

## Compatibility

- **Preserves** the nine stacks, the Makefile contract and both flows.
- **Adds** one stack key and one reference file.
- **Breaks** nothing. A repo scaffolded before this stack is unaffected.

## Dependencies

- **Blocks:** every new algorithm page repo.
- **Built on:** the dev-playbook skill; bower EPIC-31 for Phase 4.
- **Related:** bowery EPIC-111 (the widgets a page pins; not yet published);
  `EPIC_Playbook_Release_Targets.md` (a page repo gets `make tag` and
  `make release` from it).

## Verification

```bash
# In folkengine/.claude
python3 -m unittest discover -s skills/dev-playbook/tests

# A scaffold
/dev-playbook rust-page pktoy-cycle
cd pktoy-cycle && make ayce

# The update flow on the two existing repos, read-only until an offer is taken
cd pktoy-leduc && /dev-playbook update
cd pktoy-kuhn  && /dev-playbook update
```

Exit criteria:

1. The scaffold's `make ayce` is green and its `ayce` line is the baseline's.
2. The scaffold has one browser test, passing in both projects.
3. Both update runs name the stack as `rust-page` and list gaps and drift.
4. Neither update run changes a file before an offer is accepted.
5. The five tests of § Test Plan pass.

---

## As built

27 December 2026. Where the stack differs from the design above:

1. **`make test` depends on `build`.** Alone, it would otherwise test an old
   `www/pkg`. `ayce`'s own line is the baseline's.
2. **`make test` deletes the Playwright report when all tests pass.** Before
   `git init` the secrets scan reads plain files, and it took a string in the
   report's bundled code for a password.
3. **CI calls `make lint`, `make test` and `make docs`,** in one job.
4. **The one browser test also checks the page title, and that no other
   origin is asked for anything.** Playwright reuses a server already on port
   8080, which may be another page repo's.
5. **No question about a worker or widgets.** A page adds a worker when it
   trains (this answers open question 3). The widget pin is 0c.
6. **No `test-count`, `LAB.md` or second browser project** until Phase 4.
7. **The update flow treats another name as drift, not a gap.** Both repos
   already have a test workflow and a deploy workflow under other names. A
   second deploy workflow would publish the same site twice.

**Proof so far.** A throwaway page, written from the stack file's own blocks,
passed `make ayce` with a temporary copy of betterleaks 2.0.3. It did not hold
the baseline's prose files, the devcontainer or `.okf/`, and its workflows
have not run on GitHub. `pktoy-cycle` (7a) is not created.

**The two repos,** probed by script on exports of `main`, not by a full
`/dev-playbook update` run, so 7b and 7c stay open:

| | pktoy-kuhn `9f0e928` | pktoy-leduc `61645a0` |
|---|---|---|
| Detected as `rust-page` | Yes | Yes |
| `playwright.config.ts` | No drift | No drift |
| `make build` | Debug build | Debug build |
| `make test` | Rust and browser | Browser only |
| Missing phases | `fmt`, `lint`, `security-scan`, `docs` | `fmt`, `security-scan`, `docs` |
| `rust-toolchain.toml` | Missing | Present |
| Other name | `playwright.yml`, `deploy.yml` | `test.yml`, `deploy.yml`, `rustfmt.toml` |

Both also lack `default: ayce`, `make betterleaks`, `make open`, both `bin/`
scripts, `security.yaml`, Dependabot, `deny.toml`, the pedantic lints,
`.tool-versions`, `.editorconfig`, the devcontainer, `CLAUDE.md`, the Copilot
file, `AI-BOM.md`, `.okf/`, `docs/page.md`, the three community files and the
two README bullets.

---

## Open questions

1. Does Phase 4 wait for EPIC-31 to be built in one of the two repos, or
   does the scaffold carry the first implementation? Leaning wait:
   [`theory-book-concept.md`](https://github.com/ImperialBower/pkdocs/blob/main/concepts/theory-book-concept.md)
   § 7 lets EPIC-31 start in `pktoy-leduc` before this stack is done, and
   "the stack then ships it".
2. Should bowery's `ayce` be brought back to the contract, with `wasm`,
   `size` and `e2e` folded into `build` and `test`?
3. Is a worker part of every scaffold, or added by a page when it trains?
4. Does a page repo get a size gate on its wasm, as bowery has
   (`bowery/Makefile:41`)?
