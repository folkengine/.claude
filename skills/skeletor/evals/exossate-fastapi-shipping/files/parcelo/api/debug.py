from fastapi import APIRouter

from parcelo.config import get_settings

router = APIRouter(prefix="/_debug", tags=["debug"])


@router.get("/settings")
def dump_settings():
    return {k: ("***" if "secret" in k or "token" in k else v) for k, v in get_settings().model_dump().items()}
