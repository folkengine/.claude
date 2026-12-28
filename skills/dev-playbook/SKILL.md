---
name: dev-playbook
description: Use when the user types /dev-playbook, asks to start, scaffold, bootstrap, or init a new project/repo/library in rust, rust-page (a Rust-to-WebAssembly page), python, go, java, cpp, c, php, ts-lib, or ts-next, or asks to bump/update an existing playbook repo's toolchain, dependencies, or language version, or to check an existing repo for playbook items it is missing (licenses, Makefile targets, betterleaks, CI, Dependabot, OKF, …). Replaces forking the devplaybooks GitHub org templates.
---

# Dev Playbook

Scaffold repos the devplaybooks way: opinionated supporting files layered on top
of the stack's native init — quality gates, CI, security scanning, CLAUDE.md,
and an OKF knowledge bundle — no application code beyond hello-world, and a
quality gate that is green before the first commit. Also updates an existing
playbook repo's toolchain and dependencies to latest or to pinned versions,
and offers, item by item, the playbook pieces an existing repo is missing.
"Cruel to be kind in the right measure."

## How to read this skill

Always read `references/baseline.md` plus exactly ONE stack file from the
roster. Never read more than one stack file per run.

## Stack roster

| Key | Reference | Stack-specific questions |
|---|---|---|
| rust | references/rust.md | lib vs bin; edition/MSRV; miri opt-in |
| rust-page | references/rust-page.md | page name; kernel crate and its features |
| python | references/python.md | lib vs app |
| go | references/go.md | module path |
| java | references/java.md | maven vs gradle; JDK version (default 21) |
| cpp | references/cpp.md | cmake vs bazel; gtest vs catch2 (bazel→gtest only) |
| c | references/c.md | — |
| php | references/php.md | lib vs app; package name (vendor/name); namespace root |
| ts-lib | references/ts-lib.md | package scope; entry points |
| ts-next | references/ts-next.md | — (create-next-app runs its own) |

## Flow 1: Scaffold

`/dev-playbook [stack] [name] [--<tool> <version> ...]`

1. **Interview** — ask only what wasn't given, one question at a time:
   stack → project name → stack-specific questions (roster) → license(s)
   (default: all three of MIT, Apache-2.0, GPLv3) → target directory
   (default `./<name>`) → version targeting (default: current stable;
   accept pins like `--python 3.11`).
2. **Preflight** — target dir must not exist or be empty, else STOP and ask.
   Native tool must be installed, else STOP and report the install command
   (prefer `mise install`). `betterleaks` must be installed too, because
   `make ayce` runs it; else STOP and report `brew install betterleaks`. Resolve every version now (ask the toolchain,
   e.g. `rustup check`, `uv python list`; never guess from memory). Check that
   the version manager has each resolved version (baseline.md,
   § .tool-versions → Every line must be installed); a version it lacks
   breaks that tool's shim in the new repo, and `make ayce` may not notice.
3. **Native init** — run the stack's init command (stack file, section Init).
4. **Layer** — apply baseline layers (baseline.md) then stack layer
   (stack file, sections Config/Gate/CI). Order: baseline files → AI files →
   stack configs.
5. **Knowledge** — seed `.okf/` last (baseline.md, OKF section), so toolchain
   decisions exist to record.
6. **Verify** — run `make ayce`; iterate on failures until green. If still red
   after ~3 distinct fix attempts, deliver anyway and state plainly which
   target fails and why. Never claim green that isn't.
7. **Validate OKF** — run the okf validator (baseline.md, OKF section). If the
   plugin is absent, say validation was skipped.
8. **Hand off** — first check that git will see every file. Files the scaffold
   wrote must not be ignored, by the repo or by a global gitignore. In a
   throwaway copy, run `git init` and `git status --short --ignored`; only
   build output may be marked `!!`. Then print, never run:

   ```
   git init && git add -A && git commit -m "chore: scaffold <name> via dev-playbook (<stack>)"
   gh repo create <name> --public --source=. --push   # optional
   ```

## Flow 2: Update

`/dev-playbook update [--<tool> <version> ...]` inside an existing repo.

