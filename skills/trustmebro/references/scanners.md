# Scanners for /trustmebro

**Sandbox mode (the default) runs all of this for you:** `scripts/sandbox.sh
scan` runs these scanners with the flags below inside the pinned image built
from `assets/Dockerfile`. Read this file to understand a scanner's output or
its limits, or in host mode (see host-mode.md) to run them by hand.

To bump a scanner in the image: edit its version `ARG` (and, for the binary
tools, both `SHA256` lines from the project's release checksum file) in
`assets/Dockerfile`, then `sandbox.sh build`. The image tag is a hash of the
Dockerfile, so a change builds a new image automatically.

Run every scanner **from outside the target**, with the target path as an
argument, writing raw output to the work folder (`$W` below; the folder that
holds the report, or a temp folder for local targets). `$R` is the repo path.
Record the version of each (`<tool> --version`).

## Contents

- Safety rules for scanners
- Universal (every repo)
- Per ecosystem
- Install lines
- Tools never to run on an untrusted repo

## Safety rules for scanners

- A scanner that **reads** files or lockfiles is fine. A scanner that
  **resolves, installs, builds, or imports** the project is not: that runs the
  target's code.
- Never point a scanner at the target's own config or allowlist. A hostile
  repo can ship a `.gitleaks.toml` or `.semgrepignore` that hides its payload.
- Never enable live secret validation. It sends the secret to a third party.
- If a scanner fails, record the error in Coverage; don't retry with riskier
  flags.

## Universal (every repo)

### betterleaks (or gitleaks) — secrets, working tree and history

The flags depend on the version (`betterleaks --version`). Homebrew installs
2.x, so host mode normally uses these:

```bash
# history (only when git is safe to run in $R — see SKILL.md rule 4)
betterleaks git "$R" --no-banner --redact --no-allow-signatures \
  --output "$W/secrets-git.json"
# working tree, including untracked files
betterleaks fs "$R" --no-banner --redact --no-allow-signatures \
  --output "$W/secrets-dir.json"
```

2.x never loads a config or ignore file from the target by itself. Its report
is an object, with the leaks under `findings`. `fs` also looks inside `.git`: a
hit under `.git/objects/` repeats one from the history scan, so count it once.

The sandbox image pins betterleaks 1.x, which takes the older flags. gitleaks
takes them too (`gitleaks git` / `gitleaks dir`):

```bash
EMPTY=$(mktemp -d)     # so the target's .betterleaksignore/.gitleaksignore is not used
betterleaks git "$R" --no-banner --redact --ignore-gitleaks-allow \
  -i "$EMPTY" -f json -r "$W/secrets-git.json"
betterleaks dir "$R" --no-banner --redact --ignore-gitleaks-allow \
  -i "$EMPTY" -f json -r "$W/secrets-dir.json"
```

Never pass `--validate` or `--analyze` (2.x), or `--unsafe-auto-load-config`,
`--trust-local-git-config` or `--validation` (1.x). Exit code 1 means "leaks
found", not failure. Any other code, or no report file, means the scan failed.

Triage: test fixtures, docs examples (`AKIAIOSFODNN7EXAMPLE`), and revoked
keys are common. A secret still present at HEAD is worse than one deleted in
history, but a deleted one is still exposed to anyone who clones.

### osv-scanner — known vulns in every lockfile it recognizes

```bash
osv-scanner scan source -r "$R" --format json > "$W/osv.json"
```

Reads lockfiles and manifests only. Covers npm, PyPI, crates.io, Go, Maven,
RubyGems, Packagist, NuGet, Pub, and more. Needs network for the OSV API.

### semgrep — SAST leads

```bash
semgrep scan --metrics=off --disable-version-check \
  --config p/security-audit --config p/secrets \
  --exclude-rule-ids='' --json -o "$W/semgrep.json" "$R"
```

Do not use `--config auto` (it requires sending metrics). Ignore the
target's `.semgrepignore` by adding `--x-ignore-semgrepignore-files` when the
installed version supports it; otherwise note in Coverage that the target's
ignore file was honored and list what it excluded.

### trivy — vulns, misconfig (Dockerfile, Terraform, k8s), secrets

```bash
trivy fs --scanners vuln,misconfig,secret --format json -o "$W/trivy.json" "$R"
```

Useful when the repo has infrastructure files. Overlaps osv-scanner on vulns;
keep both if both ran and reconcile.

### zizmor — GitHub Actions workflow audit

```bash
zizmor --offline --format json "$R/.github/workflows" > "$W/zizmor.json"
```

Only if `.github/workflows/` exists. Finds template injection,
`pull_request_target` misuse, excessive permissions, unpinned actions,
credential persistence. `--offline` skips checks that need the GitHub API;
drop it only if the user is fine with API calls.

## Per ecosystem

### Node (package.json)

- `npm audit --package-lock-only --json > "$W/npm-audit.json"` — run with
  `--prefix "$R"`. Reads `package-lock.json`; does not run scripts. Needs the
  registry. Skip if there is no `package-lock.json` (osv-scanner covers
  `yarn.lock` / `pnpm-lock.yaml`).
- `guarddog npm scan "$R" --output-format json > "$W/guarddog.json"` —
  malicious-package heuristics (install scripts, exfiltration, obfuscation)
  for the repo itself as a package. Static.

### Python (pyproject.toml, setup.py, requirements*.txt)

- osv-scanner covers lockfiles and pinned requirements.
- `guarddog pypi scan "$R" --output-format json > "$W/guarddog.json"` — same
  idea as npm.
- `pip-audit`: **only** in the form
  `pip-audit --disable-pip --no-deps -r "$R/requirements.txt"` and only when
  every line is pinned (`==`). Any other form builds a venv and can execute
  `setup.py` of the target or its deps.
- `bandit -r "$R" -f json -o "$W/bandit.json"` — Python SAST, static.

### Rust (Cargo.toml)

- `cargo audit -f "$R/Cargo.lock" --json > "$W/cargo-audit.json"` — reads the
  lockfile only. If there is no `Cargo.lock`, record "no lockfile" and rely on
  manual review of `Cargo.toml`.
- Never `cargo build`, `check`, `clippy`, `test`, `metadata` with network, or
  `deny` (it resolves the graph): build scripts and proc macros run.

### Go (go.mod)

- osv-scanner covers `go.mod`/`go.sum`.
- Do not run `govulncheck` or `go build`/`vet`: package loading can invoke
  cgo and `go generate` hints; not worth it on untrusted code.

### Ruby (Gemfile)

- `bundle-audit check --gemfile-lock "$R/Gemfile.lock"` (no `--update` needed
  if the DB is fresh). Never `bundle install`.

### PHP (composer.json)

- osv-scanner covers `composer.lock`. Never `composer install` (runs
  scripts).

### Containers / IaC (Dockerfile, *.tf, k8s yaml)

- trivy `misconfig`. Read Dockerfiles for `curl | sh`, unpinned base images,
  `ADD <url>`.

## Install lines

Only offer the ones relevant to the ecosystems found. The inventory command
prints this list already filtered.

| Tool | Install |
|---|---|
| betterleaks | `brew install betterleaks` |
| gitleaks (alt) | `brew install gitleaks` |
| osv-scanner | `brew install osv-scanner` |
| semgrep | `brew install semgrep` |
| trivy | `brew install trivy` |
| zizmor | `brew install zizmor` |
| guarddog | `pipx install --python python3.12 guarddog` (needs a Python with prebuilt pygit2 + yara-python wheels; the newest Python often has none) |
| bandit | `pipx install --python python3.12 bandit` |
| cargo-audit | `cargo install cargo-audit --locked` |
| bundler-audit | `gem install bundler-audit` |

## Tools never to run on an untrusted repo

`npm install/ci`, `yarn`, `pnpm install`, `pip install`, `uv sync/run`,
`poetry install`, `pip-audit` (default mode), `cargo build/check/test/clippy`,
`cargo deny`, `go build/vet/generate/test`, `govulncheck`, `make`, `just`,
`gradle`, `mvn`, `bundle install`, `composer install`, `docker build`,
`docker compose up`, `pre-commit run`, `tox`, `nox`, the repo's own scripts,
and any editor or agent opened *inside* the folder.
