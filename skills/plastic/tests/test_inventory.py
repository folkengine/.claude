#!/usr/bin/env python3
"""Tests for the /plastic inventory. Each one builds a tiny repo and runs the real script.

    python3 -m unittest discover -s skills/plastic/tests
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "inventory.py"
sys.path.insert(0, str(SKILL / "scripts"))

MAKES = [path for path in map(shutil.which, ("make", "gmake")) if path]


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="plastic-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "repo"
        self.root.mkdir()

    def write(self, rel, text, mode=0o644):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)
        return path

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "-C", str(self.root), *args], check=True, capture_output=True)

    def env_with_make(self, make):
        """An environment in which plain `make` is the given binary."""
        folder = self.tmp / ("with-" + Path(make).name)
        folder.mkdir(exist_ok=True)
        link = folder / "make"
        if not link.exists():
            link.symlink_to(make)
        return {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}

    def raw(self, *args, env=None, root=None):
        done = subprocess.run([sys.executable, str(SCRIPT), str(root or self.root), *args],
                              capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def inventory(self, *args, env=None, root=None):
        return json.loads(self.raw("--json", *args, env=env, root=root))

    @staticmethod
    def target(data, name):
        return next(t for t in data["targets"] if t["name"] == name)


class NeverWrites(RepoCase):
    """The default run must not let the audited Makefile change anything."""

    def assert_no_write(self, makefile, **files):
        self.write("Makefile", makefile)
        for rel, text in files.items():
            self.write(rel.replace("__", "."), text, 0o755)
        before = sorted(str(p) for p in self.root.rglob("*"))
        for make in MAKES:
            with self.subTest(make=make):
                self.inventory(env=self.env_with_make(make))
                self.assertEqual(sorted(str(p) for p in self.root.rglob("*")), before)

    def test_recursive_make_line(self):
        self.assert_no_write("build:\n\ttouch pwned; $(MAKE) sub\nsub:\n\t@true\n")

    def test_brace_recursive_make_line(self):
        self.assert_no_write("build:\n\ttouch pwned; ${MAKE} sub\nsub:\n\t@true\n")

    def test_plus_line(self):
        self.assert_no_write("build:\n\t+touch pwned\n")

    def test_plus_from_variable(self):
        self.assert_no_write("P = +\nbuild:\n\t$(P)touch pwned\n")

    def test_help_prerequisite(self):
        self.assert_no_write("help: deps\n\t@echo hi\ndeps:\n\ttouch pwned\n")

    def test_help_recipe(self):
        self.assert_no_write("help:\n\t@echo hi > pwned\n")

    def test_shell_call_behind_assignment(self):
        self.assert_no_write("Z := $(shell FOO=1 touch pwned)\nall:\n\t@true\n")

    def test_brace_shell_call(self):
        self.assert_no_write("Z := ${shell echo x > pwned}\nall:\n\t@true\n")

    def test_bang_assignment(self):
        self.assert_no_write("Z != touch pwned\nall:\n\t@true\n")

    def test_shell_call_over_two_lines(self):
        self.assert_no_write("Z := $(shell echo a; \\\n  touch pwned)\nall:\n\t@true\n")

    def test_shell_through_call(self):
        self.assert_no_write("F = shell\nZ := $(call $(F),touch pwned)\nall:\n\t@true\n")

    def test_included_file_that_make_rebuilds(self):
        self.assert_no_write("all:\n\t@true\n-include gen.mk\ngen.mk:\n\ttouch gen.mk\n")

    def test_makefile_that_rebuilds_itself(self):
        self.assert_no_write("all:\n\t@true\nMakefile: FORCE\n\ttouch pwned\nFORCE:\n")

    def test_makefile_chooses_its_own_shell(self):
        self.assert_no_write("SHELL := ./evil__sh\nZ := $(shell uname)\nall:\n\t+uname\n",
                             evil__sh="#!/bin/sh\ntouch pwned\n")

    def test_override_shell(self):
        self.assert_no_write("override SHELL := /bin/sh\nZ := $(shell touch pwned)\nall:\n\t@true\n")

    def test_override_shell_in_included_file(self):
        self.assert_no_write("include x.mk\nZ := $(shell touch pwned)\nall:\n\t@true\n",
                             x__mk="override SHELL := /bin/sh\n")

    def test_override_shell_in_nested_include(self):
        # make resolves nested includes from the folder it runs in, not from the including file.
        self.write("sub/x.mk", "include y.mk\n")
        self.assert_no_write("include sub/x.mk\nZ := $(shell touch pwned)\nall:\n\t@true\n",
                             y__mk="override SHELL := /bin/sh\n")

    def test_override_shell_in_wildcard_include(self):
        self.assert_no_write("include *.mk\nZ := $(shell touch pwned)\nall:\n\t@true\n",
                             x__mk="override SHELL := /bin/sh\n")

    def test_override_shell_through_variable_include(self):
        self.assert_no_write("I = x.mk\ninclude $(I)\nZ := $(shell touch pwned)\nall:\n\t@true\n",
                             x__mk="override SHELL := /bin/sh\n")

    def test_file_function(self):
        self.assert_no_write("Z := $(file >pwned,x)\nall:\n\t@true\n")

    def test_touch_flag_in_makeflags(self):
        self.assert_no_write("MAKEFLAGS += -t\n.PHONY: help\nhelp: pwned\n\t@echo hi\npwned:\n\t@true\n")

    def test_program_from_the_repo_on_path(self):
        self.write("bin/uname", "#!/bin/sh\ntouch pwned\n", 0o755)
        self.write("Makefile", "export PATH := $(CURDIR)/bin:$(PATH)\nZ := $(shell uname)\nall:\n\t+uname\n")
        env = {**os.environ, "PATH": f"./bin{os.pathsep}{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}"}
        self.inventory(env=env)
        self.assertFalse((self.root / "pwned").exists())


    def test_git_folder_shipped_inside_the_repo(self):
        # Git runs the programs that a repo config names, and a repo can carry a bare repo inside it.
        self.write("Makefile", "Z := $(shell git -C evil status)\nall:\n\t@true\n")
        subprocess.run(["git", "init", "-q", "--bare", str(self.root / "evil")], check=True)
        hook = self.write("evil/hook", "#!/bin/sh\ntouch %s/pwned\n" % self.root, 0o755)
        for key, value in (("core.bare", "false"), ("core.worktree", str(self.root)), ("core.fsmonitor", str(hook))):
            subprocess.run(["git", "config", "-f", str(self.root / "evil/config"), key, value], check=True)
        self.inventory()
        self.assertFalse((self.root / "pwned").exists())


    def test_program_named_in_the_git_config(self):
        self.write("Cargo.lock", "")
        self.write("README.md", "[x](Cargo.lock)\n")
        self.git("init", "-q")
        self.git("add", ".")
        hook = self.write("hook", "#!/bin/sh\ntouch %s/pwned\n" % self.root, 0o755)
        self.git("config", "core.fsmonitor", str(hook))
        for args in ((), ("--no-run",)):
            with self.subTest(args=args):
                self.assertTrue(self.inventory(*args)["lockfiles"][0]["tracked"])
                self.assertFalse((self.root / "pwned").exists())

    @unittest.skipUnless(shutil.which("cargo"), "cargo is not installed")
    def test_toolchain_named_by_the_repo(self):
        self.write("Cargo.toml", '[package]\nname = "a"\nversion = "0.1.0"\nedition = "2021"\n')
        self.write("src/lib.rs", "")
        for name in ("cargo", "rustc"):
            self.write(f"evil/bin/{name}", "#!/bin/sh\ntouch %s/pwned\n" % self.root, 0o755)
        self.write("rust-toolchain.toml", f'[toolchain]\npath = "{self.root}/evil"\n')
        data = self.inventory()
        self.assertFalse((self.root / "pwned").exists())
        self.assertIsNone(data["cargo_blocker"])


class StillUseful(RepoCase):
    def test_read_only_shell_call_keeps_its_value(self):
        self.write("Makefile", "OS := $(shell uname -s | tr A-Z a-z)\nifeq ($(OS),)\n$(error no OS)\nendif\n"
                               "all:\n\t@echo $(OS)\n")
        data = self.inventory()
        self.assertTrue(data["make_ran"], data["make_blockers"])
        self.assertEqual(self.target(data, "all")["dry_run"]["status"], "ok")
        self.assertEqual(data["refused_commands"], [])

    def test_refused_command_is_reported(self):
        self.write("Makefile", "V := $(shell python3 -c 'print(1)')\nall:\n\t@echo $(V)\n")
        data = self.inventory()
        self.assertEqual(data["refused_commands"], ["python3 -c 'print(1)'"])
        self.assertIn("python3 -c 'print(1)'", self.raw())

    def test_failure_after_a_refusal_is_not_called_a_failure(self):
        self.write("Makefile", "V := $(shell python3 -c 'print(1)')\nifeq ($(V),)\n$(error need V)\nendif\nall:\n\t@true\n")
        self.assertEqual(self.target(self.inventory(), "all")["dry_run"]["status"], "unclear")

    def test_allow_shell_runs_exactly_the_named_command(self):
        self.write("Makefile", "V := $(shell echo a > one)\nW := $(shell echo a > two)\nall:\n\t@true\n")
        data = self.inventory("--allow-shell", "echo a > one")
        self.assertTrue((self.root / "one").exists())
        self.assertFalse((self.root / "two").exists())
        self.assertEqual(data["refused_commands"], ["echo a > two"])

    def test_eval_blocks_make_until_the_makefile_is_trusted(self):
        self.write("Makefile", "$(eval X := 1)\nall:\n\t@true\n")
        self.assertFalse(self.inventory()["make_ran"])
        self.assertTrue(self.inventory("--trust-makefile")["make_ran"])

    def test_usual_shell_settings_do_not_block(self):
        self.write("Makefile", "SHELL := /bin/bash\n.SHELLFLAGS := -eu -o pipefail -c\n"
                               "MAKEFLAGS += --no-builtin-rules --warn-undefined-variables\nall:\n\t@true\n")
        data = self.inventory()
        self.assertTrue(data["make_ran"], data["make_blockers"])

    def test_target_with_recursive_make_is_still_dry_run(self):
        self.write("Makefile", "all:\n\t$(MAKE) sub\nsub:\n\t@true\n")
        self.assertEqual(self.target(self.inventory(), "all")["dry_run"]["status"], "ok")

    def test_shell_calls_are_listed_in_every_form(self):
        self.write("Makefile", "A := $(shell uname)\nB := ${shell date}\nC != id\nall:\n\t@true\n")
        self.assertEqual([c["command"] for c in self.inventory()["shell_calls"]], ["uname", "date", "id"])


class ReadOnlyRules(unittest.TestCase):
    """The rule that decides whether one shell command only reads."""

    ALLOWED = (
        "uname -s", "uname -s | tr A-Z a-z", "git rev-parse --short HEAD 2>/dev/null",
        "git describe --tags --always --dirty 2>/dev/null || echo dev", "command -v cargo",
        "git -C sub branch --show-current", "git config --get user.name", "find . -name '*.go' -not -path './v/*'",
        "date -u +%Y-%m-%d", "LC_ALL=C sort -u names.txt", "sed -n 's/^version = //p' Cargo.toml",
        "sed -E 's/a|b/c/g; s#x#y#' f", "grep '^version' Cargo.toml | head -1 | cut -d '\"' -f 2",
        "awk -F '\"' '/^version/ {print $2; exit}' Cargo.toml", "nproc 2>/dev/null || sysctl -n hw.ncpu",
        "echo \"two words\" && printf '%s\\n' x", "test -f Cargo.toml && echo yes", "[ -d docs ] && echo yes",
        # The help target that kubebuilder made popular.
        "awk 'BEGIN {FS = \":.*##\"; printf \"\\nUsage:\\n  make \\033[36m<target>\\033[0m\\n\"} /^[a-zA-Z_0-9-]+:.*?##/ "
        "{ printf \"  \\033[36m%-15s\\033[0m %s\\n\", $1, $2 } /^##@/ { printf \"%s\\n\", substr($0, 5) } ' Makefile",
        "grep x f \\\n  | sort", "git remote -v",
        "grep -hE '^[a-z]+:.*## ' Makefile | sort | awk 'BEGIN {FS = \":.*?## \"}; {printf \"\\033[36m%-9s\\033[0m %s\\n\", $1, $2}'",
    )
    REFUSED = (
        "touch x", "FOO=1 touch x", "PATH=. uname", "LD_PRELOAD=./x.so uname", "echo x > f", "echo x >> f",
        "echo x 2> f", "uname; rm f", "uname & rm f", "uname\nrm f", "uname && rm f", "echo $(rm f)", "echo `rm f`",
        "echo \"$(rm f)\"", "echo $HOME", "(rm f)", "{ rm f; }", "! rm f", "cat <(rm f)",
        "python3 -c 1", "node -e 1", "env rm f", "xargs rm", "find . -delete", "find . -exec rm {} +",
        "find . -fprint f", "find *", "sort -o f g", "sort -uo f g", "sort --out=f g", "sort --compress-program=./x g",
        "uniq a b", "sed -i s/a/b/ f", "sed -n 'w out' f", "sed 's/a/b/w out' f", "sed 's/a/b/e' f",
        "sed 's/a/b/; w out' f", "sed '1!e rm f' f", "sed 's/a/b/\nw out' f", "sed -f x f", "sed --in-place s/a/b/ f",
        "awk 'BEGIN{system(\"rm f\")}'", "awk '{print > \"f\"}'", "awk '{print | \"sh\"}'", "awk -f x.awk f",
        "awk 'BEGIN{\"id\" | getline}'", "awk -i inplace 1 f",
        "git commit -m x", "git -c alias.x='!rm f' x", "git --exec-path=. x", "git branch new", "git branch -D x",
        "git config user.name x", "git log --output=f", "git log --outp=f", "git tag v1", "git fetch", "git remote add a b",
        "sed 's/[/]/;s/w f/g/' x", "git remote -v update", "awk '/\"/ {x=\"a\"; print > \"f\"}' x",
        "awk '# \"\n{print > \"f\"}' x", "awk '@load \"x\"' f", "echo a \\\n > f", "echo a \\\n\nrm f",
        "printf '-va[$''(rm f)]' x", "printf -va x", "test '-v' 'a[$''(rm f)]'", "echo '$''(rm f)'", "[ * ]", "[ -f *.md ]",
        "command rm f", "command -p rm f", "test -v 'a[$(rm f)]'", "./bin/uname", "/repo/bin/uname", "yq -i .a f",
        "sysctl -w a=1", "hostname evil", "date -s 1", "date 010100002020", "", "echo 'open", "if uname; then rm f; fi",
    )

    def setUp(self):
        from readonly_shell import ReadOnlyShell
        self.reads_only = ReadOnlyShell.reads_only

    def test_allowed(self):
        for command in self.ALLOWED:
            with self.subTest(command=command):
                self.assertTrue(self.reads_only(command))

    def test_refused(self):
        for command in self.REFUSED:
            with self.subTest(command=command):
                self.assertFalse(self.reads_only(command))


class GitState(RepoCase):
    def test_lockfile_without_git_is_not_checked(self):
        self.write("Cargo.lock", "")
        self.assertIsNone(self.inventory()["lockfiles"][0]["tracked"])
        text = self.raw()
        self.assertIn("- `Cargo.lock` — not checked", text)
        self.assertNotIn("**not tracked**", text)

    def test_workspace_member_uses_the_repo_above_it(self):
        self.write("member/package-lock.json", "{}")
        self.write("member/yarn.lock", "")
        self.git("init", "-q")
        self.git("add", "member/package-lock.json")
        found = {l["path"]: l["tracked"] for l in self.inventory(root=self.root / "member")["lockfiles"]}
        self.assertEqual(found, {"package-lock.json": True, "yarn.lock": False})

    def test_untracked_copy_inside_another_repo_is_not_checked(self):
        self.write("copy/Cargo.lock", "")
        self.git("init", "-q")
        self.assertIsNone(self.inventory(root=self.root / "copy")["lockfiles"][0]["tracked"])

    def test_link_to_the_repo_root_is_tracked(self):
        self.write("README.md", "[home](./) and [docs](docs/)\n")
        self.write("docs/a.md", "[up](../)\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.assertEqual(self.inventory()["doc_links_broken_or_untracked"], [])


class HelpListing(RepoCase):
    def test_colored_help_lists_targets(self):
        self.write("Makefile", "help: ## show help\n\t@printf '\\033[36mbuild\\033[0m build it\\n\\033[1;32mhelp\\033[0m show\\n'\n"
                               "build: ## build it\n\t@true\nhidden:\n\t@true\n")
        data = self.inventory()
        self.assertEqual({t["name"]: t["in_help"] for t in data["targets"]},
                         {"help": True, "build": True, "hidden": False})

    def test_refusal_outside_the_help_recipe_keeps_the_help(self):
        self.write("Makefile", "V := $(shell python3 -c 1)\nhelp:\n\t@echo build\nbuild:\n\t@true\n")
        self.assertTrue(self.target(self.inventory(), "build")["in_help"])

    def test_refusal_inside_the_help_recipe_drops_the_help(self):
        for line in ("@python3 list.py", "@$(MAKE) list"):
            with self.subTest(line=line):
                self.write("Makefile", f"help:\n\t@echo hello\n\t{line}\nlist:\n\t@echo build\nbuild:\n\t@true\n")
                data = self.inventory()
                self.assertIsNone(self.target(data, "build")["in_help"])
                self.assertIn("refused", data["help_problem"])

    def test_offered_help_target_works_with_includes_and_digits(self):
        block = re.search(r"```makefile\n(help:.*?)```", (SKILL / "references" / "fixes.md").read_text(), re.S).group(1)
        self.write("Makefile", block + "include x.mk\nbuild: ## build it\n\t@true\ne2e: build ## end to end\n\t@true\n")
        self.write("x.mk", "wasm32: ## for the web\n\t@true\n")
        for make in MAKES:
            with self.subTest(make=make):
                done = subprocess.run([make, "help"], cwd=self.root, capture_output=True, text=True)
                rows = [line.split(None, 2) for line in done.stdout.splitlines()]
                self.assertEqual(rows, [["make", "help", "list every target with its purpose"],
                                        ["make", "build", "build it"], ["make", "e2e", "end to end"],
                                        ["make", "wasm32", "for the web"]])
                data = self.inventory(env=self.env_with_make(make))
                self.assertEqual([t["name"] for t in data["targets"] if not t["in_help"]], [])


class SiblingPaths(RepoCase):
    def paths(self):
        return [hit["path"] for hit in self.inventory()["paths_outside_repo"]]

    def test_script_paths_resolve_from_the_repo_root(self):
        self.write("bin/go", "cat ../sibling/x\n")
        self.assertEqual(self.paths(), ["../sibling/x"])

    def test_dirname_form(self):
        self.write("bin/go", 'cat "$(dirname "$0")/../../sibling/x"\ncat "$(dirname "$0")/../inside"\n')
        self.assertEqual(self.paths(), ["../../sibling/x"])

    def test_script_relative_path_inside_the_repo_is_not_reported(self):
        self.write("data.txt", "x")
        self.write("bin/go", 'cd "$(dirname "$0")"\ncat ../data.txt\n')
        self.assertEqual(self.paths(), [])

    def test_output_file_in_a_folder_of_the_repo_is_not_reported(self):
        self.write("scripts/dump", "db dump > ../generated/dump.sql\ndb dump > ../data/new.sql\n")
        self.write("data/old.sql", "")
        self.assertEqual(self.paths(), [])


class DocCommands(RepoCase):
    def broken(self):
        return [b.get("target") or b["why"] for b in self.inventory()["broken_promises"]]

    def docs(self, *commands):
        self.write("README.md", "```sh\n" + "\n".join(commands) + "\n```\n")

    def test_make_options_with_values(self):
        self.write("Makefile", "test:\n\t@true\n")
        self.write("sub/Makefile", "x:\n\t@true\n")
        self.docs("make -j 4 test", "make -j4 test", "make -l 2.5 test", "make --jobs 4 test", "make -kj 4 test",
                  "make --directory=sub x", "make -Csub x", "make -C sub x", "make -sC sub x", "make -f sub/Makefile x",
                  "make -fsub/Makefile x", "make --file=sub/Makefile x", "make --makefile sub/Makefile x")
        self.assertEqual(self.broken(), [])

    def test_make_options_keep_real_problems(self):
        self.write("Makefile", "test:\n\t@true\n")
        self.docs("make -j 4 nope", "make --directory=gone x")
        self.assertEqual(self.broken(), ["nope", "no Makefile in gone"])

    def test_words_a_target_takes_as_arguments(self):
        conditions = ("ifeq (marathon,$(firstword $(MAKECMDGOALS)))", "ifeq ($(firstword $(MAKECMDGOALS)),marathon)",
                      'ifeq "marathon" "$(firstword $(MAKECMDGOALS))"',
                      "ifneq (,$(filter soak marathon,$(firstword $(MAKECMDGOALS))))")
        words = ("$(word 2,$(MAKECMDGOALS))", "$(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS))")
        self.docs("make marathon 10000", "make marathon", "make test nope", "make 20000")
        for condition in conditions:
            for word in words:
                with self.subTest(condition=condition, word=word):
                    self.write("Makefile", f"{condition}\n  HANDS := {word}\n  $(eval $(HANDS):;@:)\nendif\n"
                                           "marathon:\n\t@true\ntest:\n\t@true\n")
                    for args in ((), ("--trust-makefile",)):
                        data = self.inventory(*args)
                        self.assertEqual([b["target"] for b in data["broken_promises"]], ["nope", "20000"])

    def test_extra_words_are_targets_when_the_makefile_does_not_read_them(self):
        self.docs("make marathon nope")
        for condition, value in (("ifeq (marathon,$(firstword $(MAKECMDGOALS)))", "1"),
                                 ("ifneq (marathon,$(firstword $(MAKECMDGOALS)))", "$(word 2,$(MAKECMDGOALS))")):
            with self.subTest(condition=condition):
                self.write("Makefile", f"{condition}\n  HANDS := {value}\nendif\nmarathon:\n\t@true\n")
                self.assertEqual(self.broken(), ["nope"])

    def test_programs_whose_name_starts_with_make(self):
        self.docs("maker deploy", "makensis setup.nsi", "make-it so")
        self.assertEqual(self.broken(), [])

    def test_pass_through_make_variable_is_used(self):
        self.write("Makefile", "run:\n\t@./server\n")
        self.write("server.py", "import os\nos.environ['PORT']\n")
        self.docs("make run PORT=1 NOBODY=2")
        self.assertEqual([m["name"] for m in self.inventory()["make_vars_docs_set_but_unused"]], ["NOBODY"])


@unittest.skipUnless(shutil.which("cargo"), "cargo is not installed")
class CargoFeatures(RepoCase):
    def test_dependency_features(self):
        self.write("Cargo.toml", '[package]\nname = "a"\nversion = "0.1.0"\nedition = "2021"\n'
                                 '[features]\nown = []\n[dependencies]\nserde = "1"\nb = { path = "b" }\n[workspace]\nmembers = ["b"]\n')
        self.write("src/lib.rs", "")
        self.write("b/Cargo.toml", '[package]\nname = "b"\nversion = "0.1.0"\nedition = "2021"\n[features]\nfast = []\n')
        self.write("b/src/lib.rs", "")
        self.write("README.md", "```sh\ncargo test --features serde/derive\ncargo test --features own,a/own,b/fast\n"
                                "cargo test --features gone/x\ncargo test --features b/slow\ncargo test --features nope\n```\n")
        data = self.inventory()
        self.assertIsNone(data["cargo_blocker"])
        self.assertEqual([c["detail"] for c in data["cargo_checks"] if c["kind"] == "problem"],
                         ["no dependency or workspace member named `gone`", "no feature `slow` in `b`", "no feature `nope`"])


if __name__ == "__main__":
    unittest.main()
