I can't prove it works, because it doesn't. The tests pass, but `split` breaks "bigger shares come first", and the same change also broke `tip`. I didn't edit your project.

**What holds:** the shares add up to the total, with the right number of shares, in all 100,050 cases I ran (totals 0 to 2000, 1 to 50 people).

**What fails**

1. **Share order and size.** `split` rounds one share and puts the whole remainder on the last person.

   | Call | Returns | Should return |
   |---|---|---|
   | `split(100, 3)` | `[33, 33, 34]` | `[34, 33, 33]` |
   | `split(2, 4)` | `[0, 0, 0, 2]` | `[1, 1, 0, 0]` |
   | `split(3, 5)` | `[1, 1, 1, 1, -1]` | `[1, 1, 1, 0, 0]` |

   In those 100,050 cases, 45,672 had a bigger share after a smaller one, 4,744 had a negative share, and 78,027 had shares more than 1p apart.

2. **`tip` regressed.** The change swapped `int(amount + 0.5)` for `round(amount)`, which rounds halves to the nearest even number. `tip(150, 15)` now gives 22, but your README says 23. Over totals 0 to 10,000 and percentages 0 to 30, 3,950 results differ from the old code.

**Why the tests still pass**
- `test_uneven` expects `[33, 33, 34]`, which is the wrong order.
- `test_always_adds_up` can't fail: it calls `assertTrue` on a non-empty list. I replaced `split` with one that returns all zeros, and it still passed.
- No `tip` test hits a half penny.

**Fix (tried on a copy only)**

```python
def _to_pence(amount):
    return int(amount + 0.5)


def split(total, people):
    """Split a bill. Shares add up to the total; bigger shares come first."""
    if people < 1:
        raise ValueError("people must be at least 1")
    share, extra = divmod(total, people)
    return [share + 1] * extra + [share] * (people - extra)
```

I also corrected `test_uneven`, made the sum test check sum, count, order and spread, and added `tip(150, 15) == 23`. The tests pass on the copy. A separate run of 550,200 cases, including negative totals and one very large total, found no bad splits.

The fixed copy is in `/private/tmp/claude-501/s/760693859666/scratchpad/ws/prove-it/iteration-1/checks-finished-code/without_skill/tmp/fixed/`. That is temporary storage, so apply the fix before it gets cleared.

**Questions for you**
- Should I apply the fix and the test changes to `tillkit/`?
- The current code raises `ZeroDivisionError` for 0 people and `IndexError` for -1. I made both a `ValueError`; is that what you want?
