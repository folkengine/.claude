import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from parcelo.config import get_settings
from parcelo.repositories.db import User, session_scope

bearer = HTTPBearer()


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> User:
    try:
        claims = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "bad token")
    with session_scope() as s:
        user = s.get(User, int(claims["sub"]))
        if user is None or user.disabled:
            raise HTTPException(401, "unknown user")
        s.expunge(user)
        return user


def admin_user(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, "admins only")
    return user
