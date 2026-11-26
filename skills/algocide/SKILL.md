---
name: algocide
description: Use when the user types `/algocide` or `/algocide <path|topic>`, or asks to "find algorithm exercises in this code", "what algorithms can I learn from this repo", "turn this codebase into algorithm practice", "where could I practice data structures here", "leetcode-style drills from real code", or "study guide of the algorithms hiding in this project" — even if they never say algocide. Do NOT trigger for a full TDD kata with stubs and tests (that is /codebase-kata), comprehension Q&A (that is /qanda), parallelism or SIMD audits (that is /smimd), or a general code review or critique (that is /code-review or /critique).
---

# /algocide

Walk a codebase and find the real code blocks that are good algorithm
lessons. Each find becomes a **study card**: the real code, the named
algorithm or data structure inside it, what it costs now, and an exercise
the developer can do. The output is a re-runnable study guide in the
repo's docs folder.

The question this skill answers: **which named algorithm or data
structure can I learn from this exact block of code?**

Each card also links an Exercism exercise that teaches the same idea
alone, so the reader sees how this code is part of the wider craft.

Read-only on the code. Write only the study guide file.

## What counts as a find

A block of code is a find only if you can fill this sentence:

> "This block is an instance of **<named algorithm, data structure, or
> classic problem>**, and studying it teaches **<one concept>**."

Named means a name a learner can look up: BFS, two pointers, sliding
window, hash-set membership, prefix sum, binary search, topological sort,
union-find, trie, recursive descent, state machine, interval merge,
memoization, Gregorian leap-year rule, string join, stable sort, and so on.

Findings that fail the sentence (style, naming, panics vs errors,
long parameter lists, security, API design) go in one line each under
**Not algorithm study** at the end, with the skill that covers them. They
get no card.

## Workflow

1. **Scope.** If an argument was given, treat it as a path or a topic
   ("graphs", "strings", "parsing") and limit the hunt. Otherwise scan all
   non-generated, non-vendored source. Tests are for checking claims, not
   a place to hunt.
2. **Hunt.** Read the source. Look for these signals:
   - nested loops over the same collection (pairs, dedupe, search)
   - `Vec`/list `contains`, `indexOf`, `in list` inside a loop (set/map)
   - recursion over a tree or graph; explicit stacks or queues
   - hand-written scanners, tokenizers, parsers, escape routines
   - sort, search, min/max, top-k, merge of sorted data
   - date, number, bit, or checksum arithmetic
   - caches, memo tables, repeated work in a loop
   - string building in a loop
3. **Pin each find.** Get the exact line range with `grep -n` or by
   reading the file. Never write `~` or "approximate" line numbers.
