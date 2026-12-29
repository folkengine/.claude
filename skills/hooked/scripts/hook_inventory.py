#!/usr/bin/env python3
"""Read-only inventory of Claude Code hooks, for the /hooked skill.

It answers four questions that are tedious and error-prone to answer by hand:

1. Which hooks are registered, where, on which event and matcher?
2. Does each registered command point at a file that exists and can run?
3. Which hook scripts sit on disk but are registered nowhere?
4. Which skills and instruction files *say* they rely on a hook, and is that
   hook really registered?

It also lists "rule signals": lines in the target files whose wording often
marks a rule that a hook could enforce. Those are leads to read, not findings.

The script never writes, never runs a hook command, and uses only the Python
standard library.

Usage:
    hook_inventory.py [--project DIR] [--home DIR] [--json] [TARGET ...]

TARGET is a file or a folder (a skill folder, a CLAUDE.md, a command file).
With no TARGET, the project's instruction files are scanned for signals.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

# Event names this script knows. A name outside this list is still reported;
# it is only marked so that a typo (which silently never fires) stands out.
KNOWN_EVENTS = (
    "PreToolUse",
    "PostToolUse",
    "PostToolUseFailure",
    "PermissionRequest",
    "PermissionDenied",
    "UserPromptSubmit",
    "UserPromptExpansion",
    "PreSkillShellCommand",
    "PostToolBatch",
    "MessageDisplay",
    "Interrupt",
    "DirectoryAdded",
    "PreModelSwitch",
    "PostModelSwitch",
    "Notification",
    "Stop",
    "StopFailure",
    "SubagentStart",
    "SubagentStop",
    "SessionStart",
    "SessionEnd",
    "PreCompact",
    "PostCompact",
    "Setup",
    "InstructionsLoaded",
    "ConfigChange",
    "CwdChanged",
    "FileChanged",
    "WorktreeCreate",
    "WorktreeRemove",
    "TaskCreated",
    "TaskCompleted",
    "TeammateIdle",
    "Elicitation",
    "ElicitationResult",
)

# Events that fire many times in one turn. A slow handler here is paid often.
HOT_EVENTS = ("PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest")

MANAGED_SETTINGS = (
    "/Library/Application Support/ClaudeCode/managed-settings.json",
    "/etc/claude-code/managed-settings.json",
)

# Programs that run a script file, and the flags that mean "the next word is code".
SHELLS_AND_PYTHON = {"bash", "sh", "zsh", "dash", "python", "python3"}
OTHER_INTERPRETERS = {"node", "ruby", "perl"}
INLINE_CODE_FLAG = re.compile(r"-[A-Za-z]*c")
INLINE_CODE_FLAG_OTHER = re.compile(r"-[A-Za-z]*[ep]|--eval|--print")
VALUE_FLAGS = {"-W", "-X", "-r", "--require", "--import", "--loader", "-o", "-O", "-I"}
# These find or fetch the real program themselves.
RUNNERS = {"npx", "bunx", "uvx", "pnpm", "yarn", "npm", "uv", "bun", "deno"}
SCRIPT_RUNNERS = {"uv", "bun", "deno"}
WRAPPERS = {"env", "exec", "command", "nohup"}
SHELL_WORDS = {
    "if", "while", "until", "for", "case", "function", "{", "!", "[", "[[", "test",
    "cd", "export", "set", "source", ".", "eval", "read", "trap", "local", "declare",
}
SCRIPT_NAME = re.compile(r".+\.(?:sh|bash|zsh|py|js|mjs|cjs|ts|rb|pl)")

SCRIPT_MENTION = re.compile(
    r"[~$\w./{}\-]*hooks/[\w.\-]+\.(?:sh|bash|zsh|py|js|mjs|cjs|ts|rb|pl)\b"
)

# class -> (regex, hint). Wording that often marks a rule a hook could carry.
SIGNALS = (
    (
        "guard",
        re.compile(
            r"\b(never|always|must(?: not)?|do not|don't|forbidden|not allowed|"
            r"under no circumstances|is off limits|are off limits)\b",
            re.I,
        ),
        "A hard rule. If a script can decide it from the tool call: PreToolUse "
        "(or a permission rule, if it is a fixed tool or path).",
    ),
    (
        "after-change",
        re.compile(
            r"\b(after|once you(?:'ve| have)?|whenever you|each time you|every time you)\b"
            r".{0,60}\b(edit|chang|writ|modif|creat|sav|add|touch|updat)",
            re.I,
        ),
        "Work that follows a change: PostToolUse on the edit tools, or Stop if it is slow.",
    ),
    (
        "before-done",
        re.compile(
            r"\bbefore (?:you |claude )?(finish|stop|say|report|claim|declar|mark|hand|end|"
            r"complet|commit|push|open|merg|ship|releas)",
            re.I,
        ),
        "A gate at the end: Stop (before done) or PreToolUse on Bash (before commit or push).",
    ),
    (
        "every-turn",
        re.compile(
            r"\b((every|each) (turn|reply|response|message|prompt)|from now on|"
            r"for the rest of|keep in mind|remember (to|that)|do(?:n't| not) forget|"
            r"while .{0,40} (is on|is active|exists))\b",
            re.I,
        ),
        "A rule that must outlive a long session: UserPromptSubmit, or SessionStart "
        "(which also fires after compaction).",
    ),
    (
        "session-start",
        re.compile(
            r"\b(at the (start|beginning)|when (a|the) session (starts|begins)|"
            r"first thing|on startup|before (anything else|starting|you start))\b",
            re.I,
        ),
        "Context or setup at the start: SessionStart.",
    ),
    (
        "notify",
        re.compile(
            r"\b(notify|ping me|alert me|let me know when|tell me when|play a sound)\b",
            re.I,
        ),
        "A signal to the human: Notification (needs input) or Stop (turn is done).",
    ),
)

MAX_SIGNALS_PER_FILE = 40


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------

def load_json(path: Path):
    """Return (data, error). Missing file is (None, None)."""
    if not path.is_file():
        return None, None
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, ValueError) as exc:
        return None, f"{type(exc).__name__}: {exc}"


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def expand(command: str, project: Path, home: Path, plugin_root: Path | None) -> str:
    out = command
    pairs = [
        ("${CLAUDE_PROJECT_DIR}", str(project)),
        ("$CLAUDE_PROJECT_DIR", str(project)),
        ("${HOME}", str(home)),
        ("$HOME", str(home)),
    ]
    if plugin_root is not None:
        pairs += [
            ("${CLAUDE_PLUGIN_ROOT}", str(plugin_root)),
            ("$CLAUDE_PLUGIN_ROOT", str(plugin_root)),
        ]
    for needle, value in pairs:
        out = out.replace(needle, value)
    out = re.sub(r"(^|\s|[\"'])~/", lambda m: f"{m.group(1)}{home}/", out)
    return out


def first_command(expanded: str) -> tuple[list[str], bool]:
    """Words of the first simple command, and whether more shell follows it."""
    lex = shlex.shlex(expanded.replace("\\\n", " ").strip(), posix=True,
                      punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    words = []
    for tok in lex:
        if tok and set(tok) <= set(";&|()<>\n"):
            return words, True
        words.append(tok)
    return words, False


def file_health(target: str, project: Path, needs_exec: bool) -> dict:
    if "$" in target:
        return {"kind": "script", "ok": None, "path": target,
                "note": "path uses a variable this script cannot resolve"}
    path = Path(target)
    if not path.is_absolute():
        path = project / path
    if not path.exists():
        return {"kind": "script", "ok": False, "path": str(path), "note": "file is missing"}
    if needs_exec and not os.access(path, os.X_OK):
        return {"kind": "script", "ok": False, "path": str(path), "note": "file is not executable"}
    return {"kind": "script", "ok": True, "path": str(path), "note": ""}


def program_health(name: str, project: Path) -> dict:
    if "/" in name or "$" in name:
        return file_health(name, project, needs_exec=True)
    found = shutil.which(name)
    if found:
        return {"kind": "program", "ok": True, "path": found, "note": ""}
    return {"kind": "program", "ok": False, "path": name, "note": "program is not on PATH"}


def words_health(words: list[str], project: Path) -> dict:
    """Health of one simple command."""
    unchecked = {"kind": "inline", "ok": None, "note": "shell code; read it by hand"}
    words = list(words)
    while words and (re.match(r"[A-Za-z_][A-Za-z0-9_]*=", words[0])
                     or os.path.basename(words[0]) in WRAPPERS):
        words.pop(0)
    if not words or words[0].startswith("-") or words[0] in SHELL_WORDS:
        return unchecked
    program, args = words[0], words[1:]
    name = os.path.basename(program)
    base = program_health(program, project)
    if name in RUNNERS:
        if base["ok"] is not True:
            return base
        if name in SCRIPT_RUNNERS:
            for arg in args:
                if SCRIPT_NAME.fullmatch(arg):
                    found = file_health(arg, project, needs_exec=False)
                    if found["ok"] is False:
                        found.update(ok=None, note=f"`{arg}` not found; check what `{name}` runs")
                    return found
        return {"kind": "program", "ok": None, "path": base["path"],
                "note": f"cannot tell what `{name}` runs"}
    if name not in SHELLS_AND_PYTHON | OTHER_INTERPRETERS or base["ok"] is not True:
        return base
    inline = INLINE_CODE_FLAG if name in SHELLS_AND_PYTHON else INLINE_CODE_FLAG_OTHER
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif inline.fullmatch(arg):
            return {"kind": "inline", "ok": True, "note": "inline script"}
        elif arg == "-m" and name.startswith("python"):
            return {"kind": "program", "ok": None, "path": base["path"],
                    "note": "runs a Python module; not checked"}
        elif arg in VALUE_FLAGS:
            skip = True
        elif not arg.startswith("-"):
            return file_health(arg, project, needs_exec=False)
    return {"kind": "inline", "ok": True, "note": "interpreter only"}


def command_health(command: str, project: Path, home: Path, plugin_root: Path | None) -> dict:
    """Say whether the thing a hook command runs is there and can run.

    ok is True, False, or None for "cannot tell". A wrong "broken" sends the
    user to fix a hook that works, so shell code gets None, not a guess.
    """
    unchecked = {"kind": "inline", "ok": None, "note": "shell code; read it by hand"}
    expanded = expand(command, project, home, plugin_root)
    if "`" in expanded:
        return unchecked
    try:
        words, compound = first_command(expanded)
    except ValueError:
        return unchecked
    health = words_health(words, project)
    # In `x.sh || true` the script is still worth checking. Anything else in a
    # longer line says little about the line as a whole.
    if compound and health["kind"] != "script":
        return unchecked
    return health


def names_script(command: str, name: str) -> bool:
    """True if the command names this file, not one that only ends the same way."""
    return re.search(rf"(?<![\w.\-]){re.escape(name)}(?![\w.\-])", command) is not None


def parse_hooks(hooks_obj, source: str, file: Path, project: Path, home: Path,
                plugin_root: Path | None = None, enabled: bool | None = None) -> list[dict]:
    rows = []
    if not isinstance(hooks_obj, dict):
        return rows
    for event, groups in hooks_obj.items():
        if not isinstance(groups, list):
            continue
        for group in groups:
            if not isinstance(group, dict):
                continue
            matcher = group.get("matcher", "")
            for handler in group.get("hooks", []) or []:
                if not isinstance(handler, dict):
                    continue
                kind = handler.get("type", "command")
                command = handler.get("command", "")
                row = {
                    "source": source,
                    "file": str(file),
                    "event": event,
                    "known_event": event in KNOWN_EVENTS,
                    "matcher": matcher,
                    "type": kind,
                    "command": command,
                    "timeout": handler.get("timeout"),
                    "extras": {k: v for k, v in handler.items()
                               if k not in ("type", "command", "timeout")},
                    "enabled": enabled,
                }
                if kind == "command" and command:
                    row["health"] = command_health(command, project, home, plugin_root)
                rows.append(row)
    return rows


def settings_hooks(project: Path, home: Path):
    """Hooks from the settings files. Returns (rows, notes)."""
    rows, notes = [], []
    sources = [
        ("user", home / ".claude" / "settings.json"),
        ("project", project / ".claude" / "settings.json"),
        ("local", project / ".claude" / "settings.local.json"),
    ] + [("managed", Path(p)) for p in MANAGED_SETTINGS]
    enabled_plugins = {}
    for source, path in sources:
        data, error = load_json(path)
        if error:
            notes.append(f"{path}: cannot parse ({error}). Its hooks do not load.")
            continue
        if not isinstance(data, dict):
            continue
        if data.get("disableAllHooks"):
            notes.append(f"{path}: `disableAllHooks` is true. No hook runs.")
        if isinstance(data.get("enabledPlugins"), dict):
            enabled_plugins.update(data["enabledPlugins"])
        rows += parse_hooks(data.get("hooks"), source, path, project, home)
    return rows, notes, enabled_plugins


def installed_plugin_roots(project: Path, home: Path) -> dict[str, list[Path]]:
    """Plugin key -> folders in use here, from installed_plugins.json."""
    data, _ = load_json(home / ".claude" / "plugins" / "installed_plugins.json")
    plugins = data.get("plugins") if isinstance(data, dict) else None
    out = {}
    for key, entries in (plugins.items() if isinstance(plugins, dict) else ()):
        usable = [e for e in (entries if isinstance(entries, list) else [entries])
                  if isinstance(e, dict) and e.get("installPath")]
        here = [e for e in usable if not e.get("projectPath")
                or Path(e["projectPath"]).resolve() in (project, *project.parents)]
        roots = [Path(e["installPath"]) for e in here or usable]
        roots = [r for r in roots if r.is_dir()]
        if roots:
            out[key] = roots
    return out


def plugin_hooks(project: Path, home: Path, enabled_plugins: dict) -> list[dict]:
    """Hooks that installed plugins ship in hooks/hooks.json."""
    rows = []
    root = home / ".claude" / "plugins"
    if not root.is_dir():
        return rows

    def add(plugin_root: Path, name: str, enabled: bool | None) -> None:
        path = plugin_root / "hooks" / "hooks.json"
        data, error = load_json(path)
        if not error and isinstance(data, dict):
            rows.extend(parse_hooks(data.get("hooks", data), f"plugin:{name}", path,
                                    project, home, plugin_root, enabled))

    # Old versions stay in the cache. Where the install list names the version
    # in use, read only that one.
    installed = installed_plugin_roots(project, home)
    for key, roots in installed.items():
        enabled = bool(enabled_plugins[key]) if key in enabled_plugins else None
        for plugin_root in roots:
            add(plugin_root, key, enabled)
    base_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        if len(here.parts) - base_depth > 6:
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git")]
        if here.name == "hooks" and "hooks.json" in filenames:
            name, enabled = plugin_identity(here.parent, root, enabled_plugins)
            if name not in installed:
                add(here.parent, name, enabled)
    return rows


def plugin_identity(plugin_root: Path, plugins_dir: Path, enabled_plugins: dict):
    """Best effort: cache/<marketplace>/<plugin>/<version>/ -> name and enabled flag."""
    rel = plugin_root.relative_to(plugins_dir).parts
    name = plugin_root.name
    marketplace = None
    if len(rel) >= 3 and rel[0] == "cache":
        marketplace, name = rel[1], rel[2]
    elif len(rel) >= 2 and rel[0] in ("marketplaces", "repos"):
        marketplace = rel[1]
    key = f"{name}@{marketplace}" if marketplace else name
    if key in enabled_plugins:
        return key, bool(enabled_plugins[key])
    for k, v in enabled_plugins.items():
        if k.split("@")[0] == name:
            return k, bool(v)
    return key, None


def frontmatter(text: str) -> tuple[str, int]:
    """Return (frontmatter text, line where the body starts, 1-based)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return "", 1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return "\n".join(lines[1:i]), i + 2
    return "", 1


