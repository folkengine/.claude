#!/usr/bin/env python3
"""Inventory a repo's front door for the /plastic audit.

Reads the Makefile(s) and the docs, then cross-checks them in both directions:
targets with no documentation, and documented `make` commands or scripts that
do not exist. Optionally dry-runs every target with `make -n`.

Stdlib only. Never writes to the repo: make gets a shell that runs only commands
that read (see readonly_shell.py). That is a guard, not a sandbox. For a repo you
do not trust, use --no-run.

    python3 inventory.py <repo>                     # markdown report on stdout
    python3 inventory.py <repo> --json              # same data as JSON
    python3 inventory.py <repo> --no-run            # parse only; never start make
    python3 inventory.py <repo> --allow-shell 'CMD' # also let make run exactly CMD
                                                    # (repeatable)
    python3 inventory.py <repo> --trust-makefile    # start make even if the Makefile
                                                    # could get around that shell
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAKEFILE_NAMES = ("GNUmakefile", "makefile", "Makefile")

# Docs a newcomer reads first. Mentions anywhere else in docs/ are "secondary":
# they may describe history (an old EPIC), so a missing target there is a
# weaker signal than one in the README.
PRIMARY_DOC_GLOBS = (
    "README*", "INSTALL*", "CONTRIBUTING*", "GETTING_STARTED*", "USAGE*",
    "CLAUDE.md", "AGENTS.md", "docs/README*", "docs/index.md",
    "docs/INSTALL*", "docs/GETTING_STARTED*", "docs/USAGE*",
)
SECONDARY_DOC_GLOBS = ("docs/**/*.md",)
SKIP_DIRS = {".git", "target", "node_modules", "dist", "build", ".venv",
             "venv", "vendor", "__pycache__", ".superpowers", "generated"}

SHELL_FENCES = {"", "sh", "bash", "zsh", "shell", "console", "shell-session",
                "text", "txt", "fish", "powershell", "ps1", "cmd", "bat",
                "terminal"}

TARGET_LINE = re.compile(r"^([^\s:=#][^:=#]*?)\s*(::?)(?![=])\s*(.*)$")
ASSIGN_LINE = re.compile(r"^(?:export\s+|override\s+)?([A-Za-z_][A-Za-z0-9_.-]*)"
                         r"\s*(\?=|:=|::=|\+=|!=|=)")
ABS_PATH = re.compile(r"(/Users/[^/\s\"']+|/home/[^/\s\"']+|[A-Z]:\\\\Users)")
TARGET_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.%/-]*$")
SCRIPT_TOKEN = re.compile(r"^(?:\./|bin/|scripts/)[A-Za-z0-9_./-]+$")


class Makefile:
    """A parsed Makefile plus the files it includes."""

    def __init__(self, path: Path, root: Path):
        self.path = path
        self.root = root
        self.targets: dict[str, dict] = {}
        self.phony: set[str] = set()
        self.default_goal: str | None = None
        self.first_target: str | None = None
        self.variables: list[dict] = []
        self.shell_calls: list[dict] = []
        self.abs_paths: list[dict] = []
        self.escapes: list[str] = []
        self.includes: list[str] = []
        self.text_all = ""
        self._parse(path, seen=set())

    # Ways a Makefile can write files itself, or get around the read-only shell.
    ESCAPES = (
        (re.compile(r"\$[({]\s*eval\b"), "$(eval ...) can define anything"),
        (re.compile(r"\$[({]\s*file\s+(?!<)"), "$(file ...) writes files"),
        (re.compile(r"\$[({]\s*guile\b"), "$(guile ...) runs code inside make"),
        (re.compile(r"\$[({]\s*call\s+(?:[^,)}]*\$|(?:eval|file|guile)\b)"), "$(call ...) of a built-in or computed function"),
        (re.compile(r"^\s*-?load\s+[^:=]*$"), "`load` runs a binary inside make"),
        (re.compile(r"\boverride\b[^:=]*(?:\$|\bSHELL\b)"), "`override` can replace the read-only shell"),
        (re.compile(r"\b(?:LD_PRELOAD|LD_AUDIT|LD_LIBRARY_PATH|DYLD_\w+)\b"), "loads a library into every command"),
    )
    MAKEFLAGS_LINE = re.compile(r"\b(?:GNU)?MAKEFLAGS\s*[:?+]*=(.*)$")
    HARMLESS_MAKEFLAG = re.compile(
        r"-?[rRskS]+|-?j\d*|--(?:warn-undefined-variables|no-builtin-rules|no-builtin-variables|"
        r"no-print-directory|silent|quiet|jobs(?:=\d+)?|output-sync(?:=\w+)?|keep-going)|-O\w*")

    def _find_escapes(self, line: str, where: str) -> None:
        for pattern, why in self.ESCAPES:
            if pattern.search(line):
                self.escapes.append(f"{where}: {why}")
        flags = self.MAKEFLAGS_LINE.search(line)
        if flags and not all(self.HARMLESS_MAKEFLAG.fullmatch(flag)
                             for flag in flags.group(1).split("#", 1)[0].split()):
            self.escapes.append(f"{where}: MAKEFLAGS can turn on options that write")

    @staticmethod
    def _logical(lines: list[str]):
        """Lines as make reads them: a trailing backslash joins the next line."""
        start, parts = 0, []
        for number, line in enumerate(lines, 1):
            start = start if parts else number
            if re.search(r"(?<!\\)(?:\\\\)*\\$", line):
                parts.append(line[:-1])
                continue
            yield start, " ".join([*parts, line])
            parts = []
        if parts:
            yield start, " ".join(parts)

    def _include(self, items: str, seen: set[Path]) -> None:
        for item in items.split("#", 1)[0].split():
            if "$" in item:
                self.includes.append(item + " (not followed: uses a variable)")
                self.escapes.append(f"`include {item}` was not read: it uses a variable")
                continue
            self.includes.append(item)
            # Make resolves every include, nested ones too, from the folder it runs in.
            base = self.path.parent
            for found in sorted(base.glob(item)) if re.search(r"[*?\[]", item) else [base / item]:
                self._parse(found.resolve(), seen)

    def _parse(self, path: Path, seen: set[Path]) -> None:
        if path in seen or not path.is_file():
            return
        seen.add(path)
        rel = str(path.relative_to(self.root)) if path.is_relative_to(self.root) else str(path)
        lines = path.read_text(errors="replace").splitlines()
        self.text_all += "\n".join(lines) + "\n"
        current: list[str] = []
        prev_comment: str | None = None
        in_define = False
        for number, line in self._logical(lines):
            if line.lstrip().startswith("#"):
                continue
            where = f"{rel}:{number}"
            self._find_escapes(line, where)
            for command in self._shell_calls(line):
                self.shell_calls.append({"where": where, "command": command})
            include = re.match(r"^\s*(?:-|s)?include\s+(.+)$", line)
            if include:
                self._include(include.group(1), seen)
        for number, raw in enumerate(lines, 1):
            where = f"{rel}:{number}"
            for match in ABS_PATH.finditer(raw):
                self.abs_paths.append({"where": where, "path": match.group(1)})
            if in_define:
                if raw.strip().startswith("endef"):
                    in_define = False
                continue
            if raw.startswith("define ") or raw.strip().startswith("define "):
                in_define = True
                continue
            if raw.startswith("\t"):
                body = raw[1:].lstrip()
                for name in current:
                    self.targets[name]["has_recipe"] = True
                    self.targets[name]["recipe"].append(body)
                continue
            stripped = raw.strip()
            if not stripped:
                prev_comment = None
                continue
            if stripped.startswith("#"):
                text = stripped.lstrip("#").strip()
                if prev_comment is None and re.search(r"[A-Za-z]{2}", text):
                    prev_comment = text
                continue
            if re.match(r"^(?:-|s)?include\s", stripped):
                current = []
                continue
            goal = re.match(r"^\.DEFAULT_GOAL\s*:?=\s*(\S+)", stripped)
            if goal:
                self.default_goal = goal.group(1)
                continue
            target = TARGET_LINE.match(raw)
            assign = None if target else ASSIGN_LINE.match(stripped)
            if assign:
                self.variables.append({"name": assign.group(1), "op": assign.group(2), "where": where})
            if not target:
                current = []
                prev_comment = None
                continue
            names_part, rest = target.group(1), target.group(3)
            if re.match(r"^\s*(?:export\s+|override\s+)?[A-Za-z_][\w.-]*\s*[?:+!]?=", rest):
                # Target-specific variable (`test: FEATURES = full`), not a rule.
                current = []
                continue
            doc = None
            if "##" in rest:
                rest, doc = rest.split("##", 1)
                doc = doc.strip()
            deps_part = rest.split(";", 1)[0].split("#", 1)[0]
            names = names_part.split()
            if names == [".PHONY"]:
                self.phony.update(deps_part.split())
                current = []
                continue
            current = []
            for name in names:
                if name.startswith(".") or "%" in name or "$" in name:
                    continue
                if self.first_target is None:
                    self.first_target = name
                entry = self.targets.setdefault(name, {
                    "name": name, "where": where, "doc": None,
                    "doc_kind": None, "deps": [], "has_recipe": False, "recipe": []})
                entry["deps"].extend(dep for dep in deps_part.split() if "$" not in dep)
                if doc and not entry["doc"]:
                    entry["doc"], entry["doc_kind"] = doc, "##"
                elif prev_comment and not entry["doc"]:
                    entry["doc"], entry["doc_kind"] = prev_comment, "comment-above"
                current.append(name)
            prev_comment = None

    @staticmethod
    def _shell_calls(line: str) -> list[str]:
        """Commands make runs while it reads a line: `$(shell x)`, `${shell x}` and `VAR != x`."""
        bang = re.match(r"^\s*(?:(?:export|override)\s+)*[\w.-]+\s*!=\s*(.+)$", line)
        calls = [bang.group(1).strip()] if bang else []
        start = 0
        while opening := re.compile(r"\$([({])\s*shell\s").search(line, start):
            left = opening.group(1)
            right = {"(": ")", "{": "}"}[left]
            depth, cursor = 1, opening.end()
            while cursor < len(line):
                if line[cursor] == left and line[cursor - 1] != "\\":
                    depth += 1
                elif line[cursor] == right and line[cursor - 1] != "\\":
                    depth -= 1
                    if depth == 0:
                        break
                cursor += 1
            calls.append(re.sub(r"\s{2,}", " ", line[opening.end():cursor].strip()))
            start = cursor + 1
        return calls

    # `make marathon 10000`: the Makefile asks which target comes first, then reads the words after it.
    FIRST_GOAL = r"\$\(firstword\s+\$\(MAKECMDGOALS\)\)"
    ASKS_FIRST_GOAL = re.compile(rf"^\s*(?:else\s+)?(ifn?eq)\b(.*{FIRST_GOAL}.*)$", re.M)
    READS_LATER_GOALS = re.compile(r"^[^#\n]*\$\((?:word|wordlist)\s+2\b.*MAKECMDGOALS", re.M)

    def goals(self, words: list[str]) -> list[str]:
        """The words of a make command that name targets, without the arguments of the first one."""
        if len(words) < 2 or not self.READS_LATER_GOALS.search(self.text_all):
            return words
        for kind, condition in self.ASKS_FIRST_GOAL.findall(self.text_all):
            # `ifneq (,$(filter a b,...))` is true for a and b; a plain `ifneq` is true for all others.
            if (kind == "ifneq") == bool(re.search(r"\$\(filter\s", condition)):
                names = re.sub(self.FIRST_GOAL, " ", condition)
                if words[0] in re.findall(r"[\w./-]+", re.sub(r"\$\(filter\s", " ", names)):
                    return words[:1]
        return words

    @property
    def default(self) -> str | None:
        return self.default_goal or self.first_target

    def is_file_target(self, name: str) -> bool:
        if name in self.phony:
            return False
        return "/" in name or bool(re.search(r"\.[A-Za-z0-9]{1,5}$", name))

    def closure(self, name: str) -> set[str]:
        out, todo = set(), [name]
        while todo:
            item = todo.pop()
            if item in out:
                continue
            out.add(item)
            todo.extend(self.targets.get(item, {}).get("deps", []))
        return out


class Docs:
    """Commands and script paths that the docs tell a reader to run."""

    def __init__(self, root: Path):
        self.root = root
        self.primary: list[Path] = self._collect(PRIMARY_DOC_GLOBS)
        primary_set = set(self.primary)
        self.secondary: list[Path] = [p for p in self._collect(SECONDARY_DOC_GLOBS)
                                      if p not in primary_set]
        self.make_mentions: list[dict] = []
        self.script_mentions: list[dict] = []
        self.cargo_mentions: list[dict] = []
        self.env_mentions: list[dict] = []
        self.make_var_mentions: list[dict] = []
        self.link_mentions: list[dict] = []
        self.text: dict[str, str] = {}
        for path in self.primary:
            self._scan(path, "primary")
        for path in self.secondary:
            self._scan(path, "secondary")

    def mentions_name(self, name: str, tier: str | None = None) -> bool:
        """Whether a name appears anywhere in the docs of one tier (or any)."""
        pattern = re.compile(rf"\b{re.escape(name)}\b")
        return any(pattern.search(text) for key, text in self.text.items()
                   if tier is None or key.startswith(tier + ":"))

    def _collect(self, globs) -> list[Path]:
        found: list[Path] = []
        for pattern in globs:
            for path in sorted(self.root.glob(pattern)):
                if not path.is_file() or path.suffix.lower() not in {".md", ".markdown", ".rst", ".txt", ""}:
                    continue
                if any(part in SKIP_DIRS for part in path.relative_to(self.root).parts):
                    continue
                if path not in found:
                    found.append(path)
        return found

    def _scan(self, path: Path, tier: str) -> None:
        rel = str(path.relative_to(self.root))
        text = path.read_text(errors="replace")
        self.text[f"{tier}:{rel}"] = text
        fence_lang: str | None = None
        for number, line in enumerate(text.splitlines(), 1):
            fence = re.match(r"^\s*(```+|~~~+)\s*([\w+-]*)", line)
            if fence:
                fence_lang = None if fence_lang is not None else fence.group(2).lower()
                continue
            chunks: list[str] = []
            if fence_lang is not None:
                if fence_lang in SHELL_FENCES and not line.strip().startswith("#"):
                    chunks.append(re.sub(r"^\s*(?:❯|[$>%])\s+", "", line))
            else:
                chunks.extend(re.findall(r"`([^`]+)`", line))
                self._links(line, path, f"{rel}:{number}", tier)
            for chunk in chunks:
                self._commands(chunk, f"{rel}:{number}", tier)

    def _links(self, line: str, doc: Path, where: str, tier: str) -> None:
        for target in re.findall(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", line):
            if re.match(r"^(?:[a-z][a-z0-9+.-]*:|#|//)", target, re.I) or "{" in target:
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            resolved = (doc.parent / target).resolve()
            if not resolved.is_relative_to(self.root):
                continue
            self.link_mentions.append({"where": where, "tier": tier, "target": target,
                                       "path": str(resolved.relative_to(self.root))})

    MAKE_LONG = {"directory": "C", "file": "f", "makefile": "f", "include-dir": "I", "old-file": "o",
                 "assume-old": "o", "what-if": "W", "new-file": "W", "assume-new": "W",
                 "jobs": "j", "load-average": "l", "max-load": "l"}

    @classmethod
    def _make_args(cls, tokens: list[str]) -> tuple[str | None, str | None, list[str] | None]:
        """The folder, the Makefile and the targets of a make command; targets is None for a template."""
        values: dict[str, str] = {}
        targets: list[str] = []
        todo = list(tokens)
        while todo:
            token = todo.pop(0)
            if token == "-" or '"' in token or "'" in token:
                break
            letter, attached = None, ""
            if token.startswith("--"):
                name, _, attached = token[2:].partition("=")
                letter = cls.MAKE_LONG.get(name)
            elif token.startswith("-"):
                # In a bundle such as `-kj4`, the first option that takes a value ends it.
                bundle = re.match(r"-[^CfIoWjl]*([CfIoWjl])(.*)$", token)
                if bundle:
                    letter, attached = bundle.groups()
            if letter:
                if not attached and todo and (letter not in "jl" or re.fullmatch(r"\d+(\.\d+)?", todo[0])):
                    attached = todo.pop(0)
                values[letter] = attached
                continue
            if token.startswith("-") or "=" in token:
                continue
            if any(mark in token for mark in "<>{}$…") or "..." in token:
                return values.get("C"), values.get("f"), None
            if not TARGET_NAME.match(token):
                break
            targets.append(token)
        return values.get("C"), values.get("f"), targets

    def _commands(self, chunk: str, where: str, tier: str) -> None:
        for match in re.finditer(r"(?:^\s*|[;&|(]\s*)make(?![\w.-])((?:\s+[^\s;&|)#]+)*)", chunk):
            tokens = match.group(1).split()
            directory, makefile, targets = self._make_args(tokens)
            if targets is None:
                continue
            self.make_mentions.append({"where": where, "tier": tier,
                                       "dir": directory, "file": makefile,
                                       "targets": targets or ["(default)"],
                                       "text": ("make" + match.group(1)).strip()})
            for token in tokens:
                variable = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=", token)
                if variable:
                    self.make_var_mentions.append({"where": where, "tier": tier,
                                                   "name": variable.group(1)})
        for match in re.finditer(r"(?:^\s*|[;&|(]\s*)cargo\s+([^;&|)]*)", chunk):
            text = re.split(r"\s#|\s{3,}", match.group(1), maxsplit=1)[0].strip()
            if text:
                self.cargo_mentions.append({"where": where, "tier": tier,
                                            "text": "cargo " + text, "tokens": text.split()})
        if not re.match(r"^\s*make\b", chunk):
            names = set(re.findall(r"(?:^|\s|env\s+|export\s+)([A-Z][A-Z0-9_]{2,})=", chunk))
            names |= set(re.findall(r"\$\{?([A-Z][A-Z0-9_]{2,})\}?", chunk))
            for name in sorted(names):
                if not EnvVars.is_tool_variable(name):
                    self.env_mentions.append({"where": where, "tier": tier, "name": name})
        for token in re.split(r"[\s;&|()]+", chunk):
            token = token.rstrip(".,:")
            if SCRIPT_TOKEN.match(token) and not token.endswith("/"):
                self.script_mentions.append({"where": where, "tier": tier, "path": token})


class Runner:
    """Decides whether it is safe to start make, and runs the dry runs."""

    LAUNCHER = """#!{python} -IS
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, {scripts!r})
from readonly_shell import ReadOnlyShell
sys.exit(ReadOnlyShell({path!r}, {log!r}, {allowed!r}).main(sys.argv))
"""

    def __init__(self, makefile: Makefile, allow_shell: list[str], trust_makefile: bool, no_run: bool):
        self.makefile = makefile
        self.blockers: list[str] = []
        self.refused: list[str] = []
        if no_run:
            self.blockers.append("--no-run given")
        if not shutil.which("make"):
            self.blockers.append("make is not installed")
        if not trust_makefile:
            self.blockers += [f"{escape}; read it, then re-run with --trust-makefile"
                              for escape in makefile.escapes]
        self._folder = tempfile.TemporaryDirectory(prefix="plastic-")
        self.shell = Path(self._folder.name) / "shell"
        self.log = Path(self._folder.name) / "refused"
        self.shell.write_text(self.LAUNCHER.format(
            python=os.path.realpath(sys.executable), scripts=str(Path(__file__).resolve().parent),
            path=os.environ.get("PATH", os.defpath), log=str(self.log), allowed=allow_shell))
        self.shell.chmod(0o700)

    @property
    def allowed(self) -> bool:
        return not self.blockers

    def run(self, target: str, timeout: int, dry: bool = True) -> dict:
        """Asks make for one target. Every command make starts goes through the read-only shell."""
        self.log.write_text("")
        env = {k: v for k, v in os.environ.items()
               if k not in {"MAKEFLAGS", "GNUMAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEFILES"}}
        try:
            done = subprocess.run(["make", "--no-print-directory", *(["-n"] if dry else []),
                                   f"SHELL={self.shell}", "--", target],
                                  cwd=self.makefile.path.parent, env=env, capture_output=True,
                                  text=True, errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "detail": f"no answer in {timeout}s"}
        refused = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.refused += [command for command in refused if command not in self.refused]
        detail = (done.stderr.strip().splitlines() or [""])[-1][:200]
        if done.returncode == 0:
            return {"status": "ok", "detail": "", "stdout": done.stdout, "refused": refused}
        if "No rule to make target" in done.stderr:
            return {"status": "missing", "detail": detail}
        if refused:
            return {"status": "unclear", "detail": f"a command was refused, then: {detail}"}
        return {"status": "fail", "detail": detail}


class Pins:
    """Tool versions the repo pins, so the docs can be checked against them."""

    @staticmethod
    def collect(root: Path) -> list[dict]:
        pins: list[dict] = []

        def add(tool, value, where):
            pins.append({"tool": tool, "version": value, "where": where})

        for name in ("rust-toolchain.toml", "rust-toolchain"):
            path = root / name
            if path.is_file():
                text = path.read_text(errors="replace")
                match = re.search(r'channel\s*=\s*"([^"]+)"', text) or re.match(r"\s*(\S+)", text)
                if match:
                    add("rust", match.group(1), name)
        for cargo in [root / "Cargo.toml", *sorted(root.glob("crates/*/Cargo.toml"))]:
            if cargo.is_file():
                match = re.search(r'^rust-version\s*=\s*"([^"]+)"', cargo.read_text(errors="replace"), re.M)
                if match:
                    add("rust (rust-version)", match.group(1), str(cargo.relative_to(root)))
        tool_versions = root / ".tool-versions"
        if tool_versions.is_file():
            for line in tool_versions.read_text().splitlines():
                parts = line.split()
                if len(parts) >= 2 and not parts[0].startswith("#"):
                    add(parts[0], parts[1], ".tool-versions")
        for name, tool in ((".python-version", "python"), (".nvmrc", "node"), (".node-version", "node")):
            path = root / name
            if path.is_file():
                add(tool, path.read_text().strip(), name)
        package = root / "package.json"
        if package.is_file():
            try:
                engines = json.loads(package.read_text()).get("engines", {})
                for tool, value in engines.items():
                    add(tool, value, "package.json engines")
            except json.JSONDecodeError:
                pass
        pyproject = root / "pyproject.toml"
        if pyproject.is_file():
            match = re.search(r'^requires-python\s*=\s*"([^"]+)"', pyproject.read_text(errors="replace"), re.M)
            if match:
                add("python (requires-python)", match.group(1), "pyproject.toml")
        gomod = root / "go.mod"
        if gomod.is_file():
            match = re.search(r"^go\s+(\S+)", gomod.read_text(), re.M)
            if match:
                add("go", match.group(1), "go.mod")
        return pins

    @staticmethod
    def other_runners(root: Path) -> list[str]:
        found = []
        for name in ("justfile", "Justfile", ".justfile", "Taskfile.yml", "Taskfile.yaml",
                     "Rakefile", "noxfile.py", "tox.ini", "xtask"):
            if (root / name).exists():
                found.append(name)
        package = root / "package.json"
        if package.is_file():
            try:
                scripts = json.loads(package.read_text()).get("scripts", {})
                if scripts:
                    found.append("package.json scripts: " + ", ".join(sorted(scripts)))
            except json.JSONDecodeError:
                pass
        cargo_config = root / ".cargo" / "config.toml"
        if cargo_config.is_file() and "[alias]" in cargo_config.read_text(errors="replace"):
            found.append(".cargo/config.toml [alias]")
        return found

    @staticmethod
    def readme_sections(root: Path) -> list[str]:
        out = []
        wanted = re.compile(r"install|getting started|quick ?start|usage|how to|build|setup|"
                            r"develop|contribut|requirement|prerequisite|run|test|example", re.I)
        for readme in sorted(root.glob("README*")):
            if not readme.is_file():
                continue
            for number, line in enumerate(readme.read_text(errors="replace").splitlines(), 1):
                if line.startswith("#") and wanted.search(line):
                    out.append(f"{readme.name}:{number} {line.strip()}")
        return out


CODE_EXTENSIONS = {".rs", ".py", ".go", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java",
                   ".kt", ".c", ".h", ".cc", ".cpp", ".hpp", ".rb", ".php", ".sh", ".bash",
                   ".zsh", ".ex", ".exs", ".erl", ".toml", ".yaml", ".yml", ".mk", ".env"}
CODE_NAMES = {"Makefile", "GNUmakefile", "makefile", "Dockerfile", "Justfile", "justfile"}
LOCKFILES = ("Cargo.lock", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb",
             "poetry.lock", "uv.lock", "Pipfile.lock", "go.sum", "Gemfile.lock", "composer.lock")
LOCAL_SETUP_FILES = ("rust-toolchain.toml", "rust-toolchain", ".tool-versions", ".python-version",
                     ".nvmrc", ".node-version", ".devcontainer/devcontainer.json", ".env.example",
                     ".cargo/config.toml")


class Code:
    """The repo's source and config text, for 'does anything read this?' checks."""

    def __init__(self, root: Path):
        self.root = root
        self.files: dict[str, str] = {}
        for dirpath, dirnames, filenames in os.walk(root):
            rel_dir = Path(dirpath).relative_to(root)
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and d != "docs"
                           and not (rel_dir == Path(".") and d in {"data", "fixtures"})]
            for name in filenames:
                path = Path(dirpath) / name
                in_bin = rel_dir.parts[:1] in {("bin",), ("scripts",)}
                if path.suffix not in CODE_EXTENSIONS and name not in CODE_NAMES and not in_bin:
                    continue
                try:
                    if path.stat().st_size > 1_000_000:
                        continue
                    self.files[str(path.relative_to(root))] = path.read_text(errors="replace")
                except OSError:
                    continue

    def contains(self, name: str) -> bool:
        pattern = re.compile(rf"\b{re.escape(name)}\b")
        return any(pattern.search(text) for text in self.files.values())


