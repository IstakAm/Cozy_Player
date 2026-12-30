import asyncio

from unittest.mock import AsyncMock

import pytest

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.db.session import get_db
from app.main import app
from app.modules.auth.dependencies import get_auth_service
from app.modules.auth.exceptions import (
    EmailAlreadyRegisteredError,
)
from app.modules.auth.repository import UserRepository
from app.schemas.auth import UserRegister


@pytest.mark.asyncio
async def test_duplicate_email_database_handling(
    db_session,
    monkeypatch,
):
    service = await get_auth_service(db_session)

    data = UserRegister(
        email="alice@example.com",
        password="SecurePassword123!",
        display_name="Alice",
    )

    await service.register_user(data)

    # Simulate the availability check missing an
    # already committed user.
    monkeypatch.setattr(
        service.repository,
        "get_by_email",
        AsyncMock(return_value=None),
    )

    with pytest.raises(EmailAlreadyRegisteredError):
        await service.register_user(data)

    # Verify that rollback restored the session
    # to a usable state.
    result = await db_session.execute(
        select(func.count()).select_from(User)
    )

    assert result.scalar_one() == 1

@pytest.mark.asyncio
async def test_concurrent_registration(
    client,
    db_session,
    monkeypatch,
):

    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Concurrent registration test requires PostgreSQL"
        )

    async def independent_db_session():

        async with AsyncSession(
            bind=db_session.bind,
            expire_on_commit=False,
            autoflush=False,
        ) as session:

            try:
                yield session

            except Exception:
                await session.rollback()
                raise

    previous_override = app.dependency_overrides[get_db]

    # Each HTTP request must receive its own session.
    app.dependency_overrides[get_db] = (
        independent_db_session
    )

    both_checked = asyncio.Event()
    arrived = 0

    original_get_by_email = UserRepository.get_by_email

    async def synchronized_email_check(self, email):

        nonlocal arrived

        user = await original_get_by_email(
            self,
            email,
        )

        assert user is None

        arrived += 1

        if arrived == 2:
            both_checked.set()

        # Both requests must complete their initial
        # availability check before either inserts.
        await asyncio.wait_for(
            both_checked.wait(),
            timeout=10,
        )

        return user

    monkeypatch.setattr(
        UserRepository,
        "get_by_email",
        synchronized_email_check,
    )

    payload = {
        "email": "alice@example.com",
        "password": "SecurePassword123!",
        "display_name": "Alice",
    }

    tasks = []

    try:
        tasks = [
            asyncio.create_task(
                client.post(
                    "/api/v1/auth/register",
                    json=payload,
                )
            )
            for _ in range(2)
        ]

        responses = await asyncio.wait_for(
            asyncio.gather(*tasks),
            timeout=15,
        )

        statuses = sorted(
            response.status_code
            for response in responses
        )

        assert statuses == [201, 409]

        result = await db_session.execute(
            select(func.count())
            .select_from(User)
            .where(User.email == payload["email"])
        )

        assert result.scalar_one() == 1

    finally:
        for task in tasks:
            if not task.done():
                task.cancel()

        if tasks:
            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

        app.dependency_overrides[get_db] = (
            previous_override
        )