def frontmatter_hooks(paths: list[Path]) -> list[dict]:
    """Skills and agents that declare `hooks:` in their own frontmatter."""
    rows = []
    for path in paths:
        fm, _ = frontmatter(read_text(path))
        lines = fm.splitlines()
        for i, line in enumerate(lines):
            if not re.match(r"^hooks:\s*($|#)", line):
                continue
            block = []
            for nxt in lines[i + 1:]:
                if nxt.strip() and not nxt.startswith((" ", "\t")):
                    break
                if not nxt.lstrip().startswith("#"):
                    block.append(nxt)
            # Event names sit at the first indent level; deeper keys are not events.
            indent = next((re.match(r"\s*", x).group(0) for x in block if x.strip()), "")
            handlers = []
            for text in block:
                event = re.match(rf"{indent}([A-Za-z]+):", text)
                if event:
                    handlers.append({"event": event.group(1), "text": ""})
                if handlers:
                    handlers[-1]["text"] += text + "\n"
            rows.append({"file": str(path), "events": [h["event"] for h in handlers],
                         "handlers": handlers, "block": "\n".join(block).rstrip()})
            break
    return rows


def frontmatter_rows(found: list[dict], project: Path, home: Path) -> list[dict]:
    """Frontmatter hooks in the shape of settings rows, to match script names against.

    `command` holds the raw YAML of the event: enough to see which script it names.
    """
    rows = []
    for f in found:
        path = Path(f["file"])
        name = path.parent.name if path.name == "SKILL.md" else path.stem
        loaded = any(base / ".claude" in path.parents for base in (project, home))
        when = "only while it is active" if loaded else "only once it is installed and active"
        for h in f["handlers"]:
            rows.append({"source": f"frontmatter of `{name}` ({when})", "event": h["event"],
                         "matcher": "", "command": h["text"]})
    return rows


