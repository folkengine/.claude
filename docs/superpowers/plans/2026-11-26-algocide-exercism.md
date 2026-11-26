# algocide Exercism Slot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every /algocide study card gets a required Exercism slot that links 0–2 real exercises practicing the card's pattern.

**Architecture:** Edit the skill prose only. The skill fetches each needed track's public `config.json`, matches exercises to the card's **Pattern**, and writes a fixed slot. A small checker script proves every written slug exists and is active.

**Tech Stack:** Markdown skill file, `curl`, Python 3 (stdlib only) for the checker.

**Spec:** `docs/superpowers/specs/2026-11-26-algocide-exercism-design.md`

## Global Constraints

- Track list URL: `https://raw.githubusercontent.com/exercism/<track>/main/config.json`, key `exercises.practice[]`, fields `slug`, `name`, `difficulty`, `practices`.
- Exercise link: `https://exercism.org/tracks/<track>/exercises/<slug>`.
- Download command: `exercism download --track=<track> --exercise=<slug>`.
- 0–2 exercises per card. "None fits" is valid.
- Send nothing from the repo to the network.
- The skill stays read-only on the target repo.
- The user runs all state-changing git commands. Commit steps are suggestions to show the user.

## Review Focus

1. **Deprecated exercises.** 7 of 106 Rust exercises have `"status": "deprecated"`. The skill must skip any exercise whose `status` is `deprecated` or `wip`. Pinned by the checker in Task 1.
2. **No track for the language** (a 404 on the URL, or a language like Nix or YAML). The card gets `track not available (<track>)`, not a guessed link. Pinned by Task 1 Step 4 case 3.
3. **Offline / fetch fails.** Same slot as case 2. The guide header says which tracks failed.
4. **Merged card with locations in two languages.** Use the language of the excerpted file only.
5. **Track slug is not the lowercase name** (`C++` is `cpp`, `C#` is `csharp`, `F#` is `fsharp`). The skill gets a small name→slug table, and the 404 rule catches the rest.

---

### Task 1: Exercism slot in /algocide

**Files:**
- Modify: `skills/algocide/SKILL.md` (Workflow step 6 area, Guide shape, Common mistakes)
- Create: `skills/algocide/scripts/check_exercism.py`

**Interfaces:**
- Produces: `python3 skills/algocide/scripts/check_exercism.py <guide.md> <config_dir>`. `<config_dir>` holds `<track>.json` files the skill fetched. Exit 0 and print `OK <n> links` when every Exercism link in the guide names an existing, non-deprecated, non-wip slug in that track's file, and every card has exactly one `**Exercism:**` line. Otherwise exit 1 and print one line per problem: `card <n>: <problem>`.
- Rust rule: the checker is Python, so the user's "no free functions in Rust" rule does not apply. Still, keep the functions in one `class ExercismCheck:` with `@staticmethod`s, to match the house style.

- [ ] **Step 1: Write the checker and its failing fixture**

  Fixtures in the scratchpad (not in the repo):
  - `good.md`: two cards. One has `[Leap](https://exercism.org/tracks/rust/exercises/leap)`. One has `- **Exercism:** none fits.`
  - `bad.md`: a card with slug `leap-year` (does not exist), a card with a deprecated Rust slug from the fetched list, and a card with no `**Exercism:**` line.
  - `rust.json`: the fetched Rust `config.json`.

  Expected results: `good.md` → exit 0, `OK 1 links`. `bad.md` → exit 1 with three `card <n>:` lines.

- [ ] **Step 2: Run the checker on `bad.md` before it has logic**

  Run: `python3 skills/algocide/scripts/check_exercism.py <scratch>/bad.md <scratch>`
  Expected: it fails, or it wrongly passes. Both show that the check is not built yet.

- [ ] **Step 3: Implement `ExercismCheck` and edit `SKILL.md`**

  `SKILL.md` edits:
  - New Workflow step between "Rank" and "Write the guide": **Exercism.** Find the language of each card's excerpted file. Map it to a track slug with this table: `Rust→rust, Python→python, Go→go, JavaScript→javascript, TypeScript→typescript, Java→java, C→c, C++→cpp, C#→csharp, F#→fsharp, Ruby→ruby, Kotlin→kotlin, Swift→swift, Elixir→elixir, Haskell→haskell`. For other languages, use the lowercase name. Fetch each track's list once into a scratch folder as `<track>.json`. Skip exercises whose `status` is `deprecated` or `wip`. Pick 0–2 exercises that practice the card's **Pattern**.
  - Guide header line: `Exercism tracks: <track> (list fetched <YYYY-MM-DD>)[; not available: <track>]`.
  - Cards table: add an `Exercism` column with the slugs, or `—`.
  - The card shape gets the slot after **Done when**, with the three forms from the spec (link form, `none fits.`, `track not available (<track>).`).
  - A new step before "Report": run `python3 scripts/check_exercism.py <guide> <scratch>` and fix the guide until it prints `OK`.
  - Common mistakes: add the row "Exercism slug from memory → Use only slugs in the fetched list; the checker must print OK."

- [ ] **Step 4: Run the checker on the fixtures**

  Run it on `good.md`. Expected: `OK 1 links`, exit 0.
  Run it on `bad.md`. Expected: exit 1, with 3 lines: unknown slug, deprecated slug, missing slot.
  Case 3: a guide with `track not available (nix).` is accepted (exit 0).

- [ ] **Step 5: GREEN run of the skill**

  Dispatch two fresh subagents with the updated skill: one on `/Users/christoph/src/github.com/folkengine/tomllib`, and one on `/Users/christoph/src/github.com/folkengine/bkdk`. Each one writes its guide to the scratchpad, not into the repo.
  Expected:
  - The `tomllib` leap-year card links `leap`.
  - The `bkdk` `reader.js` card uses the `javascript` track.
  - The checker prints `OK` for both guides.
  - Neither repo shows changes in `git status`.

- [ ] **Step 6: Update README and suggest the commit**

  The README description is unchanged (the trigger text is the same). Show the user:

  ```bash
  git add skills/algocide docs/superpowers && git commit -m "algocide: link study cards to Exercism exercises"
  ```
