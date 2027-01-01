I wrote the list to `/private/tmp/claude-501/s/760693859666/scratchpad/ws/feature-map/iteration-1/maps-a-cli/with_skill/project/shelf/docs/FEATURES.md`. It has 13 features, each with the command, what you should see, and a copy-and-run block that uses a temporary shelf, so your real data isn't touched.

**What you can do with shelf**
- Add a book, with one or more tags if you like.
- See the list, show only one tag, or order it by title.
- Tick off a book.
- Undo the last add.
- Export the list as CSV.
- Preview a share, or share your titles with the book club.
- See how many books you've read.
- Choose where the data is kept (`SHELF_HOME`).

I ran every block as written (Python 3.13.7). 11 behaved as expected and 2 failed.

**Two things that don't work**
1. **Undo after ticking off a book deletes a book.** I added Dune and Beloved, ticked Dune, then ran `undo`. Beloved was gone. `done` records no undo point, so `undo` goes back to before the last add. This matters because a user note says they sometimes tick the wrong book and want undo.
2. **Export leaves out tags.** The README says exports include every field, but the CSV has only `id,title,done`.

I changed no code.

**Not tested:** real delivery to the book club. I ran `share` with a fake in place of the send, so nothing was posted. Separately, the code writes the share log before sending, and a failed send ends in a Python traceback.

**Questions for you**
- Should `undo` reverse a tick? I assumed so and marked it as failing. The code deliberately skips the undo point for `done`, but losing a book seems unlikely to be intended.
- For export, is the code or the README right? I treated the README as the promise.
- Should I add this line to the project's `CLAUDE.md`? I haven't added it. "A change that adds, moves or removes a user-visible feature updates `docs/FEATURES.md` in the same commit."

I can also turn these steps into a test script if you want.
