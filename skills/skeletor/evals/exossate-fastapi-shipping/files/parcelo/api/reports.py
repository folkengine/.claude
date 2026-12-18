from fastapi import APIRouter, Depends

from parcelo.api.deps import admin_user
from parcelo.schemas import ReportOut
from parcelo.services import reports as service

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(admin_user)])

PERIODS = {"daily": 1, "weekly": 7, "monthly": 30}


def _make(period: str, days: int):
    def handler() -> ReportOut:
        return service.summarise(period, days)

    handler.__name__ = f"{period}_report"
    return handler


for _period, _days in PERIODS.items():
    router.add_api_route(f"/{_period}", _make(_period, _days), response_model=ReportOut)
