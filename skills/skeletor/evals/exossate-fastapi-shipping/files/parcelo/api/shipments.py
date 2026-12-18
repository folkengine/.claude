from fastapi import APIRouter, Depends, HTTPException, Query, Response

from parcelo.api.deps import current_user
from parcelo.repositories.db import User
from parcelo.schemas import ShipmentIn, ShipmentOut, ShipmentPage
from parcelo.services import shipments as service

router = APIRouter(prefix="/shipments", tags=["shipments"])


@router.get("", response_model=ShipmentPage)
def list_shipments(
    status: str | None = None,
    cursor: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
):
    return service.list_for(user.id, status=status, cursor=cursor, limit=limit)


@router.post("", response_model=ShipmentOut, status_code=201)
def book_shipment(body: ShipmentIn, user: User = Depends(current_user)):
    try:
        return service.book(user.id, body)
    except service.CarrierRefused as e:
        raise HTTPException(422, str(e))
    except service.PaymentFailed as e:
        raise HTTPException(402, str(e))


@router.get("/{shipment_id}", response_model=ShipmentOut)
def get_shipment(shipment_id: int, user: User = Depends(current_user)):
    found = service.get(user.id, shipment_id)
    if found is None:
        raise HTTPException(404, "no such shipment")
    return found


@router.delete("/{shipment_id}", status_code=204)
def delete_shipment(shipment_id: int, user: User = Depends(current_user)):
    if not service.delete(user.id, shipment_id):
        raise HTTPException(404, "no such shipment")


@router.get("/{shipment_id}/label")
def label(shipment_id: int, user: User = Depends(current_user)):
    pdf = service.label_pdf(user.id, shipment_id)
    if pdf is None:
        raise HTTPException(404, "no such shipment")
    return Response(pdf, media_type="application/pdf")
