# Rank anchors

Rank every finding on two fixed scales, and give both numbers with the
finding. Between two anchors, take the lower payoff or the higher cost,
and say why in one clause. Never invent a scale for one run: the anchors are what
make two runs of the audit comparable.

## Payoff

| Payoff | Anchor: the highest line that is true |
|---|---|
| **3** | Speeds up a path that a benchmark or profile in the repo shows hot. Or removes a dependency from the build. Or removes an `unsafe` block, a panic path, or a whole class of bug (overflow, silent truncation, wrong charset). |
| **2** | Makes code shorter or safer at ten or more sites, or across one core module. Or a speed gain that the release notes document but nobody measured here. Or tooling that catches a kind of mistake from now on (a lint, a compiler check). |
| **1** | Taste: same length, same safety, same speed, newer spelling. |

Rules that go with the table:

- A `speed` win with no hot path behind it is payoff 2 at most, and only
  when the release notes or std docs state the gain. Otherwise it is
  whatever its `less-code` or `safer` side earns.
- `drops-dep` is payoff 3 only when the dependency really leaves the
  build. If another dependency still pulls it in, it is payoff 1.
- A "free with the upgrade" gain has no code sites. Rank the bump that
  delivers it, not the gain.

## Cost

| Cost | Anchor: the lowest line that is true |
|---|---|
| **1** | Mechanical. A linter autofix or a search-and-replace, no change in behavior, the floor stays where it is. |
| **2** | Needs judgment at each site, or changes behavior in an edge case that tests can pin. Or needs a floor bump that stays inside the project's support policy (an application; a library whose users track the stable release). |
| **3** | Needs a floor bump that cuts off users the project supports. Or an edition or major-version migration. Or a change in meaning that tests cannot easily pin (drop order, float rounding, thread scheduling, which exception is raised). |

## What to do with the rank

| Payoff | Cost | Goes to |
|---|---|---|
| 3 | 1 or 2 | Top of its bucket; a TODO |
| 3 | 3 | **Decision points**, with the trigger that would justify it |
| 2 | 1 or 2 | A TODO |
| 2 | 3 | Decision points, or "Not worth it" with the reason |
| 1 | 1, and a linter fixes every site | One bundled TODO: "turn on lint X" |
| 1 | anything else | "Not worth it" |

Order inside a bucket: payoff high to low, then cost low to high, then
number of real sites high to low.

## Claim tiers for `speed`

| Tier | Meaning | What the finding must cite |
|---|---|---|
| measured | This run timed the site before and after in a scratch copy, or a benchmark result already in the repo covers it | The measurement block (`M-n`) with command and raw output, or the file with the numbers |
| documented | The release notes or the std docs state the gain | The line from the saved notes, or the docs URL |
| reasoned | It follows from how the feature works | The mechanism in one sentence, why it was not measured, and the measurement that would confirm it, in Verification |

A measured gain that is inside the run-to-run spread is not a speed win.
Re-rank the finding on what is left (`less-code`, `safer`), and keep the
numbers in the report so the next run does not measure it again.