class EnvVars:
    """Env vars the docs name versus the ones the code reads."""

    TOOL_EXACT = {"PATH", "HOME", "USER", "SHELL", "PWD", "TERM", "LANG", "TMPDIR", "EDITOR",
                  "RUSTFLAGS", "RUSTDOCFLAGS", "MAKEFLAGS", "MAKE", "CC", "CXX", "CFLAGS",
                  "LDFLAGS", "PYTHONPATH", "VIRTUAL_ENV", "DISPLAY", "NO_COLOR", "TAG", "VERSION",
                  # set by cargo for build scripts
                  "TARGET", "HOST", "OUT_DIR", "RUSTC", "RUSTDOC", "PROFILE", "OPT_LEVEL",
                  "DEBUG", "NUM_JOBS"}
    TOOL_PREFIXES = ("CARGO_", "RUSTUP_", "RUST_", "GITHUB_", "RUNNER_", "npm_", "NPM_", "PIP_",
                     "UV_", "GIT_", "XDG_", "LC_", "MISE_", "ASDF_")
    READS = (
        r"env::var(?:_os)?\(\s*\"([A-Z][A-Z0-9_]+)\"",
        r"option_env!\(\s*\"([A-Z][A-Z0-9_]+)\"",
        r"\benv\s*=\s*\"([A-Z][A-Z0-9_]+)\"",
        r"os\.environ(?:\.get)?[\[(]\s*[\"']([A-Z][A-Z0-9_]+)",
        r"os\.getenv\(\s*[\"']([A-Z][A-Z0-9_]+)",
        r"process\.env\.([A-Z][A-Z0-9_]+)",
        r"process\.env\[\s*[\"']([A-Z][A-Z0-9_]+)",
        r"import\.meta\.env\.([A-Z][A-Z0-9_]+)",
        r"os\.(?:Getenv|LookupEnv)\(\s*\"([A-Z][A-Z0-9_]+)\"",
        r"System\.getenv\(\s*\"([A-Z][A-Z0-9_]+)\"",
        r"\$\{([A-Z][A-Z0-9_]+):[-=]",
        r"(?i:env)\w*\s*:\s*&(?:'static\s+)?str\s*=\s*\"([A-Z][A-Z0-9]*_[A-Z0-9_]+)\"",
    )

    @classmethod
    def is_tool_variable(cls, name: str) -> bool:
        return name in cls.TOOL_EXACT or name.startswith(cls.TOOL_PREFIXES)

    @classmethod
    def read_in_code(cls, code: Code) -> dict[str, str]:
        found: dict[str, str] = {}
        for rel, text in code.files.items():
            if rel.startswith(".github/"):
                continue
            for pattern in cls.READS:
                for match in re.finditer(pattern, text):
                    name = match.group(1)
                    if not cls.is_tool_variable(name) and name not in found:
                        line = text.count("\n", 0, match.start()) + 1
                        found[name] = f"{rel}:{line}"
        return found


