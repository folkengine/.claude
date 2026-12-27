"""Bit-flag helpers for the reconcile inner loop. This is the hot path (docs/PERF.md)."""

import operator
from functools import lru_cache, reduce
from typing import Iterable, List, Sequence, Tuple


def flag_weight(flags: int) -> int:
    """How many flags are set on a posting."""
    return bin(flags).count("1")


def runs(cents: Sequence[int]) -> List[Tuple[int, int]]:
    """Adjacent pairs whose sign flips: where a run of debits meets credits."""
    return [(a, b) for a, b in zip(cents, cents[1:]) if (a < 0) != (b < 0)]


def scale(factors: Iterable[int]) -> int:
    """Product of the currency scale factors."""
    return reduce(operator.mul, factors, 1)


@lru_cache(maxsize=None)
def bucket(cents: int) -> int:
    """Size bucket of an amount, cached because amounts repeat."""
    return len(str(abs(cents)))


def chunked(postings: Sequence[object], size: int) -> Iterable[Sequence[object]]:
    for i in range(0, len(postings), size):
        yield postings[i:i + size]


def pair_up(debits: Sequence[int], credits: Sequence[int]) -> List[Tuple[int, int]]:
    # The feeds send one trailing checksum row on the credit side only.
    # zip stops at the shorter list on purpose: the extra row must be dropped.
    return list(zip(debits, credits))
