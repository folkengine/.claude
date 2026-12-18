import base64
import io
import secrets

import httpx
import stripe
from reportlab.lib.pagesizes import A6
from reportlab.pdfgen import canvas

from parcelo.config import get_settings
from parcelo.repositories import shipments as repo
from parcelo.repositories.db import Shipment
from parcelo.schemas import ShipmentIn, ShipmentOut, ShipmentPage

BANDS = [(100, 285), (500, 340), (1_000, 415), (2_000, 560), (10_000, 1_190), (30_000, 2_450)]
SURCHARGE = {"standard": 1.0, "express": 1.6, "sameday": 2.4}
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class CarrierRefused(Exception):
    pass


class PaymentFailed(Exception):
    pass


def price(weight_grams: int, service: str, country: str) -> int:
    base = next(p for limit, p in BANDS if weight_grams <= limit)
    abroad = 1.0 if country == "GB" else 2.1
    return round(base * SURCHARGE.get(service, 1.0) * abroad)


def _view(s: Shipment) -> ShipmentOut:
    return ShipmentOut.model_validate(s, from_attributes=True)


def list_for(user_id: int, status: str | None, cursor: str | None, limit: int) -> ShipmentPage:
    after = int(base64.urlsafe_b64decode(cursor)) if cursor else 0
    rows, total = repo.page(user_id, status, after, limit)
    more = len(rows) > limit
    rows = rows[:limit]
    nxt = base64.urlsafe_b64encode(str(rows[-1].id).encode()).decode() if more else None
    return ShipmentPage(items=[_view(r) for r in rows], total=total, next_cursor=nxt)


def get(user_id: int, shipment_id: int) -> ShipmentOut | None:
    found = repo.one(user_id, shipment_id)
    return _view(found) if found else None


def book(user_id: int, body: ShipmentIn) -> ShipmentOut:
    settings = get_settings()
    pence = price(body.weight_grams, body.service, body.recipient.country)
    code = "PX" + "".join(secrets.choice(ALPHABET) for _ in range(10))
    for attempt in range(3):
        r = httpx.post(
            f"{settings.carrier_base_url}/consignments",
            headers={"Authorization": f"Bearer {settings.carrier_token}"},
            json={"ref": code, "to": body.recipient.model_dump(), "grams": body.weight_grams},
            timeout=5 * (attempt + 1),
        )
        if r.status_code < 500:
            break
    if r.status_code >= 400:
        raise CarrierRefused(r.json().get("reason", "carrier refused the parcel"))
    try:
        charge = stripe.PaymentIntent.create(api_key=settings.stripe_api_key, amount=pence, currency="gbp", confirm=True)
    except stripe.CardError as e:
        raise PaymentFailed(e.user_message)
    row = Shipment(user_id=user_id, tracking_code=code, recipient=body.recipient.model_dump(), weight_grams=body.weight_grams, price_pence=pence, charge_id=charge.id)
    return _view(repo.add(row))


def delete(user_id: int, shipment_id: int) -> bool:
    return repo.remove(user_id, shipment_id)


def label_pdf(user_id: int, shipment_id: int) -> bytes | None:
    found = repo.one(user_id, shipment_id)
    if found is None:
        return None
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A6)
    y = 380
    for line in (found.tracking_code, *found.recipient.values()):
        c.drawString(24, y, str(line))
        y -= 18
    c.save()
    return buf.getvalue()
