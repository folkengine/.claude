# Root Cause Analysis: DEFECT_061, `Dealer` deals in a player with no chips

**Defect:** [`DEFECT_061`](DEFECT_061_dealer_deals_in_a_broke_player.md)  
**Date of analysis:** 2026-12-30  
**Severity:** Medium  
**Introduced in:** `a59522d1` (2026-03-02), the first version of `Dealer`  
**Fixed in:** `1ac5ebc1` (2026-12-26), released as `0.26.2`  
**Follow-on:** [`DEFECT_068`](DEFECT_068_aborted_hand_skips_a_big_blind.md), fixed in `0.27.2`

---

## Summary

`Dealer::start_hand` did not remove players who had no chips. `Table` places
blinds and deals by seat and seat state, so a broke player who kept a seat
could be given a blind or cards. If the broke player owed a blind, the start
failed after the button had moved, and a small blind already posted stayed on
the table.

There were two faults. Either one alone would have been a smaller problem:

1. **The broke seat was not cleared.** This caused the failed or wrong hand.
2. **A failed start was not undone.** This turned the failure into stranded
   chips and a moved button.

---

## Impact

Measured on the parent of the fix (`1ac5ebc1^`), four seats, blinds 50/100.

**A player loses the last chips in one hand, then the next hand starts:**

| Broke player's place in the next hand | `start_hand` | Chips left in the pot | Broke player dealt |
|---|---|---|---|
| Small blind | `InsufficientChips` | 0 | no |
| Big blind | `InsufficientChips` | 50 (the small blind) | no |
| Either other seat | `Ok` | 150 | **yes** |

**A player is seated with 0 chips before the first hand:** the two blind seats
fail in the same way. In the other two seats the hand starts and the player is
**not** dealt cards.

In both cases the button had moved when the start failed.

The `DEFECT_061` document says the broke player "got cards". That is true for a
player who busts during play, and not for one seated with no chips.

No production incident is recorded. The defect was found by code review.

---

## Root cause

### Fault 1: the rule "a broke player has no seat" was not enforced by `Dealer`

`Table` does not look at chips to decide who is in a hand. `button_up` and
`act_forced_bets` work from who holds a seat, and `deal_cards_to_seats` deals
to every seat whose state says it is in the hand. So the caller has to clear
broke seats between hands.

`Dealer` instead filtered broke players out of a local list, `occupied`, and
used that list to count players:

```rust
if seat.is_empty() || !seat.is_in_hand() || seat.player.is_tapped_out() {
    return None;
}
// ...
if occupied.len() < 2 {
    return Err(DealerError::NotEnoughPlayers);
}
```

`Table` never saw the list. The seat stayed as it was, and at the end of each
hand `Seats::reset_state` set every occupied seat, broke or not, back to
`YetToAct`. That is why a player who busted was dealt cards, while a player
seated with nothing (whose state was never set) was not.

### Fault 2: `start_hand` had no way back

```rust
self.table.act_shuffle_deck();
self.table.act_new_hand();
self.table.button_up();
self.table.act_forced_bets().map_err(DealerError::from)?;
self.table.deal_cards_to_seats().map_err(DealerError::from)?;
```

Four things changed before the last call that could fail. Each `?` returned
with those changes in place and `hand_in_progress` still `false`.

---

## Why it was not caught, and why it lasted

| Date | Event |
|------|-------|
| 2026-03-02 | `a59522d1` adds `Dealer`. `occupied` holds every non-empty seat, broke or not, and there is no rollback. |
| 2026-03-12 | `50269353` leaves tapped-out players out of `occupied`. This fixes the player count and not the seat. |
| 2026-03-13 | `b6c9a599` adds `set_funded_players_to_yet_to_act`, which skips broke players but does not change their seats. |
| 2026-04 | `Table::eliminate_busted` is added. `SimTable` clears broke seats and `PokerSession` offers the call. `Dealer` does not use it. |
| 2026-10-19 | The automated review records the defect in [`TECHNICAL_DEBT.md`](../TECHNICAL_DEBT.md) (`f39f5d77`). |
| 2026-12-19 | [`DEFECT_054`](DEFECT_054_failed_hand_start_keeps_the_blinds.md) makes `PokerSession` undo a failed start. It notes that `Dealer::start_hand` still has the same fault. |
| 2026-12-26 | Both faults are fixed in `1ac5ebc1`. |

