# shelf features

Everything a person can do with `shelf`, with a way to try each one.

**Running the steps:** start in the `shelf/` folder. Each Exercise block is complete: it makes its own empty shelf in a temporary folder, so your `data/` is not touched. Run the whole block in one shell. Only F-10 involves the network, and its steps replace the send with a fake.

**Last run** means the block was run as written, on Python 3.13.7. `fail` means shelf did not do what Expect says.

| ID | Feature | Last run |
|---|---|---|
| F-01 | Add a book | pass |
| F-02 | Tag a book while adding it | pass |
| F-03 | See the reading list | pass |
| F-04 | Show only one tag | pass |
| F-05 | Order the list by title | pass |
| F-06 | Tick off a book | pass |
| F-07 | Undo adding a book | pass |
| F-08 | Undo a tick | **fail** |
| F-09 | Export as CSV | **fail** |
| F-10 | Share the list with the book club | pass, with a fake send |
| F-11 | Preview a share | pass |
| F-12 | See how many books are read | pass |
| F-13 | Choose where the data is kept | pass |

### F-01 Add a book
- **Also called:** `add`
- **Where:** `shelf.py add TITLE`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py add "Beloved"
  ```
- **Expect:** prints `added 1: Dune`, then `added 2: Beloved`
- **Code:** `shelf.py` (`cmd_add`)
- **Side effects:** writes `books.json` and `last.json` in the data folder
- **Last run:** 2027-01-01, pass

### F-02 Tag a book while adding it
- **Also called:** `--tag`
- **Where:** `shelf.py add TITLE --tag TAG`, repeatable
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune" --tag scifi --tag classic
  python3 shelf.py list --tag scifi
  python3 shelf.py list --tag classic
  ```
- **Expect:** both lists show `Dune`
- **Code:** `shelf.py` (`cmd_add`)
- **Side effects:** same as F-01
- **Last run:** 2027-01-01, pass

### F-03 See the reading list
- **Also called:** `list`
- **Where:** `shelf.py list`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py add "Beloved"
  python3 shelf.py list
  ```
- **Expect:** the list is `  1 [ ] Dune` then `  2 [ ] Beloved`, in the order added
- **Code:** `shelf.py` (`cmd_list`)
- **Side effects:** none
- **Last run:** 2027-01-01, pass

### F-04 Show only one tag
- **Also called:** `list --tag`
- **Where:** `shelf.py list --tag TAG`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune" --tag scifi
  python3 shelf.py add "Beloved" --tag classic
  python3 shelf.py list --tag classic
  ```
- **Expect:** the list shows `Beloved` and not `Dune`
- **Code:** `shelf.py` (`cmd_list`)
- **Side effects:** none
- **Last run:** 2027-01-01, pass

### F-05 Order the list by title
- **Also called:** `list --order`; `list --sort` before 0.3.0 (no longer accepted)
- **Where:** `shelf.py list --order title` (the other value, `added`, is the default)
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py add "anna Karenina"
  python3 shelf.py list --order title
  ```
- **Expect:** `anna Karenina` (number 2) is listed above `Dune` (number 1); capital letters do not affect the order
- **Code:** `shelf.py` (`cmd_list`)
- **Side effects:** none
- **Last run:** 2027-01-01, pass

### F-06 Tick off a book
- **Also called:** `done`, "tick off" (user note)
- **Where:** `shelf.py done NUMBER`, using the number shown by `list`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py done 1
  python3 shelf.py list
  python3 shelf.py done 99
  ```
- **Expect:** prints `done: Dune`; the list shows `  1 [x] Dune`; `done 99` prints `no book 99` and exits 1
- **Code:** `shelf.py` (`cmd_done`)
- **Side effects:** writes `books.json`
- **Last run:** 2027-01-01, pass

