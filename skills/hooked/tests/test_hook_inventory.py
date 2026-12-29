#!/usr/bin/env python3
"""Tests for the /hooked inventory. Each one builds a tiny project and home, then runs the real script.

    python3 -m unittest discover -s skills/hooked/tests
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "hook_inventory.py"


class InventoryCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="hooked-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.project = self.tmp / "project"
        self.home = self.tmp / "home"
        (self.project / ".claude").mkdir(parents=True)
        (self.home / ".claude").mkdir(parents=True)

    def write(self, path: Path, text: str, executable: bool = False) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if executable:
            path.chmod(0o755)
        return path

    def settings(self, where: Path, hooks: dict, **extra) -> Path:
        return self.write(where, json.dumps({"hooks": hooks, **extra}))

    def fake_git(self, tracked: tuple = (), ignored: tuple = ()) -> None:
        """Put a stand-in `git` first on PATH, so no test touches real git state."""
        body = "#!/bin/sh\nshift 2\ncase \"$1\" in\n  rev-parse) exit 0 ;;\n"
        body += "  ls-files) case \"$4\" in " + "".join(f"*{n}) exit 0 ;; " for n in tracked) + "esac; exit 1 ;;\n"
        body += "  check-ignore) case \"$4\" in " + "".join(f"*{n}) exit 0 ;; " for n in ignored) + "esac; exit 1 ;;\n"
        body += "esac\nexit 1\n"
        self.write(self.tmp / "bin/git", body, executable=True)
        self.path_prefix = str(self.tmp / "bin") + os.pathsep

    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        env["PATH"] = getattr(self, "path_prefix", "") + env.get("PATH", "")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--project", str(self.project),
             "--home", str(self.home), *args],
            capture_output=True, text=True, env=env, check=True,
        )

    def inventory(self, *targets: str) -> dict:
        return json.loads(self.run_script("--json", *targets).stdout)

    @staticmethod
    def handler(command: str, matcher: str = "") -> dict:
        group = {"hooks": [{"type": "command", "command": command}]}
        if matcher:
            group["matcher"] = matcher
        return group

    def test_registered_script_is_healthy(self):
        self.write(self.project / ".claude/hooks/format.sh", "#!/bin/sh\n", executable=True)
        self.settings(self.project / ".claude/settings.json", {
            "PostToolUse": [self.handler('"$CLAUDE_PROJECT_DIR"/.claude/hooks/format.sh', "Edit|Write")],
        })
        inv = self.inventory()
        (row,) = inv["registered"]
        self.assertEqual(row["event"], "PostToolUse")
        self.assertEqual(row["matcher"], "Edit|Write")
        self.assertTrue(row["health"]["ok"])
        self.assertEqual(inv["scripts_on_disk"][0]["status"], "registered")
        self.assertEqual(inv["problems"], [])

    def test_missing_file_is_a_problem(self):
        self.settings(self.project / ".claude/settings.json", {
            "SessionStart": [self.handler("$CLAUDE_PROJECT_DIR/.claude/hooks/gone.sh")],
        })
        inv = self.inventory()
        self.assertFalse(inv["registered"][0]["health"]["ok"])
        self.assertIn("file is missing", inv["problems"][0])

    def test_not_executable_is_a_problem_unless_run_by_an_interpreter(self):
        self.write(self.project / ".claude/hooks/a.sh", "#!/bin/sh\n")
        self.settings(self.project / ".claude/settings.json", {
            "Stop": [self.handler("$CLAUDE_PROJECT_DIR/.claude/hooks/a.sh"),
                     self.handler("bash $CLAUDE_PROJECT_DIR/.claude/hooks/a.sh")],
        })
        direct, via_bash = self.inventory()["registered"]
        self.assertFalse(direct["health"]["ok"])
        self.assertIn("not executable", direct["health"]["note"])
        self.assertTrue(via_bash["health"]["ok"])

    def test_script_on_disk_that_nothing_registers(self):
        self.write(self.home / ".claude/hooks/guard.sh", "#!/bin/sh\n", executable=True)
        inv = self.inventory()
        (entry,) = inv["scripts_on_disk"]
        self.assertEqual(entry["status"], "NOT REGISTERED")

    def test_claim_without_registration(self):
        self.write(self.home / ".claude/hooks/guard.sh", "#!/bin/sh\n", executable=True)
        self.write(self.project / ".claude/skills/guard/SKILL.md",
                   "---\nname: guard\ndescription: x\n---\n\n"
                   "A `PreToolUse` hook (`~/.claude/hooks/guard.sh`) enforces this.\n")
        (claim,) = self.inventory()["claims"]
        self.assertFalse(claim["registered"])
        self.assertEqual(claim["claimed_events"], ["PreToolUse"])
        self.assertEqual(claim["line"], 6)

    def test_claim_on_the_wrong_event(self):
        self.write(self.home / ".claude/hooks/guard.sh", "#!/bin/sh\n", executable=True)
        self.settings(self.home / ".claude/settings.json", {
            "PostToolUse": [self.handler("$HOME/.claude/hooks/guard.sh", "Bash")],
        })
        self.write(self.project / ".claude/skills/guard/SKILL.md",
                   "---\nname: guard\ndescription: x\n---\n\n"
                   "A `PreToolUse` hook (`~/.claude/hooks/guard.sh`) blocks pushes.\n")
        (claim,) = self.inventory()["claims"]
        self.assertTrue(claim["registered"])
        self.assertTrue(claim["event_mismatch"])

    def test_repo_copy_that_drifted_from_the_installed_copy(self):
        self.write(self.home / ".claude/hooks/mode.sh", "#!/bin/sh\necho old\n", executable=True)
        self.write(self.project / "hooks/mode.sh", "#!/bin/sh\necho new\n", executable=True)
        self.settings(self.home / ".claude/settings.json", {
            "UserPromptSubmit": [self.handler("$HOME/.claude/hooks/mode.sh")],
        })
        by_path = {Path(e["path"]).parent.name + "/" + Path(e["path"]).name: e
                   for e in self.inventory()["scripts_on_disk"]}
        repo_copy = [e for e in by_path.values() if e["path"].startswith(str(self.project))][0]
        self.assertEqual(repo_copy["status"], "same name registered from another path")
        self.assertFalse(repo_copy["identical"])

    def test_unknown_event_name_stands_out(self):
        self.settings(self.project / ".claude/settings.json", {
            "PreToolUsage": [self.handler("true", "Bash")],
        })
        inv = self.inventory()
        self.assertFalse(inv["registered"][0]["known_event"])
        self.assertTrue(any("PreToolUsage" in p for p in inv["problems"]))

    def test_hot_event_with_no_matcher(self):
        self.settings(self.project / ".claude/settings.json", {
            "PreToolUse": [self.handler("true")],
        })
        self.assertTrue(any("no matcher on a hot event" in p for p in self.inventory()["problems"]))

    def test_disable_all_hooks_and_bad_json_are_noted(self):
        self.settings(self.home / ".claude/settings.json", {}, disableAllHooks=True)
        self.write(self.project / ".claude/settings.json", "{ not json")
        notes = " ".join(self.inventory()["notes"])
        self.assertIn("disableAllHooks", notes)
        self.assertIn("cannot parse", notes)

    def test_frontmatter_hooks_are_found(self):
        self.write(self.project / ".claude/skills/ro/SKILL.md",
                   "---\nname: ro\ndescription: x\nhooks:\n  PreToolUse:\n    - matcher: \"Edit\"\n"
                   "      hooks:\n        - type: command\n          command: \"exit 2\"\n---\n\nBody.\n")
        (found,) = self.inventory()["frontmatter_hooks"]
        self.assertEqual(found["events"], ["PreToolUse"])

    def test_signals_skip_frontmatter_and_code_fences(self):
        target = self.write(self.project / "CLAUDE.md",
                            "---\ndescription: never ever\n---\n\n"
                            "Never push to main.\n\n"
                            "```\nalways in a fence\n```\n\n"
                            "After you edit a Python file, run ruff.\n"
                            "Before you finish, run make lint.\n"
                            "We like small functions.\n")
        signals = self.inventory(str(target))["signals"]
        got = {(s["line"], tuple(s["classes"])) for s in signals}
        self.assertEqual(got, {(5, ("guard",)), (11, ("after-change",)), (12, ("before-done",))})

    def test_default_targets_are_the_instruction_files(self):
        self.write(self.project / "CLAUDE.md", "Never push.\n")
        inv = self.inventory()
        self.assertEqual([Path(t).name for t in inv["targets"]], ["CLAUDE.md"])

    def test_plugin_hooks_only_for_enabled_plugins(self):
        for name in ("on-plugin", "off-plugin"):
            self.write(self.home / f".claude/plugins/cache/market/{name}/1.0.0/hooks/hooks.json",
                       json.dumps({"hooks": {"Stop": [self.handler("true")]}}))
        self.write(self.home / ".claude/settings.json",
                   json.dumps({"enabledPlugins": {"on-plugin@market": True, "off-plugin@market": False}}))
        inv = self.inventory()
        self.assertEqual([r["source"] for r in inv["registered"]], ["plugin:on-plugin@market"])
        self.assertTrue(any("off-plugin@market" in n for n in inv["notes"]))
        everything = json.loads(self.run_script("--json", "--all-plugins").stdout)
        self.assertEqual(len(everything["registered"]), 2)

    def test_project_hook_files_that_git_does_not_track(self):
        self.write(self.project / ".claude/hooks/guard.sh", "#!/bin/sh\n", executable=True)
        self.settings(self.project / ".claude/settings.json", {
            "PreToolUse": [self.handler('"$CLAUDE_PROJECT_DIR"/.claude/hooks/guard.sh', "Bash")],
        })
        self.fake_git(tracked=("settings.json",), ignored=("guard.sh",))
        problems = self.inventory()["problems"]
        self.assertEqual(len(problems), 1)
        self.assertIn("`.claude/hooks/guard.sh` is ignored in git", problems[0])
        self.fake_git(tracked=("settings.json", "guard.sh"))
        self.assertEqual(self.inventory()["problems"], [])

    def health(self, command: str) -> dict:
        self.settings(self.project / ".claude/settings.json", {"Stop": [self.handler(command)]})
        return self.inventory()["registered"][0]["health"]

    def test_working_commands_are_not_called_broken(self):
        self.path_prefix = str(self.tmp / "bin") + os.pathsep
        for name in ("npx", "uv", "node"):
            self.write(self.tmp / "bin" / name, "#!/bin/sh\n", executable=True)
        self.write(self.project / "x.js", "")
        self.write(self.project / "s.py", "")
        for command in (
            "f=$(jq -r '.tool_input.file_path') && npx prettier --write \"$f\"",
            'f="$(jq -r .x)"; echo "$f"',
            "f=`jq -r .x` && echo $f",
            "npx prettier --write .",
            "python3 -m some_module",
            "python3 -c 'print(1)'",
            "bash -lc 'no-such-program here'",
            "node x.js",
            "uv run --with pkg s.py",
            "if [ -f a ]; then echo b; fi",
            "f() { echo hi; }; f",
            "cd sub && ./run.sh",
        ):
            with self.subTest(command):
                self.assertIsNot(self.health(command)["ok"], False)

    def test_broken_commands_are_still_called_broken(self):
        for command in (
            "no-such-program-xyz --flag",
            "python3 gone.py",
            "bash -e .claude/hooks/gone.sh",
            "$CLAUDE_PROJECT_DIR/.claude/hooks/gone.sh || true",
            "X=1 $CLAUDE_PROJECT_DIR/.claude/hooks/gone.sh 2>/dev/null",
        ):
            with self.subTest(command):
                self.assertIs(self.health(command)["ok"], False)

    def test_missing_script_in_a_project_path_with_a_space(self):
        self.project = self.tmp / "with space"
        health = self.health('"$CLAUDE_PROJECT_DIR"/.claude/hooks/gone.sh')
        self.assertIs(health["ok"], False)
        self.assertEqual(health["note"], "file is missing")

    def test_name_that_is_the_end_of_another_name(self):
        for name in ("guard.sh", "freeze-guard.sh"):
            self.write(self.project / ".claude/hooks" / name, "#!/bin/sh\n", executable=True)
        self.settings(self.project / ".claude/settings.json", {
            "PreToolUse": [self.handler("$CLAUDE_PROJECT_DIR/.claude/hooks/freeze-guard.sh", "Bash")]})
        self.write(self.project / "CLAUDE.md", "The hook .claude/hooks/guard.sh blocks it.\n")
        inv = self.inventory()
        status = {Path(e["path"]).name: e["status"] for e in inv["scripts_on_disk"]}
        self.assertEqual(status, {"guard.sh": "NOT REGISTERED", "freeze-guard.sh": "registered"})
        self.assertFalse(inv["claims"][0]["registered"])

    def test_script_registered_in_skill_frontmatter(self):
        self.write(self.project / ".claude/hooks/guard.sh", "#!/bin/sh\n", executable=True)
        skill = self.write(self.project / ".claude/skills/ro/SKILL.md",
                           "---\nname: ro\nhooks:\n  PreToolUse:\n  - matcher: Bash\n    hooks:\n"
                           "    - type: command\n"
                           "      command: '\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/guard.sh'\n---\n\n"
                           "The PreToolUse hook .claude/hooks/guard.sh blocks it.\n")
        inv = self.inventory(str(skill))
        (found,) = inv["frontmatter_hooks"]
        self.assertEqual(found["events"], ["PreToolUse"])
        self.assertEqual(inv["scripts_on_disk"][0]["status"], "registered")
        self.assertIn("only while it is active", inv["scripts_on_disk"][0]["by"])
        self.assertTrue(inv["claims"][0]["registered"])
        self.assertFalse(inv["claims"][0]["event_mismatch"])

    def test_claim_checks_every_line_and_shows_a_broken_hook(self):
        self.settings(self.project / ".claude/settings.json", {
            "PostToolUse": [self.handler("$CLAUDE_PROJECT_DIR/hooks/g.sh", "Bash")]})
        self.write(self.project / "CLAUDE.md",
                   "See hooks/g.sh.\n\nThe PreToolUse hook hooks/g.sh blocks it.\n")
        (claim,) = self.inventory()["claims"]
        self.assertEqual(claim["line"], 1)
        self.assertEqual(claim["mismatches"], [{"line": 3, "events": ["PreToolUse"]}])
        self.assertEqual(claim["broken"], "file is missing")
        self.assertIn("BROKEN: file is missing", self.run_script().stdout.split("## 4.")[1])

    def test_folder_target_below_a_folder_named_evals(self):
        target = self.tmp / "evals/proj"
        self.write(target / "a.md", "Never push.\n")
        self.write(target / "evals/b.md", "Never push.\n")
        self.assertEqual([Path(t).name for t in self.inventory(str(target))["targets"]], ["a.md"])

    def test_plugin_health_comes_from_the_installed_version(self):
        cache = self.home / ".claude/plugins/cache/m/p"
        for version in ("1.0.0", "2.0.0", "3.0.0"):
            self.write(cache / version / "hooks/hooks.json", json.dumps(
                {"hooks": {"Stop": [self.handler("${CLAUDE_PLUGIN_ROOT}/x.sh")]}}))
        self.write(cache / "2.0.0/x.sh", "#!/bin/sh\n", executable=True)
        self.write(self.home / ".claude/settings.json", json.dumps({"enabledPlugins": {"p@m": True}}))
        for version, ok in (("1.0.0", False), ("2.0.0", True), ("3.0.0", False)):
            self.write(self.home / ".claude/plugins/installed_plugins.json", json.dumps(
                {"version": 2, "plugins": {"p@m": [{"scope": "user", "installPath": str(cache / version)}]}}))
            (row,) = self.inventory()["registered"]
            self.assertIs(row["health"]["ok"], ok, version)

    def test_markdown_output_and_nothing_written(self):
        self.write(self.home / ".claude/hooks/guard.sh", "#!/bin/sh\n", executable=True)
        before = sorted(str(p) for p in self.tmp.rglob("*"))
        out = self.run_script().stdout
        self.assertIn("# Hook inventory", out)
        self.assertIn("**NOT REGISTERED**", out)
        self.assertEqual(before, sorted(str(p) for p in self.tmp.rglob("*")))


if __name__ == "__main__":
    unittest.main()
