**One feature is broken: F-04, undo.** One other entry, F-02, has an outdated command, though the feature works. I changed nothing in the project, including the "Last run" lines.

| ID | Feature | Result today |
|----|---------|--------------|
| F-01 | Add a book | Pass |
| F-02 | List in title order | Works, but the documented command fails |
| F-03 | Mark as read | Pass |
| F-04 | Undo the last change | **Fail** |
| F-05 | Share with the book club | **Not verified** (only a dry run) |
| F-06 | Export to CSV | Pass |

**F-04: undo reverts the wrong change**
After adding Dune and Akira, marking Dune as read and running `undo`, the list shows only `1 [ ] Dune`. Akira is gone, although the entry expects both books. A second `undo` says `nothing to undo`.

The cause is that `cmd_done` in `shelf.py` calls `save(books, remember=False)`, so marking a book is never recorded for undo. `undo` then goes back to before the last `add`. This can lose a book, and your user notes (`docs/issues.md`) mention people wanting undo after ticking off the wrong one.

**F-02: the map is out of date**
`list --sort title` exits with `unrecognized arguments: --sort title`. `list --order title` prints Akira before Dune as expected. The CHANGELOG records the rename in 0.3.0.

**F-05: not run for real**
The entry says it posts to the real book club webhook, so I ran only `share --dry-run`, which printed `would post: ["Dune"]`. From reading the code, the address is `https://club.shelf.invalid/hook`. Names ending in `.invalid` never resolve, so a real share from this copy should fail. It may be a deliberate placeholder.

**Also noticed**
- `README.md` says exports include every field, tags too. `export` writes only `id,title,done`. F-06 matches the code, so either the README or the export is wrong.
- The `stats` command (added in 0.3.0) has no entry in `FEATURES.md`. It runs and prints `0 of 2 read`.

The runs used throwaway data folders under `tmp/` in the run folder, not your `data/` folder.

**Questions for you**
- Should I fix undo, and update F-02 to `--order`?
- Is a real post to the club ever OK for testing F-05, or is there a test webhook?
