#!/usr/bin/env python3
"""Runs the `help` target that the references tell the skill to write.

    python3 -m unittest discover -s skills/dev-playbook/tests
"""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REFERENCES = Path(__file__).resolve().parent.parent / "references"


class HelpTarget(unittest.TestCase):
    def test_includes_and_digits(self):
        for name in ("baseline.md", "c.md"):
            with self.subTest(reference=name), tempfile.TemporaryDirectory() as folder:
                rule = re.search(r"^help:.*\n(?:\t.*\n)+", (REFERENCES / name).read_text(), re.M).group(0)
                Path(folder, "Makefile").write_text(rule + "include x.mk\nbuild: ## build it\n\t@true\n"
                                                    "e2e: build ## end to end\n\t@true\n")
                Path(folder, "x.mk").write_text("wasm32: ## for the web\n\t@true\n")
                done = subprocess.run(["make", "help"], cwd=folder, capture_output=True, text=True)
                rows = [line.split(None, 2) for line in done.stdout.splitlines()]
                self.assertEqual(rows[0][:2], ["make", "help"])
                self.assertEqual(rows[1:], [["make", "build", "build it"], ["make", "e2e", "end to end"],
                                            ["make", "wasm32", "for the web"]])


if __name__ == "__main__":
    unittest.main()
