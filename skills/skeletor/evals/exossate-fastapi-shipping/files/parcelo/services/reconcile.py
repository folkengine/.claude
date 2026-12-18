import logging
from datetime import UTC, datetime

from parcelo.repositories import shipments as repo

log = logging.getLogger(__name__)
LOST_AFTER_DAYS = 21


def reconcile_lost_parcels() -> int:
    """Nightly: anything in transit for three weeks is called lost."""
    lost = repo.stale(LOST_AFTER_DAYS)
    for s in lost:
        repo.add_scan(s.tracking_code, datetime.now(UTC), "system", "presumed lost", "lost")
    log.info("reconciled %d lost parcels", len(lost))
    return len(lost)
