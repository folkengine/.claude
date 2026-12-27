"""Ledger data types."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Union


class Side(str, Enum):
    DEBIT = "debit"
    CREDIT = "credit"


@dataclass
class Posting:
    """One line of a journal entry. Reconcile builds millions of these per run."""

    account: str
    side: Side
    cents: int
    flags: int = 0
    memo: Optional[str] = None


@dataclass
class Account:
    """An account. Importers attach feed-specific attributes at run time."""

    code: str
    name: str
    tags: List[str] = field(default_factory=list)

    def annotate(self, **extra: Union[str, int]) -> None:
        # Feeds add fields we do not know in advance (iban, branch, ...).
        for key, value in extra.items():
            setattr(self, key, value)

    def extras(self) -> Dict[str, object]:
        known = {"code", "name", "tags"}
        return {k: v for k, v in self.__dict__.items() if k not in known}


def strip_prefix(code: str, prefix: str) -> str:
    if code.startswith(prefix):
        return code[len(prefix):]
    return code


def merge_meta(base: Dict[str, str], override: Dict[str, str]) -> Dict[str, str]:
    return {**base, **override}
