import hashlib
import hmac

import stripe
from fastapi import APIRouter, Header, HTTPException, Request

from parcelo.config import get_settings
from parcelo.worker.queue import enqueue

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/stripe")
async def stripe_hook(request: Request, stripe_signature: str = Header()):
    payload = await request.body()
    try:
        event = stripe.Webhook.construct_event(payload, stripe_signature, get_settings().stripe_webhook_secret)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "bad signature")
    if event["type"] == "charge.refunded":
        enqueue("refund.recorded", {"charge": event["data"]["object"]["id"]})
    return {"received": True}


@router.post("/carrier", status_code=202)
async def carrier_hook(request: Request, x_signature: str = Header()):
    payload = await request.body()
    expected = hmac.new(get_settings().carrier_token.encode(), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, x_signature):
        raise HTTPException(400, "bad signature")
    enqueue("parcel.scanned", await request.json())
    return {"queued": True}