1. **Detect** stack from `.tool-versions` + manifests (Cargo.toml,
   pyproject.toml, go.mod, pom.xml/build.gradle*, CMakeLists.txt/MODULE.bazel,
   Makefile-with-cc-rules + Check-based tests/ for c, composer.json,
   package.json). Check for `rust-page` before `rust` and `ts-lib`: a
   `cdylib` crate on `wasm-bindgen`, with `www/index.html` and a root
   `playwright.config.ts`. Read the matching stack file. On a repo
   that only partially matches playbook conventions, list what was and wasn't
   recognized and touch only the recognized parts.
2. **Dirty-tree check** — `git status --porcelain`; if dirty, warn and get
   explicit go-ahead before touching files (reading git state is allowed;
   changing it is not).
3. **Resolve targets** — latest stable per tool, overridden by explicit pins.
4. **Propagate versions** to every location this stack declares — the
   baseline set is `.tool-versions`, CI matrix, devcontainer toolchain pin
   (image tag where the family encodes the language version; otherwise the
   postCreateCommand/feature pin — see baseline.md § Devcontainer), and
   manifest pins; the stack file names any it adds (Python adds
   `.python-version`). A changed `.tool-versions` line gets the installed
   check (baseline.md, § .tool-versions → Every line must be installed).
   Enumerate the set from the stack file rather than assuming a count. Bump
   GitHub Actions `uses:` versions too.
5. **Update dependencies** — run the stack file's Update-section commands.
6. **Drift check** — for each generated file the stack file defines a
   drift probe for (its Update section names them), regenerate what the
   current toolchain would produce and diff against the repo's file.
   REPORT divergence with the actual diff; never silently rewrite — after
   the first commit these files belong to the user. Offer to apply the
   fresh output only if the user asks.
7. **Gap check** — find the playbook items this repo does not have yet and
   ask about each one (baseline.md, § Playbook gap check). Run every probe
   first. Then ask one question per missing item, with AskUserQuestion: "Add"
   or "Skip". Add only the items the user picks. Never overwrite a file or
   a recipe that already exists; a different-but-present item is drift
   (step 6), not a gap. No gaps → say so in one line and go on.
8. **Verify** — `make ayce` to green, security-scan included. If an upgrade
   breaks the build, report the offender and offer to hold it back pinned so
   the rest lands.
9. **Record** — append dated `.okf/log.md` entry; update
   `.okf/decisions/toolchain.md` if a tool (not just a version) changed.
   List the gap-check items added and the items skipped.
10. **Hand off** — report what changed and why; print git commands, never run.

## Hard rules

- Never run state-changing git commands. Print them for the user.
- `make ayce` is always the default Makefile target; its meaning never varies.
- One security-scan definition (`bin/security-scan`); Makefile and CI call it.
- Every scaffold gets `bin/secrets-scan` (betterleaks) and `make betterleaks`
  (baseline.md, § Makefile contract). `bin/security-scan` calls
  `bin/secrets-scan` first, so `make ayce` and `security.yaml` run it. CI
  installs betterleaks and checks out with `fetch-depth: 0`.
- Every scaffold gets `.github/dependabot.yml` (baseline.md, § Dependabot)
  for weekly dependency-update PRs. It does not turn on Dependabot alerts;
  print the `gh api` command for that, never run it. `bin/security-scan`
  never reads Dependabot alerts.
- Every scaffold gets `make open` (baseline.md, § Makefile contract → The
  `open` target). It opens the repo's `origin` page in the browser. It stays
  out of `ayce` and out of CI.
- Every version-declaring location agrees. The set is stack-dependent — the
  baseline four plus whatever the stack file adds — so enumerate it per stack
  and never assert a fixed count.
- GitHub Actions `uses:` majors are resolved at scaffold time like any other
  version, never copied from a reference file — stack files write them as
  `@<resolved-major>` for exactly this reason. Refs that name a thing rather
  than a version (`dtolnay/rust-toolchain@stable`,
  `taiki-e/install-action@cargo-audit`) are copied verbatim and never
  resolved. See baseline.md, § CI workflows → Action version pins.
- Report failures plainly; never claim a green gate that isn't.
- Offline or registry unreachable: do what is possible, then list exactly which
  steps (version resolution, dependency fetch, advisory databases) need
  connectivity to finish.