Contributing causes:

- **The rule had no single owner.** Each of the three hand runners (`Dealer`,
  `PokerSession`, `SimTable`) was responsible for clearing broke seats in its
  own way, or for telling its caller to. `eliminate_busted` arrived after
  `Dealer`, and `Dealer` was not revisited.
- **The earlier change looked like a fix.** Filtering `occupied` made the
  player count correct, so the code appears to handle broke players.
- **No test started a hand with a broke player at the table.**
  `set_funded_players_to_yet_to_act_sets_only_eligible_players` seated a player
  with 0 chips, but tested only that helper.
- **Fixes were made one hand runner at a time.** `DEFECT_054` fixed the same
  missing rollback in `PokerSession` a week earlier and left `Dealer` open.

---

## The fix

`start_hand` in `src/casino/dealer.rs` now:

1. Counts funded players, and returns `NotEnoughPlayers` before it changes any
   chair.
2. Calls `Table::eliminate_busted`.
3. Saves the button.
4. If the blinds or the deal fail, calls `Table::abort_hand` and puts the
   button back.

A visible change in behaviour: a broke player loses the seat when the next hand
starts, and must be seated again to rebuy.

### Follow-on: `DEFECT_068`

The new abort path left the failed hand's big blind in the event log.
`button_up` read it and moved on, so the player who was refunded did not post
that big blind. `0.27.2` fixed this in `Table::next_big_blind`. The tests for
`DEFECT_061` checked chips and button after a failed start, but did not play
the hand after it.

---

## Verification

Run on 2026-12-30:

- On the parent of the fix, with the four `DEFECT_061` tests added, three
  failed: `start_hand_leaves_out_a_player_with_no_chips`,
  `a_player_who_busts_is_left_out_of_the_next_hand` and
  `a_failed_start_hand_returns_the_chips_and_the_button`. The fourth,
  `start_hand_without_enough_players_keeps_the_broke_player_seated`, passed. It
  guards behaviour that was already right.
- On `ad5747ec`, `cargo test --lib casino::dealer` passed, 39 of 39.

---

## What is still open

- **`PokerSession` relies on its caller.** On `ad5747ec`, `start_hand` without a
  prior `eliminate_busted`, with one player on 0 chips out of four, either dealt
  that player in (not in a blind seat) or returned `InsufficientChips` with no
  chips committed (in a blind seat). Its documentation says to make the call.
- **`SimTable::run_hand` has no abort on error.** This is an open item in
  [`TECHNICAL_DEBT.md`](../TECHNICAL_DEBT.md), found by review and not tested
  here.
- **A player whose ante takes the last chip, in a blind seat, stops
  `act_forced_bets` halfway.** Also open in `TECHNICAL_DEBT.md` and not tested
  here. `Dealer` now undoes such a start, but that does not let the hand begin.

---

## Recommended actions

These are proposals. None has been done.

| Action | Addresses |
|--------|-----------|
| Give one test table (broke player in each role, both freshly seated and just busted) to all three hand runners | Fault 1, fixes made one runner at a time |
| Decide whether `PokerSession::start_hand` should clear broke seats itself or refuse the start | The rule has no single owner |
| Add the abort on error to `SimTable::run_hand` | Fault 2 |
| For any new failure path, test the hand after the failure as well as the state after it | `DEFECT_068` |
| When a defect document says "the same shape is still open", give that shape its own defect number | Deferral from `DEFECT_054` |
