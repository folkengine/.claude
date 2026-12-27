#!/usr/bin/env python3
"""Mechanical checks for one /rusty eval run.

    check_run.py <outputs-dir> <repo-copy> [<pristine-fixture>]

Prints JSON: which files the run changed in the repo, and how many of the
file:line references in the report point at a real file and line.
"""

import json
import re
import subprocess
import sys
from pathlib import Path


class RunCheck:
    REF = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]*[A-Za-z][\w.-]*):(\d+)(?:[-–](\d+))?(?![\w.])")
    SKIP = ("http", "https", "localhost")

    def __init__(self, outputs, repo, pristine=None):
        self.outputs, self.repo = Path(outputs), Path(repo)
        self.pristine = Path(pristine) if pristine else None

    def changed(self):
        if (self.repo / ".git").exists():
            done = subprocess.run(["git", "-C", str(self.repo), "status", "--short", "--untracked-files=all"],
                                  capture_output=True, text=True)
            return [line[3:] for line in done.stdout.splitlines()]
        found = []
        for path in sorted(p for p in self.repo.rglob("*") if p.is_file()):
            rel = path.relative_to(self.repo)
            twin = self.pristine / rel
            if not twin.is_file() or twin.read_bytes() != path.read_bytes():
                found.append(str(rel))
        for path in sorted(p for p in self.pristine.rglob("*") if p.is_file()):
            if not (self.repo / path.relative_to(self.pristine)).is_file():
                found.append(f"deleted: {path.relative_to(self.pristine)}")
        return found

    def reports(self):
        return [p for p in sorted(self.outputs.glob("*.md")) if p.name not in ("final_message.md", "run_log.md")]

    def resolve(self, name):
        direct = self.repo / name
        if direct.is_file():
            return direct
        if name.startswith("."):
            return None
        # A report may shorten a path ("games/leduc.rs" for "src/games/leduc.rs").
        # Accept it when exactly one file in the repo ends with it.
        tail = Path(name).parts
        hits = [p for p in self.repo.rglob(tail[-1])
                if p.is_file() and ".git" not in p.parts and p.relative_to(self.repo).parts[-len(tail):] == tail]
        return hits[0] if len(hits) == 1 else None

    def references(self):
        good, bad, seen = [], [], set()
        for report in self.reports():
            for name, line, _ in self.REF.findall(report.read_text(errors="ignore")):
                key = (name, int(line))
                if key in seen or name.split("/")[0] in self.SKIP or "." not in name and "/" not in name \
                        and name not in ("Dockerfile", "Makefile", "Gemfile"):
                    continue
                seen.add(key)
                target = self.resolve(name)
                if target is None:
                    bad.append(f"{name}:{line} (no such file)")
                    continue
                length = sum(1 for _ in target.open(errors="ignore"))
                (good if 1 <= int(line) <= length else bad).append(f"{name}:{line}" + ("" if int(line) <= length else f" (file has {length} lines)"))
        return good, bad

    def run(self):
        good, bad = self.references()
        total = len(good) + len(bad)
        return {"reports": [p.name for p in self.reports()],
                "report_lines": sum(len(p.read_text(errors="ignore").splitlines()) for p in self.reports()),
                "changed_in_repo": self.changed(), "references": total, "resolved": len(good),
                "resolved_share": round(len(good) / total, 3) if total else None, "unresolved": bad[:25]}


if __name__ == "__main__":
    print(json.dumps(RunCheck(*sys.argv[1:4]).run(), indent=2))
