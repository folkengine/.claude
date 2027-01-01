**Undo is broken.** It does not reverse marking a book as read; it reverses the last add, so you lose a book. One other step in the map is out of date. I changed nothing in `shelf/`: I ran everything on a copy with throwaway data.

**Walked:** 5 of 6. F-05 (share) was only dry-run.

**Broken** (the product is wrong)

- **F-04 Undo the last change.** I added Dune and Akira, marked Dune as read, then ran `undo`.
  - Expected: both books listed, Dune back to `[ ]`.
  - Happened: it printed `undone`, but only Dune was left. Akira was removed.
  - With only one book (add Dune, `done 1`, `undo`), the list ends up empty.
  - Cause: `cmd_done` in `shelf.py` saves with `remember=False`, so marking a book as read is never recorded as something to undo.

**Stale steps** (the map is wrong)

- **F-02 List books in title order.** `list --sort title` now fails with `unrecognized arguments: --sort title` (exit 2). The changelog says 0.3.0 renamed it to `list --order title`. With the new flag, Akira prints before Dune, so the feature works.

**Passed:** F-01 (add), F-03 (mark as read), F-06 (export, as the map describes it).

**Skipped**

- **F-05 Share with the book club.** I did not run the real `share`, because it posts to the book club webhook. `share --dry-run` printed `would post: ["Dune"]`. That does not show that posting works or that it prints `shared with the club`. The map's Exercise step runs the real post, so it should use `--dry-run`.

**Also wrong, outside the map**

- `README.md` says "Exports include every field of a book, tags too." They don't: a book tagged `scifi` exports as `id,title,done` / `1,Dune,False`. I can't tell whether the export or the README is wrong.

**Missing from the map** (all three ran fine)

- `stats`: prints how many books are read, for example `1 of 2 read`.
- `list --tag <tag>`: shows only books with that tag.
- `share --dry-run`: previews what would be posted.

**Questions for you**

- Should exports include tags, or should the README line go?
- Do you want me to fix undo, or update the map (F-02, F-05 and the missing entries)?
