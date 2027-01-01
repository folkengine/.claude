**Verdict: NOT PROVEN.** The shares do add up, but bigger shares often do not come first, and the change also broke `tip`. The 4 tests pass anyway.

| Claim | Evidence | Result |
|---|---|---|
| Shares add up to the total | Totals 0-2000 split 1-20 ways (40,020 cases), no wrong sums | Holds |
| Bigger shares come first | `split(100, 3)` gives `[33, 33, 34]`, should be `[34, 33, 33]`. Out of order in 16,422 of 40,020 cases | **Fails** |
| Shares differ by at most 1p, none negative (my reading of a fair split) | `split(100, 8)` gives seven 12s and a 16; `split(3, 5)` gives `[1, 1, 1, 1, -1]` | **Fails** |
| `tip` is unchanged | `tip(150, 15)` gave 23 before the change and gives 22 now. The README says 23 | **Fails (regression)** |
| The new tests can catch a break | See below | **Fails** |

**Causes**
- `split` rounds one share and puts the whole difference on the last person.
- `_to_pence` was changed from `int(amount + 0.5)` to `round(amount)`, which rounds halves to the nearest even number. Your request did not ask for a change to `tip`.

**Checker found:** an independent agent, given only your request, the contract and the project, found the same ordering, spread, negative-share and `tip` failures. I reproduced them.

**Hollow or wrong tests**
- `test_always_adds_up` cannot fail. It asserts a non-empty list (`assertTrue([... == total])`), and it passed with `split` returning `[]`.
- `test_uneven` expects `[33, 33, 34]`, the opposite of what you asked for.
- No test covers half-penny tips. Truncating instead of rounding still passes.

**Suggested fix (not applied to your project)**

In `tillkit.py`, restore the old rounding in `_to_pence`:

```python
return int(amount + 0.5)
```

and make the body of `split`:

```python
share, extra = divmod(total, people)
return [share + 1] * extra + [share] * (people - extra)
```

In the tests, expect `[34, 33, 33]` and use `self.assertEqual(sum(tillkit.split(total, people)), total)`. It is also worth adding `tip(150, 15) == 23`.

I tried this in a copy (/private/tmp/claude-501/s/760693859666/scratchpad/ws/prove-it/iteration-1/checks-finished-code/with_skill/tmp/fix/): the 4 tests pass, all 40,020 cases match the expected shares, and `tip(150, 15)` is 23. The checker did not review this fixed copy.

**Questions for you**
- Should I apply the fix?
- What should `people <= 0` do? Now, 0 raises `ZeroDivisionError` and -1 raises `IndexError`. With the fix, -1 would silently return `[]`, so I would add a `ValueError` for both.

**Not checked:** callers outside this folder (any that rely on `tip` or on the current share order), non-integer totals, and very large group sizes. Negative totals were only spot-checked: `split(-100, 3)` adds up, but whether refunds should work that way is your call.
