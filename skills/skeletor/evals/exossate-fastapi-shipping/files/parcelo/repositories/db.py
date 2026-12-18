from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache

from sqlalchemy import JSON, ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from parcelo.config import get_settings


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    is_admin: Mapped[bool] = mapped_column(default=False)
    disabled: Mapped[bool] = mapped_column(default=False)
    stripe_customer: Mapped[str | None]


class Shipment(Base):
    __tablename__ = "shipments"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    tracking_code: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(default="booked")
    recipient: Mapped[dict] = mapped_column(JSON)
    weight_grams: Mapped[int]
    price_pence: Mapped[int]
    charge_id: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))


class Scan(Base):
    __tablename__ = "scans"
    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id"), index=True)
    at: Mapped[datetime]
    place: Mapped[str]
    note: Mapped[str]


@lru_cache
def _sessions():
    engine = create_engine(get_settings().database_url, pool_pre_ping=True, pool_size=10)
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def session_scope():
    s = _sessions()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
