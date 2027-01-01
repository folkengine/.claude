---
name: "feature-map"
description: "Use when the user types /feature-map, or asks to list an app's or library's features from the user's point of view, or to keep steps an agent can follow to exercise each one."
---

# /feature-map

Write `FEATURES.md`: every feature as its user would describe it, what they would call it, and how to exercise it. It lets an agent resolve "that thing in the left sidebar" without guessing, and gives checks a fixed list to walk.

This is not an architecture map. `/skeletor` lists parts and endpoints; this lists what someone can **do**.

| Invocation | Does |
|---|---|
| `/feature-map` | Create the map, or update it if it exists |
| `/feature-map check` | Walk every entry and report what no longer works. Change nothing |
| `/feature-map <phrase>` | Say which feature the phrase means, and where its code is |

## Create or update

1. **Find the public surface.** Routes and screens, CLI subcommands and flags, public API, keyboard shortcuts, scheduled jobs. For a library, the user is the developer calling it: group by task ("compare two hands"), not by module.
2. **Write one entry per thing a user can do.** Split an entry when half of it could break while the other half works.
3. **Run the steps before recording them.** An entry whose steps were not run is marked `unverified`. Never invent an expected result.
4. **Put it with the repo's other docs**, or in the root if there is no docs folder. If a feature list already exists, extend that one.

```markdown
### F-07 Undo the last move
- **Also called:** back button, take-back
- **Where:** toolbar, left of the timer
- **Exercise:** start a game, make one move, press Undo
- **Expect:** the board returns to its starting position; the move counter reads 0
- **Code:** `src/game/history.rs`
- **Side effects:** none
- **Last run:** 2027-01-04, pass
```

Rules for entries:

- IDs are permanent. A removed feature keeps its ID under `## Retired`.
- "Also called" holds names people have really used: issues, docs, UI text, the user's own words. Do not make up synonyms.
- "Expect" must be something that can be observed and can be wrong.
- "Side effects" names anything that sends, publishes, pays, deletes or changes shared data. Steps for those use a dry run or a fake.
- Code links name a file, not a line number, because lines drift.

On update, read the changes since the map was last touched. Add, edit and retire only the affected entries.

## Check

Walk every entry through the public surface. Skip real side effects and list what was skipped. Report:

```
**Walked:** <n> of <total>
**Broken:** <ID, what was expected, what happened>
**Stale steps:** <ID, what moved>
**Missing from the map:** <features found in the code with no entry>
**Skipped:** <ID and why>
```

Keep broken and stale apart: broken means the product is wrong, stale means the map is. If you cannot tell, say so.

## Keep it alive

Offer, and do not add without a yes, one line for the repo's `CLAUDE.md`: a change that adds, moves or removes a user-visible feature updates `FEATURES.md` in the same commit. An entry whose steps can be scripted belongs in the test suite as well. Offer to write that test.