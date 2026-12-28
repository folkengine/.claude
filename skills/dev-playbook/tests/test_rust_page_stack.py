#!/usr/bin/env python3
"""Holds references/rust-page.md to the playbook's contract, and to rust.md.

    python3 -m unittest discover -s skills/dev-playbook/tests
"""

import re
import unittest
from pathlib import Path

REFERENCES = Path(__file__).resolve().parent.parent / "references"
PAGE = (REFERENCES / "rust-page.md").read_text()
RUST = (REFERENCES / "rust.md").read_text()
BASELINE = (REFERENCES / "baseline.md").read_text()

HEADINGS = ["Init", "Toolchain", "Config files", "Quality gate", "CI", "CLAUDE.md addenda", "Update"]
PHASES = ["clean", "fmt", "build", "test", "lint", "security-scan", "docs"]


def section(text, name):
    return text.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0]


def blocks(text, language):
    return re.findall(rf"^```{language}\n(.*?)^```", text, re.S | re.M)


def targets(makefile):
    return re.findall(r"^([a-z-]+):", makefile, re.M)


class RustPageStack(unittest.TestCase):
    def test_headings(self):
        self.assertEqual(re.findall(r"^## (.+)$", PAGE, re.M), HEADINGS)

    def test_phases(self):
        self.assertEqual(targets(blocks(section(PAGE, "Quality gate"), "makefile")[0]), PHASES)

    def test_ayce_untouched(self):
        gate = section(PAGE, "Quality gate")
        self.assertNotIn("ayce", [name for block in blocks(gate, "makefile") for name in targets(block)])
        self.assertIn("\nayce: " + " ".join(PHASES) + " ##", BASELINE)

    def test_rust_config_blocks(self):
        shared = blocks(section(RUST, "Config files"), "toml")
        self.assertTrue(shared)
        page = blocks(section(PAGE, "Config files"), "toml")
        for block in shared:
            with self.subTest(block=block.splitlines()[0]):
                self.assertIn(block, page)

    def test_rust_claude_addenda(self):
        shared = section(RUST, "CLAUDE.md addenda").split("\n---\n")[1].strip()
        self.assertIn(shared, section(PAGE, "CLAUDE.md addenda"))

    def test_rust_security_scan(self):
        shared = blocks(section(RUST, "Quality gate"), "bash")[0]
        self.assertIn(shared, blocks(section(PAGE, "Quality gate"), "bash")[0])

    def test_no_pinned_versions(self):
        self.assertEqual(re.findall(r"uses: \S+@v?\d\S*", PAGE), [])
        found = set(re.findall(r"\b\d+\.\d+\.\d+\b", PAGE))
        self.assertEqual(found, {"0.1.0"}, "only the scaffolded crate's own version may be exact")


if __name__ == "__main__":
    unittest.main()
