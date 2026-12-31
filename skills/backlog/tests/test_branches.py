"""Tests for branches.py. Run: python3 -m unittest discover -s skills/backlog/tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import branches  # noqa: E402

NOW = 1_800_000_000


def branch(**kw):
    b = {"name": "feat", "sha": "aaa", "last_commit": NOW - 5 * branches.DAY, "unpicked": 2,
         "merges": 0, "same_content": False, "upstream_gone": False, "in_pr": lambda oid: False}
    return {**b, **kw}


def pr(state, **kw):
    return {"number": 7, "state": state, "headRefName": "feat", "headRefOid": "aaa",
            "isDraft": False, "isCrossRepository": False, **kw}


class Classify(unittest.TestCase):
    def status(self, b, prs):
        return branches.classify(b, prs, NOW, 30)[0]

    def test_status_table(self):
        old = NOW - 31 * branches.DAY
        cases = [
            ("no PR, new", branch(), [], "active"),
            ("no PR, old", branch(last_commit=old), [], "stale"),
            ("open PR beats age", branch(last_commit=old), [pr("OPEN")], "open-pr"),
            ("squash merged", branch(), [pr("MERGED")], "landed"),
            ("work after merge", branch(), [pr("MERGED", headRefOid="bbb")], "commits-after-merge"),
            ("old copy", branch(in_pr=lambda o: True), [pr("MERGED", headRefOid="bbb")], "landed"),
            ("closed PR", branch(), [pr("CLOSED")], "closed-pr"),
            ("reopened as new PR", branch(), [pr("CLOSED"), pr("OPEN")], "open-pr"),
            ("cherry-picked", branch(unpicked=0), [], "landed"),
            ("merge commits hide work", branch(unpicked=0, merges=1), [], "active"),
            ("cherry failed", branch(unpicked=None), [], "active"),
            ("same files on main", branch(same_content=True), [], "landed"),
            ("same name in a fork", branch(),
             [pr("MERGED", headRefOid="bbb", isCrossRepository=True)], "active"),
            ("GitHub not checked", branch(), None, "active"),
        ]
        for label, b, prs, want in cases:
            with self.subTest(label):
                self.assertEqual(self.status(b, prs), want)

    def test_deleted_remote_is_noted(self):
        self.assertIn("may have landed", branches.classify(branch(upstream_gone=True), None, NOW, 30)[2])


class ParseRefs(unittest.TestCase):
    def line(self, ref, sha):
        return branches.SEP.join([ref, sha, str(NOW), "A", "", "", "subject"])

    def test_same_commit_is_one_branch(self):
        got = branches.parse_refs("\n".join([
            self.line("refs/heads/a/b", "1"), self.line("refs/remotes/origin/a/b", "1")]))
        self.assertEqual([(b["name"], b["where"]) for b in got], [("a/b", ["local", "remote"])])

    def test_different_commits_stay_apart(self):
        got = branches.parse_refs("\n".join([
            self.line("refs/heads/a", "1"), self.line("refs/remotes/origin/a", "2")]))
        self.assertEqual(len(got), 2)


if __name__ == "__main__":
    unittest.main()
