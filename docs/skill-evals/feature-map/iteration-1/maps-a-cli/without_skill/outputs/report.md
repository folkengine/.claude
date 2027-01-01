I wrote the list to `project/shelf/docs/features.md`. It covers 13 things you can do with shelf, from adding a book to sharing with the club, each with steps to try it and the output to expect, plus what you can't do.

I ran all 14 command blocks against a copy of the app and the output matched. Each block uses a new, empty list, so your real one isn't touched. The share steps send to a stand-in on your own machine; nothing was sent to the club.

Things that behave differently from what you might expect:

- **`undo` can lose a book.** It only rewinds to before the last `add`. Add two books, tick the first, then `undo`: the tick goes, and so does the second book. A note in `docs/issues.md` suggests people want `undo` for a wrong tick, which is exactly this case.
- **Exports leave out tags.** `README.md` says they include every field.
- **A failed `share` shows a Python traceback.** The attempt is still written to `share_attempts.log`, so that log doesn't show what the club received.
- **`share` sends immediately**, with no confirmation.
- **Your list depends on where you run it.** Without `SHELF_HOME`, it uses `./data` in the current folder.

I documented these as they are and changed no code or other docs.

Two questions for you:

- Should `undo` also reverse `done`?
- For tags in exports, which is wrong, the README or the code?
