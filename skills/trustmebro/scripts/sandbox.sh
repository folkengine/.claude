#!/usr/bin/env bash
# sandbox.sh — run /trustmebro's fetch and scan steps in a throwaway container.
#
#   sandbox.sh check                      engine + image status (exit 3: no engine, 4: engine not running)
#   sandbox.sh build                      build the scanner image if missing (first time: a few minutes)
#   sandbox.sh clone <url> <workdir> [--depth N]
#                                         git clone inside the container -> <workdir>/repo
#   sandbox.sh scan <repo> <outdir> [--offline]
#                                         run every scanner; raw output + scanners.tsv in <outdir>
#   sandbox.sh git <repo> <git args...>   read-only git (log, show, rev-parse) inside the container
#
# Isolation: repo mounted read-only; no home folder, keys or host env; all
# capabilities dropped; no-new-privileges; memory/pid/cpu limits; --network
# none for everything except `clone` and the vulnerability-lookup phase of
# `scan` (osv-scanner, trivy), which needs advisory databases.
# Works with Docker or Podman. Bash 3.2 compatible (macOS).
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ASSETS="$SKILL_DIR/assets"
SCRIPTS="$SKILL_DIR/scripts"
CACHE_VOL="trustmebro-cache"

die() { echo "sandbox: $*" >&2; exit "${2:-1}"; }

engine() {
  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then echo docker; return; fi
  if command -v podman >/dev/null 2>&1 && podman info >/dev/null 2>&1; then echo podman; return; fi
  if command -v docker >/dev/null 2>&1 || command -v podman >/dev/null 2>&1; then
    die "a container engine is installed but not running (start Docker Desktop: 'open -a Docker', or 'podman machine start')" 4
  fi
  die "no container engine found (install Docker Desktop or Podman)" 3
}

image_tag() {
  echo "trustmebro-scanner:$(cat "$ASSETS/Dockerfile" "$ASSETS/gitconfig" | shasum -a 256 | cut -c1-12)"
}

abspath() { (cd "$1" && pwd -P); }

# Hardened `run` flags shared by every container.
base_run() {
  local eng="$1"
  RUN=(run --rm --init --read-only
       --tmpfs /tmp:rw,nosuid,nodev,size=1g
       --cap-drop ALL --security-opt no-new-privileges
       --pids-limit 512 --memory 4g --cpus 2
       --user "$(id -u):$(id -g)"
       -e HOME=/tmp -e GIT_LFS_SKIP_SMUDGE=1)
  if [ "$eng" = podman ]; then RUN+=(--userns=keep-id); fi
}

cmd_check() {
  local eng tag
  eng="$(engine)"
  tag="$(image_tag)"
  echo "engine=$eng version=$($eng version --format '{{.Server.Version}}' 2>/dev/null || $eng --version)"
  if $eng image inspect "$tag" >/dev/null 2>&1; then echo "image=$tag present"; else echo "image=$tag missing (run: sandbox.sh build)"; fi
}

cmd_build() {
  local eng tag
  eng="$(engine)"
  tag="$(image_tag)"
  if $eng image inspect "$tag" >/dev/null 2>&1; then echo "image=$tag present"; return; fi
  echo "building $tag (first build takes a few minutes)..." >&2
  $eng build -t "$tag" "$ASSETS" >&2
  echo "image=$tag built"
}

ensure_image() {
  local eng="$1" tag
  tag="$(image_tag)"
  $eng image inspect "$tag" >/dev/null 2>&1 || cmd_build >/dev/null
  echo "$tag"
}

cmd_clone() {
  [ $# -ge 2 ] || die "usage: sandbox.sh clone <url> <workdir> [--depth N]"
  local url="$1" work="$2" depth=()
  shift 2
  if [ "${1:-}" = "--depth" ]; then depth=(--depth "$2"); fi
  # ssh URLs need keys the container must not have; map known hosts to https.
  case "$url" in
    git@github.com:*|git@gitlab.com:*|git@bitbucket.org:*)
      url="https://${url#git@}"; url="${url/:/\/}" ;;
  esac
  case "$url" in
    https://*) ;;
    *) die "refusing URL scheme (only https://, or git@github/gitlab/bitbucket): $url" ;;
  esac
  mkdir -p "$work"
  work="$(abspath "$work")"
  [ ! -e "$work/repo" ] || die "$work/repo already exists; use a fresh work folder"
  local eng tag
  eng="$(engine)"; tag="$(ensure_image "$eng")"
  base_run "$eng"
  echo "+ git clone --no-recurse-submodules ${depth[*]:-} $url (inside $eng, hooks off, ext/file protocols blocked)" >&2
  $eng "${RUN[@]}" -v "$work:/work:rw" "$tag" \
    git -c core.hooksPath=/dev/null -c core.fsmonitor=false \
        -c protocol.ext.allow=never -c protocol.file.allow=never \
        clone --no-recurse-submodules ${depth[@]+"${depth[@]}"} "$url" /work/repo
  echo "repo=$work/repo"
}

