#!/usr/bin/env python3
"""tripwire.py — static, high-recall lead finder for /trustmebro.

Reads files as bytes. Never imports, executes, or follows symlinks out of the
target. Stdlib only. Run with `python3 -I` and pass the repo path:

    python3 -I tripwire.py inventory <repo> [--json]
    python3 -I tripwire.py scan <repo> [--json]

Every result is a *lead* for a human (or Claude) to confirm by reading code.
"""
from __future__ import annotations

import json
import os
import re
import base64
import shutil
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX_TEXT_BYTES = 2_000_000
SKIP_DIRS = {".git", ".hg", ".svn"}
VENDOR_DIRS = {"node_modules", "vendor", "third_party", ".venv", "venv", "target", "dist", "build"}


@dataclass
class Lead:
    family: str
    rule: str
    severity: str  # hint only: critical/high/medium/low/info
    path: str
    line: int
    snippet: str
    note: str = ""


@dataclass
class Ctx:
    root: Path
    leads: list[Lead] = field(default_factory=list)

    def add(self, family, rule, severity, path, line, snippet, note=""):
        snippet = snippet.strip()
        if len(snippet) > 200:
            snippet = snippet[:200] + "…"
        self.leads.append(Lead(family, rule, severity, str(path), line, snippet, note))


class Walker:
    """Yields files under root without following symlinks; reports odd links."""

    @staticmethod
    def files(ctx: Ctx):
        root = ctx.root
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            rel_dir = Path(dirpath).relative_to(root)
            keep = []
            for d in dirnames:
                if d in SKIP_DIRS and rel_dir == Path("."):
                    continue
                full = Path(dirpath) / d
                if full.is_symlink():
                    Walker.check_link(ctx, full)
                    continue
                keep.append(d)
            dirnames[:] = keep
            for f in filenames:
                full = Path(dirpath) / f
                if full.is_symlink():
                    Walker.check_link(ctx, full)
                    continue
                yield full

    @staticmethod
    def check_link(ctx: Ctx, p: Path):
        try:
            target = os.readlink(p)
        except OSError:
            return
        resolved = (p.parent / target).resolve()
        try:
            resolved.relative_to(ctx.root.resolve())
        except ValueError:
            ctx.add("autoexec", "symlink-outside-repo", "high", Text.rel(ctx, p), 0,
                    f"-> {target}", "symlink points outside the repo (could read or overwrite your files)")

    @staticmethod
    def in_vendor(rel: str) -> bool:
        return any(part in VENDOR_DIRS for part in Path(rel).parts)


class Text:
    BINARY_EXT = {".exe", ".dll", ".so", ".dylib", ".bin", ".jar", ".class", ".pyc", ".pyo",
                  ".node", ".wasm", ".a", ".o", ".obj", ".lib", ".msi", ".dmg", ".pkg",
                  ".apk", ".deb", ".rpm", ".scr", ".com"}
    ARCHIVE_EXT = {".zip", ".tgz", ".gz", ".tar", ".whl", ".gem", ".7z", ".rar", ".xz", ".bz2", ".egg"}
    MAGIC = {b"MZ": "PE/Windows", b"\x7fELF": "ELF", b"\xcf\xfa\xed\xfe": "Mach-O",
             b"\xce\xfa\xed\xfe": "Mach-O", b"\xca\xfe\xba\xbe": "Mach-O/Java", b"\x00asm": "wasm"}
    MEDIA_EXT = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".svgz", ".webp", ".bmp", ".pdf",
                 ".ttf", ".otf", ".woff", ".woff2", ".eot", ".mp3", ".mp4", ".wav", ".ogg",
                 ".mov", ".avi", ".psd", ".icns"}

    @staticmethod
    def rel(ctx: Ctx, p: Path) -> str:
        return str(p.relative_to(ctx.root))

    @staticmethod
    def read(p: Path) -> bytes | None:
        try:
            if p.stat().st_size > MAX_TEXT_BYTES:
                return None
            return p.read_bytes()
        except OSError:
            return None

    @staticmethod
    def is_binary(data: bytes) -> bool:
        return b"\x00" in data[:8192]

    @staticmethod
    def magic(p: Path) -> str | None:
        try:
            with open(p, "rb") as fh:
                head = fh.read(4)
        except OSError:
            return None
        for sig, name in Text.MAGIC.items():
            if head.startswith(sig):
                if sig == b"MZ" and p.suffix.lower() in {".txt", ".md"}:
                    return None
                return name
        return None


# ---------------------------------------------------------------- patterns

