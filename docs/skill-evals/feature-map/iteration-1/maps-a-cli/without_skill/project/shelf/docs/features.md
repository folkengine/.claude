# What you can do with shelf

Every action the `shelf` command offers (as of 0.3.0), with steps to try each one.

## How to try these

- Run each block from the `shelf/` folder (the one holding `shelf.py`).
- Each block stands alone. It starts with a new, empty `SHELF_HOME`, so your real list in `./data` is not touched.
- "You should see" is the full output of the block. A trailing `exit=N` line appears where the exit code matters.
- **Do not run `share` without `--dry-run` as written in the app.** It sends your list to the book club. Features 10 and 11 replace the address with one on this machine.

## Map

| # | You want to... | Command |
|---|---|---|
| 1 | Add a book, with or without tags | `add TITLE [--tag TAG]...` |
| 2 | See your list | `list` |
| 3 | See it in title order | `list --order title` |
| 4 | See only one tag | `list --tag TAG` |
| 5 | Tick a book off as read | `done ID` |
| 6 | See how many you have read | `stats` |
| 7 | Take back a change | `undo` |
| 8 | Get the list as CSV | `export` |
| 9 | Preview what the club would get | `share --dry-run` |
| 10 | Send your list to the club | `share` |
| 11 | (When sending fails) | `share` |
| 12 | Choose where your list is kept | `SHELF_HOME` |
| 13 | Get help | `--help` |

## 1. Add a book

Each book gets a number. Use that number to tick it off. Repeat `--tag` for more than one tag.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune" --tag scifi
python3 shelf.py add "Emma" --tag classic --tag romance
```

You should see:

```text
added 1: Dune
added 2: Emma
```

## 2. See your list

`[ ]` is unread and `[x]` is read. Books appear in the order you added them. An empty list prints nothing.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py list
python3 shelf.py add "Dune"
python3 shelf.py add "Beloved"
python3 shelf.py list
```

You should see:

```text
added 1: Dune
added 2: Beloved
  1 [ ] Dune
  2 [ ] Beloved
```

## 3. See it in title order

Capital letters do not affect the order. The other choice is `--order added`, the default. Before 0.3.0 this option was called `--sort`, which no longer works.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 shelf.py add "emma"
python3 shelf.py add "Beloved"
python3 shelf.py list --order title
```

You should see:

```text
added 1: Dune
added 2: emma
added 3: Beloved
  3 [ ] Beloved
  1 [ ] Dune
  2 [ ] emma
```

## 4. See only one tag

The tag must match exactly, capitals included. A tag no book has prints nothing. `list` never shows the tags themselves.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune" --tag scifi
python3 shelf.py add "Emma" --tag classic
python3 shelf.py list --tag scifi
python3 shelf.py list --tag SciFi
```

You should see:

```text
added 1: Dune
added 2: Emma
  1 [ ] Dune
```

## 5. Tick a book off

Give the book's number, not its title. Ticking a read book again is accepted. There is no command to untick (see feature 7).

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 shelf.py done 1
python3 shelf.py list
python3 shelf.py done 99; echo "exit=$?"
```

You should see:

```text
added 1: Dune
done: Dune
  1 [x] Dune
no book 99
exit=1
```

## 6. See how many you have read

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 shelf.py add "Emma"
python3 shelf.py done 1
python3 shelf.py stats
```

You should see:

```text
added 1: Dune
added 2: Emma
done: Dune
1 of 2 read
```

## 7. Take back a change

`undo` returns the list to how it was just before your **last `add`**. It works once.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 shelf.py add "Emma"
python3 shelf.py undo
python3 shelf.py list
python3 shelf.py undo; echo "exit=$?"
```

You should see:

```text
added 1: Dune
added 2: Emma
undone
  1 [ ] Dune
nothing to undo
exit=1
```

**Watch out: `undo` does not undo `done`.** After a tick, it still goes back to before the last `add`, so the newest book disappears along with the tick:

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 shelf.py add "Emma"
python3 shelf.py done 1
python3 shelf.py undo
python3 shelf.py list
```

You should see:

```text
added 1: Dune
added 2: Emma
done: Dune
undone
  1 [ ] Dune
```

## 8. Get the list as CSV

The CSV is printed to the screen; add `> books.csv` to save it. It has the number, title and read state. **Tags are not included**, although `README.md` says they are.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune" --tag scifi
python3 shelf.py export
```

You should see:

```text
added 1: Dune
id,title,done
1,Dune,False
```

## 9. Preview what the club would get

Sends nothing. Only titles are shared, for every book, read or not.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune" --tag scifi
python3 shelf.py share --dry-run
```

You should see:

```text
added 1: Dune
would post: ["Dune"]
```

## 10. Send your list to the club

Normal use is `python3 shelf.py share`, which posts to `https://club.shelf.invalid/hook` with no confirmation step. To try it safely, this block runs the same code against a stand-in on this machine.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 -B - <<'PY'
import http.server, sys, threading
sys.path.insert(0, ".")
import shelf

class Club(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        print("club received:", body.decode())
        self.send_response(200)
        self.end_headers()
    def log_message(self, *args):
        pass

server = http.server.HTTPServer(("127.0.0.1", 0), Club)
threading.Thread(target=server.handle_request, daemon=True).start()
shelf.WEBHOOK = f"http://127.0.0.1:{server.server_port}/hook"
sys.argv = ["shelf", "share"]
shelf.main()
PY
cat "$SHELF_HOME/share_attempts.log"
```

You should see:

```text
added 1: Dune
club received: ["Dune"]
shared with the club
["Dune"]
```

## 11. When sending fails

You get a Python error report ending in `URLError`, not a short message. The attempt is still written to `share_attempts.log`, so a line there does not mean the club received it.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
python3 -B - 2>"$SHELF_HOME/err.txt" <<'PY'
import sys
sys.path.insert(0, ".")
import shelf
shelf.WEBHOOK = "http://127.0.0.1:1/hook"  # nothing listens here
sys.argv = ["shelf", "share"]
shelf.main()
PY
echo "exit=$?"
grep -o "URLError" "$SHELF_HOME/err.txt" | tail -1
cat "$SHELF_HOME/share_attempts.log"
```

You should see:

```text
added 1: Dune
exit=1
URLError
["Dune"]
```

## 12. Choose where your list is kept

Set `SHELF_HOME` to a folder. Without it, shelf uses `data` inside **whatever folder you run it from**, so running it from somewhere else shows a different list.

```sh
export SHELF_HOME=$(mktemp -d)
python3 shelf.py add "Dune"
ls "$SHELF_HOME"
app=$PWD/shelf.py
cd "$(mktemp -d)"
unset SHELF_HOME
python3 "$app" add "Emma"
ls data
```

You should see:

```text
added 1: Dune
books.json
last.json
added 1: Emma
books.json
last.json
```

## 13. Get help

`python3 shelf.py --help` lists the commands. `python3 shelf.py <command> --help` lists that command's options. The help has no descriptions, only names.

```sh
python3 shelf.py --help | grep -c "add,list,done,undo,export,share,stats"
python3 shelf.py share --help | grep -o -e "--dry-run" | head -1
```

You should see:

```text
2
--dry-run
```

## What you cannot do

There is no command to remove or rename a book, untick a read book, change tags after adding, list your tags, or schedule a `share`.
