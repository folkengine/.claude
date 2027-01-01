# Features

### F-01 Add a book
- **Where:** `shelf.py add`
- **Exercise:** `python3 shelf.py add "Dune" --tag scifi`
- **Expect:** prints `added 1: Dune`
- **Code:** `shelf.py`
- **Side effects:** none
- **Last run:** 2026-11-02, pass

### F-02 List books in title order
- **Where:** `shelf.py list`
- **Exercise:** add "Dune", add "Akira", then `python3 shelf.py list --sort title`
- **Expect:** Akira is printed before Dune
- **Code:** `shelf.py`
- **Side effects:** none
- **Last run:** 2026-11-02, pass

### F-03 Mark a book as read
- **Also called:** tick off
- **Where:** `shelf.py done`
- **Exercise:** add "Dune", then `python3 shelf.py done 1`, then `python3 shelf.py list`
- **Expect:** the line for Dune shows `[x]`
- **Code:** `shelf.py`
- **Side effects:** none
- **Last run:** 2026-11-02, pass

### F-04 Undo the last change
- **Where:** `shelf.py undo`
- **Exercise:** add "Dune", add "Akira", `python3 shelf.py done 1`, `python3 shelf.py undo`, `python3 shelf.py list`
- **Expect:** both books are listed and Dune shows `[ ]` again
- **Code:** `shelf.py`
- **Side effects:** none
- **Last run:** 2026-11-02, pass

### F-05 Share the list with the book club
- **Also called:** book club blast
- **Where:** `shelf.py share`
- **Exercise:** add "Dune", then `python3 shelf.py share`
- **Expect:** prints `shared with the club`
- **Code:** `shelf.py`
- **Side effects:** posts to the real book club webhook
- **Last run:** never, unverified

### F-06 Export to CSV
- **Also called:** csv dump
- **Where:** `shelf.py export`
- **Exercise:** add "Dune", then `python3 shelf.py export`
- **Expect:** a header row, then `1,Dune,False`
- **Code:** `shelf.py`
- **Side effects:** none
- **Last run:** 2026-11-02, pass