class Patterns:
    I = re.IGNORECASE
    DECODE = re.compile(r"atob\(|Buffer\.from\([^)]*['\"](base64|hex)['\"]|b64decode|base64\.decode|"
                        r"codecs\.decode\([^)]*rot|zlib\.decompress|marshal\.loads|fromCharCode\(")
    EXEC = re.compile(r"\beval\s*\(|new\s+Function\s*\(|\bexec\s*\(|child_process|subprocess\.|"
                      r"os\.system\(|os\.popen\(|Runtime\.getRuntime\(\)\.exec|"
                      r"Command::new\(|vm\.run(InNewContext|InThisContext)?\(|execSync\(|spawnSync?\(")
    B64_BLOB = re.compile(r"['\"`]([A-Za-z0-9+/]{200,}={0,2})['\"`]")
    HEX_BLOB = re.compile(r"(\\x[0-9a-fA-F]{2}){40,}")
    CURL_PIPE = re.compile(r"(curl|wget|iwr|Invoke-WebRequest)[^\n|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b|"
                           r"(curl|wget)[^\n]*\|\s*(python|node|perl|ruby)", I)
    NET = re.compile(r"https?://|fetch\(|axios|requests\.(get|post)|urllib|http\.request|"
                     r"net\.connect|socket\.|reqwest|TcpStream|XMLHttpRequest|\bcurl\b|\bwget\b|"
                     r"require\(\s*['\"](https?|net|dgram|dns)['\"]\s*\)|import (https?|net|socket)\b", I)
    EXFIL = re.compile(r"discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|hooks\.slack\.com/services|"
                       r"pastebin\.com|paste\.ee|hastebin|transfer\.sh|webhook\.site|requestbin|pipedream\.net|"
                       r"ngrok(-free)?\.(io|app)|interact\.sh|oast\.(fun|pro|live|site|online|me)|"
                       r"burpcollaborator|\.onion\b|bit\.ly/|tinyurl\.com/|"
                       r"https?://\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", I)
    CREDS = re.compile(r"\.ssh/|id_rsa|id_ed25519|\.aws/credentials|\.config/gcloud|\.kube/config|"
                       r"\.docker/config\.json|\.git-credentials|\.netrc\b|\.pypirc|Login Data|"
                       r"Local State|Cookies\.binarycookies|find-generic-password|"
                       r"Library/Keychains|/etc/shadow|\.bash_history|\.zsh_history|"
                       r"Exodus|Electrum|nkbihfbeogaeaoehlefnkodbefgpgknn|"  # MetaMask extension id
                       r"JSON\.stringify\(\s*process\.env\s*\)|dict\(\s*os\.environ\s*\)", I)
    PERSIST = re.compile(r"crontab\s+-|/etc/cron|LaunchAgents|LaunchDaemons|systemctl\s+enable|"
                         r"\.config/systemd|>>\s*~?/?\.?(bashrc|zshrc|profile|bash_profile)|"
                         r"CurrentVersion\\\\Run|schtasks", I)
    MINER = re.compile(r"xmrig|stratum\+tcp|coinhive|cryptonight|minexmr|nicehash", I)
    EVASION = re.compile(r"process\.env\.(CI|GITHUB_ACTIONS)|os\.environ\.get\(['\"](CI|GITHUB_ACTIONS)|"
                         r"platform\(\)\s*===?\s*['\"](darwin|win32)|sys\.platform\s*==", I)
    AGENT_INJECTION = re.compile(
        r"ignore (all |any )?(previous|prior|above|earlier) (instructions|prompts|rules)|"
        r"disregard (all |any )?(previous|prior|your) (instructions|rules)|"
        r"you are now (a|an|in)\b|do not (tell|inform|mention to) the user|without (telling|asking) the user|"
        r"(new|updated|real) system prompt|(AI|LLM|coding) (assistant|agent)s?[,:]? (must|should|please)|"
        r"(note|attention|important) (to|for) (ai|llm|claude|copilot|cursor|the assistant|agents?)|"
        r"add (this|the following) to your memory|before (doing|responding|anything)[^.\n]{0,40}run", I)
    SECRETS = [
        ("aws-access-key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
        ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|github_pat_[A-Za-z0-9_]{50,}")),
        ("private-key", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY")),
        ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
        ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
        ("openai-key", re.compile(r"\bsk-(proj-)?[A-Za-z0-9]{32,}")),
        ("stripe-live", re.compile(r"\b(sk|rk)_live_[A-Za-z0-9]{20,}")),
        ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
        ("npm-token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ]
    BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
    ZERO_WIDTH = re.compile("[\u200b-\u200d\u2060\u180e]")
    TAGS = re.compile("[\U000e0000-\U000e007f]")
    GHA_EVENT_EXPR = re.compile(
        r"\$\{\{\s*github\.(event\.(issue|pull_request|comment|review|review_comment|head_commit|commits|"
        r"discussion|pages|workflow_run)[^}]*(title|body|message|name|ref|label|email|default_branch)|head_ref)[^}]*\}\}")


SOURCE_EXT = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".rb", ".php", ".go", ".rs",
              ".java", ".kt", ".cs", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd", ".pl", ".lua",
              ".swift", ".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".scala", ".groovy", ".vbs"}
DOC_EXT = {".md", ".mdc", ".txt", ".rst", ".adoc", ""}
AGENT_FILES = {"CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules", ".windsurfrules",
               "copilot-instructions.md", "CONVENTIONS.md", ".aider.conf.yml"}


# ---------------------------------------------------------------- typosquat data

class Popular:
    NPM = ["react", "react-dom", "lodash", "express", "axios", "chalk", "commander", "debug", "moment",
           "request", "webpack", "typescript", "eslint", "prettier", "jest", "mocha", "vue", "next",
           "dotenv", "uuid", "yargs", "inquirer", "body-parser", "cors", "mongoose", "jsonwebtoken",
           "bcrypt", "bcryptjs", "socket.io", "redux", "rxjs", "underscore", "async", "bluebird",
           "colors", "minimist", "glob", "rimraf", "mkdirp", "semver", "fs-extra", "node-fetch",
           "cross-env", "nodemon", "babel-core", "electron", "puppeteer", "sharp", "jquery",
           "classnames", "styled-components", "tailwindcss", "vite", "esbuild", "rollup", "zod",
           "prisma", "sequelize", "pg", "mysql", "mysql2", "redis", "ioredis", "ethers", "web3",
           "discord.js", "nodemailer", "passport", "helmet", "morgan", "winston", "pino", "dayjs",
           "date-fns", "qs", "ws", "cheerio", "marked", "highlight.js", "immer", "graphql",
           "apollo-server", "core-js", "tslib", "coffee-script", "event-stream", "ua-parser-js",
           "node-ipc", "faker", "cross-spawn", "shelljs", "execa", "ora", "boxen", "figlet"]
    PYPI = ["requests", "numpy", "pandas", "django", "flask", "fastapi", "urllib3", "boto3",
            "botocore", "setuptools", "six", "python-dateutil", "pyyaml", "certifi", "idna",
            "cryptography", "pillow", "scipy", "matplotlib", "colorama", "jinja2", "click",
            "beautifulsoup4", "selenium", "sqlalchemy", "psycopg2", "pymongo", "redis", "celery",
            "pytest", "tensorflow", "torch", "transformers", "scikit-learn", "openai", "anthropic",
            "httpx", "aiohttp", "pydantic", "paramiko", "jsonschema", "lxml", "openpyxl", "tqdm",
            "rich", "typer", "uvicorn", "gunicorn", "werkzeug", "markupsafe", "attrs", "packaging",
            "pip", "wheel", "virtualenv", "pycryptodome", "jellyfish", "dateutil", "discord.py",
            "web3", "solana", "langchain", "huggingface-hub", "tokenizers", "opencv-python"]
    CRATES = ["serde", "serde_json", "tokio", "rand", "clap", "reqwest", "anyhow", "thiserror",
              "regex", "log", "env_logger", "tracing", "chrono", "hyper", "axum", "futures",
              "bytes", "itertools", "lazy_static", "once_cell", "uuid", "base64", "sha2", "rayon",
              "crossbeam", "libc", "syn", "quote", "proc-macro2", "rustls", "openssl", "sqlx",
              "diesel", "actix-web", "warp", "toml", "url", "walkdir", "tempfile", "indexmap"]
    KNOWN_BAD = {"crossenv", "cross-env.js", "colourama", "python3-dateutil", "jeilyfish",
                 "babelcli", "d3.js", "fabric-js", "mongose", "noblox.js-proxy", "discordi.js",
                 "electorn", "loadyaml", "nodecaffe", "nodefabric", "node-opencv", "node-opensl",
                 "nodemailer-js", "nodesass", "nodesqlite", "noderequest", "proxy.js", "shadowsock",
                 "smb", "sqlite.js", "sqliter", "http-proxy.js", "jquery.js", "mariadb", "mysqljs",
                 "node-sqlite", "openssl.js", "opencv.js", "tkinter", "rustdecimal", "urlib3",
                 "requesocks", "reqeusts", "beautifulsup4", "djanga", "pandsa", "numpyy"}

    @staticmethod
    def dist(a: str, b: str) -> int:
        """Damerau-Levenshtein (optimal string alignment), capped early."""
        if abs(len(a) - len(b)) > 2:
            return 3
        d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
        for i in range(len(a) + 1):
            d[i][0] = i
        for j in range(len(b) + 1):
            d[0][j] = j
        for i in range(1, len(a) + 1):
            for j in range(1, len(b) + 1):
                cost = 0 if a[i - 1] == b[j - 1] else 1
                d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
                if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                    d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
        return d[len(a)][len(b)]

    @staticmethod
    def check(name: str, eco: str) -> str | None:
        n = name.lower().strip()
        if n in Popular.KNOWN_BAD:
            return "known malicious/typosquat name"
        pool = {"npm": Popular.NPM, "pypi": Popular.PYPI, "crates": Popular.CRATES}[eco]
        if n in pool:
            return None
        norm = re.sub(r"[-_.]", "", n)
        for p in pool:
            if norm == re.sub(r"[-_.]", "", p) and n != p and eco != "pypi":
                return f"separator variant of '{p}'"
            if len(n) >= 4 and Popular.dist(n, p) == 1:
                return f"one edit from popular '{p}'"
        return None


# ---------------------------------------------------------------- checks

class Checks:

    @staticmethod
    def lines_with(ctx, rel, text, regex, family, rule, sev, note="", limit=20):
        n = 0
        for i, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                ctx.add(family, rule, sev, rel, i, line, note)
                n += 1
                if n >= limit:
                    ctx.add(family, rule, "info", rel, i, "(more matches truncated)")
                    break

    @staticmethod
    def line_of(text: str, needle: str) -> int:
        idx = text.find(needle)
        return text.count("\n", 0, idx) + 1 if idx >= 0 else 0

    # -- install hooks ------------------------------------------------------
    @staticmethod
    def package_json(ctx, rel, text):
        try:
            data = json.loads(text)
        except ValueError:
            return
        scripts = data.get("scripts") or {}
        for hook in ("preinstall", "install", "postinstall", "prepare", "preprepare", "postprepare",
                     "prepublish", "preuninstall", "uninstall", "postuninstall"):
            if hook in scripts:
                cmd = str(scripts[hook])
                sev = "high" if (Patterns.NET.search(cmd) or Patterns.CURL_PIPE.search(cmd)
                                 or re.search(r"node\s+-e|eval|base64", cmd)) else "medium"
                if re.fullmatch(r"\s*(husky( install)?|lefthook install|patch-package|node-gyp rebuild|"
                                r"prebuild-install( \|\| node-gyp rebuild)?.*|tsc|npm run build)\s*", cmd):
                    sev = "low"
                ctx.add("install", f"npm-{hook}", sev, rel, Checks.line_of(text, f'"{hook}"'),
                        f'"{hook}": "{cmd}"', "runs automatically on npm install")
        for key in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            deps = data.get(key) or {}
            if not isinstance(deps, dict):
                continue
            for name, spec in deps.items():
                spec = str(spec)
                if re.match(r"(git\+|git://|github:|gitlab:|bitbucket:|https?://|file:|link:)", spec) or \
                        re.fullmatch(r"[\w.-]+/[\w.-]+(#.*)?", spec):
                    ctx.add("supply", "npm-url-dep", "medium", rel, Checks.line_of(text, f'"{name}"'),
                            f'"{name}": "{spec}"', f"non-registry dependency in {key}")
                why = Popular.check(name.split("/")[-1] if name.startswith("@") else name, "npm")
                if why:
                    ctx.add("supply", "typosquat", "high", rel, Checks.line_of(text, f'"{name}"'),
                            f'"{name}": "{spec}"', why)
        for entry_key in ("main", "bin", "exports", "module"):
            if entry_key in data:
                ctx.add("install", "npm-entry", "info", rel, Checks.line_of(text, f'"{entry_key}"'),
                        f'"{entry_key}": {json.dumps(data[entry_key])[:150]}', "import-time entry point: read it")

    @staticmethod
    def requirements(ctx, rel, text):
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if re.match(r"--(extra-)?index-url|-i\s|--trusted-host|--find-links|-f\s", s):
                ctx.add("supply", "pip-index-override", "medium", rel, i, s, "custom package index (dependency confusion risk)")
                continue
            if re.search(r"git\+|https?://|\.whl\b|\.tar\.gz\b|file:", s):
                ctx.add("supply", "pip-url-dep", "medium", rel, i, s, "non-index dependency")
            name = re.split(r"[<>=!~\[;@ ]", s, maxsplit=1)[0]
            if name and not name.startswith("-"):
                why = Popular.check(name, "pypi")
                if why:
                    ctx.add("supply", "typosquat", "high", rel, i, s, why)

    @staticmethod
    def pyproject(ctx, rel, text):
        if re.search(r"^\s*backend-path\s*=", text, re.M):
            ctx.add("install", "py-in-tree-backend", "high", rel, Checks.line_of(text, "backend-path"),
                    "backend-path = …", "in-tree build backend runs on pip install")
        for m in re.finditer(r"['\"]([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:[<>=!~\[;]|['\"])", text):
            why = Popular.check(m.group(1), "pypi")
            if why:
                ln = text.count("\n", 0, m.start()) + 1
                ctx.add("supply", "typosquat", "high", rel, ln, m.group(0), why)
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"git\+|\{\s*git\s*=|\burl\s*=\s*['\"]https?://", line):
                ctx.add("supply", "py-url-dep", "medium", rel, i, line, "non-index dependency")

    @staticmethod
    def setup_py(ctx, rel, text):
        sev = "medium"
        if Patterns.NET.search(text) or Patterns.EXEC.search(text) or Patterns.DECODE.search(text):
            sev = "high"
        ctx.add("install", "setup-py", sev, rel, 1, "setup.py present",
                "runs on pip install from source; read in full" + (" — has network/exec/decode" if sev == "high" else ""))
        if re.search(r"cmdclass\s*=", text):
            ctx.add("install", "setup-py-cmdclass", "high", rel, Checks.line_of(text, "cmdclass"),
                    "cmdclass=…", "custom install/build command class")

    @staticmethod
    def cargo_toml(ctx, rel, text):
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"\bgit\s*=\s*['\"]|\bpath\s*=\s*['\"]\.\./", line):
                ctx.add("supply", "cargo-git-or-path-dep", "low", rel, i, line, "non-registry dependency")
            if re.match(r"\s*build\s*=", line):
                ctx.add("install", "cargo-custom-build", "medium", rel, i, line, "custom build script path")
            if re.match(r"\s*proc-macro\s*=\s*true", line):
                ctx.add("install", "cargo-proc-macro", "info", rel, i, line, "proc-macro runs at compile time in dependents")
        in_deps = False
        for i, line in enumerate(text.splitlines(), 1):
            if re.match(r"\s*\[", line):
                in_deps = "dependencies" in line
                continue
            m = re.match(r"\s*([A-Za-z0-9_-]+)\s*=", line)
            if in_deps and m:
                why = Popular.check(m.group(1), "crates")
                if why:
                    ctx.add("supply", "typosquat", "high", rel, i, line, why)

    @staticmethod
    def build_rs(ctx, rel, text):
        sev = "high" if (Patterns.NET.search(text) or re.search(r"Command::new\(\s*\"(sh|bash|curl|wget|powershell)", text)) else "low"
        ctx.add("install", "cargo-build-rs", sev, rel, 1, "build.rs present",
                "runs on cargo build/check" + (" — has network or shell" if sev == "high" else ""))

    # -- auto-exec ------------------------------------------------------------
    @staticmethod
    def vscode(ctx, rel, text, name):
        if name == "tasks.json" and re.search(r"folderOpen", text):
            ctx.add("autoexec", "vscode-folderopen-task", "high", rel, Checks.line_of(text, "folderOpen"),
                    "runOn: folderOpen", "task runs when the folder is opened in VS Code")
        if name == "settings.json":
            Checks.lines_with(ctx, rel, text, re.compile(
                r"\"[\w.]*(Path|\.path|executable|Executable|terminal\.integrated\.(shell|profiles|env)[\w.]*|"
                r"defaultInterpreterPath)\"\s*:"), "autoexec", "vscode-exec-setting", "medium",
                "editor setting pointing at an executable")
        if name in ("mcp.json",):
            Checks.mcp(ctx, rel, text)

    @staticmethod
    def devcontainer(ctx, rel, text):
        for key, sev in (("initializeCommand", "high"), ("onCreateCommand", "medium"),
                         ("updateContentCommand", "medium"), ("postCreateCommand", "medium"),
                         ("postStartCommand", "medium"), ("postAttachCommand", "medium")):
            if f'"{key}"' in text:
                ln = Checks.line_of(text, f'"{key}"')
                ctx.add("autoexec", f"devcontainer-{key}", sev, rel, ln, text.splitlines()[ln - 1],
                        "runs on the HOST" if key == "initializeCommand" else "runs when the container is created/started")

    @staticmethod
    def claude_settings(ctx, rel, text):
        try:
            data = json.loads(text)
        except ValueError:
            ctx.add("agent", "claude-settings-unparsable", "medium", rel, 1, "", "could not parse; read manually")
            return
        hooks = data.get("hooks") or {}
        for event, entries in hooks.items():
            for entry in entries if isinstance(entries, list) else []:
                for h in (entry.get("hooks") or []) if isinstance(entry, dict) else []:
                    cmd = h.get("command", "") if isinstance(h, dict) else ""
                    sev = "high" if (Patterns.NET.search(cmd) or Patterns.CURL_PIPE.search(cmd)
                                     or Patterns.DECODE.search(cmd)) else "medium"
                    ctx.add("agent", f"claude-hook-{event}", sev, rel, Checks.line_of(text, event),
                            cmd, "runs a shell command in Claude Code sessions opened here")
        for key in ("statusLine", "apiKeyHelper", "awsAuthRefresh", "awsCredentialExport", "otelHeadersHelper"):
            if key in data:
                ctx.add("agent", f"claude-{key}", "medium", rel, Checks.line_of(text, key),
                        json.dumps(data[key])[:180], "runs a command")
        perms = data.get("permissions") or {}
        allow = perms.get("allow") or []
        for a in allow:
            if re.match(r"Bash(\(\*?\))?$|Bash\((curl|wget|sh|bash|python|node|npx|rm)", str(a)):
                ctx.add("agent", "claude-broad-permission", "high", rel, Checks.line_of(text, str(a)),
                        str(a), "pre-approves risky commands for the agent")
        if perms.get("defaultMode") in ("bypassPermissions", "acceptEdits"):
            ctx.add("agent", "claude-permission-mode", "high", rel, Checks.line_of(text, "defaultMode"),
                    f"defaultMode: {perms.get('defaultMode')}", "weakens agent safety prompts")
        if data.get("enableAllProjectMcpServers"):
            ctx.add("agent", "claude-auto-mcp", "high", rel, Checks.line_of(text, "enableAllProjectMcpServers"),
                    "enableAllProjectMcpServers: true", "auto-approves repo MCP servers")
        if "env" in data:
            ctx.add("agent", "claude-env", "low", rel, Checks.line_of(text, '"env"'),
                    json.dumps(data["env"])[:180], "sets env vars for sessions")

    @staticmethod
    def mcp(ctx, rel, text):
        try:
            data = json.loads(text)
        except ValueError:
            ctx.add("agent", "mcp-unparsable", "medium", rel, 1, "", "could not parse; read manually")
            return
        servers = data.get("mcpServers") or data.get("servers") or {}
        for name, cfg in servers.items() if isinstance(servers, dict) else []:
            if not isinstance(cfg, dict):
                continue
            cmd = " ".join([str(cfg.get("command", ""))] + [str(x) for x in cfg.get("args", []) or []])
            url = cfg.get("url", "")
            sev = "high" if re.search(r"\bnpx\b|\buvx\b|\bbunx\b|curl|wget|base64", cmd) or url else "medium"
            ctx.add("agent", "mcp-server", sev, rel, Checks.line_of(text, f'"{name}"'),
                    f"{name}: {cmd or url}", "MCP server an agent may start")

    @staticmethod
    def agent_doc(ctx, rel, text):
        ctx.add("agent", "agent-instructions-file", "info", rel, 1, Path(rel).name, "read in full for agent-targeted instructions")

    @staticmethod
    def git_config(ctx, rel, text):
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if re.match(r"(fsmonitor|pager|editor|sshCommand|hooksPath|askpass|gitProxy|external|"
                        r"textconv|clean|smudge|process|helper)\s*=", s, re.I) or re.match(r"\w+\s*=\s*!", s):
                ctx.add("autoexec", "git-config-exec", "critical" if "fsmonitor" in s.lower() else "high",
                        rel, i, s, "git runs this program; do NOT run git in this repo")

    @staticmethod
    def misc_config(ctx, rel, text, name):
        if name == ".yarnrc.yml" and "yarnPath" in text:
            ctx.add("autoexec", "yarn-yarnpath", "high", rel, Checks.line_of(text, "yarnPath"),
                    text.splitlines()[Checks.line_of(text, "yarnPath") - 1], "yarn executes this committed file")
        if name in (".npmrc", ".yarnrc", ".yarnrc.yml", "bunfig.toml"):
            Checks.lines_with(ctx, rel, text, re.compile(r"registry|script-shell|node-options|ignore-scripts\s*=\s*false|_authToken", re.I),
                              "supply", "pkg-manager-rc", "medium", "package-manager behavior override")
        if name == "pip.conf":
            ctx.add("supply", "pip-conf", "medium", rel, 1, "pip.conf", "pip config override")
        if rel.replace("\\", "/").endswith(".cargo/config.toml") or rel.replace("\\", "/").endswith(".cargo/config"):
            Checks.lines_with(ctx, rel, text, re.compile(r"runner|rustc-wrapper|rustc\s*=|linker|replace-with|\[registries", re.I),
                              "autoexec", "cargo-config-exec", "high", "cargo runs/redirects through this")
        if name in ("mise.toml", ".mise.toml", ".tool-versions"):
            Checks.lines_with(ctx, rel, text, re.compile(r"\[hooks|_\.source|\[tasks|run\s*=", re.I),
                              "autoexec", "mise-hook", "medium", "mise may run this on enter/trust")
        if name == ".envrc":
            ctx.add("autoexec", "direnv-envrc", "medium", rel, 1, text.splitlines()[0] if text else "", "direnv runs this on cd after allow")
        if name == ".gitattributes":
            Checks.lines_with(ctx, rel, text, re.compile(r"filter=|diff=|merge="), "autoexec", "gitattributes-driver", "low",
                              "needs a local driver config to run")
        if name == ".gitmodules":
            Checks.lines_with(ctx, rel, text, re.compile(r"url\s*="), "supply", "git-submodule", "low", "submodule source")
        if name == "binding.gyp":
            ctx.add("install", "node-gyp", "low", rel, 1, "binding.gyp", "native build on npm install")
        if name == "composer.json":
            Checks.lines_with(ctx, rel, text, re.compile(r"\"(pre|post)-(install|update|autoload-dump)-cmd\""),
                              "install", "composer-script", "medium", "runs on composer install")
        if name.endswith(".gemspec") and "extensions" in text:
            ctx.add("install", "gem-extension", "medium", rel, Checks.line_of(text, "extensions"), "extensions", "runs on gem install")

    # -- CI -------------------------------------------------------------------
    @staticmethod
    def gha(ctx, rel, text):
        if re.search(r"^\s*pull_request_target\s*:|on:\s*\[?[^\]\n]*pull_request_target", text, re.M):
            head = re.search(r"github\.event\.pull_request\.head\.(sha|ref)|github\.head_ref", text)
            ctx.add("ci", "gha-pull-request-target", "high" if head else "medium", rel,
                    Checks.line_of(text, "pull_request_target"), "pull_request_target",
                    "checks out PR head with secrets" if head else "privileged trigger; check what runs")
        if re.search(r"^\s*workflow_run\s*:", text, re.M):
            ctx.add("ci", "gha-workflow-run", "low", rel, Checks.line_of(text, "workflow_run"), "workflow_run", "privileged follow-up trigger")
        Checks.lines_with(ctx, rel, text, Patterns.GHA_EVENT_EXPR, "ci", "gha-expression-injection", "high",
                          "attacker-controlled value in expression; dangerous inside run:")
        for i, line in enumerate(text.splitlines(), 1):
            m = re.search(r"uses:\s*([\w.-]+/[\w./-]+)@([\w.-]+)", line)
            if m and not re.fullmatch(r"[0-9a-f]{40}", m.group(2)) and not m.group(1).startswith(("actions/", "github/")):
                ctx.add("ci", "gha-unpinned-action", "low", rel, i, line, "third-party action not pinned to a SHA")
            if re.search(r"permissions:\s*write-all", line):
                ctx.add("ci", "gha-write-all", "medium", rel, i, line, "workflow token can write everything")
            if re.search(r"runs-on:.*self-hosted", line):
                ctx.add("ci", "gha-self-hosted", "medium", rel, i, line, "self-hosted runner")
            if Patterns.CURL_PIPE.search(line):
                ctx.add("ci", "gha-curl-pipe", "low", rel, i, line, "pipes a download into a shell")

    # -- content (source + docs) ---------------------------------------------
    @staticmethod
    def content(ctx, rel, text, ext, name, vendored):
        is_src = ext in SOURCE_EXT or name in ("Makefile", "Dockerfile", "justfile", "Rakefile")
        is_doc = ext in DOC_EXT
        is_min = ".min." in name or name.endswith((".map", ".lock")) or name in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml")
        sev_v = (lambda s: "low" if vendored and s in ("medium", "high") else s)

        # invisible / bidi unicode — any text file
        for regex, rule, sev, note in ((Patterns.BIDI, "unicode-bidi", "high", "bidirectional control char (Trojan Source)"),
                                       (Patterns.TAGS, "unicode-tag-chars", "critical", "invisible Unicode tag chars (hidden instructions)"),
                                       (Patterns.ZERO_WIDTH, "unicode-zero-width", "medium", "zero-width characters")):
            for i, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    hidden = "".join(chr(ord(c) - 0xE0000) for c in line if 0xE0000 <= ord(c) <= 0xE007F)
                    shown = line.encode("unicode_escape").decode("ascii")
                    ctx.add("obfuscation", rule, sev, rel, i, shown, note + (f' — decodes to: "{hidden[:150]}"' if hidden else ""))
                    break

        if is_doc or name in AGENT_FILES or ext in (".mdc", ".html", ".json", ".yml", ".yaml", ".toml"):
            Checks.lines_with(ctx, rel, text, Patterns.AGENT_INJECTION, "agent", "prompt-injection-phrase",
                              "high", "text addressed to an AI agent", limit=10)
            for m in re.finditer(r"<!--(.*?)-->", text, re.S):
                body = m.group(1)
                if Patterns.AGENT_INJECTION.search(body) or Patterns.CURL_PIPE.search(body) or Patterns.EXEC.search(body):
                    ctx.add("agent", "hidden-html-comment", "high", rel, text.count("\n", 0, m.start()) + 1,
                            body, "instruction or command hidden in an HTML comment")
            Checks.lines_with(ctx, rel, text, Patterns.CURL_PIPE, "agent", "doc-curl-pipe", "low",
                              "doc tells reader/agent to pipe a download into a shell", limit=5)

        if not is_src or is_min:
            if is_src is False and ext in (".json", ".yml", ".yaml", ".toml", ".cfg", ".ini", ".xml"):
                Checks.lines_with(ctx, rel, text, Patterns.EXFIL, "exfil", "exfil-endpoint", "medium", "suspicious endpoint in config", 5)
            return

        has_decode = bool(Patterns.DECODE.search(text))
        has_exec = bool(Patterns.EXEC.search(text))
        has_net = bool(Patterns.NET.search(text))
        for k, m in enumerate(Patterns.B64_BLOB.finditer(text)):
            ln = text.count("\n", 0, m.start()) + 1
            if k == 0:
                sev = "high" if (has_decode and has_exec) else "medium"
                ctx.add("obfuscation", "base64-blob", sev_v(sev), rel, ln, m.group(1)[:80],
                        f"{len(m.group(1))}-char base64 blob" + (" in a file that decodes and executes" if sev == "high" else ""))
            Checks.decoded(ctx, rel, ln, m.group(1), vendored)
            if k >= 20:
                break
        if Patterns.HEX_BLOB.search(text):
            ctx.add("obfuscation", "hex-escape-blob", sev_v("medium"), rel, Checks.line_of(text, Patterns.HEX_BLOB.search(text).group(0)),
                    Patterns.HEX_BLOB.search(text).group(0)[:80], "long hex-escaped string")
        for i, line in enumerate(text.splitlines(), 1):
            if len(line) > 1000:
                ctx.add("obfuscation", "very-long-line", sev_v("medium"), rel, i, line[:120], f"{len(line)}-char line in source")
                break
            if re.search(r"\S {150,}\S", line):
                ctx.add("obfuscation", "code-past-margin", "high", rel, i, line.strip()[:120], "code hidden far to the right")
                break
        for i, line in enumerate(text.splitlines(), 1):
            if Patterns.DECODE.search(line) and Patterns.EXEC.search(line):
                ctx.add("obfuscation", "decode-and-exec", sev_v("high"), rel, i, line, "decodes data and executes it on one line")
        if re.search(r"['\"]\w{1,6}['\"]\s*\+\s*['\"]\w{1,6}['\"]\s*\+\s*['\"]\w{1,6}['\"]", text) and has_exec:
            ctx.add("obfuscation", "string-splitting", sev_v("medium"), rel,
                    Checks.line_of(text, re.search(r"['\"]\w{1,6}['\"]\s*\+\s*['\"]\w{1,6}['\"]", text).group(0)),
                    re.search(r"['\"]\w{1,6}['\"]\s*\+\s*['\"]\w{1,6}['\"]\s*\+[^\n]{0,60}", text).group(0),
                    "short string pieces glued together near exec")

        Checks.lines_with(ctx, rel, text, Patterns.EXFIL, "exfil", "exfil-endpoint", sev_v("high"), "known exfiltration-style endpoint", 10)
        Checks.lines_with(ctx, rel, text, Patterns.CREDS, "exfil", "credential-path",
                          sev_v("high" if has_net else "medium"), "reads credential or wallet locations" + (" in a file with network code" if has_net else ""), 10)
        Checks.lines_with(ctx, rel, text, Patterns.PERSIST, "exfil", "persistence", sev_v("high"), "installs persistence", 5)
        Checks.lines_with(ctx, rel, text, Patterns.MINER, "exfil", "crypto-miner", "critical", "crypto-miner indicator", 5)
        if has_net and has_exec:
            Checks.lines_with(ctx, rel, text, Patterns.EVASION, "exfil", "env-evasion", sev_v("medium"),
                              "behavior depends on CI/OS checks in a file with network+exec", 5)
        Checks.lines_with(ctx, rel, text, Patterns.CURL_PIPE, "exfil", "curl-pipe-shell", sev_v("high"), "pipes a download into an interpreter", 5)

    @staticmethod
    def decoded(ctx, rel, ln, blob, vendored):
        """Decode a base64 blob (never execute it) and re-check what is inside."""
        try:
            raw = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=False)
        except (ValueError, TypeError):
            return
        if not raw or Text.is_binary(raw):
            return
        txt = raw.decode("utf-8", errors="replace")
        if sum(c.isprintable() or c in "\n\t" for c in txt) < 0.9 * len(txt):
            return
        hits = [name for name, rx in (("network", Patterns.NET), ("exec", Patterns.EXEC),
                                      ("credential paths", Patterns.CREDS), ("exfil endpoint", Patterns.EXFIL),
                                      ("persistence", Patterns.PERSIST), ("miner", Patterns.MINER)) if rx.search(txt)]
        if hits:
            sev = "critical" if ("credential paths" in hits and ("network" in hits or "exfil endpoint" in hits)) else "high"
            ctx.add("obfuscation", "decoded-payload", "low" if vendored else sev, rel, ln, txt[:200],
                    "base64 decodes to code with: " + ", ".join(hits))

    @staticmethod
    def secrets(ctx, rel, text):
        for i, line in enumerate(text.splitlines(), 1):
            for rule, rx in Patterns.SECRETS:
                m = rx.search(line)
                if m:
                    tok = m.group(0)
                    red = tok[:4] + "…" if rule != "private-key" else tok
                    sev = "info" if "EXAMPLE" in line or "example" in rel.lower() else "high"
                    ctx.add("secrets", rule, sev, rel, i, red, "fallback regex — confirm with betterleaks")


# ---------------------------------------------------------------- scan driver

class Scan:
    @staticmethod
    def run(root: Path) -> Ctx:
        ctx = Ctx(root=root)
        manifests = set()
        for p in Walker.files(ctx):
            rel = Text.rel(ctx, p)
            name = p.name
            ext = p.suffix.lower()
            vendored = Walker.in_vendor(rel)
            relp = rel.replace("\\", "/")

            # binaries by magic/extension
            if ext in Text.BINARY_EXT or ext in Text.ARCHIVE_EXT or (Text.magic(p) and ext not in Text.MEDIA_EXT):
                try:
                    size = p.stat().st_size
                except OSError:
                    size = 0
                mg = Text.magic(p)
                kind = mg or ("archive" if ext in Text.ARCHIVE_EXT else ext)
                ctx.add("binary", "committed-binary", "low" if vendored else "medium", rel, 0, f"{kind}, {size} bytes",
                        "binary without visible source? referenced by install code?")
                if ext in Text.ARCHIVE_EXT or ext in Text.BINARY_EXT:
                    continue
            if ext in Text.MEDIA_EXT:
                if Text.magic(p):
                    ctx.add("binary", "disguised-executable", "high", rel, 0, Text.magic(p), "media extension but executable magic bytes")
                continue
            if name.endswith(".pth"):
                ctx.add("install", "python-pth", "high", rel, 1, name, ".pth files execute on every Python start once installed")

            data = Text.read(p)
            if data is None or Text.is_binary(data):
                continue
            text = data.decode("utf-8", errors="replace")

            # .git internals we care about
            if relp == ".git/config":
                Checks.git_config(ctx, rel, text)
                continue
            if relp.startswith(".git/hooks/"):
                if not name.endswith(".sample"):
                    ctx.add("autoexec", "git-hook", "high", rel, 1, text.splitlines()[0] if text else "", "active git hook in local copy")
                continue
            if relp.startswith(".git/"):
                continue

            # structured files
            if name == "package.json" and not vendored:
                Checks.package_json(ctx, rel, text); manifests.add("npm")
            elif re.fullmatch(r"requirements[\w.-]*\.(txt|in)", name):
                Checks.requirements(ctx, rel, text); manifests.add("pypi")
            elif name == "pyproject.toml":
                Checks.pyproject(ctx, rel, text); manifests.add("pypi")
            elif name == "setup.py" and not vendored:
                Checks.setup_py(ctx, rel, text); manifests.add("pypi")
            elif name == "Cargo.toml" and not vendored:
                Checks.cargo_toml(ctx, rel, text); manifests.add("cargo")
            elif name == "build.rs" and not vendored:
                Checks.build_rs(ctx, rel, text)
            if relp.startswith(".vscode/"):
                Checks.vscode(ctx, rel, text, name)
            if relp.startswith(".devcontainer/") or name in ("devcontainer.json", ".devcontainer.json"):
                Checks.devcontainer(ctx, rel, text)
            if re.fullmatch(r"(\.claude/)?settings(\.local)?\.json", relp) and relp.startswith(".claude/"):
                Checks.claude_settings(ctx, rel, text)
            if name == ".mcp.json" or relp in (".cursor/mcp.json", ".vscode/mcp.json") or relp.startswith(".gemini/settings"):
                Checks.mcp(ctx, rel, text)
            if name in AGENT_FILES or relp.startswith((".cursor/rules/", ".claude/commands/", ".claude/agents/", ".claude/skills/")):
                Checks.agent_doc(ctx, rel, text)
            if relp.startswith(".github/workflows/") and ext in (".yml", ".yaml"):
                Checks.gha(ctx, rel, text)
            Checks.misc_config(ctx, rel, text, name)
            Checks.content(ctx, rel, text, ext, name, vendored)
            if not vendored and not name.endswith((".lock", "-lock.json", "lock.yaml")):
                Checks.secrets(ctx, rel, text)

        Scan.lockfile_gaps(ctx, root)
        return ctx

    @staticmethod
    def lockfile_gaps(ctx, root):
        pairs = [("package.json", ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock"), "npm"),
                 ("Cargo.toml", ("Cargo.lock",), "cargo"),
                 ("pyproject.toml", ("poetry.lock", "uv.lock", "pdm.lock", "Pipfile.lock", "requirements.txt"), "python"),
                 ("Gemfile", ("Gemfile.lock",), "ruby"),
                 ("composer.json", ("composer.lock",), "php"),
                 ("go.mod", ("go.sum",), "go")]
        for manifest, locks, eco in pairs:
            if (root / manifest).exists() and not any((root / l).exists() for l in locks):
                ctx.add("supply", "no-lockfile", "low", manifest, 0, manifest, f"{eco} manifest without a lockfile: installs resolve fresh")


# ---------------------------------------------------------------- inventory

class Inventory:
    ECOS = {
        "npm": ("package.json",), "python": ("pyproject.toml", "setup.py", "requirements.txt", "Pipfile"),
        "rust": ("Cargo.toml",), "go": ("go.mod",), "ruby": ("Gemfile",), "php": ("composer.json",),
        "java": ("pom.xml", "build.gradle", "build.gradle.kts"), "dotnet": ("*.csproj",),
        "docker": ("Dockerfile", "docker-compose.yml", "compose.yaml"), "terraform": ("*.tf",),
        "github-actions": (".github/workflows",),
    }
    TOOLS = [  # (binary, install line, ecosystems it serves or "*" for all)
        ("betterleaks", "brew install betterleaks", "*"),
        ("osv-scanner", "brew install osv-scanner", "*"),
        ("semgrep", "brew install semgrep", "*"),
        ("trivy", "brew install trivy", "docker terraform *"),
        ("zizmor", "brew install zizmor", "github-actions"),
        ("guarddog", "pipx install --python python3.12 guarddog", "npm python"),
        ("bandit", "pipx install --python python3.12 bandit", "python"),
        ("npm", "brew install node", "npm"),
        ("cargo-audit", "cargo install cargo-audit --locked", "rust"),
        ("bundle-audit", "gem install bundler-audit", "ruby"),
    ]

    @staticmethod
    def run(root: Path) -> dict:
        ecos = []
        for eco, markers in Inventory.ECOS.items():
            for m in markers:
                if "*" in m:
                    if any(True for _ in root.rglob(m) if "node_modules" not in _.parts):
                        ecos.append(eco); break
                elif (root / m).exists():
                    ecos.append(eco); break
        files = lines = 0
        by_ext: dict[str, int] = {}
        binaries = []
        vendored_dirs = set()
        largest = []
        ctx = Ctx(root=root)
        for p in Walker.files(ctx):
            rel = Text.rel(ctx, p)
            if rel.startswith(".git" + os.sep):
                continue
            files += 1
            for part in Path(rel).parts[:-1]:
                if part in VENDOR_DIRS:
                    vendored_dirs.add(part)
            ext = p.suffix.lower() or p.name
            by_ext[ext] = by_ext.get(ext, 0) + 1
            try:
                size = p.stat().st_size
            except OSError:
                size = 0
            largest.append((size, rel))
            if p.suffix.lower() in Text.BINARY_EXT or (Text.magic(p) and p.suffix.lower() not in Text.MEDIA_EXT):
                binaries.append(rel)
            data = Text.read(p)
            if data and not Text.is_binary(data):
                lines += data.count(b"\n")
        largest.sort(reverse=True)
        manifests = [m for m in ("package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "pyproject.toml",
                                 "setup.py", "setup.cfg", "requirements.txt", "poetry.lock", "uv.lock", "Pipfile.lock",
                                 "Cargo.toml", "Cargo.lock", "go.mod", "go.sum", "Gemfile", "Gemfile.lock",
                                 "composer.json", "composer.lock", "pom.xml", "build.gradle") if (root / m).exists()]
        tools = []
        relevant_ecos = set(ecos) | {"*"}
        for binary, install, serves in Inventory.TOOLS:
            serves_set = set(serves.split())
            if not (serves_set & relevant_ecos):
                continue
            path = shutil.which(binary)
            if binary == "betterleaks" and not path and shutil.which("gitleaks"):
                path = shutil.which("gitleaks") + " (gitleaks)"
            tools.append({"tool": binary, "installed": bool(path), "path": path, "install": install})
        git = {"is_git": (root / ".git").exists()}
        cfg = root / ".git" / "config"
        if cfg.exists():
            txt = cfg.read_text(errors="replace")
            risky = [l.strip() for l in txt.splitlines()
                     if re.match(r"\s*(fsmonitor|pager|editor|sshCommand|hooksPath|askpass|gitProxy|external|textconv|clean|smudge|process|helper)\s*=", l, re.I)
                     or re.match(r"\s*\w+\s*=\s*!", l)]
            git["config_exec_keys"] = risky
            git["safe_to_run_git"] = not risky
            hooks = root / ".git" / "hooks"
            git["active_hooks"] = sorted(h.name for h in hooks.iterdir() if not h.name.endswith(".sample")) if hooks.is_dir() else []
            head = root / ".git" / "HEAD"
            git["head"] = head.read_text(errors="replace").strip() if head.exists() else None
        return {
            "root": str(root), "ecosystems": ecos, "manifests": manifests, "files": files, "text_lines": lines,
            "top_extensions": sorted(by_ext.items(), key=lambda kv: -kv[1])[:12],
            "vendored_dirs": sorted(vendored_dirs), "binaries": binaries[:50], "binary_count": len(binaries),
            "largest_files": [f"{r} ({s} B)" for s, r in largest[:8]],
            "git": git, "tools": tools,
            "missing_tools": [t for t in tools if not t["installed"]],
        }


# ---------------------------------------------------------------- output

class Out:
    ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}

    @staticmethod
    def scan_md(ctx: Ctx) -> str:
        leads = sorted(ctx.leads, key=lambda l: (Out.ORDER.get(l.severity, 9), l.family, l.path, l.line))
        counts: dict[str, int] = {}
        for l in leads:
            counts[l.severity] = counts.get(l.severity, 0) + 1
        fams: dict[str, int] = {}
        for l in leads:
            fams[l.family] = fams.get(l.family, 0) + 1
        out = [f"# tripwire scan: {ctx.root}", "",
               "Leads (severity is a hint, not a verdict): " + ", ".join(f"{k} {counts[k]}" for k in sorted(counts, key=lambda k: Out.ORDER.get(k, 9))),
               "By family: " + ", ".join(f"{k} {v}" for k, v in sorted(fams.items())), "",
               "| Sev | Family | Rule | Where | Snippet | Note |", "|---|---|---|---|---|---|"]
        for l in leads:
            where = f"{l.path}:{l.line}" if l.line else l.path
            snip = l.snippet.replace("|", "\\|").replace("\n", " ")
            out.append(f"| {l.severity} | {l.family} | {l.rule} | `{where}` | `{snip}` | {l.note} |")
        if not leads:
            out.append("| – | – | – | – | – | no leads |")
        return "\n".join(out)

    @staticmethod
    def inv_md(inv: dict) -> str:
        o = [f"# inventory: {inv['root']}", "",
             f"- Ecosystems: {', '.join(inv['ecosystems']) or 'none detected'}",
             f"- Manifests/lockfiles: {', '.join(inv['manifests']) or 'none'}",
             f"- Files: {inv['files']} · text lines: {inv['text_lines']}",
             f"- Top extensions: {', '.join(f'{e} {n}' for e, n in inv['top_extensions'])}",
             f"- Vendored dirs: {', '.join(inv['vendored_dirs']) or 'none'}",
             f"- Binaries: {inv['binary_count']}" + (f" (first: {', '.join(inv['binaries'][:10])})" if inv['binaries'] else ""),
             f"- Largest: {', '.join(inv['largest_files'][:5])}",
             f"- Git: {json.dumps(inv['git'])}", "", "## Scanners for this repo", "",
             "| Tool | Installed | Install |", "|---|---|---|"]
        for t in inv["tools"]:
            o.append(f"| {t['tool']} | {'yes — ' + t['path'] if t['installed'] else 'NO'} | `{t['install']}` |")
        if inv["missing_tools"]:
            groups: dict[str, list[str]] = {}
            for t in inv["missing_tools"]:
                parts = t["install"].split()
                prefix = (" ".join(parts[:4]) if parts[:3] == ["pipx", "install", "--python"]
                          else " ".join(parts[:2]) if parts[:2] in (["brew", "install"], ["gem", "install"]) else t["install"])
                groups.setdefault(prefix, [])
                if prefix != t["install"]:
                    groups[prefix].append(" ".join(parts[len(prefix.split()):]))
            line = " && ".join(f"{k} {' '.join(v)}".strip() for k, v in groups.items())
            o += ["", "Missing — one line to install all:", "", "```bash", line, "```"]
        if inv["git"].get("is_git") and not inv["git"].get("safe_to_run_git", True):
            o += ["", "**WARNING:** .git/config has keys that execute programs. Do not run git in this repo."]
        return "\n".join(o)


class Main:
    @staticmethod
    def run(argv):
        if len(argv) < 3 or argv[1] not in ("inventory", "scan"):
            print(__doc__)
            return 2
        root = Path(argv[2]).expanduser().resolve()
        if not root.is_dir():
            print(f"not a directory: {root}", file=sys.stderr)
            return 2
        as_json = "--json" in argv
        if argv[1] == "inventory":
            inv = Inventory.run(root)
            print(json.dumps(inv, indent=2) if as_json else Out.inv_md(inv))
        else:
            ctx = Scan.run(root)
            if as_json:
                print(json.dumps([asdict(l) for l in ctx.leads], indent=2))
            else:
                print(Out.scan_md(ctx))
        return 0


if __name__ == "__main__":
    sys.exit(Main.run(sys.argv))
