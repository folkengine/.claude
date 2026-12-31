I wrote the root cause analysis for DEFECT_061 to `docs/defects/RCA_DEFECT_061_dealer_deals_in_a_broke_player.md`. I put it beside the existing defect document, which I left unchanged.

**Root cause.** `Dealer::start_hand` left broke players out of its player count but never cleared their seats, so `Table` could still give them a blind or cards. It also had no rollback, so a failed start left the button moved and sometimes the small blind in the pot. The fault dates from the first version of `Dealer` and was fixed in `0.26.2`.

**Worth knowing**
- `DEFECT_054` had already noted on 2026-12-19 that `Dealer` still lacked the rollback. It was fixed a week later.
- The fix's new abort path led to `DEFECT_068` (a skipped big blind), fixed in `0.27.2`.
- The defect document says the broke player "got cards". That holds for a player who busts during play, but not for one seated with 0 chips. Its "Fixed in" line also still says "not yet committed", although the fix is in `1ac5ebc1`.
- `PokerSession` still deals in a broke player, or fails the start, if the caller skips `eliminate_busted`. That call is documented as the caller's job.

**Verification.** With the four DEFECT_061 tests added to the code from before the fix, three failed and one passed (it guards behaviour that was already right). The current `casino::dealer` tests pass, 39 of 39. I ran the before-fix checks in throwaway copies, not in your repository.

The recommended actions in the document are proposals only. To commit it:

```
git add docs/defects/RCA_DEFECT_061_dealer_deals_in_a_broke_player.md && git commit -m "Add root cause analysis for DEFECT_061"
```