### F-07 Undo adding a book
- **Also called:** `undo`
- **Where:** `shelf.py undo`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py add "Beloved"
  python3 shelf.py undo
  python3 shelf.py list
  python3 shelf.py undo
  ```
- **Expect:** prints `undone`; the list shows only `Dune`; the second `undo` prints `nothing to undo` and exits 1 (one level only)
- **Code:** `shelf.py` (`cmd_undo`, `save`)
- **Side effects:** removes the last added book
- **Last run:** 2027-01-01, pass

### F-08 Undo a tick
- **Also called:** `undo`; a user note asks for it after ticking off the wrong book
- **Where:** `shelf.py undo`, right after `done`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py add "Beloved"
  python3 shelf.py done 1
  python3 shelf.py undo
  python3 shelf.py list
  ```
- **Expect:** both books remain and `Dune` is unticked
- **Code:** `shelf.py` (`cmd_done`, `cmd_undo`)
- **Side effects:** as it behaves now, deletes a book
- **Last run:** 2027-01-01, **fail**. The list shows only `  1 [ ] Dune`: `Beloved` is gone. `done` does not record an undo point, so `undo` goes back to before the last `add`.

### F-09 Export as CSV
- **Also called:** `export`, "the csv dump" (user note)
- **Where:** `shelf.py export`, prints to the terminal; redirect it to make a file
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune" --tag scifi
  python3 shelf.py done 1
  python3 shelf.py export
  ```
- **Expect:** a CSV header and one row holding every field of the book, including the tag `scifi` (README: "Exports include every field of a book, tags too")
- **Code:** `shelf.py` (`cmd_export`)
- **Side effects:** none
- **Last run:** 2027-01-01, **fail**. Output is `id,title,done` and `1,Dune,True`: no tags.

### F-10 Share the list with the book club
- **Also called:** `share`, "the book club blast" (user note)
- **Where:** `shelf.py share`
- **Exercise:** uses a fake in place of the send. Do not run plain `shelf.py share` to test.
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 -B -c 'import sys, urllib.request as u
  u.urlopen = lambda url, body, **kw: print("FAKE POST", url, body.decode())
  import shelf
  sys.argv = ["shelf", "share"]
  shelf.main()'
  cat "$SHELF_HOME/share_attempts.log"
  ```
- **Expect:** prints `FAKE POST https://club.shelf.invalid/hook ["Dune"]`, then `shared with the club`; the log holds `["Dune"]`
- **Code:** `shelf.py` (`cmd_share`)
- **Side effects:** **sends every title to the club webhook**; appends to `share_attempts.log`. The log is written before the send, so a failed send is logged too. A failed send ends in a Python traceback.
- **Last run:** 2027-01-01, pass with the fake. Real delivery is unverified.

### F-11 Preview a share
- **Also called:** `share --dry-run`
- **Where:** `shelf.py share --dry-run`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py share --dry-run
  ls "$SHELF_HOME"
  ```
- **Expect:** prints `would post: ["Dune"]`; the folder has no `share_attempts.log`
- **Code:** `shelf.py` (`cmd_share`)
- **Side effects:** none
- **Last run:** 2027-01-01, pass

### F-12 See how many books are read
- **Also called:** `stats`
- **Where:** `shelf.py stats`
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  python3 shelf.py add "Beloved"
  python3 shelf.py done 1
  python3 shelf.py stats
  ```
- **Expect:** prints `1 of 2 read`
- **Code:** `shelf.py` (`cmd_stats`)
- **Side effects:** none
- **Last run:** 2027-01-01, pass

### F-13 Choose where the data is kept
- **Also called:** `SHELF_HOME`
- **Where:** environment variable; default is `data` under the folder you run from
- **Exercise:**
  ```sh
  export SHELF_HOME=$(mktemp -d)
  python3 shelf.py add "Dune"
  ls "$SHELF_HOME"
  ```
- **Expect:** the folder contains `books.json`
- **Code:** `shelf.py` (`HOME`)
- **Side effects:** none beyond F-01
- **Last run:** 2027-01-01, pass
