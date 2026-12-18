"""Version 1 quote endpoint. Shops moved to POST /shipments in 2.0."""
from fastapi import APIRouter

router = APIRouter(prefix="/quotes", tags=["legacy"])


@router.post("")
def quote(weight_grams: int, country: str):
    base = 350 if country == "GB" else 1250
    return {"price_pence": base + weight_grams // 10}
