from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from parcelo.repositories.db import Scan, Shipment, session_scope


def page(user_id: int, status: str | None, after_id: int, limit: int) -> tuple[list[Shipment], int]:
    with session_scope() as s:
        q = select(Shipment).where(Shipment.user_id == user_id, Shipment.id > after_id)
        if status:
            q = q.where(Shipment.status == status)
        rows = list(s.scalars(q.order_by(Shipment.id).limit(limit + 1)))
        total = s.scalar(select(func.count()).select_from(Shipment).where(Shipment.user_id == user_id))
        return rows, total or 0


def one(user_id: int, shipment_id: int) -> Shipment | None:
    with session_scope() as s:
        return s.scalar(select(Shipment).where(Shipment.id == shipment_id, Shipment.user_id == user_id))


def by_code(code: str) -> tuple[Shipment, list[Scan]] | None:
    with session_scope() as s:
        found = s.scalar(select(Shipment).where(Shipment.tracking_code == code))
        if found is None:
            return None
        return found, list(s.scalars(select(Scan).where(Scan.shipment_id == found.id).order_by(Scan.at)))


def add(shipment: Shipment) -> Shipment:
    with session_scope() as s:
        s.add(shipment)
        s.flush()
        return shipment


def remove(user_id: int, shipment_id: int) -> bool:
    with session_scope() as s:
        found = s.scalar(select(Shipment).where(Shipment.id == shipment_id, Shipment.user_id == user_id))
        if found is None or found.status != "booked":
            return False
        s.delete(found)
        return True


def add_scan(code: str, at: datetime, place: str, note: str, status: str) -> None:
    with session_scope() as s:
        found = s.scalar(select(Shipment).where(Shipment.tracking_code == code))
        if found is None:
            return
        s.add(Scan(shipment_id=found.id, at=at, place=place, note=note))
        found.status = status


def totals_since(days: int) -> tuple[int, int]:
    since = datetime.now(UTC) - timedelta(days=days)
    with session_scope() as s:
        row = s.execute(select(func.count(), func.coalesce(func.sum(Shipment.price_pence), 0)).where(Shipment.created_at >= since)).one()
        return int(row[0]), int(row[1])


def stale(days: int) -> list[Shipment]:
    cutoff = datetime.now(UTC) - timedelta(days=days)
    with session_scope() as s:
        return list(s.scalars(select(Shipment).where(Shipment.status == "in_transit", Shipment.created_at < cutoff)))
