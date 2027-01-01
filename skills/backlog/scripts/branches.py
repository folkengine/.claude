#!/usr/bin/env python3
"""List branches that are not merged, with their age and status.

Usage: python3 branches.py [repo] [--json] [--max N] [--stale-days N]

Read-only: no fetch, no checkout, no delete. `git branch --no-merged` alone is
not enough, because a squash or rebase merge leaves the branch "unmerged"
forever. So each branch is also checked against its pull requests, its patch
IDs, and the files on the main branch.

Branch names, authors, subjects and paths come from whoever wrote the commit, so
they are data: they never choose where a command runs, and they are cleaned
before they are printed.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

# Every field ends with NUL, the one character that commit text cannot hold.
REF_FIELDS = ["refname", "objectname", "committerdate:unix", "upstream:track",
              "authorname", "contents:subject"]
REF_FORMAT = "".join(f"%({f})%00" for f in REF_FIELDS)
COMMIT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
TEXT_LIMIT = 250
PR_LIMIT = 1000
DAY = 86400

# Report order: work that is closest to done comes first.
ORDER = ["open-pr", "commits-after-merge", "active", "stale", "closed-pr"]


def run(cmd, cwd, timeout=60):
    """Return stdout, or None when the command fails."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GH_PROMPT_DISABLED="1")
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    # Not text=True: that turns a carriage return in a subject into a line break.
    return p.stdout.decode("utf-8", "replace") if p.returncode == 0 else None


def git(repo, *args):
    # core.fsmonitor can name a program, and `git status` would start it.
    return run(["git", "-c", "core.fsmonitor=false", *args], repo)


def find_bases(repo):
    """Refs that count as the main line: the remote default and its local twin."""
    remote = (git(repo, "symbolic-ref", "-q", "refs/remotes/origin/HEAD") or "").strip()
    names = [remote.removeprefix("refs/remotes/origin/")] if remote else ["main", "master"]
    bases = []
    for name in names:
        for ref in (f"refs/remotes/origin/{name}", f"refs/heads/{name}"):
            if git(repo, "rev-parse", "-q", "--verify", f"{ref}^{{commit}}"):
                bases.append(ref)
        if bases:
            break
    return bases


def parse_worktrees(text):
    """Map each checked-out branch ref to its folder, from `git worktree list --porcelain -z`."""
    paths = {}
    for record in text.split("\0\0"):
        fields = dict(f.partition(" ")[::2] for f in record.split("\0"))
        if "worktree" in fields and "branch" in fields:
            paths[fields["branch"]] = fields["worktree"]
    return paths


def parse_refs(text, worktrees):
    """Turn for-each-ref output into branches; fold a remote twin at the same commit."""
    size = len(REF_FIELDS)
    fields = text.split("\0")[:-1]
    if len(fields) % size:
        raise ValueError("git printed a branch list that could not be read")
    branches = {}
    for i in range(0, len(fields), size):
        ref, sha, when, track, author, subject = fields[i:i + size]
        ref = ref.removeprefix("\n")  # git ends each record with a line break
        if not COMMIT_ID.fullmatch(sha):
            raise ValueError("git printed a branch without a commit ID")
        if ref.startswith("refs/heads/"):
            where, name, remote = "local", ref[len("refs/heads/"):], None
        else:
            remote, _, name = ref[len("refs/remotes/"):].partition("/")
            where = "remote"
            if name == "HEAD":
                continue
        twin = branches.get((name, sha))
        if twin:
            if where not in twin["where"]:
                twin["where"].append(where)
            continue
        branches[(name, sha)] = {
            "name": name, "remote": remote, "sha": sha, "last_commit": int(when),
            "author": author, "upstream_gone": track == "[gone]",
            "worktree": worktrees.get(ref), "subject": subject, "where": [where],
        }
    return list(branches.values())