class Git:
    """Which files git tracks: a file on disk that git ignores never reaches a fresh clone."""

    def __init__(self, root: Path):
        self.root = root
        self.tracked: set[str] | None = None
        if not shutil.which("git"):
            return
        # Ask git, do not look for .git: a workspace member has none of its own.
        top = self._run("rev-parse", "--show-toplevel")
        files = self._run("ls-files", "-z")
        if top.returncode != 0 or files.returncode != 0:
            return
        tracked = set(filter(None, files.stdout.split("\0")))
        # A folder that merely sits inside some other repo tells us nothing.
        if tracked or Path(top.stdout.strip()).resolve() == root:
            self.tracked = tracked

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        """Git, without the programs that the audited repo's own config can name."""
        return subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
                               "-c", "safe.bareRepository=explicit", "-C", str(self.root), *args],
                              env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}, capture_output=True, text=True)

    def is_tracked(self, rel: str) -> bool | None:
        if self.tracked is None:
            return None
        rel = rel.rstrip("/")
        if rel in {"", "."}:
            return True
        return rel in self.tracked or any(path.startswith(rel + "/") for path in self.tracked)

    def why_ignored(self, rel: str) -> str | None:
        done = self._run("check-ignore", "-v", "--no-index", "--", rel)
        if done.returncode != 0 or not done.stdout.strip():
            return None
        source = done.stdout.split("\t", 1)[0]
        return source.replace(str(Path.home()), "~")