def skill_like_files(project: Path, home: Path) -> list[Path]:
    """Every SKILL.md, agent file and command file this machine would load."""
    found = []
    for root in (project / ".claude" / "skills", project / "skills", home / ".claude" / "skills"):
        if root.is_dir():
            found += sorted(root.glob("*/SKILL.md"))
    for root in (project / ".claude" / "agents", home / ".claude" / "agents",
                 project / ".claude" / "commands", home / ".claude" / "commands",
                 project / "commands"):
        if root.is_dir():
            found += sorted(root.glob("*.md"))
    seen, unique = set(), []
    for p in found:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def git_state(path: Path, project: Path) -> str | None:
    """tracked / ignored / untracked, or None when the project is not a git repo.

    Read-only git calls. A hook in a shared file reaches other people only if
    git tracks that file, and a global gitignore often hides `.claude/`.
    """
    def git(*args: str) -> int | None:
        try:
            return subprocess.run(["git", "-C", str(project), *args], capture_output=True,
                                  timeout=10, check=False).returncode
        except (OSError, subprocess.SubprocessError):
            return None

    if git("rev-parse", "--is-inside-work-tree") != 0:
        return None
    if git("ls-files", "--error-unmatch", "--", str(path)) == 0:
        return "tracked"
    return "ignored" if git("check-ignore", "-q", "--", str(path)) == 0 else "untracked"


