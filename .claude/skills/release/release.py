#!/usr/bin/env python3
"""release.py: the facts and the three commands behind this repo's /release skill.

    release.py plan [patch|minor|major|X.Y.Z] [--json]
        Read-only. Finds the last version tag, works out the next one, checks
        that the repo is ready, and lists what changed since the last tag,
        sorted into the groups that the release notes use.

    release.py publish X.Y.Z --title "vX.Y.Z: ..." --notes-file FILE [--yes]
        Without --yes: prints the commands and changes nothing.
        With --yes: makes the annotated tag, pushes that one tag, and creates
        the GitHub release. It checks the repo again first and refuses when a
        check fails. It never pushes a branch and never deletes a tag.

    release.py edit X.Y.Z --notes-file FILE [--title "..."] [--yes]
        Rewrites the title and notes of a release that exists. No git change.

Python 3.9 or later, standard library only. Needs `git`, and `gh` for publish
and edit.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
BUMPS = ("patch", "minor", "major")
# Paths that are evidence of work, not something a reader of the notes installs or reads.
QUIET = ("docs/skill-evals/",)
QUIET_INSIDE_SKILL = ("evals/", "tests/")


class Shell:
    """Runs commands. Kept in one place so that tests can feed canned answers."""

    def __init__(self, root):
        self.root = str(root)

    def run(self, *args, check=False):
        done = subprocess.run(list(args), cwd=self.root, capture_output=True, text=True)
        if check and done.returncode != 0:
            raise SystemExit(f"Failed: {shlex.join(args)}\n{done.stderr.strip()}")
        return done.returncode, done.stdout.strip(), done.stderr.strip()

    def out(self, *args):
        return self.run(*args)[1]


class Version:
    @staticmethod
    def parse(tag):
        found = TAG.match(tag.strip())
        return tuple(int(n) for n in found.groups()) if found else None

    @staticmethod
    def show(version):
        return "v" + ".".join(str(n) for n in version)

    @staticmethod
    def bump(version, how):
        major, minor, patch = version
        if how == "major":
            return (major + 1, 0, 0)
        if how == "minor":
            return (major, minor + 1, 0)
        return (major, minor, patch + 1)

    @staticmethod
    def next(last, tags, wanted):
        """The next version, or SystemExit with the reason it cannot be that one."""
        wanted = (wanted or "patch").strip()
        if wanted in BUMPS:
            target = Version.bump(last, wanted)
        else:
            target = Version.parse(wanted if wanted.startswith("v") else "v" + wanted)
            if target is None:
                raise SystemExit(f"'{wanted}' is not patch, minor, major or a version like 0.1.0.")
        newest = max(tags) if tags else last
        if target in tags:
            raise SystemExit(f"{Version.show(target)} exists already.")
        if target <= newest:
            raise SystemExit(f"{Version.show(target)} is not above the newest tag {Version.show(newest)}.")
        return target


class Changes:
    """Sorts `git diff --name-status` lines into the groups that the release notes use."""

    def __init__(self, lines, subjects_for=None, front_matter=None, heading=None):
        self.lines = [line for line in lines if line.strip()]
        self.subjects_for = subjects_for or (lambda path: [])
        self.front_matter = front_matter or (lambda path: {})
        self.heading = heading or (lambda path: None)

    @staticmethod
    def split(line):
        parts = line.split("\t")
        status, path = parts[0][0], parts[-1]  # for a rename, the new path
        return status, path

    def sort(self):
        groups = {"new_skills": {}, "updated_skills": {}, "removed_skills": [], "renamed_skills": [], "new_commands": [],
                  "updated_commands": [], "new_hooks": [], "updated_hooks": [], "new_docs": [],
                  "updated_docs": [], "tooling": [], "quiet": 0}
        skill_files = {}
        for line in self.lines:
            status, path = self.split(line)
            old = line.split("\t")[1].split("/") if status == "R" else []
            if (len(old) == 3 and old[0] == "skills" and old[2] == "SKILL.md"
                    and path.startswith("skills/") and path.endswith("/SKILL.md") and path.split("/")[1] != old[1]):
                # A skill that moved to a new name: people must learn the new name, so it gets its own line.
                groups["renamed_skills"].append({"from": old[1], "to": path.split("/")[1], "path": path})
                continue
            if path.startswith(QUIET):
                groups["quiet"] += 1
                continue
            parts = path.split("/")
            if parts[0] == "skills" and len(parts) >= 3:
                skill_files.setdefault(parts[1], []).append((status, "/".join(parts[2:])))
            elif parts[0] in ("commands", "hooks") and len(parts) == 2:
                kind = "new" if status == "A" else "updated"
                if status != "D":
                    groups[f"{kind}_{parts[0]}"].append({"path": path, "commits": self.subjects_for(path)})
            elif parts[0] == "docs" and path.endswith(".md"):
                if status != "D":
                    entry = {"path": path, "title": self.heading(path) or parts[-1], "commits": self.subjects_for(path)}
                    groups["new_docs" if status == "A" else "updated_docs"].append(entry)
            elif path != "README.md":  # the README lists the skills; the skills speak for themselves
                groups["tooling"].append({"path": path, "status": status, "commits": self.subjects_for(path)})
        for name, files in sorted(skill_files.items()):
            folder = f"skills/{name}"
            main = dict((rel, status) for status, rel in files).get("SKILL.md")
            shown = [rel for _, rel in files if not rel.startswith(QUIET_INSIDE_SKILL)]
            groups["quiet"] += len(files) - len(shown)
            if main == "D":
                groups["removed_skills"].append(name)
            elif main == "A":
                meta = self.front_matter(f"{folder}/SKILL.md")
                groups["new_skills"][name] = {"path": f"{folder}/SKILL.md", "description": meta.get("description", ""),
                                              "files": len(shown)}
            elif shown:
                groups["updated_skills"][name] = {"path": f"{folder}/SKILL.md", "files": sorted(shown),
                                                  "commits": self.subjects_for(folder)}
        return groups


class Repo:
    def __init__(self, root):
        self.root = Path(root)
        self.sh = Shell(root)

    def tags(self):
        found = [Version.parse(tag) for tag in self.sh.out("git", "tag", "--list", "v*").splitlines()]
        return sorted(version for version in found if version)

    def last_tag(self):
        """The newest version tag that HEAD descends from."""
        tag = self.sh.out("git", "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*.[0-9]*.[0-9]*")
        return Version.parse(tag) if tag else None

    def slug(self):
        url = self.sh.out("git", "remote", "get-url", "origin")
        found = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
        return found.group(1) if found else None

    def default_branch(self):
        head = self.sh.out("git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        return head.split("/", 1)[1] if "/" in head else "main"

    def front_matter(self, path):
        try:
            text = (self.root / path).read_text(encoding="utf-8")
        except OSError:
            return {}
        block = re.match(r"---\n(.*?)\n---", text, re.S)
        if not block:
            return {}
        return {key: value.strip() for key, value in re.findall(r"(?m)^(\w+):\s*(.*)$", block.group(1))}

    def heading(self, path):
        try:
            for line in (self.root / path).read_text(encoding="utf-8").splitlines():
                if line.startswith("# "):
                    return line[2:].strip()
        except OSError:
            pass
        return None

    def checks(self, target=None):
        """(name, ok, detail) for each thing that must hold before a release."""
        sh, branch = self.sh, self.default_branch()
        current = sh.out("git", "rev-parse", "--abbrev-ref", "HEAD")
        dirty = sh.out("git", "status", "--porcelain")
        head = sh.out("git", "rev-parse", "HEAD")
        remote = sh.out("git", "ls-remote", "origin", f"refs/heads/{branch}").split("\t")[0]
        results = [
            (f"on {branch}", current == branch, f"on '{current}'"),
            ("working tree clean", not dirty, f"{len(dirty.splitlines())} changed or untracked files"),
            ("HEAD is pushed", bool(remote) and remote == head,
             f"origin/{branch} is at {remote[:7] or 'unknown'}, HEAD is {head[:7]}: push the branch first"),
            ("origin is a GitHub repo", bool(self.slug()), "cannot read owner/repo from the origin URL"),
        ]
        if target:
            name = Version.show(target)
            there = sh.out("git", "ls-remote", "--tags", "origin", f"refs/tags/{name}")
            results.append((f"{name} is not on origin yet", not there, f"{name} exists on origin"))
        return results

    def plan(self, wanted=None):
        last = self.last_tag()
        if last is None:
            raise SystemExit("No version tag (vX.Y.Z) found below HEAD. Tag the first release by hand.")
        target = Version.next(last, self.tags(), wanted)
        span = f"{Version.show(last)}..HEAD"
        sh = self.sh

        def subjects_for(path):
            return [line for line in sh.out("git", "log", "--format=%s", span, "--", path).splitlines() if line]

        diff = sh.out("git", "diff", "--name-status", "-M", span).splitlines()
        groups = Changes(diff, subjects_for, self.front_matter, self.heading).sort()
        commits = [line for line in sh.out("git", "log", "--format=%h %ad %s", "--date=short", span).splitlines() if line]
        slug, name = self.slug(), Version.show(target)
        return {
            "last": Version.show(last), "next": name, "head": sh.out("git", "rev-parse", "--short", "HEAD"),
            "commits": commits, "groups": groups,
            "checks": [{"check": check, "ok": ok, "detail": "" if ok else detail} for check, ok, detail in self.checks(target)],
            "blob": f"https://github.com/{slug}/blob/{name}/",
            "compare": f"https://github.com/{slug}/compare/{Version.show(last)}...{name}",
        }


class Notes:
    PLACEHOLDER = re.compile(r"<!--|\bTODO\b|<write|<one sentence")

    @staticmethod
    def problems(text, plan):
        """What is wrong with a notes file, as a list of sentences. Empty means it can go out."""
        found = []
        if len(text.strip()) < 40:
            found.append("the notes are empty or too short")
        if Notes.PLACEHOLDER.search(text):
            found.append("the notes still hold a placeholder (<!-- ... -->, TODO, <write ...>)")
        if plan["compare"] not in text:
            found.append(f"the notes do not end with the full-changelog link: {plan['compare']}")
        # Only links into this repo: a link to another repo's main branch is that repo's business.
        here = re.escape(plan["blob"].rsplit("/blob/", 1)[0])
        stale = set(re.findall(here + r"/blob/([^/\s)]+)/", text)) - {plan["next"]}
        if stale:
            found.append(f"links point at {', '.join(sorted(stale))}; pin them to {plan['next']} so they do not rot")
        for name in plan["groups"]["new_skills"]:
            if f"skills/{name}/SKILL.md" not in text:
                found.append(f"the new skill '{name}' is not in the notes")
        return found


class Cli:
    @staticmethod
    def print_plan(plan):
        groups = plan["groups"]
        print(f"Last tag: {plan['last']}   Next: {plan['next']}   HEAD: {plan['head']}   Commits since: {len(plan['commits'])}")
        print("\nChecks:")
        for item in plan["checks"]:
            print(f"  [{'ok' if item['ok'] else 'NO'}] {item['check']}" + (f": {item['detail']}" if item["detail"] else ""))
        print("\nCommits:")
        for line in plan["commits"]:
            print(f"  {line}")
        print(f"\nLink base (pin every link to the new tag): {plan['blob']}")
        for title, key in (("New skills", "new_skills"), ("Updated skills", "updated_skills")):
            if groups[key]:
                print(f"\n{title}:")
                for name, entry in groups[key].items():
                    print(f"  {name}  ({entry['path']})")
                    if entry.get("description"):
                        print(f"    frontmatter: {entry['description'][:300]}")
                    for subject in entry.get("commits", []):
                        print(f"    commit: {subject}")
                    if key == "updated_skills":
                        print(f"    files: {', '.join(entry['files'][:8])}")
        if groups["removed_skills"]:
            print(f"\nRemoved skills: {', '.join(groups['removed_skills'])}")
        if groups["renamed_skills"]:
            print("\nRenamed skills: " + ", ".join(f"{r['from']} -> {r['to']}" for r in groups["renamed_skills"]))
        if groups["removed_skills"] or groups["renamed_skills"]:
            print("  (a removed or renamed skill breaks habits: propose a minor bump)")
        for title, key in (("New commands", "new_commands"), ("Updated commands", "updated_commands"),
                           ("New hooks", "new_hooks"), ("Updated hooks", "updated_hooks"),
                           ("New docs", "new_docs"), ("Updated docs", "updated_docs"), ("Tooling and other", "tooling")):
            if groups[key]:
                print(f"\n{title}:")
                for entry in groups[key]:
                    label = f"  {entry['path']}" + (f"  \"{entry['title']}\"" if entry.get("title") else "")
                    print(label)
                    for subject in entry["commits"]:
                        print(f"    commit: {subject}")
        if groups["quiet"]:
            print(f"\nNot listed one by one: {groups['quiet']} files of test evidence (skill evals and skill tests).")
        print(f"\nFull changelog: {plan['compare']}")

    @staticmethod
    def steps(name, title, notes_file):
        number = name[1:]
        return [
            ["git", "tag", "-a", name, "-m", f"version {number}"],
            ["git", "push", "origin", name],
            ["gh", "release", "create", name, "--verify-tag", "--title", title, "--notes-file", notes_file],
        ]

    @staticmethod
    def publish(repo, args):
        plan = repo.plan(args.version)
        failed = [item for item in plan["checks"] if not item["ok"]]
        if not plan["commits"]:
            failed.append({"check": "something to release", "detail": f"no commits since {plan['last']}"})
        text = Path(args.notes_file).read_text(encoding="utf-8")
        failed += [{"check": "notes", "detail": problem} for problem in Notes.problems(text, plan)]
        if not args.title.startswith(plan["next"]):
            failed.append({"check": "title", "detail": f"the title must start with {plan['next']}"})
        if failed:
            for item in failed:
                print(f"NOT READY: {item['check']}: {item['detail']}")
            return 1
        steps = Cli.steps(plan["next"], args.title, args.notes_file)
        if not args.yes:
            print(f"Ready. These commands release {plan['next']} at {plan['head']}. Nothing was changed:\n")
            for step in steps:
                print("  " + shlex.join(step))
            print("\nRun again with --yes to do it.")
            return 0
        for index, step in enumerate(steps):
            code, out, err = repo.sh.run(*step)
            print(f"$ {shlex.join(step)}\n{out or err}".rstrip())
            if code != 0:
                left = [shlex.join(later) for later in steps[index:]]
                print(f"\nSTOPPED at step {index + 1} of {len(steps)}. Nothing was undone. "
                      f"Fix the cause, then run what is left by hand:\n  " + "\n  ".join(left))
                return 1
        print(f"\nReleased: https://github.com/{repo.slug()}/releases/tag/{plan['next']}")
        return 0

    @staticmethod
    def edit(repo, args):
        version = Version.parse(args.version if args.version.startswith("v") else "v" + args.version)
        if version is None or version not in repo.tags():
            raise SystemExit(f"No tag for '{args.version}'. `edit` is for a release that exists.")
        name = Version.show(version)
        text = Path(args.notes_file).read_text(encoding="utf-8")
        if len(text.strip()) < 40 or Notes.PLACEHOLDER.search(text):
            raise SystemExit("The notes are too short or still hold a placeholder.")
        step = ["gh", "release", "edit", name, "--notes-file", args.notes_file]
        if args.title:
            step += ["--title", args.title]
        if not args.yes:
            print(f"This rewrites the notes of {name}. Nothing was changed:\n\n  {shlex.join(step)}\n\nRun again with --yes to do it.")
            return 0
        code, out, err = repo.sh.run(*step)
        print(out or err)
        return code

    @staticmethod
    def main(argv=None):
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--repo", default=".", help="the repo to release (default: the current folder)")
        commands = parser.add_subparsers(dest="command", required=True)
        plan = commands.add_parser("plan")
        plan.add_argument("bump", nargs="?", default="patch")
        plan.add_argument("--json", action="store_true")
        publish = commands.add_parser("publish")
        publish.add_argument("version")
        publish.add_argument("--title", required=True)
        publish.add_argument("--notes-file", required=True)
        publish.add_argument("--yes", action="store_true")
        edit = commands.add_parser("edit")
        edit.add_argument("version")
        edit.add_argument("--notes-file", required=True)
        edit.add_argument("--title")
        edit.add_argument("--yes", action="store_true")
        args = parser.parse_args(argv)
        root = Shell(args.repo).out("git", "rev-parse", "--show-toplevel")
        if not root:
            raise SystemExit("Not inside a git repo.")
        repo = Repo(root)
        if args.command == "plan":
            data = repo.plan(args.bump)
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                Cli.print_plan(data)
            return 0 if all(item["ok"] for item in data["checks"]) else 2
        if args.command == "publish":
            return Cli.publish(repo, args)
        return Cli.edit(repo, args)


if __name__ == "__main__":
    sys.exit(Cli.main())
