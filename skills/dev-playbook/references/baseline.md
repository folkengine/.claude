# Baseline — stack-agnostic playbook layer

Read this file on every `/dev-playbook` run, together with exactly one stack
file (`references/<stack>.md`). This file is instructions for you, the
executing agent — carry out each section as a step, in order, don't just
summarize it back.

Stack files supply the concrete values (tool names, versions, commands,
snippets) that plug into the skeletons below. They always use these section
headings, in this order: `## Init`, `## Toolchain`, `## Config files`,
`## Quality gate`, `## CI`, `## CLAUDE.md addenda`, `## Update`. Wherever a
stack file's Quality Gate section expands a phase, it must use exactly these
seven phase names and no others: `clean`, `fmt`, `build`, `test`, `lint`,
`security-scan`, `docs`.

**Version-consistency rule** (state this to the user verbatim whenever you
touch any version-declaring location, and re-verify the whole set every time):

> Every location that declares a runtime or tool version MUST agree. The
> baseline set is: `.tool-versions`, the CI matrix, the devcontainer
> toolchain pin (the image tag, where that image family's tag encodes the
> language version — otherwise a `postCreateCommand`/feature version pin
> instead; see § Devcontainer), and manifest pins (rust-version,
> requires-python, engines, java toolchain). **A stack may add more**, and
> the stack file names them — Python adds `.python-version`, which uv reads
> before anything else. Whenever any one of them changes, re-verify every
> location in this stack's set.

Never state this rule with a fixed count ("all four"). The set is
stack-dependent, and a count that is right for one stack silently undercounts
another — a rule that undercounts its own pins is worse than no rule, because
the location it omits is exactly the one nobody checks.

Apply layers in this order, after the stack's native init has already run:
baseline files (this document) → AI files (CLAUDE.md,
copilot-instructions.md, AI-BOM.md) → stack configs (stack file, Config files / Quality gate / CI sections) →
`.okf/` seeding (this document, § OKF seeding — always last).

Never hardcode an exact language or tool version anywhere you write from this
file. The only pins allowed are cron strings and `okf_version: "0.1"`. Every
runtime/tool version comes from the interview or from "current stable"
resolved at run time — and that **includes GitHub Actions `uses:` majors**,
which are resolved exactly like any other version (see § CI workflows, Action
version pins). Any `@v<N>` appearing in this document or in a stack file is
illustrative, never authoritative: treat every one as `@<resolved-major>`.

## § Files every scaffold gets

Write every row below into the target repo. "Substitute" means replace
`{{project}}` with the project name, `{{owner}}` with `git config user.name`
(ask the user if unset), and `{{year}}` with the current year — in every file
that contains those placeholders.

| File | Source | Action |
|---|---|---|
| `LICENSE-MIT`, `LICENSE-APACHE`, `LICENSE-GPLv3` | `assets/licenses/LICENSE-*` | Copy byte-stable, one file per license the user chose. Substitute `{{year}}`/`{{owner}}` where the license text has placeholders. |
| `CODE_OF_CONDUCT.md` | `assets/CODE_OF_CONDUCT.md` | Copy verbatim, no substitution. |
| `SECURITY.md` | `assets/SECURITY.md.tmpl` | Copy, substitute `{{project}}`. |
| `CONTRIBUTING.md` | `assets/CONTRIBUTING.md.tmpl` | Copy, substitute `{{project}}`. |
| `README.md` | generated | See § README shape below. |
| `.gitignore` | generated | Stack-appropriate ignores (stack file names the language-specific patterns) plus always `.idea/` on its own line, plus the block in § Files a global gitignore can hide. |
| `.editorconfig` | generated | Stack-appropriate indent/charset rules (stack file may add per-extension overrides); always include a `root = true` top block. |
| `.tool-versions` | generated | See § .tool-versions below. |
| `Makefile` | this file, § Makefile contract | Copy the skeleton verbatim; stack file fills phase bodies. |
| `bin/security-scan` | generated | See § bin/ scripts below; `chmod +x`. |
| `bin/secrets-scan` | this file, § bin/ scripts | Copy verbatim; `chmod +x`. Backs `make betterleaks` (§ Makefile contract → The `betterleaks` target). `bin/security-scan` calls it first, so `make ayce` and `security.yaml` run it too. |
| `.github/workflows/ci.yaml` | generated | See § CI workflows below. |
| `.github/workflows/security.yaml` | this file, § CI workflows | Copy the skeleton verbatim; stack file supplies the toolchain setup step(s). |
| `.github/dependabot.yml` | this file, § Dependabot | Generate from the skeleton; pick ecosystems from the stack table there. |
| `.devcontainer/devcontainer.json` | generated | See § Devcontainer below. |
| `CLAUDE.md` | generated | See § CLAUDE.md skeleton below. |
| `.github/copilot-instructions.md` | generated | See § CLAUDE.md skeleton below (three lines). |
| `AI-BOM.md` | `assets/AI-BOM.md.tmpl` | Copy, substitute `{{project}}`; then replace the placeholder row in "AI tools in use" with the agent + model actually performing the scaffold, resolved at run time (e.g. `Claude Code` / the current model / role `scaffolding`) — never leave the placeholder comment row in the generated file. |
| `.okf/` | generated | See § OKF seeding below — apply this step LAST, after everything above exists. |