def shared_file_problems(project: Path, rows: list[dict]) -> list[str]:
    """Project-level hooks whose files git does not track."""
    out, seen = [], set()
    for r in rows:
        if r["source"] != "project":
            continue
        files = [Path(r["file"])]
        health = r.get("health") or {}
        if health.get("kind") == "script" and health.get("ok"):
            files.append(Path(health["path"]))
        for f in files:
            if f in seen or project not in f.parents:
                continue
            seen.add(f)
            state = git_state(f, project)
            if state in ("ignored", "untracked"):
                out.append(f"`{f.relative_to(project)}` is {state} in git. A project hook is meant "
                           "to be shared, but a clone of this repo does not get this file. "
                           "(A global gitignore that hides `.claude/` is a common cause.)")
    return out


def digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def scripts_on_disk(project: Path, home: Path, rows: list[dict]) -> list[dict]:
    """Hook scripts in the usual folders, and whether anything registers them."""
    dirs = [home / ".claude" / "hooks", project / ".claude" / "hooks", project / "hooks"]
    commands = [(r, expand(r["command"], project, home, None)) for r in rows if r.get("command")]
    registered_paths = {
        Path(r["health"]["path"]).resolve(): r
        for r in rows
        if r.get("health", {}).get("kind") == "script" and r["health"].get("ok") is not None
        and "/" in str(r["health"].get("path", ""))
    }
    out, seen = [], set()
    for folder in dirs:
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.name.startswith(".") or path.name == "hooks.json":
                continue
            real = path.resolve()
            if real in seen:
                continue
            seen.add(real)
            entry = {"path": str(path), "executable": os.access(path, os.X_OK)}
            if real in registered_paths:
                r = registered_paths[real]
                entry.update(status="registered", by=f'{r["source"]} {r["event"]}'
                             + (f' [{r["matcher"]}]' if r["matcher"] else ""))
            else:
                same_name = [(r, c) for r, c in commands if names_script(c, path.name)]
                same_path = [r for r, c in same_name
                             if str(path) in re.sub(r"[\"'\\]", "", c)]
                if same_path:
                    r = same_path[0]
                    entry.update(status="registered", by=f'{r["source"]} {r["event"]}'
                                 + (f' [{r["matcher"]}]' if r["matcher"] else ""))
                elif same_name:
                    r, _ = same_name[0]
                    health = r.get("health", {})
                    other = health.get("path") if health.get("kind") == "script" else None
                    entry.update(status="same name registered from another path",
                                 by=f'{r["source"]} {r["event"]}', other=other)
                    if other and Path(other).is_file():
                        entry["identical"] = digest(path) == digest(Path(other))
                else:
                    entry.update(status="NOT REGISTERED")
            out.append(entry)
    return out