cmd_git() {
  [ $# -ge 2 ] || die "usage: sandbox.sh git <repo> <git args...>"
  local repo
  repo="$(abspath "$1")"; shift
  local eng tag
  eng="$(engine)"; tag="$(ensure_image "$eng")"
  base_run "$eng"
  $eng "${RUN[@]}" --network none -v "$repo:/repo:ro" "$tag" \
    git -C /repo -c core.fsmonitor=false -c core.hooksPath=/dev/null -c core.pager=cat \
        -c diff.external= --no-pager "$@"
}

# The scan script that runs inside the offline container.
read -r -d '' OFFLINE_SCRIPT <<'EOS' || true
set -u
TSV=/out/scanners.tsv
log() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$TSV"; }
printf 'tool\tstatus\tversion\texit\tnote\n' > "$TSV"
# Writable throwaway copy, minus files a hostile repo could use to blind scanners.
cp -a /repo /scratch/r
find /scratch/r -path /scratch/r/.git -prune -o -type f \( -name .semgrepignore -o -name .gitleaks.toml \
  -o -name .betterleaks.toml -o -name .gitleaksignore -o -name .betterleaksignore -o -name .trivyignore \
  -o -name osv-scanner.toml -o -name .bandit -o -name zizmor.yml -o -name .zizmor.yml \) -print -delete \
  > /out/stripped-ignore-files.txt 2>/dev/null
R=/scratch/r

python3 -I /skill/tripwire.py inventory /repo --json > /out/inventory.json 2>/out/inventory.err; e=$?
python3 -I /skill/tripwire.py scan /repo --json > /out/tripwire.json 2>/out/tripwire.err; e2=$?
python3 -I /skill/tripwire.py scan /repo > /out/tripwire.md 2>>/out/tripwire.err
log tripwire.py ran bundled "$e/$e2" "inventory.json, tripwire.json, tripwire.md"

EMPTY=$(mktemp -d)
BLV=$(betterleaks version 2>/dev/null | head -1)
if [ -d "$R/.git" ]; then
  betterleaks git "$R" --no-banner --redact --ignore-gitleaks-allow -i "$EMPTY" -f json -r /out/secrets-git.json >/out/secrets-git.log 2>&1; e=$?
  log "betterleaks (history)" ran "$BLV" "$e" "exit 1 = leaks found"
else
  log "betterleaks (history)" skipped "$BLV" - "not a git repo"
fi
betterleaks dir "$R" --no-banner --redact --ignore-gitleaks-allow -i "$EMPTY" -f json -r /out/secrets-dir.json >/out/secrets-dir.log 2>&1; e=$?
log "betterleaks (tree)" ran "$BLV" "$e" "exit 1 = leaks found"

SGV=$(semgrep --version 2>/dev/null)
semgrep scan --metrics=off --disable-version-check --config /opt/rules/security-audit.yml \
  --config /opt/rules/secrets.yml --json -o /out/semgrep.json "$R" >/out/semgrep.log 2>&1; e=$?
log semgrep ran "$SGV" "$e" "baked rules p/security-audit + p/secrets, offline"

if find "$R" -name '*.py' -not -path '*/.git/*' | head -1 | grep -q .; then
  bandit -r "$R" -f json -o /out/bandit.json -q >/out/bandit.log 2>&1; e=$?
  log bandit ran "$(bandit --version 2>/dev/null | head -1)" "$e" "exit 1 = issues found"
else
  log bandit skipped "$(bandit --version 2>/dev/null | head -1)" - "no Python files"
fi

if [ -d "$R/.github/workflows" ]; then
  zizmor --offline --format json "$R/.github/workflows" > /out/zizmor.json 2>/out/zizmor.log; e=$?
  log zizmor ran "$(zizmor --version 2>/dev/null)" "$e" "offline; nonzero = findings"
else
  log zizmor skipped "$(zizmor --version 2>/dev/null)" - "no .github/workflows"
fi

GDV=$(guarddog --version 2>/dev/null | head -1)
ran_gd=0
if [ -f "$R/package.json" ]; then
  guarddog npm scan "$R" --output-format json > /out/guarddog-npm.json 2>/out/guarddog-npm.log; e=$?
  log "guarddog (npm)" ran "$GDV" "$e" "local package heuristics"; ran_gd=1
fi
if [ -f "$R/setup.py" ] || [ -f "$R/pyproject.toml" ]; then
  guarddog pypi scan "$R" --output-format json > /out/guarddog-pypi.json 2>/out/guarddog-pypi.log; e=$?
  log "guarddog (pypi)" ran "$GDV" "$e" "local package heuristics"; ran_gd=1
fi
[ "$ran_gd" = 1 ] || log guarddog skipped "$GDV" - "no npm or Python package manifest"
exit 0
EOS

read -r -d '' ONLINE_SCRIPT <<'EOS' || true
set -u
TSV=/out/scanners.tsv
log() { printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$TSV"; }
cp -a /repo /scratch/r
find /scratch/r -path /scratch/r/.git -prune -o -type f \( -name osv-scanner.toml -o -name .trivyignore \) -print -delete >/dev/null 2>&1
R=/scratch/r
printf '' > /tmp/empty.toml
osv-scanner scan source -r --config /tmp/empty.toml --format json "$R" > /out/osv.json 2>/out/osv.log; e=$?
log osv-scanner ran "$(osv-scanner --version 2>/dev/null | head -1)" "$e" "exit 1 = vulns found; 128 = no lockfiles"
trivy fs --cache-dir /cache/trivy --quiet --scanners vuln,misconfig,secret --format json -o /out/trivy.json "$R" >/out/trivy.log 2>&1; e=$?
log trivy ran "$(trivy --version 2>/dev/null | head -1)" "$e" "vuln DB fetched into the trustmebro-cache volume"
exit 0
EOS

cmd_scan() {
  [ $# -ge 2 ] || die "usage: sandbox.sh scan <repo> <outdir> [--offline]"
  local repo out offline=0
  repo="$(abspath "$1")"; mkdir -p "$2"; out="$(abspath "$2")"
  [ "${3:-}" = "--offline" ] && offline=1
  local eng tag
  eng="$(engine)"; tag="$(ensure_image "$eng")"
  base_run "$eng"
  echo "+ offline phase (--network none): tripwire, betterleaks, semgrep, bandit, zizmor, guarddog" >&2
  $eng "${RUN[@]}" --network none --mount type=volume,dst=/scratch \
    -v "$repo:/repo:ro" -v "$SCRIPTS:/skill:ro" -v "$out:/out:rw" \
    "$tag" bash -c "$OFFLINE_SCRIPT"
  if [ "$offline" = 1 ]; then
    printf 'osv-scanner\tskipped\t-\t-\t--offline requested\ntrivy\tskipped\t-\t-\t--offline requested\n' >> "$out/scanners.tsv"
  else
    echo "+ online phase (advisory lookups only): osv-scanner, trivy" >&2
    $eng volume inspect "$CACHE_VOL" >/dev/null 2>&1 || $eng volume create "$CACHE_VOL" >/dev/null
    # fresh volumes are root-owned; open the trivy cache dir to the scan user
    $eng run --rm -v "$CACHE_VOL:/cache" --user 0 "$tag" sh -c 'mkdir -p /cache/trivy && chmod 1777 /cache /cache/trivy' >/dev/null
    $eng "${RUN[@]}" --mount type=volume,dst=/scratch -v "$CACHE_VOL:/cache:rw" \
      -v "$repo:/repo:ro" -v "$out:/out:rw" \
      "$tag" bash -c "$ONLINE_SCRIPT"
  fi
  echo "engine=$eng image=$tag" > "$out/sandbox.txt"
  echo "outdir=$out"
  column -t -s "$(printf '\t')" "$out/scanners.tsv" 2>/dev/null || cat "$out/scanners.tsv"
}

sub="${1:-}"; [ $# -gt 0 ] && shift
case "$sub" in
  check) cmd_check ;;
  build) cmd_build ;;
  clone) cmd_clone "$@" ;;
  scan)  cmd_scan "$@" ;;
  git)   cmd_git "$@" ;;
  *) sed -n '2,12p' "$0"; exit 2 ;;
esac