## § Files a global gitignore can hide

A developer's own `core.excludesFile` often ignores `.tool-versions`,
`.devcontainer/` or `bin/`. `git add -A` then leaves them out and says nothing.
The gate is green on that machine, and every CI job fails. End every
`.gitignore` with this block; a repo's own rules win over the global file:

```
# The build needs these. A personal global gitignore may hide them.
!/.tool-versions
!/.devcontainer/
!/bin/
```

## § README shape

Generate `README.md` with, in this order:

1. **Badge row** — one badge per line, in this order: CI workflow badge, then
   Contributor Covenant, then one license badge per license the user chose,
   then the AI-BOM badge last (always present — every scaffold ships an
   `AI-BOM.md`). Port the markdown shape verbatim from the badge row style below (this was
   ported read-only from `rs_blank/README.md` lines 1-7 — adapt only the repo
   path, org, and license set to the new project; keep the same badge
   services and image styles):

   ```markdown
   [![Build and Test](https://github.com/<org>/<repo>/actions/workflows/ci.yaml/badge.svg)](https://github.com/<org>/<repo>/actions/workflows/ci.yaml)
   [![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.0-4baaaa.svg)](CODE_OF_CONDUCT.md)
   [![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE-MIT)
   [![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue?style=flat-square)](LICENSE-APACHE)
   [![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0.en.html)
   [![AI-BOM](https://img.shields.io/badge/AI--BOM-declared-8A2BE2?style=flat-square)](AI-BOM.md)
   ```

   The Contributor Covenant badge's version number MUST match the version
   named inside `assets/CODE_OF_CONDUCT.md` (currently 2.0) — if that asset is
   ever upgraded to a newer Contributor Covenant release, update this badge to
   match; never let the badge and the document it links to disagree.

   Include only the license badges for licenses actually chosen; drop the
   rest. A trailing `---` line after the badge row is optional but matches
   house style.
2. **One-paragraph description** — what the project is, in plain language;
   ask the user for this if not already given during the interview.
3. **"How to use"** — a short section: clone/install steps plus the one
   command to run everything: `make ayce`. Mention `make help` for the full
   target list.
4. **"What's in the box"** — a bullet list of the tooling choices (formatter,
   linter, test framework, security scanner, etc.). Each bullet states WHAT
   was chosen, and links its WHY into `.okf/decisions/toolchain.md` (e.g.
   `- **Linting:** ruff — see [toolchain decisions](.okf/decisions/toolchain.md)`)
   rather than duplicating the rationale prose in the README. Do not restate
   the reasoning here even briefly — one sentence of "what", then the link.
   Always include a **Secrets scanning:** bullet for betterleaks that names
   `make betterleaks` and `docs/betterleaks/`, and says that `make ayce`,
   `make security-scan`, and the daily `security.yaml` workflow run it too.
   Always include a **Dependency updates:** bullet that names Dependabot and
   `.github/dependabot.yml`, and says that `make security-scan` does not read
   Dependabot alerts. Mention `make open` in the
   "How to use" section as the way to open the repo's GitHub page.

## § No YAML linter

Scaffolds do **not** ship `.yamllint` or `.yamlignore`, and no stack installs
or runs yamllint. Earlier versions of this playbook wrote a `.yamllint`; it was
dropped deliberately, so do not reintroduce it.

The reason is the playbook's own arbiter rule: `make ayce` decides whether the
repo is correct. No stack's `lint` phase or CI job ever invoked yamllint, and
no `## Toolchain` section installed it, so the config was inert — it sat in
every scaffold looking like an enforced standard while enforcing nothing. It
had in fact been broken the whole time (`ignore-from-file` named a
`.yamlignore` that no step created, so yamllint aborted with
`FileNotFoundError` rather than linting), and nothing surfaced that, because
nothing ran it. A config outside the gate has no mechanism keeping it honest.

