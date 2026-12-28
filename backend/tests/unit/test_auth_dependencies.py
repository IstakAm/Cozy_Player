
from datetime import datetime, timedelta, timezone
from inspect import signature
from uuid import uuid4

import jwt
import pytest

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import settings
from app.core.security import create_access_token
from app.modules.auth.dependencies import get_current_user
from app.schemas.auth import AuthenticatedUser


def make_credentials(token: str):
    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=token,
    )


@pytest.mark.asyncio
async def test_valid_token_authenticates_user():
    user_id = uuid4()
    token = create_access_token(str(user_id))

    user = await get_current_user(
        make_credentials(token)
    )

    assert isinstance(user, AuthenticatedUser)
    assert user.id == user_id


@pytest.mark.asyncio
async def test_invalid_token_is_rejected():
    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            make_credentials("invalid.token.value")
        )

    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_expired_token_is_rejected():
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(uuid4()),
        "iat": now - timedelta(minutes=20),
        "exp": now - timedelta(minutes=5),
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm="HS256",
    )

    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            make_credentials(token)
        )

    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_invalid_user_id_is_rejected():
    token = create_access_token("not-a-uuid")

    with pytest.raises(HTTPException) as exc:
        await get_current_user(
            make_credentials(token)
        )

    assert exc.value.status_code == 401


def test_authentication_has_no_database_dependency():
    parameters = signature(
        get_current_user
    ).parameters

    assert list(parameters) == ["credentials"]

    assert "db" not in parameters
