from unittest.mock import AsyncMock

import pytest

from app.db.models import User
from app.modules.auth import service as auth_module
from app.modules.auth.service import AuthService


def make_auth_service():
    return AuthService(
        db=AsyncMock(),
        repository=AsyncMock(),
        refresh_token_repository=AsyncMock(),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "verification_result",
    [False, True],
)
async def test_unknown_user_uses_dummy_hash(
    monkeypatch,
    verification_result,
):
    service = make_auth_service()

    service.repository.get_by_email.return_value = None

    verify = AsyncMock(
        return_value=verification_result,
    )

    issue_tokens = AsyncMock()

    monkeypatch.setattr(
        auth_module,
        "verify_password_async",
        verify,
    )

    monkeypatch.setattr(
        service,
        "_issue_tokens",
        issue_tokens,
    )

    result = await service.authenticate_user(
        "unknown@example.com",
        "SomePassword123!",
    )

    assert result is None

    verify.assert_awaited_once_with(
        "SomePassword123!",
        auth_module.DUMMY_PASSWORD_HASH,
    )

    issue_tokens.assert_not_awaited()







@pytest.mark.asyncio
async def test_existing_user_uses_real_hash(
    monkeypatch,
):
    service = make_auth_service()

    user = User(
        email="alice@example.com",
        hashed_password="real-password-hash",
        display_name="Alice",
        is_active=True,
    )

    service.repository.get_by_email.return_value = user

    verify = AsyncMock(return_value=False)

    monkeypatch.setattr(
        auth_module,
        "verify_password_async",
        verify,
    )

    result = await service.authenticate_user(
        "alice@example.com",
        "WrongPassword",
    )

    assert result is None

    verify.assert_awaited_once_with(
        "WrongPassword",
        user.hashed_password,
    )




@pytest.mark.asyncio
async def test_inactive_user_still_verifies_password(
    monkeypatch,
):
    service = make_auth_service()

    user = User(
        email="alice@example.com",
        hashed_password="real-password-hash",
        display_name="Alice",
        is_active=False,
    )

    service.repository.get_by_email.return_value = user

    verify = AsyncMock(return_value=True)
    issue_tokens = AsyncMock()

    monkeypatch.setattr(
        auth_module,
        "verify_password_async",
        verify,
    )

    monkeypatch.setattr(
        service,
        "_issue_tokens",
        issue_tokens,
    )

    result = await service.authenticate_user(
        "alice@example.com",
        "CorrectPassword123!",
    )

    assert result is None

    verify.assert_awaited_once_with(
        "CorrectPassword123!",
        user.hashed_password,
    )

    issue_tokens.assert_not_awaited()