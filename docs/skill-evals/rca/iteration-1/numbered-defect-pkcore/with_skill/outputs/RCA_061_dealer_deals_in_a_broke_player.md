# RCA: `Dealer` deals in a player with no chips

**Defect:** [DEFECT_061](DEFECT_061_dealer_deals_in_a_broke_player.md)  
**Date:** 2026-12-30  
**Fixed by:** `1ac5ebc1` 0.26.2: fix broke players, dead-button positions and Omaha bot hands (`v0.26.2`)  
**Introduced by:** `a59522d1` added Dealer, 2026-03-02  
**Lived:** 299 days, in tags `v0.0.17` to `v0.26.1` (105 tags)  
**Found by:** the automated review in [`TECHNICAL_DEBT.md`](../TECHNICAL_DEBT.md), recorded by 2026-10-17 (`55305169`)  
**Cause check:** confirmed by run

## Root cause

Keeping a player with no chips out of a hand is left to each hand driver,
because `Table` picks blinds and deals by who has a seat. No type, check or
shared test makes a driver do it, so `Dealer` never did.

## What happened

A player lost all their chips and stayed seated. The next
`Dealer::start_hand` dealt them in. If they owed a blind, it returned
`InsufficientChips` after the shuffle and the button move, and any blind
already posted stayed on the table.

## Timeline

| Date | Commit | Event |
|---|---|---|
| 2026-03-02 | `a59522d1` | `Dealer` written. It counts and deals every occupied seat |
| 2026-03-12 | `50269353` | The player count starts to skip tapped-out players. The deal does not |
| 2026-04-11 | `06fdc278` | The self-play example gets its own `eliminate_busted`. The commit message says blind selection skips only empty handles |
| 2026-04-12 | `2721c418` | `PokerSession` and the second table engine get `eliminate_busted` |
| 2026-08-24 | `ba1dd3fc` | `Dealer` moves to that engine. No call to `eliminate_busted` is added |
| 2026-10-17 | `55305169` | The review records the defect |
| 2026-10-26 | `44b484ee` | `DEFECT_044` changes the button move in `start_hand`. The broke-seat item stays open |
| 2026-12-20 | `41e023d1` | `DEFECT_054` fixes the non-atomic start in `PokerSession` and names `Dealer` as still open |
| 2026-12-26 | `1ac5ebc1` | Fixed |

It was not found sooner because it needs a player at zero chips and then
another hand on `Dealer`, and no test did both. After the review recorded it,
it stayed open for 70 days. Not known: why it waited.

## Why it was made

1. Why was a broke player dealt in? `start_hand` left them out of its player
   count only, then called `act_forced_bets` and `deal_cards_to_seats`, which
   use every occupied seat (`src/casino/dealer.rs:318-343` at `1ac5ebc1^`).
2. Why do those use every occupied seat? A seat counts as occupied by its
   handle. Chips are not looked at (`next_occupied_seat_after`,
   `src/casino/table.rs:790`). A broke player must first lose the seat.
3. Why did `Dealer` not remove the seat? When it was written, the engine had no
   elimination step (no `eliminate_busted` in `src/` at `a59522d1`). The step
   came later as a call that each driver makes itself (`2721c418`).
4. Why did that not reach `Dealer`? Nothing lists what a driver must do between
   hands, or fails when one does not. `src/casino/mod.rs` says that moving
   between `Dealer` and `PokerSession` is "a re-spelling rather than a change in
   behaviour" (added in `cf5f50f7`). Its own table of what `Dealer::start_hand`
   composes has no elimination step, and no test compares the two.

The half-finished start has the same shape. `start_hand` changed the deck,
button and chips before steps that can fail, with no unwind
(`dealer.rs:335-343` at `1ac5ebc1^`). `PokerSession` got the unwind in
`41e023d1`; `Dealer` got it six days later.

Origin kind: written wrong. The code never worked for a broke player.

## Why nothing caught it

