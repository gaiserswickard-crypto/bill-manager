from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database import SessionLocal
from models import User
from security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    auth: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    if auth is None:
        raise HTTPException(
            status_code=401,
            detail="请先登录",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = decode_access_token(auth.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="登录凭证无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )

    with SessionLocal() as session:
        user = session.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="当前用户已注销，请重新注册",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user