def hook_claims(files: list[Path], rows: list[dict], project: Path, home: Path) -> list[dict]:
    """Files that name a hook script, and whether that script is registered.

    One entry per script and file, at the first line that names it. Every line
    that names it is compared with the event the hook is really on.
    """
    commands = [(r, expand(r["command"], project, home, None)) for r in rows if r.get("command")]
    out = []
    for path in files:
        entries = {}
        for num, line in enumerate(read_text(path).splitlines(), 1):
            claimed = [e for e in KNOWN_EVENTS if re.search(rf"\b{e}\b", line)]
            for match in SCRIPT_MENTION.finditer(line):
                name = os.path.basename(match.group(0))
                if name not in entries:
                    hits = [r for r, c in commands if names_script(c, name)]
                    health = [r.get("health") or {} for r in hits]
                    broken = bool(hits) and all(h.get("ok") is False for h in health)
                    entries[name] = {
                        "file": str(path), "line": num, "script": match.group(0),
                        "claimed_events": [],
                        "registered": bool(hits),
                        "registered_as": [
                            f'{r["source"]} {r["event"]}'
                            + (f' [{r["matcher"]}]' if r["matcher"] else "")
                            for r in hits
                        ],
                        "broken": health[0]["note"] if broken else None,
                        "event_mismatch": False,
                        "mismatches": [],
                        "_real": {r["event"] for r in hits},
                    }
                entry = entries[name]
                entry["claimed_events"] += [e for e in claimed if e not in entry["claimed_events"]]
                if entry["registered"] and claimed and not entry["_real"] & set(claimed):
                    entry["event_mismatch"] = True
                    entry["mismatches"].append({"line": num, "events": claimed})
        for entry in entries.values():
            del entry["_real"]
            out.append(entry)
    return out


