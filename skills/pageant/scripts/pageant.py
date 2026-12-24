#!/usr/bin/env python3
"""pageant.py: the two sums a /pageant needs, done the same way every time.

  pageant.py tape  <repo> <repo> [<repo> ...] [--json]
      The tale of the tape: the same countable facts for every repo, side by
      side. Read only. It never builds, installs, or runs code from a repo.

  pageant.py score --names A,B[,C ...] "Round,weight,a,b[,c ...]" [...]
      The scorecard: points per round, totals, standings, and the verdict
      band. One score per repo, in the order of --names. A score is 0-10, or
      "-" for every repo when the round was not judged.
      For two repos, --a NAME --b NAME does the same as --names.

Two to five repos.

Standard library only.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", "vendor", ".venv",
    "venv", "__pycache__", ".next", ".tox", ".idea", ".gradle", "out",
    ".mypy_cache", ".pytest_cache", "coverage", "Pods", "bin/Debug", "obj",
}
LANGS = {
    ".rs": "Rust", ".py": "Python", ".go": "Go", ".java": "Java",
    ".kt": "Kotlin", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript",
    ".c": "C", ".h": "C/C++ header", ".cc": "C++", ".cpp": "C++",
    ".hpp": "C/C++ header", ".cs": "C#", ".rb": "Ruby", ".php": "PHP",
    ".swift": "Swift", ".scala": "Scala", ".ex": "Elixir", ".exs": "Elixir",
    ".hs": "Haskell", ".ml": "OCaml", ".lua": "Lua", ".sh": "Shell",
    ".zig": "Zig", ".dart": "Dart", ".lean": "Lean", ".sql": "SQL",
}
DOC_EXTS = {".md", ".rst", ".adoc"}
TEST_PATH = re.compile(
    r"(^|/)(tests?|spec|specs|__tests__|testing|benches)(/|$)"
    r"|(^|/)test_[^/]+$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$|Tests?\.(java|kt|cs)$"
)
# Tests that live inside source files, which a search by file name misses.
INLINE_TEST = re.compile(
    r"^\s*#\[(?:tokio::|rstest::)?(?:test|rstest)\b"      # Rust
    r"|^\s*>>> "                                           # Python doctest
    r"|^\s*(?:it|test)\(\s*['\"`]",                        # JS/TS in source
    re.M,
)
TODO = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
MAX_BYTES = 1_000_000


class Tape:
    """Countable facts about one repo."""

    @staticmethod
    def git(repo, *args):
        """Run one read-only git command with hooks and fsmonitor off."""
        # A repo's own .git/config can name programs for git to start (a
        # signature checker, a pager, an ssh command, a lazy fetch). Turn each
        # of those off: the repo may be one nobody here has vetted.
        cmd = ["git", "--no-pager",
               "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
               "-c", "log.showSignature=false", "-c", "core.sshCommand=false",
               "-c", "protocol.allow=never", "-c", "core.pager=cat",
               "-C", repo, *args]
        env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0",
               "GIT_OPTIONAL_LOCKS": "0"}
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, timeout=60, env=env)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout if done.returncode == 0 else None

    @staticmethod
    def files(repo):
        """Tracked files when the repo has git, else a walk that skips build output."""
        if os.path.isdir(os.path.join(repo, ".git")):
            out = Tape.git(repo, "ls-files", "-z")
            if out is not None:
                return [p for p in out.split("\0") if p], "git ls-files"
        found = []
        for root, dirs, names in os.walk(repo, followlinks=False):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in names:
                found.append(os.path.relpath(os.path.join(root, name), repo))
        return found, "directory walk"

    @staticmethod
    def read(repo, rel):
        path = os.path.join(repo, rel)
        try:
            if os.path.islink(path) or os.path.getsize(path) > MAX_BYTES:
                return None
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError:
            return None
        if b"\0" in data[:4096]:
            return None
        return data.decode("utf-8", errors="replace")

    @staticmethod
    def first(files, pattern):
        rx = re.compile(pattern, re.I)
        hits = [f for f in files if rx.search(f)]
        return min(hits, key=len) if hits else None

    @staticmethod
    def history(repo):
        if not os.path.isdir(os.path.join(repo, ".git")):
            return {"git_history": "no"}
        dates = (Tape.git(repo, "log", "--no-show-signature", "--format=%cI") or "").split()
        if not dates:
            return {"git_history": "no"}
        year_ago = (datetime.now(timezone.utc) - timedelta(days=365)).isoformat()
        recent = sum(
            1 for d in dates
            if datetime.fromisoformat(d) >= datetime.fromisoformat(year_ago)
        )
        authors = (Tape.git(repo, "log", "--no-show-signature", "--format=%aE") or "").split()
        tags = (Tape.git(repo, "tag", "--list") or "").split()
        head = (Tape.git(repo, "rev-parse", "--short", "HEAD") or "").strip()
        return {
            "git_history": "yes",
            "head": head,
            "commits": len(dates),
            "first_commit": dates[-1][:10],
            "last_commit": dates[0][:10],
            "commits_last_12_months": recent,
            "authors": len(set(authors)),
            "tags": len(tags),
        }

    @staticmethod
    def collect(repo):
        repo = os.path.abspath(repo)
        files, listing = Tape.files(repo)
        langs, code_lines, test_lines, doc_lines, todos = {}, 0, 0, 0, 0
        test_files, source_files, inline_tests = 0, 0, 0
        biggest = ("", 0)
        for rel in files:
            ext = os.path.splitext(rel)[1].lower()
            if ext not in LANGS and ext not in DOC_EXTS:
                continue
            text = Tape.read(repo, rel)
            if text is None:
                continue
            lines = sum(1 for line in text.splitlines() if line.strip())
            if ext in DOC_EXTS:
                doc_lines += lines
                continue
            todos += len(TODO.findall(text))
            if not TEST_PATH.search(rel):
                inline_tests += len(INLINE_TEST.findall(text))
            if TEST_PATH.search(rel):
                test_files += 1
                test_lines += lines
                continue
            source_files += 1
            code_lines += lines
            langs[LANGS[ext]] = langs.get(LANGS[ext], 0) + lines
            if lines > biggest[1]:
                biggest = (rel, lines)
        readme = Tape.first(files, r"^readme(\.[a-z]+)?$")
        readme_text = Tape.read(repo, readme) if readme else None
        top = sorted(langs.items(), key=lambda kv: -kv[1])[:3]
        facts = {
            "name": os.path.basename(repo.rstrip("/")),
            "path": repo,
            "file_listing": listing,
            "files": len(files),
            "languages": ", ".join(f"{k} {v}" for k, v in top) or "none found",
            "source_files": source_files,
            "source_lines": code_lines,
            "separate_test_files": test_files,
            "separate_test_lines": test_lines,
            "tests_inside_source_files": inline_tests,
            "prose_doc_lines": doc_lines,
            "readme": readme or "none",
            "readme_lines": len(readme_text.splitlines()) if readme_text else 0,
            "biggest_source_file": f"{biggest[0]} ({biggest[1]})" if biggest[0] else "none",
            "todo_markers": todos,
            "license": Tape.first(files, r"^(licen[sc]e|copying)[^/]*$") or "none",
            "changelog": Tape.first(files, r"^(changelog|changes|history)[^/]*$") or "none",
            "contributing": Tape.first(files, r"^(\.github/|docs/)?contributing[^/]*$") or "none",
            "ci": Tape.first(
                files,
                r"^\.github/workflows/[^/]+\.ya?ml$|^\.gitlab-ci\.yml$|^\.circleci/|"
                r"^azure-pipelines\.yml$|^Jenkinsfile$|^\.buildkite/",
            ) or "none",
            "task_runner": Tape.first(
                files, r"^(makefile|gnumakefile|justfile|taskfile\.ya?ml|makefile\.toml)$"
            ) or "none",
            "manifests": ", ".join(sorted(
                f for f in files
                if re.fullmatch(
                    r"Cargo\.toml|package\.json|pyproject\.toml|go\.mod|pom\.xml|"
                    r"build\.gradle(\.kts)?|setup\.py|Gemfile|composer\.json|"
                    r"CMakeLists\.txt|mix\.exs|lakefile\.(lean|toml)",
                    f,
                )
            )) or "none at the root",
            "lockfile": Tape.first(
                files,
                r"^(Cargo\.lock|package-lock\.json|yarn\.lock|pnpm-lock\.yaml|uv\.lock|"
                r"poetry\.lock|go\.sum|Gemfile\.lock|composer\.lock)$",
            ) or "none",
        }
        facts.update(Tape.history(repo))
        return facts

    @staticmethod
    def render(repos):
        skip = ("path", "name")
        keys = []
        for facts in repos:
            keys += [k for k in facts if k not in keys and k not in skip]
        rows = [
            "| Fact | " + " | ".join(f["name"] for f in repos) + " |",
            "|---" * (len(repos) + 1) + "|",
        ]
        for key in keys:
            label = key.replace("_", " ")
            cells = " | ".join(str(f.get(key, "n/a")) for f in repos)
            rows.append(f"| {label} | {cells} |")
        notes = [
            "",
            "Line counts are non-blank lines. Separate test files are found by "
            "path name. Tests inside source files are counted by marker (Rust "
            "`#[test]`, Python doctest prompts, JS `it(`/`test(`): a rough count, "
            "so read before you rely on it. The folder name of a downloaded "
            "snapshot is not the repo's name: use the real name in the report.",
        ]
        if len({f.get("git_history") for f in repos}) > 1:
            notes.append(
                "Not every repo has git history here. Get the missing history "
                "from the host, or do not judge history for any repo."
            )
        return "\n".join(rows + notes)


class Scorecard:
    """Points from weights and 0-10 scores. The arithmetic is not yours to do."""

    EXTRA_SCORE = re.compile(r",\s*(-|\d+(\.\d+)?)$")

    @staticmethod
    def parse(row, count):
        parts = [p.strip() for p in row.rsplit(",", count + 1)]
        if len(parts) != count + 2:
            raise ValueError(f'expected "Round,weight" and then {count} scores, got: {row}')
        name, scores = parts[0], parts[2:]
        if Scorecard.EXTRA_SCORE.search(name):
            raise ValueError(f"more than {count} scores in: {row}")
        try:
            weight = float(parts[1])
        except ValueError:
            raise ValueError(f'expected "Round,weight" and then {count} scores, got: {row}')
        blank = [s == "-" for s in scores]
        if any(blank) and not all(blank):
            raise ValueError(f'"{name}": judge a round for every repo or for none')
        if all(blank):
            return name, weight, None
        try:
            scores = [float(s) for s in scores]
        except ValueError:
            raise ValueError(f'"{name}": a score is a number from 0 to 10, or "-"')
        if not all(0 <= s <= 10 for s in scores):
            raise ValueError(f'"{name}": scores go from 0 to 10')
        return name, weight, scores

    @staticmethod
    def row(cells):
        return "| " + " | ".join(cells) + " |"

    @staticmethod
    def render(names, rows):
        count = len(names)
        judged = [r for r in rows if r[2] is not None]
        if not judged:
            raise ValueError("no round was judged")
        declared = sum(r[1] for r in rows)
        live = sum(r[1] for r in judged)
        out = [
            Scorecard.row(["Round", "Weight", *names, *(f"{n} pts" for n in names), "Sash"]),
            "|---" * (2 * count + 3) + "|",
        ]
        totals = [0.0] * count
        sashes = [0] * count
        for name, weight, scores in rows:
            if scores is None:
                out.append(Scorecard.row([name, f"{weight:g}", *["-"] * (2 * count), "not judged"]))
                continue
            scaled = weight * 100 / live
            points = [scaled * s / 10 for s in scores]
            totals = [t + p for t, p in zip(totals, points)]
            best = [i for i, s in enumerate(scores) if s == max(scores)]
            if len(best) == 1:
                sash = names[best[0]]
                sashes[best[0]] += 1
            elif len(best) == count:
                sash = "tie"
            else:
                sash = "tie: " + ", ".join(names[i] for i in best)
            out.append(Scorecard.row([
                name, f"{scaled:.1f}", *(f"{s:g}" for s in scores),
                *(f"{p:.1f}" for p in points), sash,
            ]))
        out.append(Scorecard.row([
            "**Total**", "**100**", *[""] * count, *(f"**{t:.1f}**" for t in totals),
            " to ".join(str(s) for s in sashes) if count == 2
            else ", ".join(f"{n} {s}" for n, s in zip(names, sashes)),
        ]))
        # Highest total first. Equal totals keep the order they were given in.
        order = sorted(range(count), key=lambda i: -totals[i])
        if count == 2 and totals[0] == totals[1]:
            order = [1, 0]
        first, second = order[0], order[1]
        lead = totals[first] - totals[second]
        versus = "" if count == 2 else f" {names[second]}"
        if lead < 5 and count == 2:
            band = f"SPLIT DECISION: {lead:.1f} points apart. Too close to crown on points."
        elif lead < 5:
            band = (
                f"SPLIT DECISION: {names[first]} and {names[second]} are {lead:.1f} "
                "points apart at the top. Too close to crown on points."
            )
        elif lead < 15:
            band = f"ON POINTS: {names[first]} leads{versus} by {lead:.1f}."
        else:
            band = f"CLEAR WIN: {names[first]} leads{versus} by {lead:.1f}."
        out += ["", band]
        if count > 2:
            out += ["", "Standings:", ""]
            for place, i in enumerate(order):
                line = f"{place + 1}. {names[i]} {totals[i]:.1f}"
                if place:
                    above = order[place - 1]
                    gap = totals[above] - totals[i]
                    line += f", {gap:.1f} behind {names[above]}"
                    if gap < 5:
                        line += " (too close to separate)"
                out.append(line)
        if abs(declared - 100) > 0.01 or abs(live - declared) > 0.01:
            out += ["", f"Weights were scaled to 100 (declared {declared:g}, judged {live:g})."]
        return "\n".join(out)


class Cli:
    MIN_REPOS, MAX_REPOS = 2, 5

    @staticmethod
    def check_count(count):
        if not Cli.MIN_REPOS <= count <= Cli.MAX_REPOS:
            sys.exit(
                f"a pageant takes {Cli.MIN_REPOS} to {Cli.MAX_REPOS} repos, got {count}"
            )

    @staticmethod
    def names(args):
        if args.names and (args.a or args.b):
            sys.exit("scorecard: give --names, or --a and --b, not both")
        if args.names:
            names = [n.strip() for n in args.names.split(",")]
        elif args.a and args.b:
            names = [args.a, args.b]
        else:
            sys.exit("scorecard: give --names A,B,C (or --a A --b B for two repos)")
        if not all(names) or len(set(names)) != len(names):
            sys.exit("scorecard: each repo needs its own name")
        Cli.check_count(len(names))
        return names

    @staticmethod
    def main(argv):
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        sub = parser.add_subparsers(dest="cmd", required=True)
        tape = sub.add_parser("tape")
        tape.add_argument("repos", nargs="+")
        tape.add_argument("--json", action="store_true")
        score = sub.add_parser("score")
        score.add_argument("--names", help="repo names, comma separated, in score order")
        score.add_argument("--a", help="first repo name (two repos only)")
        score.add_argument("--b", help="second repo name (two repos only)")
        score.add_argument("rows", nargs="+")
        args = parser.parse_args(argv)
        if args.cmd == "tape":
            Cli.check_count(len(args.repos))
            for repo in args.repos:
                if not os.path.isdir(repo):
                    sys.exit(f"not a directory: {repo}")
            facts = [Tape.collect(repo) for repo in args.repos]
            print(json.dumps({"repos": facts}, indent=2) if args.json else Tape.render(facts))
            return
        names = Cli.names(args)
        try:
            rows = [Scorecard.parse(r, len(names)) for r in args.rows]
            print(Scorecard.render(names, rows))
        except ValueError as err:
            sys.exit(f"scorecard: {err}")


if __name__ == "__main__":
    Cli.main(sys.argv[1:])
