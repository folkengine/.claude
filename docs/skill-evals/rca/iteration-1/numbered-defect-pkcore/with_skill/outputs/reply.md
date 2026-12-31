I wrote `docs/defects/RCA_061_dealer_deals_in_a_broke_player.md`.

**Root cause:** keeping a player with no chips out of a hand is left to each hand driver, because `Table` picks blinds and deals by who has a seat, and no type, check or shared test makes a driver do it.

The cause is confirmed by run. At `1ac5ebc1^`, three of the fix's four tests fail; at `1ac5ebc1`, all 38 `casino::dealer` tests pass. The fault lived 299 days, from `a59522d1` to `1ac5ebc1`. The fix removes this fault only, not the cause.

**Live siblings** (checked at `ad5747ec`):
- `Table::act` deals in a broke player. With one on a blind it returns `InsufficientChips`, and in one of the four seat positions the small blind stays in the pot.
- `PokerSession::start_hand` does the same dealing unless the caller calls `eliminate_busted` first. That is its documented contract, and a failed start there loses no chips.
- `SimTable::run_hand` has no `abort_hand` on a mid-hand error (by reading, already in `TECHNICAL_DEBT.md`).

**Open prevention actions:**
- Make `Table` skip or refuse a seat with no chips when it posts and deals.
- Add one test that runs every driver with a broke seat in each chair.
- Unwind a failed post or deal in `Table::act`.
- Call `abort_hand` on error in `SimTable::run_hand`.

This is the second defect from a non-atomic hand start (after DEFECT_054), so `/twice` fits.

**Not known:** why the recorded item stayed open for 70 days, why the engine move in `ba1dd3fc` did not add the call, whether any user hit this, and whether all 105 tags were published releases.

If you want the defect doc to link to the RCA, this is the line to add (I have not added it):

```markdown
**Root cause analysis:** [RCA_061](RCA_061_dealer_deals_in_a_broke_player.md)
```

The defect doc also still says "Fixed in: `0.26.2` (not yet committed)"; the fix is `1ac5ebc1`.
