# algocide + Exercism — short design

Date: 2026-11-26. Size: small change to `skills/algocide/SKILL.md`.

## Intent

Link the code in the repo to the wider coding craft. Each study card
already names the algorithm inside a real code block. An Exercism
exercise shows the same idea alone, in clean form. Put the two side by
side so the reader sees what is going on under the hood.

## Goals

- Each card gets an **Exercism** slot with 0–2 exercises from the
  language track that practice the same pattern as the card.
- Each exercise has a link, its difficulty, one line on how it is the
  same idea, and the download command.
- Only real exercises: every slug must exist in that track's list.

## Non-goals

- No download, no Exercism account, no solving of exercises.
- No separate practice-set section (approach B was not picked).

## Anti-goals

- A weak match forced onto a card. "None fits" is a valid answer.
- An invented slug or a dead link.

## Constraints

- exercism.org blocks scripts (Cloudflare). Use the public track list:
  `https://raw.githubusercontent.com/exercism/<track>/main/config.json`,
  key `exercises.practice[]` with `slug`, `name`, `difficulty`,
  `practices`.
- Send nothing from the repo to the network. Only fetch the public list.
- The skill stays read-only on the target repo.

## Approaches

- **A. One Exercism line on each card (picked).** The link sits next to
  the code it explains, which fits the goal best. Cost: some cards get
  none.
- **B. One practice-set section at the end.** One list to work through,
  but the link to the real code is weaker.

## Design

1. **Language.** Each card uses the language of its excerpted file. The
   track slug is the lowercase language name (`rust`, `python`, `go`,
   `javascript`, `typescript`, `java`, `cpp`, `c`, ...).
2. **Fetch.** Fetch each needed track's `config.json` once into a scratch
   folder. If a fetch fails or the track does not exist, those cards get
   `**Exercism:** track not available (<track>)`.
3. **Match.** An exercise matches when it practices the same named
   pattern as the card's **Pattern** line. Check the slug is in the
   fetched list before writing it.
4. **Card slot** (required, after **Done when**):
   ```markdown
   - **Exercism:** [Leap](https://exercism.org/tracks/rust/exercises/leap)
     (difficulty 1) — the same Gregorian rule, alone.
     `exercism download --track=rust --exercise=leap`
   ```
   or `- **Exercism:** none fits.`
5. **Cards table** gets an `Exercism` column with the slugs or `—`.
6. **Header** gets a line: `Exercism tracks: <track> (list fetched
   <YYYY-MM-DD>)`.

## Verification

Run the updated skill on `tomllib` (Rust; expect `leap` on the leap-year
card) and `bkdk` (Rust + JavaScript; expect a `javascript` track link on
the `reader.js` card) with output to the scratchpad. Check every slug
against the fetched lists.

## Left to the builder

The wording of each match line, and which of several fitting exercises
to show.