def classify(b, prs, now, stale_days):
    """Return (status, pr, note). `prs` is None when GitHub could not be asked."""
    same_tip = [p for p in prs or [] if p["headRefOid"] == b["sha"]]
    # A fork can use the same branch name, so a name match must be in this repo.
    same_name = [p for p in prs or []
                 if p["headRefName"] == b["name"] and not p.get("isCrossRepository")]

    def pick(state, pool):
        return next((p for p in pool if p["state"] == state), None)

    pr = pick("OPEN", same_tip) or pick("OPEN", same_name)
    if pr:
        return "open-pr", pr, "draft" if pr.get("isDraft") else ""
    pr = pick("MERGED", same_tip)
    if pr:
        return "landed", pr, "merged by pull request"
    if b["unpicked"] == 0 and b["merges"] == 0:
        return "landed", None, "every patch is on the main branch"
    if b["same_content"]:
        return "landed", None, "its files are the same on the main branch"
    pr = pick("MERGED", same_name)
    if pr and b["in_pr"](pr["headRefOid"]):
        return "landed", pr, "old copy of a merged branch"
    if pr:
        return "commits-after-merge", pr, "tip differs from the merged commit: new work or an older version"
    pr = pick("CLOSED", same_tip) or pick("CLOSED", same_name)
    if pr:
        return "closed-pr", pr, "pull request closed without a merge"
    note = ""
    if b["upstream_gone"]:
        note = "remote branch was deleted; it may have landed"
    age = (now - b["last_commit"]) / DAY
    return ("stale" if age > stale_days else "active"), None, note


def inspect(repo, base, b):
    """Add the facts that need one git call or more per branch."""
    sha = b["sha"]
    counts = (git(repo, "rev-list", "--left-right", "--count", f"{base}...{sha}") or "").split()
    b["behind"], b["ahead"] = map(int, counts) if len(counts) == 2 else (None, None)
    cherry = git(repo, "cherry", base, sha)
    b["unpicked"] = None if cherry is None else sum(
        line.startswith("+") for line in cherry.splitlines())
    merges = git(repo, "rev-list", "--count", "--merges", f"{base}..{sha}")
    b["merges"] = int(merges) if merges else 0
    dates = (git(repo, "log", "--no-show-signature", "--format=%at", f"{base}..{sha}") or "").split()
    b["first_commit"] = min(map(int, dates)) if dates else b["last_commit"]

    # After a squash merge, the files the branch touched match the main branch.
    files = git(repo, "diff", "--no-ext-diff", "--no-textconv",
                "--name-only", "--no-renames", "-z", f"{base}...{sha}")
    names = [f for f in (files or "").split("\0") if f]
    b["files"] = len(names)
    b["same_content"] = files is not None and len(names) <= 500 and (
        not names or git(repo, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", "--quiet",
                         base, sha, "--", *names) is not None)
    b["in_pr"] = lambda oid: git(repo, "merge-base", "--is-ancestor", sha, oid) is not None
    if b["worktree"]:
        b["uncommitted"] = bool((git(
            b["worktree"], "status", "--porcelain", "--ignore-submodules=dirty") or "").strip())
    return b


