"""Time handling for report cut-offs."""

from datetime import datetime

import pytz
from dateutil.parser import isoparse


def now_utc() -> datetime:
    return datetime.utcnow()


def cutoff(zone: str, stamp: str) -> datetime:
    """Parse an ISO 8601 stamp from a feed and move it to the report time zone."""
    parsed = isoparse(stamp)
    if parsed.tzinfo is None:
        parsed = pytz.utc.localize(parsed)
    return parsed.astimezone(pytz.timezone(zone))