def rule_signals(files: list[Path]) -> list[dict]:
    out = []
    for path in files:
        text = read_text(path)
        _, body_start = frontmatter(text)
        in_fence, count, dropped = False, 0, 0
        for num, line in enumerate(text.splitlines(), 1):
            if num < body_start:
                continue
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence or not line.strip():
                continue
            classes = [name for name, rx, _ in SIGNALS if rx.search(line)]
            if not classes:
                continue
            if count >= MAX_SIGNALS_PER_FILE:
                dropped += 1
                continue
            count += 1
            out.append({"file": str(path), "line": num, "classes": classes,
                        "text": line.strip()[:200]})
        if dropped:
            out.append({"file": str(path), "line": 0, "classes": ["more"],
                        "text": f"{dropped} more signal lines not shown; read the file."})
    return out


def default_targets(project: Path, home: Path) -> list[Path]:
    names = [project / "CLAUDE.md", project / ".claude" / "CLAUDE.md",
             project / "CLAUDE.local.md", project / "AGENTS.md",
             home / ".claude" / "CLAUDE.md"]
    return [p for p in names if p.is_file()]


def expand_targets(targets: list[str]) -> list[Path]:
    files = []
    for raw in targets:
        path = Path(raw).expanduser()
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            before = len(files)
            for sub in sorted(path.rglob("*")):
                # Only folders inside the target count, not the ones above it.
                inside = sub.relative_to(path).parts
                if sub.is_file() and sub.suffix.lower() in (".md", ".mdc", ".txt", ".yml", ".yaml") \
                        and not {"node_modules", ".git", "evals"} & set(inside):
                    files.append(sub)
            if len(files) == before:
                print(f"warning: no text files to scan in: {raw}", file=sys.stderr)
        else:
            print(f"warning: target not found: {raw}", file=sys.stderr)
    return files


