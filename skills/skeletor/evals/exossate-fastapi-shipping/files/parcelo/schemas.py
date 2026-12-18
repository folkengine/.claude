from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, EmailStr, Field


class ShipmentStatus(StrEnum):
    BOOKED = "booked"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    LOST = "lost"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class Address(BaseModel):
    name: str
    line1: str
    city: str
    postcode: str
    country: str = Field(min_length=2, max_length=2)


class ShipmentIn(BaseModel):
    recipient: Address
    weight_grams: int = Field(gt=0, le=30_000)
    service: str = "standard"


class ShipmentOut(BaseModel):
    id: int
    tracking_code: str
    status: ShipmentStatus
    recipient: Address
    weight_grams: int
    price_pence: int
    created_at: datetime


class ShipmentPage(BaseModel):
    items: list[ShipmentOut]
    total: int
    next_cursor: str | None = None


class TrackingEvent(BaseModel):
    at: datetime
    place: str
    note: str


class TrackingOut(BaseModel):
    tracking_code: str
    status: ShipmentStatus
    events: list[TrackingEvent]


class ReportOut(BaseModel):
    period: str
    shipments: int
    revenue_pence: int
