---
name: rca
description: Write a root cause analysis (RCA) document for one defect that has been fixed — where the fault came from, why it was made, why nothing caught it, how long it lived, and what now stops it, with a commit or file:line behind every claim. Saves one `RCA_` file, named after the defect doc, in `docs/defects/` or `documents/defects/` (made if missing). Use when the user types `/rca`, or `/rca` with a DEFECT id, a commit, a PR, or a few words, or asks for a "root cause analysis", "RCA", "post-mortem for this bug", "5 whys", "why did this bug happen", "how did this get past the tests", or "which commit broke it and why" — even if they never say rca. Do NOT trigger for a bug that is still open (regular debugging), the defect write-up of what was wrong and the fix (/epic, DEFECT form), a guardrail after a repeat mistake (/twice), triage against a Quality Commitments Matrix (/quality-commitments), a live outage, or the plain history of a piece of code (/huxley).
---

# /rca

A defect doc says what was wrong and what the fix was. An RCA says **why the project produced the defect and shipped it**. The fault in the code is only the start of that answer. "The loop stopped one seat early" is a fault. "Every test used eight seats or fewer, so no test reached seat nine" is a cause: change it, and this defect and the next one like it are caught.

Two things make an RCA worth keeping, and both are easy to skip:

- **It goes past the fault.** If the root cause names only a line of code, the analysis stopped too early.
- **It rests on evidence.** Every claim cites a commit, a `file:line`, a test name, or a doc. A guess is marked as a guess. An RCA that reads well but was not checked is worse than none, because people will act on it.

It is blame-free. Name commits, changes, and missing checks. Never name the person who wrote a commit. The question is what let the mistake through, never who made it.

One defect per document. The skill writes one file and changes nothing else: no code, no other doc.

## Input

| The user gave | Start from |
|---|---|
| A defect ID or doc (`DEFECT_061`) | The defect doc, then its fix commit: the doc's "Fixed in" line, `git log --grep`, the CHANGELOG |
| A commit, PR, or branch | `git show`, `gh pr view`, then any defect doc that names it |
| Words ("the path traversal bug") | Search defect docs, the CHANGELOG, and `git log --grep` |
| Nothing | The fix made in this conversation, else the fix on the current branch. If there is more than one candidate, ask which |

**The defect must be fixed.** The fix is the best evidence of the cause, so an RCA without one is a guess. A fix that sits uncommitted in the working tree counts: read it with `git diff` and write "not yet committed". If there is no fix, say so in one line and stop.

If one fix commit covers several defects, analyze only the one asked for.

## Git is read-only here

The user's tree may hold work in progress. Read old code with `git show <rev>:<path>`, `git blame <rev>`, and `git log`. Never check out, stash, bisect, or reset in their repository. To run old code, make a throwaway copy outside the repo:

```sh
git archive <rev> | tar -x -C <scratch-dir>
```

## Method

1. **Read the fix.** The diff, the tests it added, the defect doc. Write down the fault: the exact lines that were wrong, as they stood at `<fix>^`.

2. **Find the origin.** Run `git blame <fix>^ -L <lines> -- <file>` and `git log -S '<the wrong code>'`. Follow moves and renames (`--follow`, `-M`, `-C`) back to the commit that first wrote the fault, not the one that last moved it. Read that commit: what it was for, what it tested. Then sort the origin into one kind, because the kind decides the cause:
   - **Written wrong.** The code never worked for this input.
   - **Made wrong later.** The code was right until another commit changed what it relied on. Then that later commit is the origin, and the cause is that nothing tied the two together.
   - **Never specified.** No code or doc said what should happen in this case.

3. **Ask why it was made.** Start at the fault and ask "why" until you reach something the project can change. Usual answers: two places hold the same fact and only one was changed; a name or default invites the wrong use; an assumption was true when written and nothing states or checks it; code was copied with its limits; the rule it implements was never written down.

4. **Ask why nothing caught it.** This is a second chain, and it is often the real root. Look at each guard as it stood before the fix: tests (`git show <fix>^:<test file>`; which inputs did they use, and how far were they from the trigger?), types, lints, CI, review. Say what each one checked and why that missed. "No test" is not an answer yet: say why there was no test, for example the fixture cannot build that state, or the path only runs at showdown.

5. **Know when to stop.** A root cause passes three tests. The project can change it. Had it been different, this defect would not have been made or would have been caught. The evidence supports it. Stop there. "A person made a mistake" is too far and changes nothing. A line of code is not far enough. Three to five whys per chain is normal. Two root causes, one per chain, is normal too.

