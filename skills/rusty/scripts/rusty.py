#!/usr/bin/env python3
"""Survey a repository's language versions for /rusty.

    rusty.py survey <repo>               pins, latest releases, release notes, candidate sites
    rusty.py pins <repo>                 only the version pins
    rusty.py notes <lang> <from> <to>    save the release notes for a version range
    rusty.py verify-catalog              check the catalog against the live release notes

It only reads. It never writes inside <repo>, never builds, and never runs
the repo's code. The network calls fetch public release data and send nothing
about the repo. Needs Python 3.11 or later (for tomllib).
"""

import argparse
import ast
import datetime
import html
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit(f"rusty.py needs Python 3.11 or later; this is {sys.version.split()[0]}. "
             "Run it with a newer interpreter (python3.12, `uv run --python 3.12`, ...).")

import tomllib

SKILL = Path(__file__).resolve().parent.parent
CATALOG_DIR = SKILL / "catalog"
USER_AGENT = "rusty-skill (language version survey)"
CACHE_TTL = 12 * 3600
MAX_FILE_BYTES = 1_500_000

URLS = {
    "rust-channel": "https://static.rust-lang.org/dist/channel-rust-stable.toml",
    "rust-notes": "https://raw.githubusercontent.com/rust-lang/rust/main/RELEASES.md",
    "python-cycles": "https://endoflife.date/api/python.json",
    "python-notes": "https://raw.githubusercontent.com/python/cpython/main/Doc/whatsnew/{version}.rst",
    "java-releases": "https://api.adoptium.net/v3/info/available_releases",
    "java-notes": "https://openjdk.org/projects/jdk/{version}/",
    "ruby-cycles": "https://endoflife.date/api/ruby.json",
    "ruby-releases": "https://www.ruby-lang.org/en/downloads/releases/",
}

# How often each language ships a feature release, in days, and where to cross-check.
# A feed can run a few days behind a release, so when the newest release it reports
# is about one cycle old, a newer one may already be out.
CADENCE = {
    "rust": (42, "https://blog.rust-lang.org/"),
    "python": (365, "https://www.python.org/downloads/"),
    "ruby": (365, "https://www.ruby-lang.org/en/downloads/releases/"),
}
CADENCE_SLACK = 14
RETRY_WAIT = 2  # seconds before the one retry of a failed fetch

# Folders that never hold the repo's own code, whatever git says.
ALWAYS_SKIP = {".git", "target", "node_modules", "vendor", "third_party", "site-packages",
               ".venv", "venv", "__pycache__"}
# More folders to skip when git cannot tell us what is ignored.
WALK_SKIP = ALWAYS_SKIP | {".tox", ".mypy_cache", ".ruff_cache", ".pytest_cache", ".gradle",
                           ".idea", ".eggs", "build", "dist", "out", "bazel-out", ".cargo"}