class Siblings:
    """Paths that leave the repo: they work only where a sibling checkout exists."""

    PATH_IN_SCRIPT = re.compile(r"(?<![\w/.~-])((?:\.\./)+[\w.-]+(?:/[\w.-]+)*)")
    # `$(dirname "$0")/../x` and `${BASH_SOURCE%/*}/../x` start at the script, not where it runs.
    FROM_SCRIPT = re.compile(r"(?:dirname\s[^)]*\)|%/\*\})\"?/((?:\.\./)+[\w.-]+(?:/[\w.-]+)*)")

    @classmethod
    def collect(cls, root: Path, makefile: "Makefile | None") -> list[dict]:
        hits: list[dict] = []
        scripts = []
        if makefile:
            scripts.append(makefile.path)
        for folder in ("bin", "scripts"):
            base = root / folder
            if base.is_dir():
                scripts += [p for p in sorted(base.rglob("*")) if p.is_file() and p.stat().st_size < 512_000]
        for path in scripts:
            for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                found = [(match.group(1), path.parent) for match in cls.FROM_SCRIPT.finditer(line)]
                for match in cls.PATH_IN_SCRIPT.finditer(line):
                    # Scripts normally run from the repo root. One that runs in its own
                    # folder shows itself by naming a folder or file of the repo.
                    beside = (path.parent / match.group(1)).resolve()
                    top = beside.relative_to(root).parts[:1] if beside.is_relative_to(root) else ()
                    if not (top and (top[0] in SKIP_DIRS or (root / top[0]).exists())):
                        found.append((match.group(1), root))
                for name, base in found:
                    resolved = (base / name).resolve()
                    if not resolved.is_relative_to(root):
                        hits.append({"where": f"{path.relative_to(root)}:{number}", "path": name,
                                     "exists_here": resolved.exists(), "kind": "script"})
        manifests = [p for p in root.rglob("Cargo.toml")
                     if not SKIP_DIRS.intersection(p.relative_to(root).parts) and len(p.relative_to(root).parts) <= 3]
        manifests += [p for p in (root / "package.json", root / "pyproject.toml") if p.is_file()]
        for path in manifests:
            for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                for value in re.findall(r"path\s*=\s*\"([^\"]+)\"|\"(?:file|link):([^\"]+)\"", line):
                    target = value[0] or value[1]
                    resolved = (path.parent / target).resolve()
                    if target and not resolved.is_relative_to(root):
                        hits.append({"where": f"{path.relative_to(root)}:{number}", "path": target,
                                     "exists_here": resolved.exists(), "kind": "dependency"})
        return hits


