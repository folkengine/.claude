"""Tests for release.py. Pure logic only: nothing here runs git or gh.

    python3 -m unittest discover -s .claude/skills/release/tests
"""

import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("release", Path(__file__).resolve().parents[1] / "release.py")
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class VersionTest(unittest.TestCase):
    TAGS = [(0, 0, 1), (0, 0, 2), (0, 0, 3), (0, 0, 4)]

    def test_bumps(self):
        nxt = release.Version.next
        self.assertEqual((0, 0, 5), nxt((0, 0, 4), self.TAGS, None))
        self.assertEqual((0, 0, 5), nxt((0, 0, 4), self.TAGS, "patch"))
        self.assertEqual((0, 1, 0), nxt((0, 0, 4), self.TAGS, "minor"))
        self.assertEqual((1, 0, 0), nxt((0, 0, 4), self.TAGS, "major"))
        self.assertEqual((0, 2, 0), nxt((0, 0, 4), self.TAGS, "0.2.0"))
        self.assertEqual((0, 2, 0), nxt((0, 0, 4), self.TAGS, "v0.2.0"))
        self.assertEqual("v0.0.5", release.Version.show((0, 0, 5)))

    def test_refuses_a_version_that_exists_or_goes_backwards_or_is_not_one(self):
        for wanted, words in (("0.0.3", "exists already"), ("0.0.0", "not above"), ("soon", "is not patch")):
            with self.assertRaises(SystemExit) as stop:
                release.Version.next((0, 0, 4), self.TAGS, wanted)
            self.assertIn(words, str(stop.exception))

    def test_a_patch_bump_from_an_old_branch_cannot_reuse_a_newer_number(self):
        with self.assertRaises(SystemExit):  # HEAD descends from v0.0.2, but v0.0.3 is taken
            release.Version.next((0, 0, 2), self.TAGS, "patch")

    def test_only_plain_version_tags_count(self):
        self.assertEqual((1, 2, 3), release.Version.parse("v1.2.3"))
        for other in ("1.2.3", "v1.2", "v1.2.3-rc1", "release-1"):
            self.assertIsNone(release.Version.parse(other))


class ChangesTest(unittest.TestCase):
    DIFF = [
        "M\tREADME.md",
        "A\tdocs/EPIC_Playbook_Page_Stack.md",
        "M\tdocs/EPIC_Old.md",
        "A\tdocs/skill-evals/rusty/iteration-1/benchmark.json",
        "M\tskills/debrief/SKILL.md",
        "A\tskills/rusty/SKILL.md",
        "A\tskills/rusty/scripts/rusty.py",
        "A\tskills/rusty/evals/case/prompt.md",
        "A\tskills/rusty/tests/test_rusty.py",
        "M\tskills/plastic/evals/case/prompt.md",
        "D\tskills/gone/SKILL.md",
        "R100\tskills/old/SKILL.md\tskills/renamed/SKILL.md",
        "A\tcommands/new.md",
        "M\thooks/slop-guard.sh",
        "A\tstatusline.sh",
        "M\tbin/push",
    ]

    def sort(self):
        return release.Changes(
            self.DIFF,
            subjects_for=lambda path: [f"commit for {path}"],
            front_matter=lambda path: {"description": f"about {path}"},
            heading=lambda path: "EPIC: " + path.split("_", 1)[1][:-3],
        ).sort()

    def test_skills_are_split_into_new_updated_and_removed(self):
        groups = self.sort()
        self.assertEqual(["rusty"], list(groups["new_skills"]))
        self.assertEqual("about skills/rusty/SKILL.md", groups["new_skills"]["rusty"]["description"])
        self.assertEqual(["debrief"], list(groups["updated_skills"]))
        self.assertEqual(["commit for skills/debrief"], groups["updated_skills"]["debrief"]["commits"])
        self.assertEqual(["gone"], groups["removed_skills"])
        self.assertEqual([{"from": "old", "to": "renamed", "path": "skills/renamed/SKILL.md"}], groups["renamed_skills"])

    def test_a_rename_is_listed_under_its_new_path(self):
        self.assertEqual(("R", "skills/renamed/SKILL.md"), release.Changes.split(self.DIFF[11]))

    def test_test_evidence_is_counted_not_listed(self):
        groups = self.sort()
        self.assertEqual(4, groups["quiet"])  # 1 skill-eval file, rusty evals + tests, plastic evals
        self.assertNotIn("plastic", groups["updated_skills"])  # only its evals changed
        self.assertEqual(2, groups["new_skills"]["rusty"]["files"])

    def test_docs_commands_hooks_and_tooling(self):
        groups = self.sort()
        self.assertEqual(["EPIC: Playbook_Page_Stack"], [d["title"] for d in groups["new_docs"]])
        self.assertEqual(["docs/EPIC_Old.md"], [d["path"] for d in groups["updated_docs"]])
        self.assertEqual(["commands/new.md"], [c["path"] for c in groups["new_commands"]])
        self.assertEqual(["hooks/slop-guard.sh"], [h["path"] for h in groups["updated_hooks"]])
        self.assertEqual(["statusline.sh", "bin/push"], [t["path"] for t in groups["tooling"]])
        self.assertNotIn("README.md", [t["path"] for t in groups["tooling"]])


class NotesTest(unittest.TestCase):
    PLAN = {"next": "v0.0.5", "blob": "https://github.com/folkengine/.claude/blob/v0.0.5/",
            "compare": "https://github.com/folkengine/.claude/compare/v0.0.4...v0.0.5",
            "groups": {"new_skills": {"rusty": {}}}}
    GOOD = ("One new skill.\n\n## New skill\n\n"
            "- [rusty](https://github.com/folkengine/.claude/blob/v0.0.5/skills/rusty/SKILL.md) — Audits the language version. "
            "Here's a [run](https://github.com/ImperialBower/pkcore/blob/main/docs/analysis/X.md).\n\n"
            "**Full changelog:** https://github.com/folkengine/.claude/compare/v0.0.4...v0.0.5\n")

    def test_good_notes_pass_and_a_link_to_another_repos_main_is_fine(self):
        self.assertEqual([], release.Notes.problems(self.GOOD, self.PLAN))

    def test_each_slip_is_named(self):
        problems = release.Notes.problems
        self.assertIn("too short", " ".join(problems("hi", self.PLAN)))
        self.assertIn("placeholder", " ".join(problems(self.GOOD + "<!-- write this -->", self.PLAN)))
        self.assertIn("full-changelog link", " ".join(problems(self.GOOD.replace("compare/v0.0.4...v0.0.5", "x"), self.PLAN)))
        self.assertIn("pin them to v0.0.5", " ".join(problems(self.GOOD.replace(".claude/blob/v0.0.5/", ".claude/blob/main/"), self.PLAN)))
        self.assertIn("'rusty' is not in the notes", " ".join(problems(self.GOOD.replace("skills/rusty/SKILL.md", "skills/r"), self.PLAN)))


class StepsTest(unittest.TestCase):
    def test_the_release_is_one_tag_one_push_of_that_tag_and_one_release(self):
        steps = release.Cli.steps("v0.0.5", "v0.0.5: rusty", "/tmp/n.md")
        self.assertEqual(["git", "tag", "-a", "v0.0.5", "-m", "version 0.0.5"], steps[0])
        self.assertEqual(["git", "push", "origin", "v0.0.5"], steps[1])  # the tag, never a branch
        self.assertEqual(["gh", "release", "create", "v0.0.5", "--verify-tag"], steps[2][:5])
        self.assertEqual(3, len(steps))


if __name__ == "__main__":
    unittest.main()
