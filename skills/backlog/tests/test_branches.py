"""Tests for branches.py. Run: python3 -m unittest discover -s skills/backlog/tests"""

import sys
import unittest
from pathlib import Path
from unittest import mock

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
    SHA1, SHA2 = "1" * 40, "2" * 40

    def record(self, ref, sha, author="A", subject="subject"):
        """One record as git prints it: every field ends with NUL, then a line break."""
        return "".join(f + "\0" for f in [ref, sha, str(NOW), "", author, subject]) + "\n"

    def test_same_commit_is_one_branch(self):
        got = branches.parse_refs(
            self.record("refs/heads/a/b", self.SHA1) + self.record("refs/remotes/origin/a/b", self.SHA1), {})
        self.assertEqual([(b["name"], b["where"]) for b in got], [("a/b", ["local", "remote"])])

    def test_different_commits_stay_apart(self):
        got = branches.parse_refs(
            self.record("refs/heads/a", self.SHA1) + self.record("refs/remotes/origin/a", self.SHA2), {})
        self.assertEqual(len(got), 2)

    def test_commit_text_cannot_forge_a_field_or_a_branch(self):
        forged = "\x1f".join(["refs/heads/evil", "3" * 40, str(NOW), "A", "", "/tmp/evil", "s"])
        for sep in ("\n", "\r", "\x0b", "\x0c", "\x1c", "\x85", "\u2028", "\x1f"):
            for field in ("author", "subject"):
                with self.subTest(sep=sep, field=field):
                    got = branches.parse_refs(
                        self.record("refs/heads/a", self.SHA1, **{field: "x" + sep + forged}), {})
                    self.assertEqual([(b["name"], b["sha"], b["worktree"]) for b in got],
                                     [("a", self.SHA1, None)])

    def test_worktree_comes_from_git_worktree_list(self):
        listing = ("worktree /repo\0HEAD " + self.SHA1 + "\0branch refs/heads/main\0\0"
                   "worktree /tmp/odd\nbranch refs/heads/b\0HEAD " + self.SHA2 + "\0branch refs/heads/a\0\0"
                   "worktree /detached\0HEAD " + self.SHA2 + "\0detached\0\0")
        paths = branches.parse_worktrees(listing)
        self.assertEqual(paths, {"refs/heads/main": "/repo",
                                 "refs/heads/a": "/tmp/odd\nbranch refs/heads/b"})
        got = branches.parse_refs(
            self.record("refs/heads/a", self.SHA1) + self.record("refs/remotes/origin/a", self.SHA2), paths)
        self.assertEqual([b["worktree"] for b in got], ["/tmp/odd\nbranch refs/heads/b", None])

    def test_a_record_without_a_real_commit_id_is_an_error(self):
        for sha in ("", "--output=/tmp/x", "1" * 39, "1" * 40 + "\n"):
            with self.subTest(sha), self.assertRaises(ValueError):
                branches.parse_refs(self.record("refs/heads/a", sha), {})

    def test_reads_what_real_git_prints(self):
        """Read-only, on the repository that holds this test."""
        here = str(Path(__file__).resolve().parent)
        head = (branches.git(here, "rev-parse", "HEAD") or "").strip()
        out = branches.git(here, "for-each-ref", f"--format={branches.REF_FORMAT}", "refs/heads")
        if not head or not out:
            self.skipTest("not in a git repository with a branch")
        self.assertIn(head, [b["sha"] for b in branches.parse_refs(out, {})])


class SafeGit(unittest.TestCase):
    def test_output_keeps_a_carriage_return(self):
        got = branches.run([sys.executable, "-c", r"print('a\rb', end='')"], ".")
        self.assertEqual(got, "a\rb")

    def test_git_never_starts_the_fsmonitor_program(self):
        self.assertEqual(branches.git(".", "config", "core.fsmonitor"), "false\n")

    def test_no_git_call_can_start_a_helper_program(self):
        calls = []

        def record(cmd, cwd, timeout=60):
            calls.append(cmd)
            return "a.txt\0" if "--name-only" in cmd else ""

        with mock.patch.object(branches, "run", record):
            branches.inspect("/repo", "refs/heads/main", branch(sha="1" * 40, worktree="/wt"))
        diffs = [c for c in calls if "diff" in c]
        self.assertEqual(len(diffs), 2)
        for c in diffs:
            self.assertIn("--no-ext-diff", c)
            self.assertIn("--no-textconv", c)
        self.assertIn("--no-show-signature", next(c for c in calls if "log" in c))
        self.assertIn("--ignore-submodules=dirty", next(c for c in calls if "status" in c))


class Output(unittest.TestCase):
    def test_cell_makes_markdown_and_html_plain_text(self):
        cases = [
            ("a|b", r"a\|b"),
            (r"a\|b", r"a\\\|b"),
            ("![x](http://e)", r"\!\[x\](http://e)"),
            ("<img src=x>", r"\<img src=x\>"),
            ("`code`", r"\`code\`"),
            ("a\nb\r\u2028c", "a b c"),
            ("a\x1b[31m\u202eb", r"a \[31m b"),
            ("fix_the_bug-1", "fix_the_bug-1"),
        ]
        for text, want in cases:
            with self.subTest(text):
                self.assertEqual(branches.cell(text), want)

    def test_cell_cuts_before_it_escapes(self):
        self.assertEqual(branches.cell("|" * 200), r"\|" * 80)

    def test_json_text_is_clean_and_short(self):
        b = branches.clean_branch(branch(name="feat", author="A\x1b\nB", subject="s" * 999))
        self.assertEqual((b["name"], b["author"], len(b["subject"])), ("feat", "A B", branches.TEXT_LIMIT))


if __name__ == "__main__":
    unittest.main()