class Cargo:
    """Checks documented cargo commands against `cargo metadata`, which never builds."""

    BUILTIN = {"build", "b", "check", "c", "clean", "doc", "d", "new", "init", "add", "remove",
               "run", "r", "test", "t", "bench", "update", "search", "publish", "install",
               "uninstall", "tree", "metadata", "fmt", "clippy", "fix", "rustc", "rustdoc",
               "package", "vendor", "fetch", "generate-lockfile", "locate-project", "login",
               "logout", "owner", "yank", "help", "version", "pkgid", "report", "config", "info"}
    TARGET_FLAGS = {"--example": "example", "--bin": "bin", "--test": "test", "--bench": "bench"}
    VALUE_FLAGS = {"-p", "--package", "--features", "-F", "--manifest-path", "--target", "-j",
                   "--jobs", "--profile", "--target-dir", "--color", "--message-format", "--exclude"}

    def __init__(self, root: Path, no_run: bool):
        self.root = root
        self.meta: dict | None = None
        self.blocker: str | None = None
        self.aliases: set[str] = set()
        config = root / ".cargo" / "config.toml"
        if config.is_file():
            alias_block = re.search(r"^\[alias\]\s*$(.*?)(?=^\[|\Z)", config.read_text(errors="replace"), re.M | re.S)
            if alias_block:
                self.aliases = set(re.findall(r"^\s*([\w-]+)\s*=", alias_block.group(1), re.M))
        if not (root / "Cargo.toml").is_file():
            self.blocker = "no Cargo.toml"
        elif no_run:
            self.blocker = "--no-run given"
        elif not shutil.which("cargo"):
            self.blocker = "cargo is not installed"
        else:
            try:
                # From an empty folder: in the repo, rust-toolchain.toml and .cargo/config.toml
                # could choose which program `cargo` is, or make rustup download one.
                with tempfile.TemporaryDirectory(prefix="plastic-") as neutral:
                    done = subprocess.run(["cargo", "metadata", "--no-deps", "--format-version", "1", "--offline",
                                           "--manifest-path", str(root / "Cargo.toml")],
                                          cwd=neutral, capture_output=True, text=True, timeout=60)
                if done.returncode == 0:
                    self.meta = json.loads(done.stdout)
                else:
                    self.blocker = "cargo metadata failed: " + (done.stderr.strip().splitlines() or [""])[-1][:160]
            except (subprocess.TimeoutExpired, json.JSONDecodeError) as error:
                self.blocker = f"cargo metadata failed: {error}"

    @property
    def members(self) -> list[dict]:
        if not self.meta:
            return []
        ids = set(self.meta.get("workspace_members", []))
        return [pkg for pkg in self.meta["packages"] if pkg["id"] in ids]

    @property
    def root_package(self) -> dict | None:
        manifest = str((self.root / "Cargo.toml").resolve())
        return next((pkg for pkg in self.members if str(Path(pkg["manifest_path"]).resolve()) == manifest), None)

    def has_binary(self) -> bool:
        return any("bin" in target["kind"] for pkg in self.members for target in pkg["targets"])

    @staticmethod
    def feature_names(pkg: dict) -> set[str]:
        names = set(pkg.get("features", {}))
        names |= {dep.get("rename") or dep["name"] for dep in pkg.get("dependencies", []) if dep.get("optional")}
        return names

    @staticmethod
    def enabled(pkg: dict, listed: list[str], all_features: bool, no_default: bool) -> set[str]:
        features = pkg.get("features", {})
        if all_features:
            return set(features) | Cargo.feature_names(pkg)
        todo = list(listed) + ([] if no_default or "default" not in features else ["default"])
        out: set[str] = set()
        while todo:
            feature = todo.pop()
            if feature in out:
                continue
            out.add(feature)
            for item in features.get(feature, []):
                if not item.startswith("dep:") and "/" not in item:
                    todo.append(item)
        return out

    def check(self, mention: dict, makefile: "Makefile | None") -> dict:
        tokens = [t.strip("\"'") for t in mention["tokens"]]
        if tokens and tokens[0].startswith("+"):
            tokens = tokens[1:]
        if not tokens or any(mark in " ".join(tokens) for mark in "<>{}…"):
            return {}
        sub = tokens[0]
        if sub == "make":
            if not (self.root / "Makefile.toml").is_file():
                return {"problem": "`cargo make` needs a Makefile.toml (cargo-make); the repo has none"}
            return {"tool": "cargo-make"}
        if sub == "xtask" and "xtask" not in self.aliases and not (self.root / "xtask").exists():
            return {"problem": "`cargo xtask` needs an xtask alias or folder; the repo has neither"}
        if sub not in self.BUILTIN and sub not in self.aliases:
            return {"tool": f"cargo-{sub}"}
        if sub in {"install"}:
            rest = [t for t in tokens[1:] if not t.startswith("-")]
            return {"tool_install": rest[0]} if rest and "--path" not in tokens else {}
        if sub not in {"run", "r", "test", "t", "build", "b", "check", "c", "bench", "clippy", "doc", "d", "rustc"}:
            return {}
        if not self.meta:
            return {}
        options: dict[str, list[str]] = {"package": [], "features": [], "targets": []}
        flags: set[str] = set()
        index = 1
        while index < len(tokens):
            token = tokens[index]
            if token == "--":
                break
            value = None
            if "=" in token and token.startswith("--"):
                token, value = token.split("=", 1)
            if token in self.TARGET_FLAGS or token in self.VALUE_FLAGS:
                if value is None:
                    index += 1
                    value = tokens[index] if index < len(tokens) else ""
                if token in self.TARGET_FLAGS:
                    options["targets"].append((self.TARGET_FLAGS[token], value))
                elif token in {"-p", "--package"}:
                    options["package"].append(value)
                elif token in {"--features", "-F"}:
                    options["features"] += [f for f in re.split(r"[,\s]+", value) if f]
                elif token == "--manifest-path":
                    return {}
            elif token.startswith("-"):
                flags.add(token)
            index += 1
        problems: list[str] = []
        notes: list[str] = []
        if options["package"]:
            packages = [pkg for pkg in self.members if pkg["name"] in options["package"]]
            for name in options["package"]:
                if not any(pkg["name"] == name for pkg in self.members):
                    problems.append(f"no workspace member named `{name}`")
        else:
            root_pkg = self.root_package
            packages = [root_pkg] if root_pkg else self.members
        all_features = "--all-features" in flags
        no_default = "--no-default-features" in flags
        own: list[str] = []
        for feature in options["features"]:
            name, slash, inner = feature.partition("/")
            if not slash:
                own.append(feature)
                if packages and not any(feature in self.feature_names(pkg) for pkg in packages):
                    problems.append(f"no feature `{feature}`")
                continue
            # `name/inner` turns on a feature of a dependency or of another member.
            name = name.rstrip("?")
            member = next((pkg for pkg in self.members if pkg["name"] == name), None)
            if member:
                if inner not in self.feature_names(member):
                    problems.append(f"no feature `{inner}` in `{name}`")
                elif member in packages:
                    own.append(inner)
            elif packages and not any(name == (dep.get("rename") or dep["name"])
                                      for pkg in packages for dep in pkg.get("dependencies", [])):
                problems.append(f"no dependency or workspace member named `{name}`")
        for kind, name in options["targets"]:
            if not name or name.startswith("-"):
                continue
            owners = [pkg for pkg in packages if any(kind in t["kind"] and t["name"] == name for t in pkg["targets"])]
            if not owners:
                problems.append(f"no {kind} target named `{name}`")
                continue
            pkg = owners[0]
            target = next(t for t in pkg["targets"] if kind in t["kind"] and t["name"] == name)
            needed = set(target.get("required-features", []))
            missing = needed - self.enabled(pkg, own, all_features, no_default)
            if missing:
                problems.append(f"{kind} `{name}` needs features {sorted(missing)}, not enabled by this command")
        if sub in {"run", "r"} and not options["targets"] and "--example" not in flags and packages:
            bins = [t for pkg in packages for t in pkg["targets"] if "bin" in t["kind"]]
            if not bins:
                problems.append("`cargo run` needs a binary target; this package has none")
            elif len(bins) > 1 and not any(pkg.get("default_run") for pkg in packages):
                problems.append("several binaries and no default-run; `cargo run` needs `--bin`")
        if sub in {"test", "t"} and not own and not all_features and makefile and "test" in makefile.targets:
            recipe = " ".join(makefile.targets["test"]["recipe"])
            if "--features" in recipe or "--all-features" in recipe:
                notes.append(f"runs default features only; `make test` runs `{recipe.strip()[:120]}`")
        return {"problems": problems, "notes": notes}


