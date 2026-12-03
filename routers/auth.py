from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database import SessionLocal
from dependencies import get_current_user
from models import User
from schemas import (
    CurrentUserResponse,
    DisplayNameUpdateInput,
    TokenResponse,
    UserLoginInput,
    UserRegisterInput,
)
from security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth")


def parse_account(account: str) -> str:
    if not 3 <= len(account) <= 39:
        raise HTTPException(
            status_code=422,
            detail="account 长度应为 3～39 个英文字母和数字",
        )

    if not account.isascii() or not account.isalnum():
        raise HTTPException(
            status_code=422,
            detail="account 只能包含英文字母和数字",
        )

    return account


@router.post(
    "/register",
    status_code=201,
    response_model=TokenResponse,
)
def register_user(user_data: UserRegisterInput):
    new_user = User(
        account=parse_account(user_data.account),
        password_hash=hash_password(user_data.password),
    )

    with SessionLocal() as session:
        try:
            session.add(new_user)
            session.commit()
            session.refresh(new_user)
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="账号已存在",
            )
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="用户注册失败，请稍后重试",
            )

    return TokenResponse(
        access_token=create_access_token(new_user.id)
    )


@router.post("/login", response_model=TokenResponse)
def login(user_data: UserLoginInput):
    with SessionLocal() as session:
        user = session.scalar(
            select(User).where(User.account == user_data.account)
        )

    if user is None or not verify_password(
        user_data.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="账号或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=create_access_token(user.id)
    )


@router.get("/me", response_model=CurrentUserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=CurrentUserResponse)
def update_me(
    profile_data: DisplayNameUpdateInput,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        try:
            user = session.get(User, current_user.id)
            if user is None:
                raise HTTPException(
                    status_code=401,
                    detail="当前用户已注销，请重新注册",
                    headers={"WWW-Authenticate": "Bearer"},
                )

            user.display_name = profile_data.display_name
            session.commit()
            session.refresh(user)
        except SQLAlchemyError:
            session.rollback()
            raise HTTPException(
                status_code=500,
                detail="显示名更新失败，请稍后重试",
            )

    return user