6. **Build the timeline.** Dates from `git log -1 --format=%cs <rev>`: introduced, found, fixed. Count the days it lived. Name the releases that shipped with it (`git tag --contains <origin>`, less those that contain the fix). Say how it was found and why not sooner.

7. **Prove the cause when that is cheap.** If the build takes a minute or two, extract `<fix>^` with `git archive`, add only the fix's regression test, and run it. A test that fails there and passes at the fix proves the fault. Record which one you have: **confirmed by run** or **confirmed by reading**. Do not claim a run that you did not do.

8. **Look for the same fault in other places.** Search the current code for the pattern behind the cause. List where you looked and what you found. A live sibling is a finding for the report. Do not fix it here.

9. **Hold the fix against the cause.** Does the fix remove the root cause, or only this one fault? Both are fair answers. If the cause is still there, say so plainly: that is the most useful line in the document.

10. **List prevention.** One row per action, tied to the cause it stops. Mark each **done** (the fix did it, cite it) or **open**. Prefer a check that runs by itself (a type, a lint, a test, CI) over a rule that someone must remember. Look through earlier defect docs for the same class: if this is the second time, say so and point to `/twice`.

## Where the file goes

1. `docs/defects/` or `documents/defects/`, if one exists.
2. Else make `defects/` in the docs folder the repo has (`docs/` or `documents/`).
3. Else make `docs/defects/`.

Leave existing defect docs where they are, even if they sit outside that folder.

**Name:** `RCA_<id>_<slug>.md`. Take `<id>` and `<slug>` from the defect doc, so that the two sort together: `DEFECT_061_dealer_deals_in_a_broke_player.md` gives `RCA_061_dealer_deals_in_a_broke_player.md`. With no defect doc, use `RCA_<slug>.md` with a short slug in snake case. If an RCA for this defect exists, update that file. Do not write a second one.

## Document template

Use these sections in this order. Leave a section in and write "None found" when it is empty, so that a reader knows you looked. Keep it to about two pages. Link to the defect doc for the details of the fault and the fix. Do not copy them.

```markdown
# RCA: <defect title>

**Defect:** [DEFECT_061](DEFECT_061_dealer_deals_in_a_broke_player.md)  (or "no defect doc")
**Date:** <today, YYYY-MM-DD>
**Fixed by:** `<hash>` <subject> (<version or PR>)
**Introduced by:** `<hash>` <subject>, <date>
**Lived:** <N> days, in releases <first> to <last>
**Found by:** <how>
**Cause check:** confirmed by run | confirmed by reading

## Root cause

One or two sentences about the project, not about a line of code.

## What happened

Trigger, wrong result, impact. Three to five lines.

## Timeline

| Date | Commit | Event |
|---|---|---|

## Why it was made

1. Why <the wrong result>? Because <claim> (`path:line` at `<hash>`).
2. Why <that>? Because ...

Origin kind: written wrong | made wrong later | never specified.

## Why nothing caught it

| Guard | What it checked then | Why it missed |
|---|---|---|

## Contributing factors

Things that made it more likely or harder to see, but are not the cause.

## Same fault in other places

| Where I looked | Result |
|---|---|

## The fix against the cause

Removes the cause, or removes this fault only. What stays.

## Prevention

| Action | Cause it stops | Kind | Status |
|---|---|---|---|

## Not known

What you could not find, and what you searched.
```

Write in the style of the repo's own defect docs. With none to follow: plain words, short sentences, active voice. Use short commit hashes and exact dates. Mark each guess with "Likely:".

## Report

In the conversation, short:

1. The path of the file.
2. The root cause, in one sentence.
3. Open prevention actions and live siblings, or "none".
4. What is not known.
5. If a defect doc exists, the one line to add there that links to the RCA. Offer it. Do not add it.

## Common mistakes

- **Stopping at the fault.** The root cause repeats the defect doc's "what was wrong". Ask why once more.
- **Blaming the last commit that touched the line.** A move or a reformat is not the origin. Follow the code back.
- **"There was no test."** True of every bug. Say what made the test unlikely or hard to write.
- **Prevention that is a wish.** "Be more careful" and "review harder" stop nothing. Each action must be a thing that can be done and checked.
- **Smooth story, no proof.** A claim with no commit or `file:line` behind it goes under "Not known", or gets a "Likely:".
- **Fixing things.** The RCA finds siblings and open actions. It does not act on them.
