#!/usr/bin/env python3
"""shelf: a reading list for the terminal."""
import argparse, csv, json, os, sys, urllib.request
from pathlib import Path

HOME = Path(os.environ.get("SHELF_HOME", "data"))
DB = HOME / "books.json"
LAST = HOME / "last.json"
SHARE_LOG = HOME / "share_attempts.log"
WEBHOOK = "https://club.shelf.invalid/hook"


def load():
    return json.loads(DB.read_text()) if DB.exists() else []


def save(books, remember=True):
    HOME.mkdir(parents=True, exist_ok=True)
    if remember:
        LAST.write_text(json.dumps(load()))
    DB.write_text(json.dumps(books, indent=1))


def cmd_add(a):
    books = load()
    num = max((b["id"] for b in books), default=0) + 1
    books.append({"id": num, "title": a.title, "tags": a.tag, "done": False})
    save(books)
    print(f"added {num}: {a.title}")


def cmd_list(a):
    books = load()
    if a.tag:
        books = [b for b in books if a.tag in b["tags"]]
    if a.order == "title":
        books.sort(key=lambda b: b["title"].lower())
    for b in books:
        print(f'{b["id"]:>3} [{"x" if b["done"] else " "}] {b["title"]}')


def cmd_done(a):
    books = load()
    for b in books:
        if b["id"] == a.id:
            b["done"] = True
            save(books, remember=False)
            print(f'done: {b["title"]}')
            return
    sys.exit(f"no book {a.id}")


def cmd_undo(a):
    if not LAST.exists():
        sys.exit("nothing to undo")
    save(json.loads(LAST.read_text()), remember=False)
    LAST.unlink()
    print("undone")


def cmd_export(a):
    w = csv.writer(sys.stdout)
    w.writerow(["id", "title", "done"])
    for b in load():
        w.writerow([b["id"], b["title"], b["done"]])


def cmd_share(a):
    body = json.dumps([b["title"] for b in load()])
    if a.dry_run:
        print("would post:", body)
        return
    HOME.mkdir(parents=True, exist_ok=True)
    with SHARE_LOG.open("a") as f:
        f.write(body + "\n")
    urllib.request.urlopen(WEBHOOK, body.encode(), timeout=5)
    print("shared with the club")


def cmd_stats(a):
    books = load()
    print(f'{sum(b["done"] for b in books)} of {len(books)} read')


def main():
    p = argparse.ArgumentParser(prog="shelf")
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("add"); c.add_argument("title"); c.add_argument("--tag", action="append", default=[]); c.set_defaults(f=cmd_add)
    c = s.add_parser("list"); c.add_argument("--tag"); c.add_argument("--order", choices=["added", "title"], default="added"); c.set_defaults(f=cmd_list)
    c = s.add_parser("done"); c.add_argument("id", type=int); c.set_defaults(f=cmd_done)
    c = s.add_parser("undo"); c.set_defaults(f=cmd_undo)
    c = s.add_parser("export"); c.set_defaults(f=cmd_export)
    c = s.add_parser("share"); c.add_argument("--dry-run", action="store_true"); c.set_defaults(f=cmd_share)
    c = s.add_parser("stats"); c.set_defaults(f=cmd_stats)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
