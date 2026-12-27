"""Benchmark for the reconcile inner loop. Results are recorded in docs/PERF.md."""

import random
import time

from ledgerd import bits
from ledgerd.models import Posting, Side


def main() -> None:
    rng = random.Random(7)
    n = 2_000_000
    flags = [rng.getrandbits(48) for _ in range(n)]
    cents = [rng.randint(-10_000, 10_000) for _ in range(n)]

    start = time.perf_counter()
    total = sum(bits.flag_weight(f) for f in flags)
    print("flag_weight", round(time.perf_counter() - start, 2), total)

    start = time.perf_counter()
    flips = len(bits.runs(cents))
    print("runs", round(time.perf_counter() - start, 2), flips)

    start = time.perf_counter()
    postings = [Posting("4000", Side.DEBIT, c, f) for c, f in zip(cents, flags)]
    print("postings", round(time.perf_counter() - start, 2), len(postings))


if __name__ == "__main__":
    main()
