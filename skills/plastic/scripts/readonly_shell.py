"""The shell that /plastic gives to make: it runs a command only if the command just reads.

`make -n` is not a pure dry run. Make still runs `$(shell ...)` and `!=` while it
parses, every recipe line that starts with `+` or contains `$(MAKE)`, and the rules
that rebuild included files. Reading the Makefile cannot find them all, because a
command can be built from variables. So inventory.py starts make with `SHELL=<this>`.
Make then hands over each final, expanded command, and this file decides.

The rule is default deny: anything it does not fully understand is refused, logged,
and reported. A refused command prints nothing and exits 0.
"""

from __future__ import annotations

import json
import re
import subprocess


class ReadOnlyShell:
    """Decides on shell commands, and runs the ones that are allowed."""

    # A fresh environment, because the Makefile can export BASH_ENV and the like. Git gets no locks
    # (`status` rewrites the index), and runs no program that a config inside the repo names.
    ENV = {"LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_COUNT": "2",
           "GIT_CONFIG_KEY_0": "safe.bareRepository", "GIT_CONFIG_VALUE_0": "explicit",
           "GIT_CONFIG_KEY_1": "core.fsmonitor", "GIT_CONFIG_VALUE_1": "false"}
    # No option or argument of these can write a file or start a program.
    PLAIN = {"basename", "cat", "cd", "column", "cut", "dirname", "echo", "egrep", "expr", "false",
             "fgrep", "getconf", "grep", "head", "id", "jq", "ls", "nproc", "printenv", "pwd",
             "readlink", "realpath", "tail", "tr", "true", "uname", "wc", "which", "whoami", ":"}
    # These can, so each has a check below.
    CHECKED = {"[", "awk", "command", "date", "find", "git", "hostname", "printf", "sed", "sort",
               "sysctl", "test", "uniq"}
    HARMLESS_ENV = re.compile(r"(?:LC_[A-Z]+|LANG|TZ)=[\w./:+-]*")
    HARMLESS_REDIRECT = re.compile(r"(?:[12]?>>?\s*/dev/null|&>\s*/dev/null|[12]>&[12])(?=$|[\s;|&])")
    GIT_READS = {"describe", "log", "ls-files", "ls-tree", "rev-list", "rev-parse", "show", "status"}
    FIND_ACTIONS = ("-exec", "-ok", "-delete", "-fprint", "-fls")
    SORT_OPTION = re.compile(r"-[bdfghiMnrRsuVz]*(?:k[\d.,bdfginr]*|t.?)?")
    SED_ADDRESS = r"(?:(?:\d+|\$|/(?:[^/\\\n]|\\.)*/)(?:,(?:\d+|\$|/(?:[^/\\\n]|\\.)*/))?)?!?"

    def __init__(self, path: str, log: str, allowed: list[str]):
        self.path = path
        self.log = log
        self.allowed = allowed

    def main(self, argv: list[str]) -> int:
        command = argv[-1] if len(argv) > 1 else ""
        if command not in self.allowed and not self.reads_only(command):
            with open(self.log, "a", encoding="utf-8") as log:
                log.write(json.dumps(command) + "\n")
            return 0
        return subprocess.run(["/bin/sh", "-c", command], env={**self.ENV, "PATH": self.path}).returncode

    @classmethod
    def reads_only(cls, command: str) -> bool:
        commands = cls._split(command)
        return bool(commands) and all(cls._simple(words) for words in commands)

    @classmethod
    def _split(cls, text: str) -> list[list[tuple[str, bool]]] | None:
        """The simple commands in a line, as (word, has a glob) pairs. None: not understood."""
        text = text.strip()
        if "`" in text or "\r" in text or "\0" in text:
            return None
        commands: list[list[tuple[str, bool]]] = [[]]
        word: str | None = None
        glob = False
        index = 0

        def finish() -> None:
            nonlocal word, glob
            if word is not None:
                commands[-1].append((word, glob))
            word, glob = None, False

        while index < len(text):
            char = text[index]
            if word is None and (redirect := cls.HARMLESS_REDIRECT.match(text, index)):
                index = redirect.end()
                continue
            if char in " \t":
                finish()
            elif char == "'":
                end = text.find("'", index + 1)
                if end == -1:
                    return None
                word = (word or "") + text[index + 1:end]
                index = end
            elif char == '"':
                word = word or ""
                index += 1
                while index < len(text) and text[index] != '"':
                    if text[index] == "$" and re.match(r"\$[\w({@*#?$!'\[-]", text[index:]):
                        return None
                    if text[index:index + 2] == "\\\n":
                        index += 2
                        continue
                    if text[index] == "\\" and index + 1 < len(text) and text[index + 1] in '$"\\':
                        index += 1
                    word += text[index]
                    index += 1
                if index >= len(text):
                    return None
            elif char == "\\":
                if index + 1 >= len(text):
                    return None
                if text[index + 1] != "\n":  # a backslash at the end of a line joins the next one
                    word = (word or "") + text[index + 1]
                index += 1
            elif char in ";|&":
                finish()
                pair = text[index:index + 2]
                if char == "&" and pair != "&&":
                    return None
                index += pair in {"&&", "||"}
                commands.append([])
            elif char in "\n$<>(){}#~" or (char == "!" and word is None):
                return None
            else:
                glob = glob or char in "*?["
                word = (word or "") + char
            index += 1
        finish()
        if not commands[-1] and len(commands) > 1 and text.endswith(";"):
            commands.pop()
        # Look at the finished words: quotes can hide a `$(` in the raw text, as in `$''(`. Bash
        # runs one that sits in an array index, for example in `printf -v 'a[$(x)]'`.
        if any(not cls._only_awk_fields(word) for words in commands for word, _ in words):
            return None
        return commands if all(commands) else None

    @staticmethod
    def _only_awk_fields(text: str) -> bool:
        """Whether every `$(` is an awk field such as `$(NF-1)`, which no shell would run."""
        return not re.search(r"\$\((?!NF(?:-\d+)?\))", text)

    @classmethod
    def _simple(cls, words: list[tuple[str, bool]]) -> bool:
        while words and cls.HARMLESS_ENV.fullmatch(words[0][0]):
            words = words[1:]
        if not words:
            return False
        (name, _), rest = words[0], words[1:]
        args = [word for word, _ in rest]
        if name in cls.PLAIN:
            return True
        if name not in cls.CHECKED:
            return False
        # An unquoted glob can expand to a file whose name is an option (`-delete`).
        if any(glob for word, glob in rest if not (name == "[" and word == "]")):
            return False
        return getattr(cls, "_" + {"[": "test"}.get(name, name))(args)

    @staticmethod
    def _test(args: list[str]) -> bool:
        return "-v" not in args

    @staticmethod
    def _printf(args: list[str]) -> bool:
        return bool(args) and not args[0].startswith("-")

    @staticmethod
    def _command(args: list[str]) -> bool:
        return bool(args) and args[0] in {"-v", "-V"}

    @staticmethod
    def _hostname(args: list[str]) -> bool:
        return all(arg in {"-s", "-f"} for arg in args)

    @staticmethod
    def _sysctl(args: list[str]) -> bool:
        return all(arg == "-n" or re.fullmatch(r"[a-z][\w.]*", arg) for arg in args)

    @staticmethod
    def _date(args: list[str]) -> bool:
        return all(re.fullmatch(r"\+.*|-u|-R|-I\w*|--utc|--iso-8601(=\w+)?", arg) for arg in args)

    @classmethod
    def _find(cls, args: list[str]) -> bool:
        return not any(arg.startswith(cls.FIND_ACTIONS) for arg in args)

    @classmethod
    def _sort(cls, args: list[str]) -> bool:
        return all(not arg.startswith("-") or cls.SORT_OPTION.fullmatch(arg) for arg in args)

    @staticmethod
    def _uniq(args: list[str]) -> bool:
        return all(re.fullmatch(r"-[cdiu]+", arg) for arg in args)

    @classmethod
    def _git(cls, args: list[str]) -> bool:
        while args[:1] == ["-C"]:
            args = args[2:]
        if not args or any(arg.startswith("--ou") for arg in args):
            return False
        sub, rest = args[0], args[1:]
        return (sub in cls.GIT_READS
                or (sub == "branch" and rest == ["--show-current"])
                or (sub == "remote" and (rest == ["-v"] or rest[:1] == ["get-url"]))
                or (sub == "config" and rest[:1] == ["--get"])
                or (sub == "symbolic-ref" and len([a for a in rest if not a.startswith("-")]) == 1
                    and all(a in {"--short", "-q", "HEAD"} or not a.startswith("-") for a in rest)))

    @staticmethod
    def _awk(args: list[str]) -> bool:
        index = 0
        while index < len(args) and args[index].startswith("-"):
            if not re.match(r"-[Fv]", args[index]):
                return False
            index += 1 if len(args[index]) > 2 else 2
        if index >= len(args):
            return False
        program = args[index].replace("||", "")
        # A `>` inside a string is harmless. Drop the strings, but only when it is certain where they
        # are: a quote inside a regex or a comment shifts them, and then one spans a `/` or a line end.
        string = r'"((?:[^"\\]|\\.)*)"'
        if "\n" not in program and not any("/" in text for text in re.findall(string, program)):
            program = re.sub(string, '""', program)
        # Awk can write and start programs with these; `@name` loads code or calls by name.
        return not re.search(r"system|getline|[|>]|@\s*[A-Za-z_]", program)

    @classmethod
    def _sed(cls, args: list[str]) -> bool:
        scripts: list[str] = []
        index = 0
        while index < len(args) and args[index].startswith("-"):
            if args[index] == "-e" and index + 1 < len(args):
                scripts.append(args[index + 1])
                index += 1
            elif args[index] not in {"-n", "-E", "-r", "-nE", "-nr", "-En", "-rn"}:
                return False
            index += 1
        rest = args[index:]
        if not scripts:
            scripts, rest = rest[:1], rest[1:]
        if not scripts or any(arg.startswith("-") for arg in rest):
            return False
        return all(cls._sed_script(script) for script in scripts)

    @classmethod
    def _sed_script(cls, script: str) -> bool:
        """Only `s` with harmless flags, `p`, `d` and `q`: `w` writes files and `e` runs programs."""
        while script := script.strip(" ;"):
            head = re.match(cls.SED_ADDRESS + r"\s*", script)
            script = script[head.end():]
            if cls._open_bracket(head.group()):
                return False
            if script[:1] == "s" and len(script) > 1 and re.match(r"[^\w\s\\\[\];]", script[1]):
                mark = re.escape(script[1])
                part = rf"(?:[^{mark}\\\n]|\\[^\n])*"
                step = re.match(rf"s{mark}({part}){mark}{part}{mark}[gIip\d]*", script)
                if step and cls._open_bracket(step.group(1)):
                    return False
            else:
                step = re.match(r"[pdq]", script)
            if not step:
                return False
            script = script[step.end():]
            if script and not re.match(r"\s*;", script):
                return False
        return True

    @staticmethod
    def _open_bracket(pattern: str) -> bool:
        """Whether a `[` is still open where this file thinks a pattern ends.

        For `[/]`, one sed ends the pattern at the slash and another does not.
        """
        return bool(re.search(r"\[\^?\]?[^\]]*$", pattern.rstrip("/ ")))
