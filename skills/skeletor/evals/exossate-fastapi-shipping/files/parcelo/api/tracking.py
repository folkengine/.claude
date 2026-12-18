from fastapi import APIRouter, HTTPException

from parcelo.schemas import TrackingOut
from parcelo.services import tracking as service

router = APIRouter(tags=["tracking"])


@router.get("/track/{code}", response_model=TrackingOut)
def track(code: str):
    found = service.history(code.strip().upper())
    if found is None:
        raise HTTPException(404, "unknown tracking code")
    return found
