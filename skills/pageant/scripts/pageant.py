#!/usr/bin/env python3
"""pageant.py: the two sums a /pageant needs, done the same way every time.

  pageant.py tape  <repoA> <repoB> [--json]
      The tale of the tape: the same countable facts for both repos, side by
      side. Read only. It never builds, installs, or runs code from a repo.

  pageant.py score --a NAME --b NAME "Round,weight,a,b" ["Round,weight,a,b" ...]
      The scorecard: points per round, totals, and the verdict band.
      A score is 0-10, or "-" for both when the round was not judged.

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
    def render(a, b):
        keys = [k for k in a if k not in ("path", "name")]
        keys += [k for k in b if k not in a and k not in ("path", "name")]
        rows = [f"| Fact | {a['name']} | {b['name']} |", "|---|---|---|"]
        for key in keys:
            label = key.replace("_", " ")
            rows.append(f"| {label} | {a.get(key, 'n/a')} | {b.get(key, 'n/a')} |")
        notes = [
            "",
            "Line counts are non-blank lines. Separate test files are found by "
            "path name. Tests inside source files are counted by marker (Rust "
            "`#[test]`, Python doctest prompts, JS `it(`/`test(`): a rough count, "
            "so read before you rely on it. The folder name of a downloaded "
            "snapshot is not the repo's name: use the real name in the report.",
        ]
        if a.get("git_history") != b.get("git_history"):
            notes.append(
                "Only one repo has git history here. Get the other's history "
                "from its host, or do not judge history for either."
            )
        return "\n".join(rows + notes)


class Scorecard:
    """Points from weights and 0-10 scores. The arithmetic is not yours to do."""

    @staticmethod
    def parse(row):
        parts = [p.strip() for p in row.rsplit(",", 3)]
        if len(parts) != 4:
            raise ValueError(f'expected "Round,weight,a,b", got: {row}')
        name, weight, a, b = parts
        weight = float(weight)
        if (a == "-") != (b == "-"):
            raise ValueError(f'"{name}": judge a round for both repos or for neither')
        if a == "-":
            return name, weight, None, None
        a, b = float(a), float(b)
        if not (0 <= a <= 10 and 0 <= b <= 10):
            raise ValueError(f'"{name}": scores go from 0 to 10')
        return name, weight, a, b

    @staticmethod
    def render(name_a, name_b, rows):
        judged = [r for r in rows if r[2] is not None]
        if not judged:
            raise ValueError("no round was judged")
        declared = sum(r[1] for r in rows)
        live = sum(r[1] for r in judged)
        out = [
            f"| Round | Weight | {name_a} | {name_b} | {name_a} pts | {name_b} pts | Sash |",
            "|---|---|---|---|---|---|---|",
        ]
        total_a = total_b = 0.0
        sash_a = sash_b = 0
        for name, weight, a, b in rows:
            if a is None:
                out.append(f"| {name} | {weight:g} | - | - | - | - | not judged |")
                continue
            scaled = weight * 100 / live
            pa, pb = scaled * a / 10, scaled * b / 10
            total_a, total_b = total_a + pa, total_b + pb
            if a > b:
                sash, sash_a = name_a, sash_a + 1
            elif b > a:
                sash, sash_b = name_b, sash_b + 1
            else:
                sash = "tie"
            out.append(
                f"| {name} | {scaled:.1f} | {a:g} | {b:g} | {pa:.1f} | {pb:.1f} | {sash} |"
            )
        out.append(
            f"| **Total** | **100** | | | **{total_a:.1f}** | **{total_b:.1f}** | "
            f"{sash_a} to {sash_b} |"
        )
        lead = abs(total_a - total_b)
        leader = name_a if total_a > total_b else name_b
        if lead < 5:
            band = f"SPLIT DECISION: {lead:.1f} points apart. Too close to crown on points."
        elif lead < 15:
            band = f"ON POINTS: {leader} leads by {lead:.1f}."
        else:
            band = f"CLEAR WIN: {leader} leads by {lead:.1f}."
        out += ["", band]
        if abs(declared - 100) > 0.01 or abs(live - declared) > 0.01:
            out.append(
                f"Weights were scaled to 100 (declared {declared:g}, judged {live:g})."
            )
        return "\n".join(out)


class Cli:
    @staticmethod
    def main(argv):
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        sub = parser.add_subparsers(dest="cmd", required=True)
        tape = sub.add_parser("tape")
        tape.add_argument("repo_a")
        tape.add_argument("repo_b")
        tape.add_argument("--json", action="store_true")
        score = sub.add_parser("score")
        score.add_argument("--a", required=True)
        score.add_argument("--b", required=True)
        score.add_argument("rows", nargs="+")
        args = parser.parse_args(argv)
        if args.cmd == "tape":
            for repo in (args.repo_a, args.repo_b):
                if not os.path.isdir(repo):
                    sys.exit(f"not a directory: {repo}")
            a, b = Tape.collect(args.repo_a), Tape.collect(args.repo_b)
            print(json.dumps({"a": a, "b": b}, indent=2) if args.json else Tape.render(a, b))
            return
        try:
            print(Scorecard.render(args.a, args.b, [Scorecard.parse(r) for r in args.rows]))
        except ValueError as err:
            sys.exit(f"scorecard: {err}")


if __name__ == "__main__":
    Cli.main(sys.argv[1:])
