from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select

from database import SessionLocal
from main import app
from models import User
from security import JWT_ALGORITHM, JWT_SECRET_KEY


def test_register_user():
    password = "MyPassword123"

    with TestClient(app) as client:
        response = client.post(
            "/auth/register",
            json={
                "account": "alice123",
                "password": password,
            },
        )

    assert response.status_code == 201, response.text
    token_data = response.json()
    assert set(token_data) == {"access_token", "token_type"}
    assert token_data["token_type"] == "bearer"

    with SessionLocal() as session:
        user = session.scalar(
            select(User).where(User.account == "alice123")
        )

    assert user is not None
    assert user.password_hash != password
    assert user.password_hash.startswith("$argon2")

    payload = jwt.decode(
        token_data["access_token"],
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
    )
    assert payload["sub"] == str(user.id)
    assert "exp" in payload


def test_register_duplicate_and_invalid_input():
    with TestClient(app) as client:
        first_response = client.post(
            "/auth/register",
            json={
                "account": "bob",
                "password": "MyPassword123",
            },
        )
        assert first_response.status_code == 201, first_response.text

        duplicate_response = client.post(
            "/auth/register",
            json={
                "account": "bob",
                "password": "OtherPass123",
            },
        )
        assert duplicate_response.status_code == 409

        invalid_accounts = [
            "ab",
            "a" * 40,
            "alice bob",
            "  alice  ",
            "alice_123",
            "中文用户",
            "-alice",
            "alice-",
            "alice--bob",
        ]
        for account in invalid_accounts:
            response = client.post(
                "/auth/register",
                json={
                    "account": account,
                    "password": "MyPassword123",
                },
            )
            assert response.status_code == 422, response.text

        invalid_passwords = [
            "1234567",
            "a" * 16,
            "Password!",
            "密码123456",
            "Pass word1",
        ]
        for password in invalid_passwords:
            response = client.post(
                "/auth/register",
                json={
                    "account": "charlie",
                    "password": password,
                },
            )
            assert response.status_code == 422, response.text


def test_login():
    with TestClient(app) as client:
        register_response = client.post(
            "/auth/register",
            json={
                "account": "loginuser",
                "password": "MyPassword123",
            },
        )
        assert register_response.status_code == 201

        login_response = client.post(
            "/auth/login",
            json={
                "account": "loginuser",
                "password": "MyPassword123",
            },
        )
        assert login_response.status_code == 200, login_response.text
        login_data = login_response.json()
        assert set(login_data) == {"access_token", "token_type"}
        assert login_data["token_type"] == "bearer"

        wrong_password_response = client.post(
            "/auth/login",
            json={
                "account": "loginuser",
                "password": "WrongPass123",
            },
        )
        assert wrong_password_response.status_code == 401

        unknown_account_response = client.post(
            "/auth/login",
            json={
                "account": "unknown",
                "password": "MyPassword123",
            },
        )
        assert unknown_account_response.status_code == 401
        assert (
            wrong_password_response.json()["detail"]
            == unknown_account_response.json()["detail"]
            == "账号或密码错误"
        )

        invalid_passwords = [
            "short",
            "a" * 16,
            "Password!",
            "密码123456",
            "Pass word1",
        ]
        for password in invalid_passwords:
            response = client.post(
                "/auth/login",
                json={
                    "account": "loginuser",
                    "password": password,
                },
            )
            assert response.status_code == 422, response.text


def test_get_current_user_me():
    with TestClient(app) as client:
        register_response = client.post(
            "/auth/register",
            json={
                "account": "meuser",
                "password": "MyPassword123",
            },
        )
        assert register_response.status_code == 201, register_response.text
        access_token = register_response.json()["access_token"]

        me_response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert me_response.status_code == 200, me_response.text
        me_data = me_response.json()
        assert set(me_data) == {"id", "account", "display_name"}
        assert isinstance(me_data["id"], int)
        assert me_data["account"] == "meuser"
        assert me_data["display_name"] is None

        no_header_response = client.get("/auth/me")
        assert no_header_response.status_code == 401
        assert no_header_response.json()["detail"] == "请先登录"

        invalid_token_response = client.get(
            "/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert invalid_token_response.status_code == 401
        assert invalid_token_response.json()["detail"] == "登录凭证无效或已过期"

        expired_token = jwt.encode(
            {
                "sub": "1",
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            JWT_SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )
        expired_response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert expired_response.status_code == 401
        assert expired_response.json()["detail"] == "登录凭证无效或已过期"

        wrong_key_token = jwt.encode(
            {
                "sub": "1",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            "wrong-secret-key-at-least-32-bytes-long",
            algorithm=JWT_ALGORITHM,
        )
        wrong_key_response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {wrong_key_token}"},
        )
        assert wrong_key_response.status_code == 401

        missing_user_token = jwt.encode(
            {
                "sub": "999999999",
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            },
            JWT_SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )
        missing_user_response = client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {missing_user_token}"},
        )
        assert missing_user_response.status_code == 401
        assert missing_user_response.json()["detail"] == "当前用户已注销，请重新注册"


def test_update_display_name():
    with TestClient(app) as client:
        unauth_response = client.patch(
            "/auth/me",
            json={"display_name": "小李"},
        )
        assert unauth_response.status_code == 401

        first_register = client.post(
            "/auth/register",
            json={
                "account": "nameuser1",
                "password": "MyPassword123",
            },
        )
        assert first_register.status_code == 201, first_register.text
        headers_1 = {
            "Authorization": f"Bearer {first_register.json()['access_token']}"
        }

        second_register = client.post(
            "/auth/register",
            json={
                "account": "nameuser2",
                "password": "MyPassword123",
            },
        )
        assert second_register.status_code == 201, second_register.text
        headers_2 = {
            "Authorization": f"Bearer {second_register.json()['access_token']}"
        }

        update_response = client.patch(
            "/auth/me",
            headers=headers_1,
            json={"display_name": "  小李  "},
        )
        assert update_response.status_code == 200, update_response.text
        assert update_response.json()["display_name"] == "小李"

        me_response = client.get("/auth/me", headers=headers_1)
        assert me_response.status_code == 200
        assert me_response.json()["display_name"] == "小李"

        duplicate_name_response = client.patch(
            "/auth/me",
            headers=headers_2,
            json={"display_name": "小李"},
        )
        assert duplicate_name_response.status_code == 200
        assert duplicate_name_response.json()["display_name"] == "小李"

        for invalid_name in ["", "   ", "a" * 51]:
            invalid_response = client.patch(
                "/auth/me",
                headers=headers_1,
                json={"display_name": invalid_name},
            )
            assert invalid_response.status_code == 422, invalid_response.text