def build(project: Path, home: Path, targets: list[str], all_plugins: bool = False) -> dict:
    rows, notes, enabled_plugins = settings_hooks(project, home)
    # A plugin can sit on disk in several versions; one row per distinct hook.
    seen_rows, skipped = set(), {}
    for r in plugin_hooks(project, home, enabled_plugins):
        key = (r["source"], r["event"], r["matcher"], r["type"], r["command"])
        if key in seen_rows:
            continue
        seen_rows.add(key)
        if r["enabled"] is True or all_plugins:
            rows.append(r)
        else:
            name = r["source"].split(":", 1)[1]
            skipped[name] = skipped.get(name, 0) + 1
    if skipped:
        names = ", ".join(f"{n} ({c})" for n, c in sorted(skipped.items()))
        notes.append("Hooks in plugins that are off, or not listed in `enabledPlugins`, "
                     f"are left out: {names}. Use `--all-plugins` to list them.")
    skill_files = skill_like_files(project, home)
    target_files = expand_targets(targets) if targets else default_targets(project, home)
    claim_files, seen = [], set()
    for p in skill_files + target_files:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            claim_files.append(p)
    problems = []
    for r in rows:
        where = f'{r["source"]} {r["event"]}' + (f' [{r["matcher"]}]' if r["matcher"] else "")
        if not r["known_event"]:
            problems.append(f'{where}: event name `{r["event"]}` is not in this script\'s list. '
                            "Check the docs: a new event, or a typo that never fires.")
        health = r.get("health")
        if health and health.get("ok") is False:
            problems.append(f'{where}: `{r["command"]}` -> {health["note"]} ({health.get("path")}).')
        if r["event"] in HOT_EVENTS and not r["matcher"] and r["type"] == "command":
            problems.append(f"{where}: no matcher on a hot event, so `{r['command']}` runs on "
                            "every tool call. Fine if it is fast and meant to; check.")
    problems += shared_file_problems(project, rows)
    in_frontmatter = frontmatter_hooks(claim_files)
    all_rows = rows + frontmatter_rows(in_frontmatter, project, home)
    return {
        "project": str(project),
        "home": str(home),
        "notes": notes,
        "registered": rows,
        "frontmatter_hooks": in_frontmatter,
        "scripts_on_disk": scripts_on_disk(project, home, all_rows),
        "claims": hook_claims(claim_files, all_rows, project, home),
        "problems": problems,
        "targets": [str(p) for p in target_files],
        "signals": rule_signals(target_files),
    }


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def short(path: str, project: str, home: str) -> str:
    if path.startswith(project + os.sep):
        return path[len(project) + 1:]
    if path.startswith(home + os.sep):
        return "~/" + path[len(home) + 1:]
    return path


