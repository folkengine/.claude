#!/usr/bin/env python3
"""Runs the bin/secrets-scan script that baseline.md tells the skill to write.

    python3 -m unittest discover -s skills/dev-playbook/tests
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

BASELINE = Path(__file__).resolve().parent.parent / "references" / "baseline.md"


class SecretsScan(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="secrets-scan-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        blocks = re.findall(r"```bash\n(.*?)```", BASELINE.read_text(), re.S)
        script = next(block for block in blocks if "report_dir=" in block)
        self.script = self.root / "bin" / "secrets-scan"
        self.script.parent.mkdir()
        self.script.write_text(script)

    def scan(self, path=None):
        env = {**os.environ, "PATH": path or os.environ["PATH"], "GIT_CEILING_DIRECTORIES": str(self.root.parent)}
        return subprocess.run(["bash", str(self.script)], cwd=self.root, env=env, capture_output=True, text=True)

    def reports(self):
        return list((self.root / "docs" / "betterleaks").glob("*.json"))

    @unittest.skipUnless(shutil.which("betterleaks"), "betterleaks is not installed")
    def test_folder_before_git_init(self):
        done = self.scan()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(self.reports()), 1)

    @unittest.skipUnless(shutil.which("betterleaks"), "betterleaks is not installed")
    def test_git_work_tree(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "commit", "-q", "--allow-empty", "-m", "x"], check=True)
        done = self.scan()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(self.reports()), 1)

    def test_failed_run_does_not_claim_an_older_report(self):
        fake = self.root / "fake"
        fake.mkdir()
        tool = fake / "betterleaks"
        path = f"{fake}{os.pathsep}{os.environ['PATH']}"
        tool.write_text('#!/bin/sh\nfor last; do :; done\necho "[]" > "$last"\n')
        tool.chmod(0o755)
        self.assertEqual(self.scan(path).returncode, 0)
        self.assertEqual(len(self.reports()), 1)
        tool.write_text("#!/bin/sh\nexit 1\n")
        done = self.scan(path)
        self.assertEqual(done.returncode, 1)
        self.assertIn("no report written", done.stderr)
        self.assertEqual(self.reports(), [])


if __name__ == "__main__":
    unittest.main()