| Guard | What it checked then | Why it missed |
|---|---|---|
| `start_hand__*` tests | Every seated player had 10,000 chips, both at `a59522d1` and before the fix | No start had a broke seat |
| `do_ready__player_tapped_out` (`594c384e`) | `do_ready` on a player with 0 chips | Never starts a hand |
| `set_funded_players_to_yet_to_act_sets_only_eligible_players` | A broke player keeps the state `Out` | Checks the state, not who gets cards or blinds |
| Multi-hand `Dealer` tests (`run_through*`, `second_hand_only_deals_to_seated_players_on_six_seat_table`) | Play between funded players | Likely: no scripted hand takes a player to zero |
| `eliminate_busted` tests | The method itself, on `SimTable` and `PokerSession` | Do not check that a driver calls it |
| Types | A seat is empty or occupied | "Occupied but cannot play" looks like any other seat |
| Review | Recorded it on 2026-10-17 | Found it, but did not stop releases |

Proof: the source at `1ac5ebc1^` with only the fix's four tests added fails
three of them (one with `InsufficientChips`). The fourth guards behaviour that
was already right. At `1ac5ebc1`, all `casino::dealer` tests pass (38 of 38).

## Contributing factors

- The count filter from `50269353` made broke players look handled.
- `Dealer` is one of several ways to run a hand, each with its own list of
  steps.
- `SimTable` has a private copy of `eliminate_busted` (`src/bot/sim.rs:749`)
  beside `Table::eliminate_busted`.

## Same fault in other places

Checked at `ad5747ec`. The `PokerSession` and `Table::act` results come from a
scratch test with four seats and one broke seat in each chair in turn.

| Where I looked | Result |
|---|---|
| `Table::act` (`src/casino/table/actions.rs`) | **Live.** A broke player off the blinds is dealt in. On a blind, `InsufficientChips`; with seat 2 broke, the 50 small blind stays in the pot |
| `PokerSession::start_hand` | A broke player is dealt in, or the start fails with no chips lost, unless the caller calls `eliminate_busted` first. This is the documented contract (`src/casino/session.rs`, `eliminate_busted`), and the same trap |
| `SimTable::run_hand` (`src/bot/sim.rs`) | Removes broke seats that have a bot. **Live** (by reading): an error mid-hand has no `abort_hand`. Already in `TECHNICAL_DEBT.md` |
| `examples/interactive_play.rs`, `examples/bot_selfplay.rs` | Call `eliminate_busted` |

## The fix against the cause

It removes this fault only. `Dealer` now calls `eliminate_busted` and unwinds a
failed start. `Table` still deals by seat, so the next driver, or a caller of
`PokerSession`, can make the same mistake.

The new unwind path also reached a separate fault: after a failed start, the
next hand skipped a big blind
([DEFECT_068](DEFECT_068_aborted_hand_skips_a_big_blind.md), fixed in
`3d59acb6`).

This is the second defect from a hand start that is not atomic
([DEFECT_054](DEFECT_054_failed_hand_start_keeps_the_blinds.md) was the first
fixed). `/twice` fits.

## Prevention

| Action | Cause it stops | Kind | Status |
|---|---|---|---|
| `Dealer::start_hand` removes broke seats | This fault | code | done (`1ac5ebc1`) |
| `Dealer::start_hand` unwinds a failed start | Chips left after an error | code | done (`1ac5ebc1`) |
| Four `Dealer` tests for broke seats and failed starts | Return of this fault | test | done (`1ac5ebc1`) |
| Make `Table` skip or refuse a seat with no chips when it posts and deals, so drivers need not remember | Rule held by each driver | code | open |
| One test that runs every driver with a broke seat in each chair, and checks the cards, the chips and an error's unwind | No shared check across drivers | test | open |
| Unwind a failed post or deal in `Table::act` | Live sibling | code | open |
| `abort_hand` on error in `SimTable::run_hand` | Live sibling | code | open |

## Not known

- Why the recorded item waited 70 days. I read the history of
  `TECHNICAL_DEBT.md` and the defect docs, and found no reason.
- Why `ba1dd3fc` did not add the call. Its message does not mention `Dealer`.
- Whether any user hit this. I did not search issues or downstream repos.
- Whether all 105 tags were published releases. I counted git tags.