def render(inv: dict) -> str:
    project, home = inv["project"], inv["home"]
    s = lambda p: short(str(p), project, home)  # noqa: E731
    out = ["# Hook inventory", "", f"Project: `{project}`", f"Home: `{home}`", ""]

    for note in inv["notes"]:
        out.append(f"> **Note:** {note}")
    if inv["notes"]:
        out.append("")

    out += ["## 1. Registered hooks", ""]
    if inv["registered"]:
        out += ["| Source | Event | Matcher | Type | Command | Health |", "|---|---|---|---|---|---|"]
        for r in inv["registered"]:
            health = r.get("health")
            if not health:
                mark = "-"
            elif health.get("ok") is True:
                mark = "ok"
            elif health.get("ok") is None:
                mark = "unchecked: " + health["note"]
            else:
                mark = "**BROKEN: " + health["note"] + "**"
            source = r["source"]
            if r.get("enabled") is False:
                source += " (plugin off)"
            elif r["source"].startswith("plugin:") and r.get("enabled") is None:
                source += " (on/off unknown)"
            command = (r["command"] or json.dumps(r["extras"]))[:110].replace("|", "\\|")
            matcher = (r["matcher"] or "(all)").replace("|", "\\|")
            out.append(f"| {source} | {r['event']} | `{matcher}` | {r['type']} | `{command}` | {mark} |")
    else:
        out.append("None in any settings file or plugin.")
    out.append("")

    out += ["## 2. Hooks declared in skill or agent frontmatter", ""]
    if inv["frontmatter_hooks"]:
        for f in inv["frontmatter_hooks"]:
            out.append(f"- `{s(f['file'])}`: events {', '.join(f['events']) or '(could not read)'}")
    else:
        out.append("None.")
    out.append("")

    out += ["## 3. Hook scripts on disk", ""]
    if inv["scripts_on_disk"]:
        out += ["| Script | Status | Detail |", "|---|---|---|"]
        for e in inv["scripts_on_disk"]:
            detail = e.get("by", "")
            if "identical" in e:
                detail += (f"; registered copy `{s(e['other'])}` is "
                           + ("identical" if e["identical"] else "**DIFFERENT (drift)**"))
            if not e["executable"]:
                detail += "; not executable"
            status = f"**{e['status']}**" if e["status"] == "NOT REGISTERED" else e["status"]
            detail = detail.replace("|", "\\|")
            out.append(f"| `{s(e['path'])}` | {status} | {detail} |")
    else:
        out.append("No files in `~/.claude/hooks`, `.claude/hooks` or `hooks/`.")
    out.append("")

    out += ["## 4. Hook claims in skills and instruction files", "",
            "A claim is a line that names a hook script. If the script is not "
            "registered, whatever the file says the hook does is not happening.", ""]
    if inv["claims"]:
        out += ["| Where | Script named | Registered? |", "|---|---|---|"]
        for c in inv["claims"]:
            if c["registered"]:
                state = "yes: " + ", ".join(c["registered_as"])
                if c["broken"]:
                    state = f"yes, but **BROKEN: {c['broken']}**: " + ", ".join(c["registered_as"])
                for m in c["mismatches"]:
                    state += f" (**line {m['line']} says {', '.join(m['events'])}**)"
                state = state.replace("|", "\\|")
            else:
                state = "**NO**"
                if c["claimed_events"]:
                    state += f" (file says {', '.join(c['claimed_events'])})"
            out.append(f"| `{s(c['file'])}:{c['line']}` | `{c['script']}` | {state} |")
    else:
        out.append("No file names a hook script.")
    out.append("")

    out += ["## 5. Problems the script can see", ""]
    out += [f"- {p}" for p in inv["problems"]] or ["None."]
    out.append("")

    out += ["## 6. Rule signals (leads, not findings)", "",
            "Lines whose wording often marks a rule a hook could carry. Read each "
            "one in context. Most will stay as text.", ""]
    hints = {name: hint for name, _, hint in SIGNALS}
    if inv["signals"]:
        current = None
        for sig in inv["signals"]:
            if sig["file"] != current:
                current = sig["file"]
                out += ["", f"**`{s(current)}`**", ""]
            if sig["line"] == 0:
                out.append(f"- ({sig['text']})")
            else:
                out.append(f"- L{sig['line']} [{', '.join(sig['classes'])}] {sig['text']}")
        used = sorted({c for sig in inv["signals"] for c in sig["classes"] if c in hints})
        out += ["", "Signal classes:", ""]
        out += [f"- `{c}`: {hints[c]}" for c in used]
    else:
        out.append("No target files, or no signal lines."
                   if not inv["targets"] else "No signal lines in the targets.")
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("targets", nargs="*", help="files or folders to scan for rule signals")
    parser.add_argument("--project", default=os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    parser.add_argument("--home", default=str(Path.home()))
    parser.add_argument("--json", action="store_true", help="print JSON, not markdown")
    parser.add_argument("--all-plugins", action="store_true",
                        help="also list hooks of plugins that are off or of unknown state")
    args = parser.parse_args(argv)
    project = Path(args.project).expanduser().resolve()
    home = Path(args.home).expanduser().resolve()
    inv = build(project, home, args.targets, args.all_plugins)
    print(json.dumps(inv, indent=2) if args.json else render(inv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