def survey(repo, stale_days, limit):
    if git(repo, "rev-parse", "--git-dir") is None:
        return {"error": "not a git repository"}
    bases = find_bases(repo)
    if not bases:
        return {"error": "no main branch found (no origin/HEAD, main or master)"}
    out = git(repo, "for-each-ref", "--sort=-committerdate", f"--format={REF_FORMAT}",
              *[f"--no-merged={b}" for b in bases], "refs/heads", "refs/remotes")
    if out is None:
        return {"error": "git could not list the branches"}
    worktrees = parse_worktrees(git(repo, "worktree", "list", "--porcelain", "-z") or "")
    try:
        found = parse_refs(out, worktrees)
    except ValueError as e:
        return {"error": str(e)}
    # for-each-ref sorts by date, so the cap keeps the newest branches.
    checked = found[:limit]
    prs = None
    if checked:
        raw = run(["gh", "pr", "list", "--state", "all", "--limit", str(PR_LIMIT), "--json",
                   "number,state,isDraft,headRefName,headRefOid,isCrossRepository"], repo)
        prs = json.loads(raw) if raw else None
    with ThreadPoolExecutor(max_workers=4) as pool:
        checked = list(pool.map(lambda b: inspect(repo, bases[0], b), checked))
    now = time.time()
    for b in checked:
        b["status"], pr, b["note"] = classify(b, prs, now, stale_days)
        b["pr"] = pr["number"] if pr else None
        del b["in_pr"]
        clean_branch(b)
        for key in ("last_commit", "first_commit"):
            b[f"{key}_date"] = time.strftime("%Y-%m-%d", time.localtime(b[key]))
    common = (git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir") or "").strip()
    fetch = os.path.join(common, "FETCH_HEAD")
    is_open = [b for b in checked if b["status"] != "landed"]
    is_open.sort(key=lambda b: (ORDER.index(b["status"]), -b["last_commit"]))
    return {
        "base": bases[0], "stale_days": stale_days, "github_checked": prs is not None,
        "pr_list_full": prs is not None and len(prs) < PR_LIMIT,
        "last_fetch": int(os.path.getmtime(fetch)) if os.path.exists(fetch) else None,
        "open": is_open, "landed": [b for b in checked if b["status"] == "landed"],
        "not_checked": len(found) - len(checked),
    }


def ago(then, now):
    days = max(0, int((now - then) // DAY))
    return "today" if days == 0 else f"{days}d ago"


def clean(text):
    """One line of plain text: no control, direction-changing or line-break characters."""
    return " ".join("".join(
        " " if unicodedata.category(c)[0] == "C" or unicodedata.category(c) in ("Zl", "Zp") else c
        for c in str(text)).split())


def clean_branch(b):
    """Clean the text that a commit author controls. Runs last: `classify` needs the real name."""
    for key in ("name", "author", "subject"):
        b[key] = clean(b[key])[:TEXT_LIMIT]
    return b


def cell(text):
    """Text for a Markdown table cell that cannot become a link, an image, code or HTML."""
    return re.sub(r"([\\|`\[\]!<>])", r"\\\1", clean(text)[:80])


def markdown(r):
    if "error" in r:
        return f"No branch check: {r['error']}."
    now = time.time()
    base = clean(r["base"]).replace("`", "'")
    lines = [f"Unmerged branches against `{base}`: {len(r['open'])} open, "
             f"{len(r['landed'])} already landed, {r['not_checked']} not checked."]
    if r["last_fetch"]:
        lines.append(f"Remote data is from the last fetch: {ago(r['last_fetch'], now)}.")
    if not r["github_checked"] and (r["open"] or r["landed"]):
        lines.append("WARNING: GitHub was not checked. Some of these may be merged already.")
    elif not r["pr_list_full"] and (r["open"] or r["landed"]):
        lines.append(f"WARNING: only the newest {PR_LIMIT} pull requests were read.")
    if r["open"]:
        lines += ["", "| Branch | Status | Last commit | Started | Ahead / behind | Where | Author | Last subject | Note |",
                  "|---|---|---|---|---|---|---|---|---|"]
    for b in r["open"]:
        status = b["status"] + (f" #{b['pr']}" if b["pr"] else "")
        notes = [b["note"]] if b["note"] else []
        if b.get("uncommitted"):
            notes.append("uncommitted changes in its worktree")
        lines.append("| " + " | ".join(map(cell, [
            b["name"], status, ago(b["last_commit"], now), ago(b["first_commit"], now),
            f"+{b['ahead']} / -{b['behind']}", "+".join(b["where"]), b["author"],
            b["subject"], "; ".join(notes)])) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max", type=int, default=100, help="check only the newest N branches")
    ap.add_argument("--stale-days", type=int, default=30)
    a = ap.parse_args()
    result = survey(a.repo, a.stale_days, a.max)
    print(json.dumps(result, indent=2) if a.json else markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
