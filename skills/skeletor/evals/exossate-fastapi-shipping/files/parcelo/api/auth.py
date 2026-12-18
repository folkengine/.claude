from fastapi import APIRouter, HTTPException

from parcelo.schemas import LoginIn, TokenOut
from parcelo.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn):
    token = auth_service.login(body.email, body.password)
    if token is None:
        raise HTTPException(401, "wrong email or password")
    return token