class Report:
    """Joins the parts and prints them."""

    def __init__(self, root: Path, allow_shell: list[str], trust_makefile: bool, no_run: bool, timeout: int):
        self.root = root
        self._drop_repo_programs()
        listing = set(os.listdir(root))
        paths = [root / name for name in MAKEFILE_NAMES if name in listing and (root / name).is_file()]
        self.makefile = Makefile(paths[0], root) if paths else None
        self.sub_makefiles = sorted(
            str(p.relative_to(root)) for p in root.glob("*/Makefile")
            if not any(part in SKIP_DIRS for part in p.relative_to(root).parts))
        self.docs = Docs(root)
        self.pins = Pins.collect(root)
        self.runners = Pins.other_runners(root)
        self.sections = Pins.readme_sections(root)
        self.bin_abs_paths = self._script_abs_paths()
        self.runner = Runner(self.makefile, allow_shell, trust_makefile, no_run) if self.makefile else None
        self.dry_runs: dict[str, dict] = {}
        self.help_output: str | None = None
        self.help_problem: str | None = None
        self.help_listed: set[str] = set()
        if self.makefile and self.runner.allowed:
            self._run_make(timeout)
        self.code = Code(root)
        self.git = Git(root)
        self.cargo = Cargo(root, no_run)
        self.siblings = Siblings.collect(root, self.makefile)

    def _drop_repo_programs(self) -> None:
        """Takes `./bin` and the like off PATH, so that no program of the repo stands in for a real one."""
        os.environ["PATH"] = os.pathsep.join(
            entry for entry in os.environ.get("PATH", os.defpath).split(os.pathsep)
            if os.path.isabs(entry) and not Path(entry).resolve().is_relative_to(self.root))

    def _extra(self) -> dict:
        """Checks beyond make: cargo commands, env vars, links, tracked files, lockfiles."""
        cargo_checks, tools, tool_installs = [], {}, []
        for mention in self.docs.cargo_mentions:
            result = self.cargo.check(mention, self.makefile)
            if result.get("problem"):
                result = {"problems": [result["problem"]]}
            for problem in result.get("problems", []):
                cargo_checks.append({**mention, "kind": "problem", "detail": problem})
            for note in result.get("notes", []):
                cargo_checks.append({**mention, "kind": "note", "detail": note})
            if result.get("tool"):
                tools.setdefault(result["tool"], []).append(mention["where"])
            if result.get("tool_install"):
                tool_installs.append({"where": mention["where"], "crate": result["tool_install"]})
        for entry in cargo_checks:
            entry.pop("tokens", None)
        documented_env: dict[str, list[str]] = {}
        for mention in self.docs.env_mentions:
            documented_env.setdefault(mention["name"], []).append(f"{mention['where']} ({mention['tier']})")
        env_not_read = [{"name": name, "where": places}
                        for name, places in sorted(documented_env.items())
                        if not self.code.contains(name)
                        and not (self.makefile and re.search(rf"\b{name}\b", self.makefile.text_all))]
        read = EnvVars.read_in_code(self.code)
        env_hidden = [{"name": name, "read_at": where,
                       "only_in_other_docs": self.docs.mentions_name(name, "secondary")}
                      for name, where in sorted(read.items())
                      if not self.docs.mentions_name(name, "primary")]
        make_vars_unused = []
        if self.makefile:
            for mention in self.docs.make_var_mentions:
                if not re.search(rf"\$[({{]{mention['name']}[)}}:]|^\s*(?:export\s+|override\s+)?{mention['name']}\s*[?:+!]?=",
                                 self.makefile.text_all, re.M) \
                        and not self.code.contains(mention["name"]):  # make exports it to the recipe
                    make_vars_unused.append(mention)
        links = []
        for mention in self.docs.link_mentions:
            exists = (self.root / mention["path"]).exists()
            tracked = self.git.is_tracked(mention["path"]) if exists else None
            if not exists or tracked is False:
                links.append({**mention, "exists": exists, "tracked": tracked,
                              "ignored_by": self.git.why_ignored(mention["path"]) if exists else None})
        untracked_setup = []
        for rel in LOCAL_SETUP_FILES:
            if (self.root / rel).exists() and self.git.is_tracked(rel) is False:
                untracked_setup.append({"path": rel, "ignored_by": self.git.why_ignored(rel)})
        lockfiles = [{"path": name, "tracked": self.git.is_tracked(name),
                      "ignored_by": self.git.why_ignored(name) if self.git.is_tracked(name) is False else None}
                     for name in LOCKFILES if (self.root / name).exists()]
        return {
            "cargo_blocker": self.cargo.blocker,
            "cargo_has_binary": self.cargo.has_binary() if self.cargo.meta else None,
            "cargo_checks": cargo_checks,
            "assumed_tools": {tool: places for tool, places in sorted(tools.items())},
            "tool_installs_in_docs": tool_installs,
            "env_documented_not_read": env_not_read,
            "env_read_not_documented": env_hidden,
            "make_vars_docs_set_but_unused": make_vars_unused,
            "doc_links_broken_or_untracked": links,
            "setup_files_not_tracked": untracked_setup,
            "lockfiles": lockfiles,
            "paths_outside_repo": self.siblings,
            "git_available": self.git.tracked is not None,
        }

    def _script_abs_paths(self) -> list[dict]:
        hits = []
        for folder in ("bin", "scripts"):
            base = self.root / folder
            if not base.is_dir():
                continue
            for path in sorted(base.rglob("*")):
                if path.is_file() and path.stat().st_size < 512_000:
                    for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                        for match in ABS_PATH.finditer(line):
                            hits.append({"where": f"{path.relative_to(self.root)}:{number}",
                                         "path": match.group(1)})
        return hits

    def _run_make(self, timeout: int) -> None:
        makefile = self.makefile
        if "help" in makefile.targets:
            result = self.runner.run("help", timeout, dry=False)
            # Help that lost a line to a refusal would make listed targets look hidden. Refusals
            # while make reads the Makefile happen for every target, so they do not count.
            reading = self.runner.run(makefile.path.name, timeout).get("refused", [])
            if result["status"] == "ok" and set(result["refused"]) <= set(reading):
                self.help_output = re.sub(r"\x1b(?:\[[0-9;?]*[A-Za-z]|\([A-Z0-9])", "", result["stdout"])
            else:
                self.help_problem = result["detail"] or "it needs a command that the read-only shell refused"
            if self.help_output:
                for name in makefile.targets:
                    if re.search(rf"^\W*(?:make\s+)?{re.escape(name)}(?=\s|:|$)", self.help_output, re.M):
                        self.help_listed.add(name)
        names = [name for name in makefile.targets if not makefile.is_file_target(name)]
        for mention in self.docs.make_mentions:
            if not mention["dir"] and not mention["file"]:
                names += [name for name in makefile.goals(mention["targets"])
                          if name != "(default)" and name not in makefile.targets]
        for name in dict.fromkeys(names):
            result = self.runner.run(name, timeout)
            self.dry_runs[name] = {"status": result["status"], "detail": result["detail"]}

    def data(self) -> dict:
        makefile = self.makefile
        mentioned: dict[str, list[str]] = {}
        broken: list[dict] = []
        seen: set[tuple] = set()
        for mention in self.docs.make_mentions:
            if mention["file"]:
                other = (self.root / (mention["dir"] or ".") / mention["file"])
                if not other.is_file():
                    broken.append({**mention, "target": mention["file"], "why": f"no file {mention['file']}"})
                    continue
                parsed = Makefile(other.resolve(), self.root)
                for name in parsed.goals(mention["targets"]):
                    if name != "(default)" and name not in parsed.targets:
                        broken.append({**mention, "target": name, "why": f"not defined in {mention['file']}"})
                continue
            if mention["dir"]:
                sub = self.root / mention["dir"]
                exists = any((sub / name).is_file() for name in MAKEFILE_NAMES)
                if not exists:
                    broken.append({**mention, "why": f"no Makefile in {mention['dir']}"})
                continue
            for name in makefile.goals(mention["targets"]) if makefile else mention["targets"]:
                if name == "(default)":
                    if not makefile:
                        broken.append({**mention, "why": "no Makefile"})
                    continue
                mentioned.setdefault(name, []).append(f"{mention['where']} ({mention['tier']})")
                defined = makefile is not None and name in makefile.targets
                dry = self.dry_runs.get(name, {})
                if not defined and dry.get("status") != "ok" and (mention["where"], name) not in seen:
                    seen.add((mention["where"], name))
                    why = "target not defined" if not dry else f"target not defined; make -n: {dry['status']}"
                    broken.append({**mention, "target": name, "why": why})
        # Build outputs (./target/release/x) are made by a build, not shipped.
        missing_scripts = [m for m in self.docs.script_mentions
                           if not (self.root / m["path"]).exists()
                           and not SKIP_DIRS.intersection(Path(m["path"]).parts)]
        targets = []
        if makefile:
            for name, entry in makefile.targets.items():
                targets.append({
                    "name": name,
                    "where": entry["where"],
                    "phony": name in makefile.phony,
                    "file_target": makefile.is_file_target(name),
                    "doc": entry["doc"],
                    "doc_kind": entry["doc_kind"],
                    "in_help": (name in self.help_listed) if self.help_output is not None else None,
                    "doc_mentions": mentioned.get(name, []),
                    "dry_run": self.dry_runs.get(name),
                    "deps": entry["deps"],
                    "alias_of": entry["deps"] if not entry["has_recipe"] and entry["deps"] else None,
                })
        undocumented = [t["name"] for t in targets
                        if not t["file_target"] and not t["doc"] and not t["doc_mentions"]
                        and not (t["alias_of"] and len(t["alias_of"]) == 1)]
        return {
            "repo": str(self.root),
            "makefile": str(makefile.path.relative_to(self.root)) if makefile else None,
            "includes": makefile.includes if makefile else [],
            "sub_makefiles": self.sub_makefiles,
            "default_target": makefile.default if makefile else None,
            "has_help": bool(makefile and "help" in makefile.targets),
            "make_ran": bool(self.runner and self.runner.allowed),
            "make_blockers": self.runner.blockers if self.runner else ["no Makefile"],
            "help_problem": self.help_problem,
            "refused_commands": self.runner.refused if self.runner else [],
            "targets": targets,
            "undocumented_targets": undocumented,
            "broken_promises": broken,
            "missing_scripts": missing_scripts,
            "variables": makefile.variables if makefile else [],
            "shell_calls": makefile.shell_calls if makefile else [],
            "absolute_paths": (makefile.abs_paths if makefile else []) + self.bin_abs_paths,
            "pins": self.pins,
            "other_runners": self.runners,
            "readme_sections": self.sections,
            "docs_scanned": {"primary": [str(p.relative_to(self.root)) for p in self.docs.primary],
                             "secondary_count": len(self.docs.secondary)},
            **self._extra(),
        }

    @staticmethod
    def _grouped(title: str, items: list[dict], key) -> list[str]:
        groups: dict[str, list[str]] = {}
        for item in items:
            groups.setdefault(key(item), []).append(item["where"])
        lines = ["", f"## {title}", ""]
        ordered = sorted(groups.items())
        for name, places in ordered[:15]:
            more = f" (+{len(places) - 1} more)" if len(places) > 1 else ""
            lines.append(f"- `{name}` — {places[0]}{more}")
        if len(ordered) > 15:
            lines.append(f"- … {len(ordered) - 15} more (use --json for all)")
        return lines if groups else lines + ["- none"]

    @staticmethod
    def markdown(data: dict) -> str:
        out = [f"# Front-door inventory: {data['repo']}", ""]
        out.append(f"- Makefile: `{data['makefile']}`" if data["makefile"] else "- Makefile: **none**")
        out.append(f"- Default target: `{data['default_target']}`")
        out.append(f"- help target: {'yes' if data['has_help'] else '**no**'}")
        if data["includes"]:
            out.append(f"- Includes: {', '.join(data['includes'])}")
        if data["sub_makefiles"]:
            out.append(f"- Other Makefiles: {', '.join(data['sub_makefiles'])}")
        out.append(f"- make ran (help + dry runs): {'yes' if data['make_ran'] else 'no'}")
        for blocker in data["make_blockers"]:
            out.append(f"  - not run: {blocker}")
        if data["help_problem"]:
            out.append(f"  - `make help` output not used: {data['help_problem']}")
        out.append(f"- Primary docs scanned: {', '.join(data['docs_scanned']['primary']) or 'none'}"
                   f"; secondary docs: {data['docs_scanned']['secondary_count']}")
        out += ["", "## Targets", "",
                "| Target | Doc | In help | Doc mentions | Dry run |",
                "|---|---|---|---|---|"]
        for target in data["targets"]:
            if target["file_target"]:
                continue
            doc = f"{target['doc']} ({target['doc_kind']})" if target["doc"] else "—"
            help_cell = {True: "yes", False: "no", None: "n/a"}[target["in_help"]]
            mentions = len(target["doc_mentions"])
            primary = sum("(primary)" in m for m in target["doc_mentions"])
            mention_cell = f"{mentions} ({primary} primary)" if mentions else "—"
            dry = target["dry_run"]
            dry_cell = "not run" if not dry else (dry["status"] + (f": {dry['detail']}" if dry.get("detail") else ""))
            out.append(f"| `{target['name']}` | {doc.replace('|', '/')} | {help_cell} | {mention_cell} | {dry_cell.replace('|', '/')} |")
        out += ["", "## Undocumented targets (no ## comment, no comment above, no doc mention)", ""]
        out += [f"- `{name}`" for name in data["undocumented_targets"]] or ["- none"]
        out += ["", "## Broken promises in primary docs (a newcomer reads these)", ""]
        primary = [b for b in data["broken_promises"] if b["tier"] == "primary"]
        out += [f"- {b['where']}: `{b['text']}` — {b['why']}" for b in primary] or ["- none"]
        out += Report._grouped("Broken promises in other docs (may be plans or history; check before reporting)",
                               [b for b in data["broken_promises"] if b["tier"] == "secondary"],
                               lambda b: b.get("target") or b["text"])
        out += ["", "## Scripts named in primary docs that do not exist", ""]
        out += [f"- {m['where']}: `{m['path']}`" for m in data["missing_scripts"] if m["tier"] == "primary"] or ["- none"]
        out += Report._grouped("Scripts named in other docs that do not exist",
                               [m for m in data["missing_scripts"] if m["tier"] == "secondary"],
                               lambda m: m["path"])
        out += ["", "## Machine-specific absolute paths", ""]
        out += [f"- {a['where']}: `{a['path']}`" for a in data["absolute_paths"]] or ["- none"]
        out += ["", "## $(shell ...) calls (run whenever make parses the file)", ""]
        out += [f"- {s['where']}: `{s['command']}`" for s in data["shell_calls"]] or ["- none"]
        out += ["", "## Commands make asked for that were not run (they might write)", ""]
        out += [f"- `{command}`" for command in data["refused_commands"]] or ["- none"]
        out += ["", "## Variables", ""]
        overridable = [v["name"] for v in data["variables"] if v["op"] == "?="]
        fixed = [v["name"] for v in data["variables"] if v["op"] != "?="]
        out.append(f"- `?=` (environment can set): {', '.join(overridable) or 'none'}")
        out.append(f"- other (only `make VAR=x` can set): {', '.join(fixed) or 'none'}")
        out += ["", "## Tool pins", ""]
        out += [f"- {p['tool']}: `{p['version']}` ({p['where']})" for p in data["pins"]] or ["- none"]
        out += ["", "## Other task runners", ""]
        out += [f"- {r}" for r in data["other_runners"]] or ["- none"]
        out += ["", "## README sections about install and use", ""]
        out += [f"- {s}" for s in data["readme_sections"]] or ["- none"]
        out += Report._extra_markdown(data)
        return "\n".join(out) + "\n"

    @staticmethod
    def _extra_markdown(data: dict) -> list[str]:
        out = ["", "## Cargo commands in docs that cannot work as written", ""]
        if data["cargo_blocker"] and data["cargo_blocker"] != "no Cargo.toml":
            out.append(f"- not checked: {data['cargo_blocker']}")
        problems = [c for c in data["cargo_checks"] if c["kind"] == "problem"]
        out += [f"- {c['where']}: `{c['text']}` — {c['detail']}" for c in problems if c["tier"] == "primary"] or ["- none in primary docs"]
        out += Report._grouped("Cargo command problems in other docs", [c for c in problems if c["tier"] == "secondary"],
                               lambda c: f"{c['text'][:70]} — {c['detail']}")
        notes = [c for c in data["cargo_checks"] if c["kind"] == "note" and c["tier"] == "primary"]
        out += ["", "## Cargo commands in primary docs that do less than the Makefile", ""]
        out += [f"- {c['where']}: `{c['text']}` — {c['detail']}" for c in notes] or ["- none"]
        out += ["", "## Tools the docs assume (third-party cargo subcommands)", ""]
        out += [f"- `{tool}` — {places[0]}" + (f" (+{len(places) - 1} more)" if len(places) > 1 else "")
                for tool, places in data["assumed_tools"].items()] or ["- none"]
        out += ["", "## Env vars the primary docs set that nothing in the repo reads", ""]
        primary_env = [e for e in data["env_documented_not_read"] if any("(primary)" in w for w in e["where"])]
        out += [f"- `{e['name']}` — {next(w for w in e['where'] if '(primary)' in w)}" for e in primary_env] or ["- none"]
        others = len(data["env_documented_not_read"]) - len(primary_env)
        if others:
            out.append(f"- ({others} more named only in other docs; see --json)")
        out += ["", "## Env vars the code reads that the primary docs never name (hidden knobs)", ""]
        out += [f"- `{e['name']}` — read at {e['read_at']}" + (" (named only in other docs)" if e["only_in_other_docs"] else "")
                for e in data["env_read_not_documented"]] or ["- none"]
        out += ["", "## Make variables the docs set that the Makefile never uses", ""]
        out += [f"- `{m['name']}` — {m['where']} ({m['tier']})" for m in data["make_vars_docs_set_but_unused"]] or ["- none"]
        out += ["", "## Doc links to files that are missing or that git does not track", ""]
        for link in data["doc_links_broken_or_untracked"]:
            state = "missing" if not link["exists"] else f"not tracked by git (ignored by {link['ignored_by'] or 'unknown'})"
            out.append(f"- {link['where']} ({link['tier']}): `{link['target']}` — {state}")
        if not data["doc_links_broken_or_untracked"]:
            out.append("- none")
        out += ["", "## Setup files on disk that a fresh clone will not have", ""]
        out += [f"- `{s['path']}` — ignored by {s['ignored_by'] or 'nothing (just never added)'}"
                for s in data["setup_files_not_tracked"]] or ["- none" if data["git_available"] else "- not checked: no git repo"]
        out += ["", "## Lockfiles", ""]
        out += [f"- `{l['path']}` — " + ("not checked: git could not say" if l["tracked"] is None else
                                          "tracked" if l["tracked"] else
                                          f"**not tracked** (ignored by {l['ignored_by'] or 'nothing'})")
                for l in data["lockfiles"]] or ["- none"]
        if data["cargo_has_binary"]:
            out.append("- (the workspace builds a binary: an app should track its lockfile)")
        out += ["", "## Paths that leave the repo (need a sibling checkout)", ""]
        out += [f"- {s['where']}: `{s['path']}` ({s['kind']}; {'exists on this machine' if s['exists_here'] else 'missing on this machine'})"
                for s in data["paths_outside_repo"]] or ["- none"]
        return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", nargs="?", default=".")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--no-run", action="store_true", help="parse only; never start make")
    parser.add_argument("--allow-shell", action="append", default=[], metavar="CMD",
                        help="let make run exactly this command, as the report printed it (repeatable)")
    parser.add_argument("--trust-makefile", action="store_true",
                        help="start make even when the Makefile could get around the read-only shell")
    parser.add_argument("--timeout", type=int, default=30, help="seconds per make call (default 30)")
    args = parser.parse_args()
    root = Path(args.repo).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    report = Report(root, args.allow_shell, args.trust_makefile, args.no_run, args.timeout)
    data = report.data()
    print(json.dumps(data, indent=2) if args.json else Report.markdown(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