LANGS = {
    "rust": {"label": "Rust", "exts": (".rs",), "manifests": ("Cargo.toml",),
             "comment": r"^\s*(//|/\*|\*)", "supported": True},
    "python": {"label": "Python", "exts": (".py", ".pyi"),
               "manifests": ("pyproject.toml", "setup.cfg", "setup.py", "Pipfile"),
               "manifest_globs": (r"requirements[^/]*\.txt$",),
               "comment": r"^\s*#", "supported": True},
    "java": {"label": "Java", "exts": (".java",),
             "manifests": ("pom.xml", "build.gradle", "build.gradle.kts"),
             "comment": r"^\s*(//|/\*|\*)", "supported": True},
    "ruby": {"label": "Ruby", "exts": (".rb",), "manifests": ("Gemfile",),
             "manifest_globs": (r"\.gemspec$",), "comment": r"^\s*#", "supported": False},
    "cpp": {"label": "C++", "exts": (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx"),
            "manifests": ("CMakeLists.txt", "meson.build"),
            "comment": r"^\s*(//|/\*|\*)", "supported": False},
}

WINS = {"speed", "less-code", "safer", "drops-dep", "build"}
KINDS = {"feature", "manual", "free", "breaks"}


# ── versions ────────────────────────────────────────────────────────────────

class Versions:
    """Feature-release versions as tuples: Rust (1, 88), Python (3, 12), Java (21,)."""

    @staticmethod
    def parse(text, lang):
        nums = [int(n) for n in re.findall(r"\d+", str(text))]
        if not nums:
            return None
        if lang == "java":
            return (nums[1],) if nums[0] == 1 and len(nums) > 1 else (nums[0],)
        if lang == "cpp":
            return (nums[0],)
        return (nums[0], nums[1]) if len(nums) > 1 else (nums[0], 0)

    @staticmethod
    def show(version):
        return ".".join(str(n) for n in version) if version else "unknown"

    @staticmethod
    def python_floor(spec):
        """Lowest version a requires-python style spec lets in, or None."""
        found = []
        for op, major, minor in re.findall(r"(>=|~=|\^|==|>|~)\s*(\d+)(?:\.(\d+))?", spec):
            found.append((int(major), int(minor or 0)))
        if not found and re.fullmatch(r"\s*\d+\.\d+(\.\d+)?\s*", spec):
            return Versions.parse(spec, "python")
        return min(found) if found else None


# ── files ───────────────────────────────────────────────────────────────────

class Repo:
    """The repo's own files: what git tracks or would track, minus vendored folders."""

    # The repo may be one that someone else wrote. Its git config can name a program to run
    # (core.fsmonitor) and a hooks folder. Listing files must start neither, and must not write
    # to the repo (git may refresh the index, unless it is told to leave the optional locks alone).
    GIT_SAFE = ("git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null")

    @staticmethod
    def inside(root, path):
        """True when `path`, with every link followed, is still in `root`.

        A repo can hold a link to a file outside it, such as a private key in the home folder.
        Reading through that link would put lines of that file in the report.
        """
        try:
            real = Path(path).resolve()
        except (OSError, RuntimeError):
            return False
        return real == root or root in real.parents

    def __init__(self, root, scope=None):
        self.root = Path(root).resolve()
        self.scope = scope.strip("/") if scope else None
        self.listing = "git"
        self.files = self._git_files()
        if self.files is None:
            self.listing = "walk"
            self.files = self._walk_files()
        self.files = sorted(f for f in self.files if not (set(Path(f).parts[:-1]) & ALWAYS_SKIP)
                            and self.inside(self.root, self.root / f))

    def _git_files(self):
        try:
            done = subprocess.run(
                [*self.GIT_SAFE, "-C", str(self.root), "ls-files", "-co", "--exclude-standard"],
                capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if done.returncode != 0:
            return None
        return [line for line in done.stdout.splitlines() if (self.root / line).is_file()]

    def _walk_files(self):
        found = []
        for folder, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if d not in WALK_SKIP]
            for name in names:
                found.append(str((Path(folder) / name).relative_to(self.root)))
        return found

    def in_scope(self, rel):
        return not self.scope or rel == self.scope or rel.startswith(self.scope + "/")

    def named(self, *names):
        return [f for f in self.files if Path(f).name in names]

    def matching(self, pattern):
        rx = re.compile(pattern)
        return [f for f in self.files if rx.search(f)]

    def sources(self, lang):
        exts = LANGS[lang]["exts"]
        return [f for f in self.files if f.endswith(exts) and self.in_scope(f)]

    def manifests(self, lang):
        spec = LANGS[lang]
        found = self.named(*spec["manifests"])
        for pattern in spec.get("manifest_globs", ()):
            found += self.matching(pattern)
        return sorted(set(found))

    def lines(self, rel):
        path = self.root / rel
        if not self.inside(self.root, path):
            return []
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                return []
            return path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            return []


# ── pins ────────────────────────────────────────────────────────────────────

class Pins:
    """Every place the repo states a language version, with file and line.

    Roles: floor (the lowest version the code must work on), toolchain (what a
    developer builds with), ci (what CI runs), lint (what the linters assume),
    image (container base), edition (Rust edition), info (anything else).
    """

    CI_FILES = r"(^\.github/workflows/[^/]+\.ya?ml$|^\.gitlab-ci\.yml$|^\.circleci/config\.yml$" \
               r"|^azure-pipelines\.ya?ml$|^\.github/actions/.+\.ya?ml$)"
    DOCKER_FILES = r"(^|/)(Dockerfile[^/]*|Containerfile[^/]*)$"

    def __init__(self, repo):
        self.repo = repo
        self.pins = []
        for collect in (self._rust, self._python, self._java, self._ruby, self._cpp,
                        self._ci, self._docker, self._tool_versions):
            collect()

    def add(self, lang, rel, line, key, raw, role, version=None):
        raw = raw.strip().strip("\"'")
        parsed = Versions.parse(version if version is not None else raw, lang)
        if version is None and not re.search(r"\d", raw):
            parsed = None
        self.pins.append({"lang": lang, "file": rel, "line": line, "key": key, "raw": raw,
                          "role": role, "version": parsed})

    def scan(self, rel, rules, lang):
        """rules: (regex, key, role). Group 1 of the regex is the raw value."""
        for number, text in enumerate(self.repo.lines(rel), 1):
            for pattern, key, role in rules:
                found = re.search(pattern, text)
                if found:
                    self.add(lang, rel, number, key, found.group(1), role)

    # Rust ---------------------------------------------------------------

    def _rust(self):
        for rel in self.repo.named("rust-toolchain.toml", "rust-toolchain"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                found = re.match(r'\s*channel\s*=\s*"([^"]+)"', text) \
                    or re.match(r"\s*([\w.\-]+)\s*$", text)
                if found and not text.lstrip().startswith("["):
                    self.add("rust", rel, number, "channel", found.group(1), "toolchain")
        for rel in self.repo.named("Cargo.toml"):
            section = ""
            for number, text in enumerate(self.repo.lines(rel), 1):
                head = re.match(r"\s*\[+([^\]]+)\]+", text)
                if head:
                    section = head.group(1).strip()
                    continue
                if section not in ("package", "workspace.package"):
                    continue
                found = re.match(r'\s*rust-version\s*=\s*"([^"]+)"', text)
                if found:
                    self.add("rust", rel, number, "rust-version", found.group(1), "floor")
                found = re.match(r'\s*edition\s*=\s*"(\d{4})"', text)
                if found:
                    self.pins.append({"lang": "rust", "file": rel, "line": number, "key": "edition",
                                      "raw": found.group(1), "role": "edition",
                                      "version": (int(found.group(1)),)})
        for rel in self.repo.named("clippy.toml", ".clippy.toml"):
            self.scan(rel, [(r'^\s*msrv\s*=\s*"([^"]+)"', "msrv", "lint")], "rust")

    # Python -------------------------------------------------------------

    def _python(self):
        for rel in self.repo.named("pyproject.toml"):
            section = ""
            for number, text in enumerate(self.repo.lines(rel), 1):
                head = re.match(r"\s*\[+([^\]]+)\]+", text)
                if head:
                    section = head.group(1).strip()
                    continue
                found = re.match(r'\s*requires-python\s*=\s*["\']([^"\']+)', text)
                if found:
                    self._python_spec(rel, number, "requires-python", found.group(1))
                found = re.match(r'\s*python\s*=\s*["\']([^"\']+)', text)
                if found and section.endswith("dependencies"):
                    self._python_spec(rel, number, "poetry python", found.group(1))
                found = re.match(r'\s*target-version\s*=\s*\[?\s*["\']py(\d)(\d+)', text)
                if found:
                    self.add("python", rel, number, f"{section} target-version",
                             f"{found.group(1)}.{found.group(2)}", "lint")
                found = re.match(r'\s*(python_version|pythonVersion|py-version)\s*=\s*["\']?(\d+\.\d+)', text)
                if found:
                    self.add("python", rel, number, f"{section} {found.group(1)}", found.group(2), "lint")
                found = re.search(r'Programming Language :: Python :: (\d+\.\d+)', text)
                if found:
                    self.add("python", rel, number, "classifier", found.group(1), "info")
        for rel in self.repo.named("setup.cfg", "setup.py"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                found = re.search(r'python_requires\s*=\s*["\']?([^"\'#\n]+)', text)
                if found:
                    self._python_spec(rel, number, "python_requires", found.group(1))
        for rel in self.repo.named("ruff.toml", ".ruff.toml"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                found = re.match(r'\s*target-version\s*=\s*["\']py(\d)(\d+)', text)
                if found:
                    self.add("python", rel, number, "ruff target-version",
                             f"{found.group(1)}.{found.group(2)}", "lint")
        for rel in self.repo.named("mypy.ini", ".mypy.ini"):
            self.scan(rel, [(r"^\s*python_version\s*=\s*(\d+\.\d+)", "mypy python_version", "lint")],
                      "python")
        for rel in self.repo.named(".python-version"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                if re.match(r"\s*\d+\.\d+", text):
                    self.add("python", rel, number, ".python-version", text, "toolchain")
        for rel in self.repo.named("Pipfile"):
            self.scan(rel, [(r'^\s*python_(?:full_)?version\s*=\s*"([^"]+)"', "Pipfile python_version",
                             "floor")], "python")
        for rel in self.repo.named("runtime.txt"):
            self.scan(rel, [(r"^\s*python-(\d+\.\d+[\w.]*)", "runtime.txt", "toolchain")], "python")
        for rel in self.repo.named("tox.ini"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                if re.match(r"\s*envlist\s*=", text) or re.match(r"\s+py\d", text):
                    for major, minor in re.findall(r"\bpy(\d)(\d+)\b", text):
                        self.add("python", rel, number, "tox envlist", f"{major}.{minor}", "ci")
        for rel in self.repo.named("environment.yml", "environment.yaml"):
            self.scan(rel, [(r"^\s*-\s*python\s*[=<>~]+\s*(\d+\.\d+)", "conda python", "toolchain")],
                      "python")

    def _python_spec(self, rel, number, key, spec):
        floor = Versions.python_floor(spec)
        self.pins.append({"lang": "python", "file": rel, "line": number, "key": key,
                          "raw": spec.strip().strip("\"',"), "role": "floor", "version": floor})

    # Java ---------------------------------------------------------------

    def _java(self):
        level = r"(\d+(?:\.\d+)?)"
        for rel in self.repo.named("pom.xml"):
            self.scan(rel, [
                (rf"<maven\.compiler\.release>\s*{level}\s*<", "maven.compiler.release", "floor"),
                (rf"<maven\.compiler\.source>\s*{level}\s*<", "maven.compiler.source", "floor"),
                (rf"<maven\.compiler\.target>\s*{level}\s*<", "maven.compiler.target", "info"),
                (rf"<java\.version>\s*{level}\s*<", "java.version", "floor"),
                (rf"<release>\s*{level}\s*<", "compiler release", "floor"),
                (rf"<source>\s*{level}\s*<", "compiler source", "floor"),
                (rf"<target>\s*{level}\s*<", "compiler target", "info"),
            ], "java")
        gradle_level = r"(?:JavaVersion\.VERSION_|JavaVersion\.toVersion\()?[\"']?(\d+(?:[._]\d+)?)"
        for rel in self.repo.named("build.gradle", "build.gradle.kts"):
            self.scan(rel, [
                (rf"sourceCompatibility\s*=?\s*{gradle_level}", "sourceCompatibility", "floor"),
                (rf"targetCompatibility\s*=?\s*{gradle_level}", "targetCompatibility", "info"),
                (r"JavaLanguageVersion\.of\(\s*(\d+)\s*\)", "toolchain languageVersion", "floor"),
                (r"jvmToolchain\(\s*(\d+)\s*\)", "jvmToolchain", "floor"),
                (r"options\.release(?:\.set\(|\s*=\s*)\s*(\d+)", "options.release", "floor"),
            ], "java")
        for rel in self.repo.named(".java-version"):
            self.scan(rel, [(r"^\s*(?:[a-z]+-)?(\d+[\d.]*)", ".java-version", "toolchain")], "java")
        for rel in self.repo.named(".sdkmanrc"):
            self.scan(rel, [(r"^\s*java\s*=\s*(\d+[\w.\-]*)", ".sdkmanrc java", "toolchain")], "java")
        for rel in self.repo.named("system.properties"):
            self.scan(rel, [(r"^\s*java\.runtime\.version\s*=\s*(\d+[\d.]*)", "java.runtime.version",
                             "toolchain")], "java")
        for rel in self.repo.named("pom.xml", "build.gradle", "build.gradle.kts"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                if "--enable-preview" in text:
                    self.pins.append({"lang": "java", "file": rel, "line": number,
                                      "key": "--enable-preview", "raw": "preview features on",
                                      "role": "info", "version": None})

    # Languages not analysed yet: pins only --------------------------------

    def _ruby(self):
        for rel in self.repo.named(".ruby-version"):
            self.scan(rel, [(r"^\s*(?:ruby-)?(\d+\.\d+[\w.]*)", ".ruby-version", "toolchain")], "ruby")
        for rel in self.repo.named("Gemfile"):
            self.scan(rel, [(r"^\s*ruby\s+[\"']([^\"']+)", "Gemfile ruby", "floor")], "ruby")
        for rel in self.repo.matching(r"\.gemspec$"):
            self.scan(rel, [(r"required_ruby_version\s*=\s*[\"']?([^\"'\n]+)", "required_ruby_version",
                             "floor")], "ruby")

    def _cpp(self):
        for rel in self.repo.named("CMakeLists.txt"):
            self.scan(rel, [
                (r"CMAKE_CXX_STANDARD\s+(\d+)", "CMAKE_CXX_STANDARD", "floor"),
                (r"(?<!CMAKE_)\bCXX_STANDARD\s+(\d+)", "CXX_STANDARD", "floor"),
                (r"cxx_std_(\d+)", "target_compile_features", "floor"),
                (r"-std=(?:c|gnu)\+\+(\w+)", "-std", "floor"),
            ], "cpp")
        for rel in self.repo.named("meson.build", "Makefile", "makefile", "GNUmakefile"):
            self.scan(rel, [(r"(?:cpp_std=|-std=)(?:c|gnu)\+\+(\w+)", "-std", "floor")], "cpp")

    # CI, containers, version managers ----------------------------------------

    def _ci(self):
        for rel in self.repo.matching(self.CI_FILES):
            for number, text in enumerate(self.repo.lines(rel), 1):
                if text.lstrip().startswith("#"):
                    continue
                found = re.search(r"rust-toolchain@([\w.\-]+)", text)
                if found and not re.fullmatch(r"[0-9a-f]{40}|v\d+|master|main", found.group(1)):
                    self.add("rust", rel, number, "rust-toolchain action", found.group(1), "ci")
                found = re.search(r"^\s*(?:rust-)?toolchain:\s*[\"']?([\w.\-]+)", text)
                if found:
                    self.add("rust", rel, number, "toolchain", found.group(1), "ci")
                found = re.search(r"rustup\s+(?:toolchain\s+install|default|override\s+set|install)\s+([\w.\-]+)", text)
                if found:
                    self.add("rust", rel, number, "rustup", found.group(1), "ci")
                found = re.search(r"python-version:\s*(.+)", text)
                if found and "matrix." not in found.group(1):
                    for version in re.findall(r"\d+\.\d+", found.group(1)):
                        self.add("python", rel, number, "python-version", version, "ci")
                found = re.search(r"java-version:\s*(.+)", text)
                if found and "matrix." not in found.group(1):
                    for version in re.findall(r"\d+(?:\.\d+)?", found.group(1)):
                        self.add("java", rel, number, "java-version", version, "ci")
                found = re.search(r"ruby-version:\s*(.+)", text)
                if found and "matrix." not in found.group(1):
                    for version in re.findall(r"\d+\.\d+", found.group(1)):
                        self.add("ruby", rel, number, "ruby-version", version, "ci")

    def _docker(self):
        for rel in self.repo.matching(self.DOCKER_FILES):
            for number, text in enumerate(self.repo.lines(rel), 1):
                found = re.match(r"\s*FROM\s+(\S+)", text, re.I)
                if not found:
                    continue
                image = found.group(1)
                for lang, pattern in (("rust", r"(?:^|/)rust:(\d+\.\d+)"),
                                      ("python", r"(?:^|/)python:(\d+\.\d+)"),
                                      ("ruby", r"(?:^|/)ruby:(\d+\.\d+)"),
                                      ("java", r"(?:temurin|openjdk|corretto|jdk|jre|java)[:\-]?(\d+)")):
                    version = re.search(pattern, image)
                    if version:
                        self.add(lang, rel, number, f"FROM {image}", version.group(1), "image")

    def _tool_versions(self):
        for rel in self.repo.named(".tool-versions", "mise.toml", ".mise.toml"):
            for number, text in enumerate(self.repo.lines(rel), 1):
                found = re.match(r'\s*(rust|python|java|ruby)\s*=?\s*["\']?(?:[a-z]+-)?(\d+[\w.]*)', text)
                if found:
                    self.add(found.group(1), rel, number, Path(rel).name, found.group(2), "toolchain")

    # Verdicts -------------------------------------------------------------

    def of(self, lang, role=None):
        return [p for p in self.pins if p["lang"] == lang and (role is None or p["role"] == role)]

    def versions(self, lang, role):
        return sorted({p["version"] for p in self.of(lang, role) if p["version"]})

    def nearest(self, lang, role):
        """The pins of this role that sit nearest the repo root, lowest version first.

        A sample crate deep in docs/ must not set the floor or the edition of the
        whole repo, so the manifest nearest the root rules and the rest get a remark.
        """
        pins = [p for p in self.of(lang, role) if p["version"]]
        if not pins:
            return [], []
        depth = min(p["file"].count("/") for p in pins)
        near = sorted((p for p in pins if p["file"].count("/") == depth), key=lambda p: p["version"])
        far = [p for p in pins if p["file"].count("/") != depth and p["version"] != near[0]["version"]]
        return near, far

    def standing(self, lang):
        """floor, built_with, edition, and where the floor came from."""
        floors, _ = self.nearest(lang, "floor")
        tools, _ = self.nearest(lang, "toolchain")
        editions, _ = self.nearest(lang, "edition")
        ci = self.versions(lang, "ci")
        source = "declared"
        floor = floors[0] if floors else None
        if floor is None and tools:
            floor, source = tools[0], "toolchain pin (no floor declared)"
        floor_version = floor["version"] if floor else None
        floor_raw = floor["raw"] if floor else None
        if floor is None and ci:
            floor_version, floor_raw, source = ci[0], Versions.show(ci[0]), "lowest CI version (no floor declared)"
        if floor_version is None:
            source = "none"
        return {"floor": floor_version, "floor_raw": floor_raw, "floor_source": source,
                "built_with": tools[-1]["version"] if tools else None,
                "built_raw": tools[-1]["raw"] if tools else None,
                "edition": editions[0]["version"] if editions else None}

    def remarks(self, lang):
        """Disagreements between pins that are worth a line in the report."""
        said = []
        show = Versions.show
        near_floors, far_floors = self.nearest(lang, "floor")
        near_tools, _ = self.nearest(lang, "toolchain")
        near_editions, far_editions = self.nearest(lang, "edition")
        floors = sorted({p["version"] for p in near_floors})
        tools = sorted({p["version"] for p in near_tools})
        ci = self.versions(lang, "ci")
        lint = self.versions(lang, "lint")
        if not floors:
            said.append("No floor is declared: nothing states the lowest version the code must work on.")
        if len(floors) > 1:
            said.append(f"Floors disagree: {', '.join(show(v) for v in floors)}. The lowest one rules.")
        if far_floors:
            where = ", ".join(f"{p['file']}:{p['line']} ({p['raw']})" for p in far_floors[:6])
            said.append(f"Nested manifests declare another floor: {where}.")
        floor = floors[0] if floors else None
        if floor and lint and any(v != floor for v in lint):
            off = [p for p in self.of(lang, "lint") if p["version"] and p["version"] != floor]
            where = ", ".join(f"{show(p['version'])} ({p['file']}:{p['line']})" for p in off)
            said.append(f"Linters assume {where} but the floor is {show(floor)}: "
                        "a lower lint target hides upgrade hints, a higher one lets in code the floor rejects.")
        if floor and tools and tools[-1] > floor:
            said.append(f"Developers build with {show(tools[-1])} but the floor is {show(floor)}: "
                        "newer features compile locally and fail for users on the floor, unless CI tests the floor.")
        if floor and ci and min(ci) > floor:
            said.append(f"CI's lowest version is {show(min(ci))}; the floor {show(floor)} is never tested.")
        images = self.versions(lang, "image")
        if floor and images and max(images) > floor:
            said.append(f"A container image runs {show(max(images))} but the floor is {show(floor)}: the runtime is "
                        "already newer than the level the code is written for. If the image is the only place "
                        "the code runs, the floor can rise to it at no cost.")
        if floor and images and min(images) < floor:
            said.append(f"A container image is on {show(min(images))}, below the floor {show(floor)}.")
        if floor and tools and tools[0] < floor:
            said.append(f"A toolchain pin ({show(tools[0])}) is below the floor ({show(floor)}).")
        floating = [p for p in self.of(lang) if p["version"] is None and p["role"] in ("toolchain", "ci")
                    and p["raw"] in ("stable", "beta", "nightly", "latest")]
        if floating:
            where = sorted({f"{p['file']}:{p['line']} ({p['raw']})" for p in floating})
            more = f" and {len(where) - 4} more" if len(where) > 4 else ""
            said.append(f"Floating channels (they move with each release): {', '.join(where[:4])}{more}.")
        if len({p["version"] for p in near_editions}) > 1:
            said.append("Editions differ at the top level: "
                        + ", ".join(f"{p['file']} ({p['raw']})" for p in near_editions) + ".")
        if far_editions:
            where = ", ".join(f"{p['file']} ({p['raw']})" for p in far_editions[:6])
            said.append(f"Nested manifests are on another edition: {where}.")
        return said


# ── network ─────────────────────────────────────────────────────────────────

class Web:
    """Fetches public release data, with a small cache so reruns and tests stay off the network.

    The cache decides what the report calls "the latest release", so it must not be
    a place another user can write to. It lives in the user's own cache folder, is
    used only when it is a real folder that this user owns and nobody else can write,
    and its entries are written by rename so that a planted link is never followed.
    """

    def __init__(self, cache_dir=None, offline=False):
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        self.cache = Path(cache_dir) if cache_dir else base / "rusty"
        self.offline = offline
        self.log = []
        self.private = self._private()

    def _private(self):
        """True when the cache folder is safe to read from and write to."""
        try:
            self.cache.mkdir(mode=0o700, parents=True, exist_ok=True)
            state = os.lstat(self.cache)
        except OSError as problem:
            self.log.append((str(self.cache), f"cache off: {problem}"))
            return False
        reason = None
        if not stat.S_ISDIR(state.st_mode):
            reason = "it is not a real folder"
        elif hasattr(os, "getuid") and state.st_uid != os.getuid():
            reason = "another user owns it"
        elif os.name == "posix" and state.st_mode & 0o022:
            reason = "other users can write to it"
        if reason:
            self.log.append((str(self.cache), f"cache off: {reason}"))
        return reason is None

    def notes_folder(self):
        """Where release notes are saved when the caller names no folder.

        One fixed folder inside the private cache, so that runs do not leave a new
        temp folder behind each time. Without a usable cache, a fresh temp folder.
        """
        if self.private:
            folder = self.cache / "notes"
            try:
                folder.mkdir(mode=0o700, exist_ok=True)
                if not folder.is_symlink():
                    return str(folder)
            except OSError:
                pass
        return tempfile.mkdtemp(prefix="rusty-notes-")

    def path(self, url):
        return self.cache / re.sub(r"[^A-Za-z0-9._-]+", "_", url)

    def _read(self, cached):
        """The cached text, or None. Only a plain file counts: never a link."""
        if not self.private:
            return None
        try:
            state = os.lstat(cached)
            if not stat.S_ISREG(state.st_mode):
                return None
            return cached.read_text(encoding="utf-8", errors="ignore"), state.st_mtime
        except OSError:
            return None

    def _write(self, cached, text):
        if not self.private:
            return
        handle, name = None, None
        try:
            handle, name = tempfile.mkstemp(dir=self.cache, prefix=".part-")
            with os.fdopen(handle, "w", encoding="utf-8") as out:
                handle = None
                out.write(text)
            os.replace(name, cached)
        except OSError:
            if handle is not None:
                os.close(handle)
            if name and os.path.exists(name):
                os.unlink(name)

    @staticmethod
    def _fetch(url):
        """(text, None) or (None, the problem)."""
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as reply:
                return reply.read().decode("utf-8", errors="ignore"), None
        except (urllib.error.URLError, OSError, ValueError) as problem:
            return None, problem

    def get(self, url, live=False):
        """The text at url. `live` asks the network first, however new the cached copy is.

        "Which release is the latest" is asked live on every run: a cached answer
        can be a release behind. Release notes for a given version do not change,
        so those may come from the cache.
        """
        cached = self.path(url)
        held = self._read(cached)
        fresh = held is not None and not live and (time.time() - held[1]) < CACHE_TTL
        if held is not None and (fresh or self.offline):
            self.log.append((url, "cache"))
            return held[0]
        if self.offline:
            self.log.append((url, "offline, not cached"))
            return None
        text, problem = self._fetch(url)
        if text is None:
            time.sleep(RETRY_WAIT)  # a 503 from a CDN is often gone a moment later
            text, problem = self._fetch(url)
        if text is None:
            if held is not None:
                self.log.append((url, f"stale cache ({problem})"))
                return held[0]
            self.log.append((url, f"failed: {problem}"))
            return None
        self._write(cached, text)
        self.log.append((url, "live"))
        return text


class Releases:
    """What the newest stable release of each language is, and what changed on the way there."""

    def __init__(self, web):
        self.web = web

    # Latest -------------------------------------------------------------

    def latest(self, lang):
        return getattr(self, f"_latest_{lang}", lambda: None)()

    def _latest_rust(self):
        text = self.web.get(URLS["rust-channel"], live=True)
        found = text and re.search(r'\[pkg\.rust\]\s*\nversion = "(\d+\.\d+\.\d+) \(\w+ (\d{4}-\d\d-\d\d)\)"', text)
        if found:
            # The date beside the version is the compiler's commit date. The day the
            # release went out is the manifest's own top-level `date`.
            released = re.search(r'(?m)^date = "(\d{4}-\d\d-\d\d)"', text)
            return {"version": Versions.parse(found.group(1), "rust"), "full": found.group(1),
                    "date": released.group(1) if released else found.group(2), "source": URLS["rust-channel"]}
        notes = self.web.get(URLS["rust-notes"])
        today = datetime.date.today().isoformat()
        for full, date in re.findall(r"(?m)^Version (\d+\.\d+\.\d+) \((\d{4}-\d\d-\d\d)\)", notes or ""):
            if date <= today:
                return {"version": Versions.parse(full, "rust"), "full": full, "date": date,
                        "source": URLS["rust-notes"] + " (channel file unreachable)"}
        return None

    def _cycles(self, key):
        text = self.web.get(URLS[key], live=True)
        try:
            return json.loads(text) if text else []
        except ValueError:
            return []

    def _latest_from_cycles(self, key, lang):
        today = datetime.date.today().isoformat()
        cycles = [c for c in self._cycles(key) if str(c.get("releaseDate", "9")) <= today]
        if not cycles:
            return None
        newest = max(cycles, key=lambda c: Versions.parse(c["cycle"], lang))
        # `releaseDate` is the day x.y.0 came out. The patch release named in `latest`
        # has its own day, `latestReleaseDate`: show that one beside the version.
        return {"version": Versions.parse(newest["cycle"], lang), "full": str(newest.get("latest")),
                "date": newest.get("latestReleaseDate") or newest.get("releaseDate"),
                "line_date": newest.get("releaseDate"), "source": URLS[key],
                "eol": {str(c["cycle"]): c.get("eol") for c in cycles}}

    def _latest_python(self):
        return self._latest_from_cycles("python-cycles", "python")

    def _latest_ruby(self):
        latest = self._latest_from_cycles("ruby-cycles", "ruby")
        return self._newer_on_ruby_lang(latest)

    def _newer_on_ruby_lang(self, latest):
        """Ruby's own release list wins when it is ahead of the feed.

        The feed has run days behind a new Ruby (4.1.0 on 2026-12-25), and a report
        that names the old version as "latest" is wrong on the day it matters most.
        Rows look like `<td>Ruby 4.1.0</td> <td>2026-12-25</td>`; previews and
        release candidates carry a suffix and are skipped.
        """
        text = self.web.get(URLS["ruby-releases"], live=True) or ""
        rows = re.findall(r"<td>Ruby (\d+\.\d+\.\d+)</td>\s*<td>(\d{4}-\d\d-\d\d)</td>", text)
        today = datetime.date.today().isoformat()
        rows = [(Versions.parse(full, "ruby"), full, day) for full, day in rows if day <= today]
        if not rows:
            return latest
        version, full, day = max(rows, key=lambda row: tuple(int(n) for n in row[1].split(".")))
        known = tuple(int(n) for n in latest["full"].split(".")) if latest and latest.get("full") else ()
        if tuple(int(n) for n in full.split(".")) <= known:
            return latest
        line_start = min((d for v, _, d in rows if v == version), default=day)
        merged = dict(latest or {})
        merged.update({"version": version, "full": full, "date": day, "line_date": line_start,
                       "source": URLS["ruby-releases"]})
        merged.setdefault("eol", {})
        return merged

    def _latest_java(self):
        text = self.web.get(URLS["java-releases"], live=True)
        try:
            data = json.loads(text) if text else None
        except ValueError:
            data = None
        if not data:
            return None
        return {"version": (int(data["most_recent_feature_release"]),),
                "full": str(data["most_recent_feature_release"]),
                "lts": (int(data["most_recent_lts"]),),
                "all_lts": [int(n) for n in data.get("available_lts_releases", [])],
                "date": None, "source": URLS["java-releases"]}

    # Release notes --------------------------------------------------------

    def rust_sections(self):
        """[(full version, date, body)] newest first."""
        text = self.web.get(URLS["rust-notes"])
        if not text:
            return []
        parts = re.split(r"(?m)^Version (\d+\.\d+\.\d+) \((\d{4}-\d\d-\d\d)\)\n=+\n", text)
        return [(parts[i], parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 2, 3)]

    def notes(self, lang, low, high, folder):
        """Save the notes for versions in (low, high]. Returns (files, outline lines)."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        return getattr(self, f"_notes_{lang}")(low, high, folder)

    def _notes_rust(self, low, high, folder):
        wanted = [(full, date, body) for full, date, body in self.rust_sections()
                  if low < Versions.parse(full, "rust") <= high]
        if not wanted:
            return [], []
        target = folder / f"rust-release-notes-{Versions.show(low)}-to-{Versions.show(high)}.md"
        target.write_text("".join(f"Version {full} ({date})\n{'=' * 26}\n{body}" for full, date, body in wanted),
                          encoding="utf-8")
        outline = []
        for full, date, body in wanted:
            sections = re.split(r"(?m)^(.+)\n-{3,}\n", body)
            counts = {sections[i].strip(): len(re.findall(r"(?m)^\s*[-*] ", sections[i + 1]))
                      for i in range(1, len(sections) - 1, 2)}
            brief = ", ".join(f"{name} {count}" for name, count in counts.items()
                              if name in ("Language", "Compiler", "Libraries", "Stabilized APIs", "Cargo",
                                          "Compatibility Notes"))
            outline.append(f"{full} ({date}): {brief or 'point release'}")
        return [str(target)], outline

    def _notes_python(self, low, high, folder):
        files, outline = [], []
        for minor in range(low[1] + 1, high[1] + 1):
            version = f"{high[0]}.{minor}"
            text = self.web.get(URLS["python-notes"].format(version=version))
            if not text:
                outline.append(f"{version}: notes not fetched")
                continue
            target = folder / f"python-whatsnew-{version}.rst"
            target.write_text(text, encoding="utf-8")
            files.append(str(target))
            lines = text.splitlines()
            heads = [f"{lines[i - 1].strip()} (line {i})" for i in range(1, len(lines))
                     if re.fullmatch(r"={4,}", lines[i].strip()) and lines[i - 1].strip()
                     and not re.fullmatch(r"[=*]+", lines[i - 1].strip())]
            outline.append(f"{version}: {len(lines)} lines. Sections: " + "; ".join(heads))
        return files, outline

    def java_jeps(self, feature):
        text = self.web.get(URLS["java-notes"].format(version=feature))
        if not text:
            return None
        start = text.find('id="Features"')
        section = text[start:] if start >= 0 else text
        end = section.find("<h2", 1)
        section = section[:end] if end > 0 else section
        seen, jeps = set(), []
        for number, title in re.findall(r'<a href="[^"]*/jeps/(\d+)">(.*?)</a>', section, re.S):
            title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", title))).strip()
            if number not in seen and not title.isdigit():
                seen.add(number)
                jeps.append((int(number), title))
        return jeps

    def _notes_java(self, low, high, folder):
        lines, outline = [], []
        for feature in range(low[0] + 1, high[0] + 1):
            jeps = self.java_jeps(feature) if feature >= 10 else None
            if jeps is None:
                outline.append(f"JDK {feature}: feature list not fetched")
                continue
            final = [j for j in jeps if not re.search(r"\((?:\w+ )?(Preview|Incubator|Experimental)\)", j[1])]
            lines.append(f"## JDK {feature}\n")
            for number, title in jeps:
                mark = "" if (number, title) in final else "  [not final: needs --enable-preview or an incubator module]"
                lines.append(f"- JEP {number}: {title}{mark}  https://openjdk.org/jeps/{number}")
            lines.append("")
            outline.append(f"JDK {feature}: {len(final)} final JEPs, {len(jeps) - len(final)} preview or incubator")
        if not lines:
            return [], outline
        target = folder / f"java-jeps-{low[0]}-to-{high[0]}.md"
        target.write_text("\n".join(lines), encoding="utf-8")
        return [str(target)], outline


# ── catalog and scan ────────────────────────────────────────────────────────

class Catalog:
    """The known features of one language, each with patterns that find the old way of doing it."""

    def __init__(self, lang):
        self.lang = lang
        path = CATALOG_DIR / f"{lang}.toml"
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        self.meta = data.get("meta", {})
        self.features = data.get("feature", [])
        self.covers = Versions.parse(self.meta.get("covers_through", "0"), lang)
        for feature in self.features:
            feature.setdefault("kind", "feature")
            feature["version"] = Versions.parse(feature["since"], lang)

    def problems(self):
        """Mistakes in the catalog file itself."""
        found, seen = [], set()
        for feature in self.features:
            name = feature.get("id", "?")
            if name in seen:
                found.append(f"{name}: duplicate id")
            seen.add(name)
            for field in ("id", "since", "title"):
                if not feature.get(field):
                    found.append(f"{name}: missing {field}")
            if feature["kind"] not in KINDS:
                found.append(f"{name}: unknown kind {feature['kind']}")
            for win in feature.get("win", []):
                if win not in WINS:
                    found.append(f"{name}: unknown win {win}")
            for field in ("find", "have", "find_manifest", "have_manifest"):
                for pattern in feature.get(field, []):
                    try:
                        re.compile(pattern)
                    except re.error as problem:
                        found.append(f"{name}: bad {field} pattern {pattern!r}: {problem}")
            for pair in feature.get("seq", []):
                if len(pair) != 2:
                    found.append(f"{name}: a seq entry needs exactly two patterns")
                for pattern in pair:
                    try:
                        re.compile(pattern)
                    except re.error as problem:
                        found.append(f"{name}: bad seq pattern {pattern!r}: {problem}")
        return found


class Scan:
    """Runs a catalog over the repo's files and sorts each feature into a bucket."""

    # Tests, examples and docs sort after the code that ships.
    SIDE_CODE = re.compile(r"(^|/)(tests?|examples?|benches|bench|docs?|retired|fixtures?|testdata|samples?)/")

    def __init__(self, repo, catalog, standing, latest, max_sites=5):
        self.repo, self.catalog, self.max_sites = repo, catalog, max_sites
        self.floor = standing["floor"]
        self.built = standing["built_with"] or standing["floor"]
        self.edition = standing["edition"]
        self.latest = latest["version"] if latest else None
        self.lts = latest.get("lts") if latest else None
        self.comment = re.compile(LANGS[catalog.lang]["comment"])

    def bucket(self, feature):
        version, kind = feature["version"], feature["kind"]
        base = self.built if kind == "free" else self.floor
        if base is None:
            return "floor-unknown"
        if version <= base:
            needs = feature.get("edition")
            if needs and self.edition and self.edition < (int(needs),):
                return "edition"
            return "ready"
        if self.latest is None:
            return "bump"
        if version > self.latest:
            return "beyond-latest"
        if self.lts and version > self.lts:
            return "bump-past-lts"
        return "bump"

    def run(self):
        features = self.catalog.features
        compiled = []
        for feature in features:
            compiled.append({
                "find": [re.compile(p) for p in feature.get("find", [])],
                "have": [re.compile(p) for p in feature.get("have", [])],
                "seq": [(re.compile(a), re.compile(b)) for a, b in feature.get("seq", [])],
                "find_manifest": [re.compile(p) for p in feature.get("find_manifest", [])],
                "have_manifest": [re.compile(p) for p in feature.get("have_manifest", [])],
            })
        sites = [[] for _ in features]
        have = [0 for _ in features]
        for rel in self.repo.sources(self.catalog.lang):
            lines = self.repo.lines(rel)
            for index, text in enumerate(lines):
                if len(text) > 600 or self.comment.match(text):
                    continue
                following = None
                for position, rules in enumerate(compiled):
                    if any(rx.search(text) for rx in rules["have"]):
                        have[position] += 1
                    hit = any(rx.search(text) for rx in rules["find"])
                    if not hit and rules["seq"]:
                        if following is None:
                            following = next((t for t in lines[index + 1:index + 4] if t.strip()), "")
                        hit = any(a.search(text) and b.search(following) for a, b in rules["seq"])
                    if hit:
                        sites[position].append((rel, index + 1, text.strip()[:160]))
        for rel in self.repo.manifests(self.catalog.lang):
            for index, text in enumerate(self.repo.lines(rel)):
                for position, rules in enumerate(compiled):
                    if any(rx.search(text) for rx in rules["find_manifest"]):
                        sites[position].append((rel, index + 1, text.strip()[:160]))
                    if any(rx.search(text) for rx in rules["have_manifest"]):
                        have[position] += 1
        results = []
        for feature, found, adopted in zip(features, sites, have):
            found.sort(key=lambda site: (bool(self.SIDE_CODE.search(site[0])), site[0], site[1]))
            per_file = {}
            for rel, _, _ in found:
                per_file[rel] = per_file.get(rel, 0) + 1
            results.append({
                "id": feature["id"], "since": feature["since"], "title": feature["title"],
                "kind": feature["kind"], "bucket": self.bucket(feature),
                "old": feature.get("old", ""), "new": feature.get("new", ""),
                "win": feature.get("win", []), "lint": feature.get("lint", ""),
                "note": feature.get("note", ""), "edition": feature.get("edition", ""),
                "sites": len(found), "files": len(per_file), "adopted": adopted,
                "top_files": sorted(per_file.items(), key=lambda item: -item[1])[:5],
                "examples": [{"file": rel, "line": line, "text": text}
                             for rel, line, text in found[:self.max_sites]],
                "all_sites": [f"{rel}:{line}" for rel, line, _ in found],
            })
        return results


# ── report ──────────────────────────────────────────────────────────────────

class Survey:
    BUCKETS = [
        ("ready", "Ready now: the floor already allows these"),
        ("edition", "Blocked by the edition, not the version"),
        ("bump", "Needs a bump: newer than the floor"),
        ("bump-past-lts", "Needs a bump past the newest LTS"),
        ("beyond-latest", "Newer than the latest stable release seen (stale lookup?)"),
        ("floor-unknown", "Floor unknown: establish it before sorting these"),
    ]

    def __init__(self, args):
        self.args = args
        self.repo = Repo(args.repo, getattr(args, "path", None))
        self.pins = Pins(self.repo)
        self.web = Web(args.cache_dir, args.offline)
        self.releases = Releases(self.web)

    def languages(self):
        found = {}
        for lang in LANGS:
            sources = len(self.repo.sources(lang))
            manifests = self.repo.manifests(lang)
            if sources or manifests or self.pins.of(lang, "floor") or self.pins.of(lang, "toolchain"):
                found[lang] = {"sources": sources, "manifests": manifests}
        wanted = getattr(self.args, "lang", None)
        if wanted:
            found = {lang: data for lang, data in found.items() if lang == wanted}
        return found

    @staticmethod
    def release_due(lang, latest, today):
        """A warning when the newest release the feed knows is about one release cycle old."""
        began = latest and (latest.get("line_date") or latest.get("date"))
        if not began or lang not in CADENCE:
            return None
        days, url = CADENCE[lang]
        try:
            age = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(str(began))).days
        except ValueError:
            return None
        if age <= days - CADENCE_SLACK:
            return None
        return (f"The newest release line the lookup knows ({latest['full']}) began {age} days ago, and this language "
                f"ships about every {days} days: a newer release may be out that the feed does not list yet. "
                f"Cross-check {url} before you name the latest version.")

    def collect(self, with_scan=True):
        notes_dir = self.args.notes_dir or self.web.notes_folder()
        out = {"repo": str(self.repo.root), "scope": self.repo.scope, "file_listing": self.repo.listing,
               "date": datetime.date.today().isoformat(), "languages": {}}
        for lang, data in self.languages().items():
            spec = LANGS[lang]
            standing = self.pins.standing(lang)
            entry = {"label": spec["label"], "supported": spec["supported"], "sources": data["sources"],
                     "manifests": data["manifests"], "pins": self.pins.of(lang), "standing": standing,
                     "remarks": self.pins.remarks(lang)}
            latest = self.releases.latest(lang)
            entry["latest"] = latest
            due = self.release_due(lang, latest, out["date"])
            if due:
                entry["remarks"].append(due)
            if latest and standing["floor"] and latest.get("eol"):
                eol = latest["eol"].get(Versions.show(standing["floor"]))
                if isinstance(eol, str) and eol <= out["date"]:
                    entry["remarks"].append(
                        f"The floor {Versions.show(standing['floor'])} reached end of life on {eol}: "
                        "it gets no security fixes.")
                entry["floor_eol"] = eol
            if spec["supported"] and with_scan:
                catalog = Catalog(lang)
                entry["catalog_covers_through"] = Versions.show(catalog.covers)
                if latest and catalog.covers and latest["version"] > catalog.covers:
                    entry["remarks"].append(
                        f"The catalog knows nothing newer than {Versions.show(catalog.covers)}; the latest "
                        f"release is {Versions.show(latest['version'])}. Read the saved notes for the versions "
                        "in between and search for their features by hand.")
                low = standing["floor"]
                if latest and low and low < latest["version"]:
                    files, outline = self.releases.notes(lang, low, latest["version"], notes_dir)
                    entry["notes"] = {"files": files, "outline": outline}
                entry["scan"] = Scan(self.repo, catalog, standing, latest, self.args.max_sites).run()
            out["languages"][lang] = entry
        out["lookups"] = [{"url": url, "result": result} for url, result in self.web.log]
        return out

    # Markdown -------------------------------------------------------------

    def render(self, data):
        show = Versions.show
        out = [f"# /rusty survey of {data['repo']}", "",
               f"Date {data['date']}. Files listed by {data['file_listing']}."
               + (f" Scope: {data['scope']}." if data["scope"] else ""), ""]
        if not data["languages"]:
            out.append("No Rust, Python, Java, Ruby or C++ found.")
        for lang, entry in data["languages"].items():
            standing, latest = entry["standing"], entry["latest"]
            out += [f"## {entry['label']}", ""]
            if not entry["supported"]:
                out.append(f"**Not analysed yet.** /rusty has no catalog for {entry['label']} "
                           "(see references/todo-languages.md). List it under Coverage and stop there.")
                out.append("")
            out.append(f"- Source files: {entry['sources']}. Manifests: {', '.join(entry['manifests']) or 'none'}.")
            raw = standing["floor_raw"] or "unknown"
            if re.search(r"[<>=~^]", raw):
                raw = f"{show(standing['floor'])}** (`{raw}`)**"
            out.append(f"- Floor: **{raw}** ({standing['floor_source']}).".replace("****", ""))
            if standing["built_with"]:
                out.append(f"- Built with: {standing['built_raw']}.")
            if standing["edition"]:
                out.append(f"- Edition: {show(standing['edition'])}.")
            if latest:
                line = f"- Latest stable: **{latest['full']}**"
                if latest.get("date"):
                    line += f" (released {latest['date']})"
                if latest.get("lts"):
                    line += f"; newest LTS **{show(latest['lts'])}** (LTS releases: {latest['all_lts']})"
                out.append(line + f". Source: {latest['source']}")
                if standing["floor"]:
                    out.append(f"- Gap: floor {show(standing['floor'])} to latest {show(latest['version'])}.")
            elif lang == "cpp":
                out.append("- Latest standard: not looked up (no source is wired in yet).")
            else:
                out.append("- Latest stable: **lookup failed**. Do not fill this in from memory; "
                           "say so in the report or look it up another way.")
            if entry.get("floor_eol"):
                out.append(f"- End of life of the floor: {entry['floor_eol']}.")
            out += ["", "### Pins", "", "| Where | Says | Role | Version |", "|---|---|---|---|"]
            for pin in entry["pins"]:
                out.append(f"| `{pin['file']}:{pin['line']}` | {pin['key']} = `{pin['raw']}` | {pin['role']} "
                           f"| {show(pin['version']) if pin['version'] else '-'} |")
            if not entry["pins"]:
                out.append("| - | no version pin found | - | - |")
            if entry["remarks"]:
                out += ["", "### Remarks on the pins", ""] + [f"- {remark}" for remark in entry["remarks"]]
            notes = entry.get("notes")
            if notes:
                out += ["", "### Release notes between the floor and the latest release", ""]
                out += [f"- Saved: `{path}`" for path in notes["files"]]
                out += [f"- {line}" for line in notes["outline"]]
            if "scan" in entry:
                out += self.render_scan(entry)
            out.append("")
        out += ["## Lookups", ""] + [f"- {item['result']}: {item['url']}" for item in data["lookups"]]
        if not data["lookups"]:
            out.append("- none")
        return "\n".join(out) + "\n"

    def render_scan(self, entry):
        out = ["", f"### Candidate sites (catalog covers through {entry['catalog_covers_through']})", "",
               "Pattern hits are candidates, not findings. Open each site before you count it. "
               "The patterns match one line at a time: a call split over lines can be missed, "
               "so treat each count as \"at least\"."]
        results = entry["scan"]
        for bucket, title in self.BUCKETS:
            chosen = [r for r in results if r["bucket"] == bucket and r["kind"] in ("feature", "manual")
                      and r["sites"]]
            if not chosen:
                continue
            out += ["", f"#### {title}", ""]
            for result in sorted(chosen, key=lambda r: -r["sites"]):
                out += self.render_feature(result)
        breaks = [r for r in results if r["kind"] == "breaks" and r["sites"]]
        if breaks:
            out += ["", "#### Breaks or warns on newer versions", ""]
            for result in sorted(breaks, key=lambda r: -r["sites"]):
                state = "already past this" if result["bucket"] in ("ready", "edition") else "hits at the bump"
                out += self.render_feature(result, state)
        manual = [r for r in results if r["kind"] == "manual" and not r["sites"]]
        if manual:
            out += ["", "#### No pattern can find these: look by hand in the hot paths", ""]
            out += [f"- `{r['id']}` (since {r['since']}, {r['bucket']}): {r['title']}. {r['note']}".rstrip()
                    for r in manual]
        free = [r for r in results if r["kind"] == "free" and r["bucket"] not in ("ready", "edition")]
        if free:
            out += ["", "#### Free with the upgrade (no code change)", ""]
            out += [f"- since {r['since']} ({r['bucket']}): {r['title']}. {r['note']}".rstrip() for r in free]
        quiet = [r for r in results if r["kind"] in ("feature", "breaks") and not r["sites"]]
        if quiet:
            out += ["", "#### Checked, no candidate sites", ""]
            out.append(", ".join(f"`{r['id']}` ({r['since']}" + (f", adopted {r['adopted']}x" if r["adopted"] else "")
                                 + ")" for r in quiet))
        return out

    def render_feature(self, result, state=None):
        head = f"- **`{result['id']}`** since {result['since']}"
        if result["edition"]:
            head += f" (edition {result['edition']})"
        head += f": {result['title']}"
        if state:
            head += f" [{state}]"
        out = [head]
        if result["old"] or result["new"]:
            out.append(f"  - Old: {result['old']}  New: {result['new']}")
        tops = ", ".join(f"{name} ({count})" for name, count in result["top_files"])
        out.append(f"  - {result['sites']} candidate sites in {result['files']} files; "
                   f"new form already used {result['adopted']}x. Most in: {tops}")
        for example in result["examples"]:
            out.append(f"  - `{example['file']}:{example['line']}`: `{example['text']}`")
        if result["win"]:
            out.append(f"  - Win: {', '.join(result['win'])}." + (f" Lint: {result['lint']}." if result["lint"] else ""))
        if result["note"]:
            out.append(f"  - Note: {result['note']}")
        return out


# ── catalog check ───────────────────────────────────────────────────────────

class CatalogCheck:
    """Compares each entry's `since` with the release notes that prove it."""

    def __init__(self, web):
        self.releases = Releases(web)

    def run(self):
        problems, checked, skipped = [], 0, 0
        rust = {}
        for full, _, body in self.releases.rust_sections():
            if full.endswith(".0"):
                rust[Versions.parse(full, "rust")] = body
        python_notes, java_notes = {}, {}
        for lang in ("rust", "python", "java"):
            catalog = Catalog(lang)
            problems += [f"{lang}: {problem}" for problem in catalog.problems()]
            for feature in catalog.features:
                proof = feature.get("evidence")
                if not proof:
                    skipped += 1
                    continue
                version = feature["version"]
                if lang == "rust":
                    text = rust.get(version)
                elif lang == "python":
                    key = Versions.show(version)
                    if key not in python_notes:
                        python_notes[key] = self.releases.web.get(URLS["python-notes"].format(version=key))
                    text = python_notes[key]
                    if text:
                        text = re.sub(r":pep:`(\d+)`", r"PEP \1", text)
                else:
                    if version[0] not in java_notes:
                        jeps = self.releases.java_jeps(version[0])
                        java_notes[version[0]] = None if jeps is None else " ".join(
                            f"JEP {number}: {title}" for number, title in jeps)
                    text = java_notes[version[0]]
                if text is None:
                    problems.append(f"{lang}: {feature['id']}: no notes fetched for {feature['since']}")
                    continue
                checked += 1
                if proof not in text:
                    hint = ""
                    if lang == "rust":
                        where = sorted(v for v, body in rust.items() if proof in body)
                        hint = f" (found in: {', '.join(Versions.show(v) for v in where) or 'no release'})"
                    problems.append(f"{lang}: {feature['id']}: {proof!r} is not in the notes for "
                                    f"{feature['since']}{hint}")
        return problems, checked, skipped


# ── command line ────────────────────────────────────────────────────────────

class Scratch:
    """A throwaway copy of the repo's own files, for building and timing outside the repo.

    The skill never builds, patches or times anything inside the user's repo: a
    measurement needs two versions of the code, and the user's tree must stay as
    it was. The copy holds what git tracks or would track (no `.git`, no build
    output), in a new private folder under the system temp folder. Links are
    copied as links, never followed.
    """

    def __init__(self, root, into=None, max_mb=2000):
        self.repo = Repo(root)
        self.into = Path(into) if into else None
        self.max_bytes = max_mb * 1024 * 1024

    def files(self):
        listed = self.repo._git_files()
        return sorted(listed if listed is not None else self.repo._walk_files())

    def copy(self):
        files = self.files()
        size = sum((self.repo.root / f).lstat().st_size for f in files)
        if size > self.max_bytes:
            raise SystemExit(f"The repo's own files are {size // (1024 * 1024)} MB, over the limit of "
                             f"{self.max_bytes // (1024 * 1024)} MB. Raise --max-mb, or skip the measurement "
                             f"and say so in the report.")
        if self.into:
            self.into.mkdir(mode=0o700, parents=True, exist_ok=False)
            target = self.into.resolve()
        else:
            target = Path(tempfile.mkdtemp(prefix="rusty-scratch-")).resolve()
        if target == self.repo.root or self.repo.root in target.parents:
            raise SystemExit("The scratch copy must be outside the repo.")
        for rel in files:
            destination = target / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.repo.root / rel, destination, follow_symlinks=False)
        return target, len(files), size


class ReportCheck:
    """Reads a finished report and lists what a careful reader would trip on.

    Test runs of the skill kept making the same slips: a code sample that would
    not parse, a file:line that points nowhere, a required section left out, a
    report too long to read. These are cheap to find by machine, so the skill
    runs this before it hands the report over. It checks form, not judgment.
    """

    REQUIRED = ("TL;DR", "Version standing", "Not worth it", "TODO checklist", "Verification", "Measurements",
                "Coverage", "Notes (human)")
    REF = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]*[A-Za-z][\w.-]*):(\d+)(?![\w.])")
    BARE_NAMES = ("Dockerfile", "Makefile", "Gemfile", "Rakefile")
    BRACE_LANGS = ("rust", "rs", "java", "c", "cpp", "c++", "kotlin", "go", "js", "ts")
    MAX_LINES = 400
    MAX_BLOCKS = 3

    def __init__(self, repo, report):
        self.repo = Path(repo).resolve()
        self.report = Path(report)
        self.lines = self.report.read_text(encoding="utf-8", errors="ignore").splitlines()
        self.issues = []

    def note(self, line, text):
        self.issues.append(f"line {line}: {text}" if line else text)

    def split(self):
        """(prose lines as (number, text), fenced blocks as (first line, language, code, label, heading)).

        The label is the last prose line before the block: the template puts
        "**Today**" before the repo's code and "**With <feature>:**" before the
        code that the reader is meant to paste. The heading is the section the
        block sits in.
        """
        prose, blocks, inside, label, heading = [], [], None, "", ""
        for number, text in enumerate(self.lines, 1):
            fence = re.match(r"\s*(`{3,}|~{3,})\s*([\w+-]*)", text)
            if fence and inside is None:
                inside = [number, fence.group(2).lower(), []]
            elif fence and inside is not None:
                blocks.append((inside[0], inside[1], "\n".join(inside[2]), label, heading))
                inside, label = None, ""
            elif inside is not None:
                inside[2].append(text)
            else:
                prose.append((number, text))
                if text.startswith("#"):
                    heading = text.lstrip("# ").strip()
                if text.strip():
                    label = text.strip()
        return prose, blocks

    def resolve(self, name):
        # A report can name `../../somewhere/else`, or a link that leaves the repo. Neither is a repo file.
        direct = self.repo / name
        if direct.is_file() and Repo.inside(self.repo, direct):
            return direct
        tail = Path(name).parts
        if ".." in tail or Path(name).is_absolute():
            return None
        hits = [p for p in self.repo.rglob(tail[-1])
                if p.is_file() and ".git" not in p.parts and p.relative_to(self.repo).parts[-len(tail):] == tail
                and Repo.inside(self.repo, p)]
        return hits[0] if len(hits) == 1 else None

    def check_sections(self, prose):
        heads = [text[3:].strip() for _, text in prose if text.startswith("## ")]
        for wanted in self.REQUIRED:
            if not any(head.startswith(wanted) for head in heads):
                self.note(0, f"required section missing: '## {wanted}'")

    def check_references(self, prose):
        seen = set()
        for number, text in prose:
            for name, line in self.REF.findall(text):
                if (name, line) in seen or name.startswith(("http", "localhost")):
                    continue
                if "." not in name and "/" not in name and name not in self.BARE_NAMES:
                    continue
                seen.add((name, line))
                target = self.resolve(name)
                if target is None:
                    self.note(number, f"`{name}:{line}` names no file in the repo (or more than one): give the full path")
                    continue
                length = sum(1 for _ in target.open(errors="ignore"))
                if not 1 <= int(line) <= length:
                    self.note(number, f"`{name}:{line}` is past the end of the file ({length} lines)")

    @staticmethod
    def brackets_balance(code):
        code = re.sub(r"//[^\n]*|/\*.*?\*/", "", code, flags=re.S)
        code = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)
        code = re.sub(r"'(?:\\.|[^'\\])'", "''", code)
        pairs, stack = {")": "(", "]": "[", "}": "{"}, []
        for char in code:
            if char in "([{":
                stack.append(char)
            elif char in pairs:
                if not stack or stack.pop() != pairs[char]:
                    return False
        return not stack

    @staticmethod
    def python_parses(code):
        """None when the sample parses, else the SyntaxError. A sample that stops at a
        `def` or `class` line is a signature shown on purpose: give it a body and try again."""
        code = textwrap.dedent(code)
        try:
            ast.parse(code)
            return None
        except SyntaxError as problem:
            last = next((line for line in reversed(code.splitlines()) if line.strip()), "")
            if last.rstrip().endswith(":"):
                indent = " " * (len(last) - len(last.lstrip()) + 4)
                try:
                    ast.parse(code + "\n" + indent + "pass\n")
                    return None
                except SyntaxError:
                    pass
            return problem

    def check_samples(self, blocks):
        """Only the samples the reader is meant to paste: code inside a finding that is
        not labelled "**Today". An excerpt of today's code may be a fragment; a
        replacement may not, whether or not it kept its "**With ..." label."""
        for number, lang, code, label, heading in blocks:
            if not re.match(r"(RN|NB)-", heading) or label.startswith("**Today"):
                continue
            if lang in ("python", "py"):
                problem = self.python_parses(code)
                if problem:
                    self.note(number, f"the Python sample does not parse ({problem.msg}, sample line {problem.lineno}): "
                                      f"a reader who pastes it gets an error. Keep the enclosing lines and the indent, "
                                      f"and mark what you left out with a `# ...` comment at the indent of the code")
            elif lang in self.BRACE_LANGS and not self.brackets_balance(code):
                lines = [line.strip() for line in code.splitlines() if line.strip()]
                marked = any(re.fullmatch(r"(//|#)?\s*(\.\.\.|…).*", line) for line in lines)
                if not marked and not (lines and lines[-1].endswith("{")):
                    self.note(number, f"the {lang} sample has brackets that do not match: it looks cut off. "
                                      f"Show whole statements, and mark what you left out with a `// ...` line")

    def check_receipts(self, blocks):
        """Each measurement block shows raw output, and the trial patch or the words "no patch"."""
        fences = {}
        for _, lang, _, _, heading in blocks:
            if re.match(r"M-\d", heading):
                fences.setdefault(heading, []).append(lang)
        text = "\n".join(self.lines)
        for number, line in enumerate(self.lines, 1):
            found = re.match(r"### (M-\d+\S*.*)", line)
            if not found:
                continue
            heading, name = found.group(1).strip(), found.group(1).split(".")[0].split()[0]
            langs = fences.get(heading, [])
            if not [lang for lang in langs if lang != "diff"]:
                self.note(number, f"{name} shows no raw output: without it the numbers are 'reasoned', not 'measured'")
            body = text.split(line, 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]
            if "diff" not in langs and "no patch" not in body.lower():
                self.note(number, f"{name} shows no trial patch: add the diff, or write 'no patch' when the code was timed as it is")

    def check_shape(self, prose):
        if len(self.lines) > self.MAX_LINES:
            self.note(0, f"the report has {len(self.lines)} lines; aim for 300 and cut when it passes {self.MAX_LINES}")
        blocks = [text for _, text in prose if re.match(r"### M-\d", text)]
        deep = any(re.match(r"\|\s*Mode\s*\|.*deep", text) for _, text in prose)
        if len(blocks) > self.MAX_BLOCKS and not deep:
            self.note(0, f"{len(blocks)} measurement blocks; outside deep mode the limit is {self.MAX_BLOCKS}")
        named = {found for _, text in prose for found in re.findall(r"^### (M-\d+)", text)}
        for number, text in prose:
            for block in re.findall(r"measured \((M-\d+)", text):
                if block not in named:
                    self.note(number, f"claims 'measured ({block})' but there is no '### {block}' block")
        defined, where = {}, {}
        for number, text in prose:
            entry = re.match(r"\s*- \[[ xX]\] \*\*(TODO-LANG-\d+)\*\*", text)
            if entry:
                if entry.group(1) in defined:
                    self.note(number, f"{entry.group(1)} is defined twice (first on line {defined[entry.group(1)]})")
                defined[entry.group(1)] = number
            elif not text.lstrip().startswith("- ["):
                for used in re.findall(r"TODO-LANG-\d+", text):
                    where.setdefault(used, number)
        for used, number in sorted(where.items()):
            if used not in defined:
                self.note(number, f"{used} is used in a finding but is not in the TODO checklist")
        finding, has_win = None, True
        for number, text in prose + [(0, "## end")]:
            if text.startswith(("## ", "### ")):
                if finding and not has_win:
                    self.note(finding[0], f"finding '{finding[1]}' names no win (speed, less-code, safer, drops-dep, build)")
                starts = re.match(r"### ((?:RN|NB)-\S+)", text)
                finding, has_win = ((number, starts.group(1).rstrip(".")), False) if starts else (None, True)
            elif finding and re.search(r"\*\*Win\*\*|\|\s*Win\s*\|", text):
                has_win = True

    def run(self):
        prose, blocks = self.split()
        self.check_sections(prose)
        self.check_references(prose)
        self.check_samples(blocks)
        self.check_receipts(blocks)
        self.check_shape(prose)
        return self.issues


class Cli:
    @staticmethod
    def parser():
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        commands = parser.add_subparsers(dest="command", required=True)

        def common(sub):
            sub.add_argument("--offline", action="store_true", help="use only cached lookups")
            sub.add_argument("--cache-dir", help="where fetched release data is kept")
            sub.add_argument("--json", action="store_true", help="print JSON")

        survey = commands.add_parser("survey", help="pins, latest releases, notes and candidate sites")
        survey.add_argument("repo")
        survey.add_argument("--lang", choices=sorted(LANGS), help="only this language")
        survey.add_argument("--path", help="only scan sources under this folder of the repo")
        survey.add_argument("--notes-dir", help="where to save release notes (default: a temp folder)")
        survey.add_argument("--max-sites", type=int, default=5, help="example sites per feature")
        common(survey)

        pins = commands.add_parser("pins", help="only the version pins")
        pins.add_argument("repo")
        common(pins)

        notes = commands.add_parser("notes", help="save release notes for versions in (from, to]")
        notes.add_argument("lang", choices=["rust", "python", "java"])
        notes.add_argument("low", metavar="from")
        notes.add_argument("high", metavar="to")
        notes.add_argument("--notes-dir", help="where to save them (default: a temp folder)")
        common(notes)

        scratch = commands.add_parser("scratch", help="copy the repo's own files to a throwaway folder for measuring")
        scratch.add_argument("repo")
        scratch.add_argument("--into", help="the new folder to create (default: a private temp folder)")
        scratch.add_argument("--max-mb", type=int, default=2000, help="refuse a copy larger than this")

        check = commands.add_parser("check-report", help="list form slips in a finished report")
        check.add_argument("repo")
        check.add_argument("report")

        verify = commands.add_parser("verify-catalog", help="check catalog entries against live notes")
        common(verify)
        return parser

    @staticmethod
    def main(argv=None):
        args = Cli.parser().parse_args(argv)
        if args.command == "verify-catalog":
            problems, checked, skipped = CatalogCheck(Web(args.cache_dir, args.offline)).run()
            for problem in problems:
                print(f"PROBLEM {problem}")
            print(f"{checked} entries checked against release notes, {skipped} have no evidence string, "
                  f"{len(problems)} problems.")
            return 1 if problems else 0
        if args.command == "notes":
            releases = Releases(Web(args.cache_dir, args.offline))
            folder = args.notes_dir or releases.web.notes_folder()
            files, outline = releases.notes(args.lang, Versions.parse(args.low, args.lang),
                                            Versions.parse(args.high, args.lang), folder)
            if args.json:
                print(json.dumps({"files": files, "outline": outline}, indent=2))
            else:
                print("\n".join([f"Saved: {path}" for path in files] + outline) or "Nothing fetched.")
            return 0 if files else 1
        if not Path(args.repo).is_dir():
            sys.exit(f"Not a folder: {args.repo}")
        if args.command == "check-report":
            if not Path(args.report).is_file():
                sys.exit(f"Not a file: {args.report}")
            issues = ReportCheck(args.repo, args.report).run()
            for issue in issues:
                print(f"- {issue}")
            print(f"{len(issues)} to fix." if issues else "Form is clean. Judgment is still yours.")
            return 1 if issues else 0
        if args.command == "scratch":
            target, count, size = Scratch(args.repo, args.into, args.max_mb).copy()
            print(f"Scratch copy: {target}")
            print(f"{count} files, {size // 1024} KB. Build, patch and time there. Delete it when you are done.")
            return 0
        if args.command == "pins":
            args.lang = args.path = args.notes_dir = None
            args.max_sites = 0
            survey = Survey(args)
            data = survey.collect(with_scan=False)
        else:
            survey = Survey(args)
            data = survey.collect()
        if args.json:
            print(json.dumps(data, indent=2, default=list))
        else:
            sys.stdout.write(survey.render(data))
        return 0


if __name__ == "__main__":
    sys.exit(Cli.main())