If a project later wants its workflows checked, add a real tool to the `lint`
phase so the gate enforces it — `actionlint` is the better fit for GitHub
Actions than a generic YAML linter, since it understands workflow schema,
expression syntax, and `runs-on` labels. Adding an unenforced config file back
is not the answer.

## § .tool-versions

Write `.tool-versions` in asdf syntax (mise-compatible: `mise install` reads
the same file). One line per runtime/tool the stack file names in its
`## Toolchain` section, format `<tool> <version>`. Resolve each version at
scaffold time (current stable, or the user's explicit pin) — never write a
version from memory.

### Every line must be installed

A line the developer's version manager cannot serve breaks that tool in the
repo: asdf answers `No version is set for command python3` for every call
through its shim, and does not fall back to another install. `make ayce` often does not see
this (Python's gate runs through `uv run`, which brings its own interpreter),
so the gate stays green on a repo where plain `python3` is dead. Check it
directly, each time this file is written or a line in it changes — Scaffold,
Update's version propagation, and gap-check item 7:

```
asdf plugin list | grep -qx <tool>      # no plugin → no shim → nothing breaks; skip the line
asdf where <tool> <version>             # exit 0 = installed, non-zero = not
```

(mise: `mise where <tool>@<version>`. Neither manager on the machine → skip
the check and say so; the file still serves other developers and CI.)

"Current stable" is the usual cause. The answer comes from the wider world
(`uv python list`, `asdf list all <tool>`), not from what this machine holds,
so it is often one patch ahead of the newest installed version.

For each line that fails, ask the user — one question, two options — and
never leave the line as it is:

1. **Install it:** `asdf install <tool> <version>` (mise: `mise install`).
   Say that it can take minutes; asdf builds Python from source. Run it only
   on this answer.
2. **Use the newest installed version of the same series:** take it from
   `asdf list <tool> <series>` (e.g. `asdf list python 3.14`). Recommend this
   one when the other locations in the consistency set name only the series
   (Python's `.python-version`, CI matrix, and image tag all say `3.14`):
   they still agree, and nothing has to be built.

Whichever version wins goes to every location in the consistency set, at the
precision that location uses. Run the probe again afterwards, and run the
tool itself once from the repo folder (`python3 --version`) — that is the
check that would have caught this.

When reading a list of available versions, keep only final releases of the
normal build. `asdf latest python 3.14` can answer `3.14.11t`, the
free-threaded build; filter with a pattern such as
`grep -E '^3\.14\.[0-9]+$'`.

State the version-consistency rule in `CLAUDE.md` (§ CLAUDE.md skeleton
handles the placement) and re-verify it on every `/dev-playbook update` run.
In the generated `CLAUDE.md`, do not paste the generic wording — **enumerate
the concrete locations this repo actually has**, by path, resolved from the
stack file. The generic rule teaches an agent what kind of thing to look for;
a concrete list tells it exactly which files to open. For a Python library
that list is:

> `.tool-versions`, `.python-version`, `pyproject.toml`'s `requires-python`,
> `.github/workflows/ci.yaml`'s matrix, and
> `.devcontainer/devcontainer.json`'s image tag MUST agree; whenever any one
> changes, verify all of them.

Substitute the equivalent paths for other stacks (`Cargo.toml`'s
`rust-version`, `go.mod`'s `go` directive, `package.json`'s `engines`, the
Java toolchain block, …). Count the locations for the stack you are actually
scaffolding; never copy a count from this document.

## § Makefile contract

Write `Makefile` starting from this exact skeleton. Never rename, remove, or
reorder the `PHONY` targets, never change what `default` points to, and never
change `ayce`'s prerequisite list. The stack file fills in the recipe body
under each phase target (the lines currently empty below); it may add extra
targets after `docs` but must not touch anything above. One documented
exception: for the **c** stack, Make *is* the build system, so `c.md`'s
Makefile adds variables above `.PHONY` and pattern rules between the phase
targets — the invariants that still bind it are `default: ayce`, the seven
phase names, and `ayce`'s prerequisite list.

```makefile
.PHONY: default help clean fmt build test lint security-scan docs ayce
default: ayce

help:  ## self-documenting: every target with a purpose comment is printed here
	@grep -hE '^[a-zA-Z0-9_./-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  make %-16s %s\n", $$1, $$2}'

clean: ## remove build artifacts
fmt: ## format all sources
build: ## compile/build
test: ## run all tests
lint: ## static analysis at the pedantic end
security-scan: ## secrets scan (betterleaks) + dependency vulnerability scan
	./bin/security-scan
docs: ## build docs, fail on warnings
ayce: clean fmt build test lint security-scan docs ## all-you-can-eat: full pre-push sweep
```

Rule: `ayce` is ALWAYS `default`; the seven phase names (`clean`, `fmt`,
`build`, `test`, `lint`, `security-scan`, `docs`) never vary and never get
renamed; stacks may add extra targets but never rename these.

### The `betterleaks` target

Every scaffold, every stack (c included), gets this target. Append it as the
last block of the Makefile, after the stack file's own extra targets:

```makefile
.PHONY: betterleaks
betterleaks: ## secrets scan (betterleaks); dated report under docs/betterleaks/
	./bin/secrets-scan
```

`make betterleaks` runs only the secrets scan. The secrets scan is also part
of the gate: `bin/security-scan` calls `bin/secrets-scan` first (§ bin/
scripts), so `make security-scan`, `make ayce`, and the `security.yaml`
workflow all run it. The `ayce` prerequisite list does not change.

betterleaks is installed outside `.tool-versions` (Homebrew or a release
binary). A missing betterleaks turns the gate red, on purpose. Locally, the
Scaffold preflight checks for it. In CI, `security.yaml` installs it
(§ CI workflows). What `bin/secrets-scan` does:

- betterleaks missing → prints where to get it, exits 1.
- betterleaks present → scans git history (`betterleaks git`) inside a work
  tree, or plain files (`betterleaks fs`) before `git init`, and writes
  `docs/betterleaks/<YYYY-MM-DD>-betterleaks.json`. Exits 1 when it finds
  leaks; the report is still written.

The report is always run with `--redact`, so it never holds a secret's value
and is safe to commit. A second run on the same day overwrites that day's
report. Because `make ayce` runs the scan, the first `ayce` run each day
writes a new report file. Commit it, or leave it untracked.

### The `open` target

Every scaffold, every stack (c included), gets this target. Append it after
the `betterleaks` block, as the last block of the Makefile. Copy it verbatim
from the `bower` repo's Makefile:

```makefile
.PHONY: open
open: ## open the repo's website (its origin remote on GitHub) in the default browser
	@url=$$(git remote get-url origin | sed -E 's#^git@([^:]+):#https://\1/#; s#\.git$$##'); \
	echo "opening $$url"; \
	if command -v open >/dev/null 2>&1; then open "$$url"; else xdg-open "$$url"; fi
```

It is standalone on purpose. It is **not** an `ayce` prerequisite and no CI
workflow runs it. It reads the `origin` remote, turns an SSH URL into an
`https://` URL, and opens it with `open` (macOS) or `xdg-open` (Linux). If
there is no `origin` remote yet, `git` prints an error and the target fails.
That is correct before the first `git remote add`.

## § bin/ scripts

Write `bin/security-scan` as an executable shell script. The baseline owns
the header and the `secrets-scan` call. The stack file supplies only the lines
after them:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Secrets first (betterleaks, § bin/secrets-scan). Under `set -e`, a leak or a
# missing betterleaks stops the script here, before the dependency scan.
"$(dirname "$0")/secrets-scan"

# <stack file supplies the scanner commands here, e.g.:
#    cargo audit
#    cargo deny check advisories
#  or: pip-audit / govulncheck / npm audit + osv-scanner / etc. >
```

Run `chmod +x bin/security-scan` after writing it. No check logic may live in
the Makefile or in any CI workflow — both call this one script. If a future
stack needs more than one scanner script, they all still live under `bin/`
and are all called from here, not inlined elsewhere.

Write `bin/secrets-scan` exactly as below (no stack fills anything in), then
`chmod +x bin/secrets-scan`. It is the only script behind `make betterleaks`.
`bin/security-scan` calls it as its first step, so it also gates `ayce` and
`security.yaml`. Keep it a separate file: some stack bodies end with an early
`exit 0`, and the secrets scan must run before them.

```bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v betterleaks >/dev/null 2>&1; then
  echo "secrets-scan: betterleaks is not installed." >&2
  echo "  Homebrew:  brew install betterleaks" >&2
  echo "  Releases:  https://github.com/betterleaks/betterleaks/releases" >&2
  exit 1
fi

report_dir=docs/betterleaks
report="$report_dir/$(date +%Y-%m-%d)-betterleaks.json"
mkdir -p "$report_dir"
rm -f "$report"  # a second run today must not pass off the first run's report

# Scan history when this is a git work tree; plain files before `git init`.
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  mode=git
else
  mode=fs
fi

# betterleaks 2.x: `fs` replaces 1.x's `dir`, and --output replaces its
# --report-format / --report-path.
status=0
betterleaks "$mode" . --no-banner --redact --output "$report" || status=$?
if [ -f "$report" ]; then
  echo "secrets-scan: report written to $report" >&2
else
  echo "secrets-scan: no report written (betterleaks exit $status)" >&2
fi
exit "$status"
```

Never name this script `bin/betterleaks`. Developers often put `./bin` on
`PATH` (direnv `PATH_add bin`, shell profiles), and then the script's own
`betterleaks` call runs the script again, in an endless loop.

## § CI workflows

**`.github/workflows/ci.yaml`** — generate from the stack file's `## CI`
section (jobs, matrix). Triggers:

```yaml
on:
  push:
  pull_request:
  schedule:
    - cron: "40 1 1 * *"   # monthly — toolchain freshness check
```

Every job must pin tool versions consistent with `.tool-versions` (same
version-consistency rule as above). Job bodies (checkout, toolchain setup,
build/test/lint invocation) come entirely from the stack file.

**`.github/workflows/security.yaml`** — write this exact shape, inserting only
the stack's toolchain setup step(s) where marked. The checkout's
`fetch-depth: 0` and the betterleaks install step are baseline-owned and
appear in every stack: `bin/security-scan` runs `bin/secrets-scan` first,
which scans the full git history (a shallow clone hides all but the last
commit). "Exact shape" governs the
name, triggers, cron, job structure, and step order — it does **not** freeze
the `uses:` major, which is resolved like every other version (below):

```yaml
name: Security
on:
  push:
  schedule:
    - cron: "17 4 * * *"   # daily — new advisories appear every day
jobs:
  security-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<resolved-major>
        with:
          fetch-depth: 0   # betterleaks scans the full git history
      - name: Install betterleaks
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          gh release download --repo betterleaks/betterleaks \
            --pattern '*_linux_x64.tar.gz' --output - \
            | sudo tar -xz -C /usr/local/bin betterleaks
      # <stack toolchain setup steps here>
      - run: ./bin/security-scan
```

The security workflow's cron is always daily; the ci.yaml cron is always
monthly. Do not swap these or make either configurable.

### Action version pins

Resolve the major of every version-pinned `uses:` at scaffold time, the same
way you resolve a language version — never copy a literal out of this document
or a stack file. Stack files write these as `@<resolved-major>` precisely so a
stale literal cannot be copied by accident.

```
gh api repos/<owner>/<repo>/releases/latest --jq .tag_name
```

or, without `gh`:

```
curl -s https://api.github.com/repos/<owner>/<repo>/releases/latest \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])'
```

Take the major from the returned tag (`v7.0.1` → pin `@v7`; some repos
tag without the `v` prefix — `2.37.2` → pin `@v2` all the same). Pin the major
only, never the full patch tag: majors are the moving refs GitHub maintains
for exactly this purpose, and a patch pin turns every action release into
manual maintenance.

**Not every `@ref` is a version. These are refs by name and must be copied
verbatim — resolving them breaks the action:**

| Ref | What it actually selects |
|---|---|
| `dtolnay/rust-toolchain@stable` / `@master` / `@miri` | Rust toolchain *channel*. This action is versioned by branch, not by release tag; there is no `@v1`. |
| `taiki-e/install-action@cargo-deny` / `@cargo-audit` | Which *tool* to install. The ref is a tool name, not a version. (With the tools named in `with: tool:`, as rust-page does, the ref is a version; resolve it.) |

Before resolving any `@ref`, ask whether it names a version or a thing. If it
names a thing, leave it alone.

**Offline / registry unreachable.** Fall back to the last-known-good majors
below, and say plainly in the handoff which pins were not verified. This table
is the single place in the playbook allowed to carry a stale action version —
it exists so that eight stack files do not each carry their own.

| Action | Last-known-good major | Verified |
|---|---|---|
| `actions/checkout` | `v7` | 2026-11-28 |
| `actions/setup-go` | `v7` | 2026-12-19 |
| `actions/setup-node` | `v7` | 2026-08-09 |
| `actions/setup-java` | `v5` | 2026-08-09 |
| `actions/cache` | `v6` | 2026-08-09 |
| `astral-sh/setup-uv` | `v10` | 2026-11-28 |
| `golangci/golangci-lint-action` | `v10` | 2026-12-19 |
| `gradle/actions/setup-gradle` | `v6` | 2026-08-09 |
| `shivammathur/setup-php` | `v2` | 2026-08-09 |
| `EmbarkStudios/cargo-deny-action` | `v2` | 2026-08-09 |
| `bazel-contrib/setup-bazel` | `0.19` | 2026-08-09 |
| `actions/upload-artifact` | `v7` | 2026-12-27 |
| `actions/upload-pages-artifact` | `v5` | 2026-12-27 |
| `actions/deploy-pages` | `v5` | 2026-12-27 |
| `taiki-e/install-action` | `v2` | 2026-12-27 |

Refresh this table's values and its Verified date whenever a `/dev-playbook
update` run resolves something newer.

## § Dependabot

Every scaffold gets `.github/dependabot.yml`. It turns on Dependabot
**version updates**: GitHub opens a pull request when a dependency has a newer
release. It is the playbook's "are my deps up to date" check. No stack gets a
`make outdated` target instead — Rust's `cargo-outdated` is broken on edition
2024 (see `rust.md`, § CI), and one GitHub-side mechanism works the same for
every stack.

Write this shape. Repeat the ecosystem block once per row the stack gets in
the table below; keep `github-actions` and `devcontainers` on every stack:

```yaml
version: 2
updates:
  - package-ecosystem: "<ecosystem>"
    directory: "/"
    schedule:
      interval: "weekly"
    groups:
      <ecosystem>-minor-and-patch:
        update-types: ["minor", "patch"]
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
    groups:
      github-actions:
        patterns: ["*"]
  - package-ecosystem: "devcontainers"
    directory: "/"
    schedule:
      interval: "weekly"
```

The `groups` blocks fold minor and patch bumps into one PR per ecosystem.
Major bumps still arrive one PR each, because they are the ones that break.

| Stack | Ecosystem(s) besides `github-actions` and `devcontainers` |
|---|---|
| rust | `cargo` |
| rust-page | `cargo` and `npm` |
| python | `uv` |
| go | `gomod` |
| java | `gradle` or `maven` — the build tool chosen at Init |
| php | `composer` |
| ts-lib, ts-next | `npm` |
| cpp, c | none — deps come through CMake `FetchContent`/bzlmod or the system, which Dependabot does not read |

Set `directory` to the folder that holds the manifest. For every stack above
that is the repo root (`/`); change it only if the stack file moves the
manifest.

**Version updates are not alerts.** This file does not turn on Dependabot
**alerts** (the Security tab warnings about known holes). Alerts are a repo
setting on GitHub, and no file in the repo can turn them on. At hand-off,
tell the user to turn them on after the first push, and print — never run —
this command:

```
gh api -X PUT repos/<owner>/<repo>/vulnerability-alerts
```

`bin/security-scan` does **not** read Dependabot alerts, and must not be
made to. It stays offline-capable and works before the repo has a GitHub
remote. The two checks often agree, because they use similar advisory data,
but they are separate: the scan gates `make ayce` and CI; alerts live on
GitHub.

## § Devcontainer

Write `.devcontainer/devcontainer.json` using the current Microsoft
dev-container image for the stack (the stack file names which image family,
e.g. `mcr.microsoft.com/devcontainers/rust`, `.../python`, `.../go`,
`.../java`, `.../cpp`, `.../typescript-node`). Resolve the current tag at
scaffold time; never hardcode one from memory.

Not every `devcontainers/<stack>` image tags itself by the *language*
version — check before assuming. Some families (e.g. `.../rust`) tag by the
devcontainer image's own release/OS-codename (`2.0.9-bookworm`, `bookworm`,
`latest`) with no runtime-version segment at all; others may tag by
language version directly. When the tag can't encode the runtime version,
version-consistency still applies, just via a different lever: pick a
stable/current tag for the base image, and pin the exact runtime version
some other way inside the container (a devcontainer feature's `version`
option, or a `postCreateCommand`) — the stack file says which. Never claim
an image tag agrees with `.tool-versions` when the tag scheme can't actually
express that version.

## § CLAUDE.md skeleton

Generate `CLAUDE.md` containing, in this order:

1. **Definition of done**: "`make ayce` passes. Run it before claiming any
   work complete."
2. **Knowledge bundle pointer**: "Consult `.okf/` for context; write durable
   learnings back to it (concepts need `type` frontmatter; append to
   `.okf/log.md`)."
3. **Stack-specific addenda** — copy the stack file's `## CLAUDE.md addenda`
   section verbatim (testing standards + documentation standards for that
   stack).

Generate `.github/copilot-instructions.md` as exactly three lines: it must
point to `CLAUDE.md` as the single source of standards, and it must name
`make ayce` as the gate. Do not duplicate any prose from `CLAUDE.md` here —
this file only points, it never repeats.

## § OKF seeding

Run this section LAST, after every file above already exists — toolchain
decisions must exist before you write rationale about them.

1. Locate the OKF plugin's init script — discover it at run time, never
   assume a user or version:
   ```
   OKF_INIT=$(ls -d "$HOME"/.claude/plugins/cache/scaccogatto/okf/*/skills/okf/scripts/okf_init.py 2>/dev/null | sort -V | tail -1)
   ```
   (`sort -V | tail -1` picks the newest installed plugin version if
   several are cached.)
   - If `$OKF_INIT` is non-empty, run:
     ```
     uv run "$OKF_INIT" .okf --title "<project>"
     ```
   - If it does not exist, hand-write the fallback bundle yourself:
     - `.okf/index.md` — frontmatter `okf_version: "0.1"` only, plus a
       listing of the concept files below.
     - `.okf/log.md` — one dated entry: "Repository scaffolded by
       dev-playbook (<stack>)".
     - `.okf/getting-started.md` — frontmatter `type: guide`.
2. Always write these two files, regardless of which path Step 1 took. Give
   both the full recommended frontmatter set the OKF validator checks for
   (`type`, `title`, `description`, `tags`, `timestamp` — an ISO-8601
   instant, written as `timestamp: '<resolved-utc-instant>'`; resolve the
   actual current UTC time at scaffold time, e.g. via
   `date -u +%Y-%m-%dT%H:%M:%SZ` — never hardcode or copy-paste a literal
   instant from this document or from any prior run), not just `type` —
   `--strict` validation (step 3 below) fails on any of these being absent,
   not only on missing `type`:
   - `.okf/decisions/toolchain.md` — frontmatter `type: decision`; a table of
     tool → version → one-line why, sourced from the stack file's
     `## Toolchain` section, plus a betterleaks row (version: "not pinned —
     installed outside `.tool-versions`"; why: secrets scan behind
     `make betterleaks`, also run first by `bin/security-scan`).
   - `.okf/processes/quality-gate.md` — frontmatter `type: process`;
     describes what each `ayce` phase runs, what "green" means, that
     `make security-scan` exists standalone, and that `security.yaml` runs it
     daily. Also say that Dependabot (`.github/dependabot.yml`) opens
     weekly dependency-update PRs, that alerts are a separate GitHub repo
     setting, and that `make security-scan` does not read those alerts.
     Also describe the secrets scan: `bin/security-scan` runs
     betterleaks first, so `ayce` and `security.yaml` both run it; a found
     secret or a missing betterleaks fails the gate. `make betterleaks` runs
     it alone. It writes a dated, redacted report to `docs/betterleaks/`. Also describe `make open`: it opens the repo's
     `origin` page in the browser, and it stays outside `ayce` and CI.
   Update `index.md`'s concept listing to include both new files (whichever
   path created `index.md`).
3. Validate the bundle: locate the validator the same way as step 1:
   ```
   OKF_VALIDATE=$(ls -d "$HOME"/.claude/plugins/cache/scaccogatto/okf/*/skills/validate/scripts/okf_validate.py 2>/dev/null | sort -V | tail -1)
   ```
   - If `$OKF_VALIDATE` is non-empty, run:
     ```
     uv run "$OKF_VALIDATE" .okf --strict
     ```
     (equivalently, invoke the `/okf:validate` skill).
   - If it does not exist, state plainly in your output that OKF validation
     was skipped — never claim validation passed without having run it.

## § Update-flow propagation table

On `/dev-playbook update`, a version bump must land in **every** location the
stack declares — the baseline set below, plus any the stack file adds. Use
this table to find where each lives per file type:

| Location | Where the version lives | Who writes it |
|---|---|---|
| `.tool-versions` | one `<tool> <version>` line per runtime/tool | baseline layer (this file) |
| CI matrix | `ci.yaml` job matrix / setup-action `version:` inputs | stack file, `## CI` section |
| Devcontainer toolchain pin | `.devcontainer/devcontainer.json` — `image` field tag IF that family's tags encode the language version; otherwise the `postCreateCommand`/feature `version` option (image tag itself then just tracks a stable base, not the pinned language version) | baseline layer, § Devcontainer |
| Manifest pins | `rust-version` (Cargo.toml), `requires-python` (pyproject.toml), `engines` (package.json), Java toolchain version (pom.xml/build.gradle*), go.mod `go` directive, etc. | stack file, `## Update` section |
| *(stack additions)* | e.g. Python's `.python-version` — read by uv before anything else | stack file, `## Init` / `## Update` sections |

Before declaring the update done, enumerate this stack's full set and re-check
every entry for agreement — the version-consistency rule applied
mechanically. Build that list from the stack file, not from a count carried
over from another stack.

## § Playbook gap check

On `/dev-playbook update` (SKILL.md Flow 2, step 7), probe the repo for every
item below. An item is a **gap** when its probe says "missing". Each gap gets
one question. The "Add" action is the same thing Scaffold writes for that
item, from the section named in the table — never a second definition.

| # | Item | Missing when | Add does |
|---|---|---|---|
| 1 | Licenses | no `LICENSE*` file at the root | Ask which licenses (default all three), then § Files every scaffold gets. |
| 2 | `CODE_OF_CONDUCT.md` | file absent | Copy `assets/CODE_OF_CONDUCT.md`. |
| 3 | `SECURITY.md` | file absent | Copy `assets/SECURITY.md.tmpl`, substitute. |
| 4 | `CONTRIBUTING.md` | file absent | Copy `assets/CONTRIBUTING.md.tmpl`, substitute. |
| 5 | `.editorconfig` | file absent | § Files every scaffold gets. |
| 6 | `.gitignore` lines | `.gitignore` absent, or has no `.idea/` line, or lacks the block in § Files a global gitignore can hide | Append what is missing (create `.gitignore` from the stack probe if absent). |
| 7 | `.tool-versions` | file absent | § .tool-versions, with the versions the repo already uses: the series comes from the repo's own pins (manifest floor such as `requires-python`, the stack's pin file, the CI matrix), never a newer series; a tool the repo does not pin takes the version in use on this machine. Then the installed check, so the new file does not break a shim. |
| 8 | Makefile phases | no `Makefile`, or no `default: ayce`, or any of the seven phase targets absent | No Makefile → § Makefile contract in full. Otherwise add only the absent targets; keep every existing recipe. |
| 9 | `make betterleaks` | no `betterleaks:` target | Append § Makefile contract → The `betterleaks` target. |
| 10 | `make open` | no `open:` target | Append § Makefile contract → The `open` target. |
| 11 | `bin/secrets-scan` | file absent | § bin/ scripts, verbatim; `chmod +x`. |
| 12 | Secrets scan in the gate | `bin/security-scan` absent, or does not call `secrets-scan` | Absent → § bin/ scripts plus the stack body. Present → insert the baseline `secrets-scan` call after `set -euo pipefail`. |
| 13 | `ci.yaml` | `.github/workflows/ci.yaml` absent | § CI workflows plus the stack file's `## CI`. |
| 14 | `security.yaml` | file absent, or no `fetch-depth: 0` on its checkout, or no `Install betterleaks` step | Absent → § CI workflows. Present → add only the missing lines. |
| 15 | Dependabot | `.github/dependabot.yml` absent, or its ecosystems differ from § Dependabot for this stack | Absent → § Dependabot. Ecosystems differ → show the diff, add the missing ecosystems. |
| 16 | Devcontainer | `.devcontainer/devcontainer.json` absent | § Devcontainer. |
| 17 | `CLAUDE.md` | file absent, or no version-consistency rule in it | Absent → § CLAUDE.md skeleton. Present → append only the rule, with this repo's concrete paths. |
| 18 | Copilot instructions | `.github/copilot-instructions.md` absent | § CLAUDE.md skeleton (three lines). |
| 19 | `AI-BOM.md` | file absent | § Files every scaffold gets (AI-BOM row). |
| 20 | OKF bundle | no `.okf/`, or no `decisions/toolchain.md` or `processes/quality-gate.md` in it | § OKF seeding, only the absent files; then validate. |
| 21 | README bullets | `README.md` has no **Secrets scanning:** or no **Dependency updates:** bullet | Append the missing bullets per § README shape. |
| 22 | Stack config files | any file that the stack file's config section tells Scaffold to write is absent (e.g. Rust's `deny.toml`) | Write it per the stack file. |

Rules:

- Run every probe before the first question. Then list the gaps in one
  short block, so the user sees how many questions come.
- Ask with AskUserQuestion, one question per gap, up to four questions per
  call. Each question names the item, the path, and a one-line reason. The
  options are "Add (Recommended)" and "Skip".
- Probes only check presence. A file that exists but differs from the
  playbook is drift (SKILL.md Flow 2, step 6): report it, never ask to
  replace it here.
- Write the added items in this table's order, and `.okf/` last, same as
  Scaffold.
- Adding item 9, 11, 12, or 14 makes the gate need betterleaks. If
  `command -v betterleaks` fails, say so and print `brew install
  betterleaks` before the Verify step.
- Item 14 is gated on item 12: if the user skips 12, `security.yaml` does
  not run betterleaks, so do not add the betterleaks lines; say why.
- Skipped items are not remembered. The next `update` run asks again.
