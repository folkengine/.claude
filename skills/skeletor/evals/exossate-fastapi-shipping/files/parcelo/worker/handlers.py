import logging
from datetime import datetime

from parcelo.repositories import shipments as repo

log = logging.getLogger(__name__)
STATUS = {"DEL": "delivered", "LST": "lost"}


def parcel_scanned(data: dict) -> None:
    status = STATUS.get(data.get("code", ""), "in_transit")
    repo.add_scan(data["ref"], datetime.fromisoformat(data["at"]), data.get("depot", "unknown"), data.get("text", ""), status)


def refund_recorded(data: dict) -> None:
    log.info("refund recorded for charge %s", data["charge"])


HANDLERS = {"parcel.scanned": parcel_scanned, "refund.recorded": refund_recorded}