4. **Prove each claim.** For each cost or bug claim, mark how you know it:
   `ran` (you ran a test, bench, or snippet), or `read` (from reading
   only). Run a quick check when it is cheap, in any language whose
   runtime is installed. Run checks on a copy in a scratch folder; the
   repo stays unchanged. If the check needs new dependencies, network
   access, or more than a few minutes of setup, or never reaches the
   claimed line, the claim is `read`. A `read` claim in the guide
   is phrased as a question for the learner ("Does `a.bc` count as a
   subtable of `a.b`?"), not as a fact.
5. **Rank.** Number cards Warm-up first, then Core, then Stretch. Inside
   a level, put the higher teaching value first. Keep 5–12 cards; when
   the argument names one file or a small folder, keep every real find,
   even if that is fewer than 5. Merge
   finds that teach the same thing into one card: list every location
   under **Where**, and excerpt the clearest one.
6. **Link Exercism.** Each card links the wider craft: an
   [Exercism](https://exercism.org) exercise that practices the card's
   **Pattern** alone, in clean form.
   - Track: the language of the card's excerpted file, mapped with this
     table: Rust→`rust`, Python→`python`, Go→`go`,
     JavaScript→`javascript`, TypeScript→`typescript`, Java→`java`,
     C→`c`, C++→`cpp`, C#→`csharp`, F#→`fsharp`, Ruby→`ruby`,
     Kotlin→`kotlin`, Swift→`swift`, Elixir→`elixir`,
     Haskell→`haskell`, Bash/Shell→`bash`, Perl→`perl5`,
     Common Lisp→`common-lisp`, Emacs Lisp→`emacs-lisp`,
     Visual Basic→`vbnet`. For any other language, use its name in
     lowercase with spaces turned into hyphens.
   - Fetch each needed track's list once into a scratch folder as
     `<track>.json`:
     `curl -sf --max-time 20 https://raw.githubusercontent.com/exercism/<track>/main/config.json -o <scratch>/<track>.json`.
     The track is not available when the fetch fails, or when the list
     has `"active": false` (it exists on GitHub but is not launched, for
     example `nix`). Send nothing from the repo to the network.
   - The exercises are in `exercises.practice[]`, with `slug`, `name`,
     `difficulty`, `practices`, and `status`. Skip any exercise whose
     `status` is `deprecated` or `wip`.
   - Check the local Exercism CLI, so the reader knows whether the
     download commands will work:
     - `command -v exercism` finds nothing → **not installed**.
     - Found → get the version with `exercism version`. Then check that
       `~/.config/exercism/user.json` exists and has a non-empty `token`
       → **configured**; otherwise **not configured**. Never print or
       write the token.
     - Write the result on the guide's `Exercism CLI:` line (shape below).
   - Pick 0–2 exercises that practice the same named pattern as the card.
     Pick from the fetched list, never from memory.
   - The `practices` tags are often empty or name language features only.
     Before you keep a pick, fetch its instructions:
     `https://raw.githubusercontent.com/exercism/<track>/main/exercises/practice/<slug>/.docs/instructions.md`.
     Judge the fit from that text, not from the name.
   - Test each pick: the exercise's best solution must use the card's
     **Pattern** at its center. If a learner could solve it well without
     that pattern, it does not fit. When no pick passes, write
     `none fits.`
7. **Write the guide** (shape below) to `<docs>/ALGORITHM_STUDY.md`. Find
   the docs folder: `docs/`, then `doc/`, then create `docs/`. If the file
   exists, replace it and keep any section headed `## Notes` that a human
   wrote.
8. **Check the Exercism links.** Run
   `python3 <this skill's dir>/scripts/check_exercism.py <guide> <scratch>`.
   Fix the guide until it prints `OK <n> links`.
9. **Report** to the user: the file path, the card count, and the three
   cards with the highest teaching value (a `ran` bug in a classic
   algorithm beats a warm-up), whatever their level.

## Guide shape

The guide has exactly these parts, in this order.

```markdown
# Algorithm study guide: <repo name>

Generated by /algocide on <YYYY-MM-DD> at commit <short sha>.
Scope: <all | the argument>.
Exercism tracks: <track, ...> (lists fetched <YYYY-MM-DD>)[; not available: <track, ...>]
Exercism CLI: <exactly one of these three lines>
  installed (<version>), configured.
  installed (<version>), not configured — get a token at https://exercism.org/settings/api_cli, then run `exercism configure --token=<your token>`.
  not installed — run `brew install exercism` (other systems: https://exercism.org/cli-walkthrough), then `exercism configure --token=<your token>`.

## Cards

| # | Algorithm / structure | Where | Level | Exercism |
|---|---|---|---|---|
| 1 | BFS reachability | `src/validate.rs:40-62` | Core | — |
| 2 | Gregorian leap-year rule | `src/types.rs:1365-1374` | Warm-up | `leap` |

## 1. <Algorithm / structure> — `<fn name>`

- **Where:** `<path>:<start>-<end>`
- **Level:** Warm-up | Core | Stretch
- **Pattern:** <named algorithm / data structure / classic problem>
- **Code now:**
  ```<lang>
  <the real excerpt, at most 15 lines; cut lines become one `...` comment>
  ```
- **What it does now:** <one or two sentences> Cost of the excerpted
  site: O(<…>) (<ran|read>).
- **Learn:** <the concept in two or three sentences, and one thing to
  look up: a textbook section or a well-known problem name>
- **Exercise:** <a standalone task: the function signature to write, its
  input and output, and the first test case to start with>
- **Done when:** <the test, property, or benchmark that proves it>
- **Exercism:** exactly one of these three forms:
  - one or two links, as plain markdown (not in a code block), each like
    this:
    [<Name>](https://exercism.org/tracks/<track>/exercises/<slug>)
    (difficulty <n>) — <one line: how it is the same idea as this code>.
    `exercism download --track=<track> --exercise=<slug>`
  - `none fits.`
  - `track not available (<track>).`
- <details><summary>Hint</summary><the key idea of the better approach and
  its target cost, not the full code></details>

## Learning path

<an ordered list of card numbers, one line each on why that order>

## Not algorithm study

- `<path>:<line>` — <one line> → <the skill that covers it: /code-review,
  /critique, /security-review, /reusability, or /smimd>
```

## Levels

| Level | Means |
|---|---|
| Warm-up | One function, one idea, under an hour. Example: list membership → hash set. |
| Core | A classic algorithm a learner should know. Example: BFS, binary search, recursive descent. |
| Stretch | Combines ideas or needs theory. Example: SCCs, a delimiter-stack parser, model-based testing of a state machine. |

## Common mistakes

| Mistake | Fix |
|---|---|
| The card is a code smell with no algorithm name | Move it to "Not algorithm study". |
| Line numbers guessed | Re-pin with `grep -n`. |
| Bug stated as fact from reading only | Run a check, or phrase it as a question. |
| Exercise says "refactor this" | Give a signature, an input, an output, and a first test. |
| The hint is the full solution | Give the idea and the target cost only. |
| Twenty cards | Merge duplicates. Keep 5–12. |
| Exercism slug from memory | Use only slugs in the fetched list. The checker must print `OK`. |
| Weak Exercism match forced onto a card | Write `none fits.` |
