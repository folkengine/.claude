from parcelo.repositories import shipments as repo
from parcelo.schemas import TrackingEvent, TrackingOut


def history(code: str) -> TrackingOut | None:
    found = repo.by_code(code)
    if found is None:
        return None
    shipment, scans = found
    return TrackingOut(
        tracking_code=code,
        status=shipment.status,
        events=[TrackingEvent(at=s.at, place=s.place, note=s.note) for s in scans],
    )
