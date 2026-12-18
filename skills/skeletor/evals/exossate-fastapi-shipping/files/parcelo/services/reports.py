from parcelo.repositories import shipments as repo
from parcelo.schemas import ReportOut


def summarise(period: str, days: int) -> ReportOut:
    count, revenue = repo.totals_since(days)
    return ReportOut(period=period, shipments=count, revenue_pence=revenue)
