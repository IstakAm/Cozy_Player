from uuid import uuid4

import pytest

from app.db.models import User
from app.modules.auth.repository import UserRepository


@pytest.mark.asyncio
async def test_create_and_get_user(db_session):
    repository = UserRepository(db_session)

    user = User(
        email="repository@example.com",
        hashed_password="test-hash",
        display_name="Repository Test",
    )

    created_user = await repository.create(user)

    assert created_user.id is not None
    assert created_user.is_active is True

    found_by_id = await repository.get_by_id(
        created_user.id,
    )

    found_by_email = await repository.get_by_email(
        created_user.email,
    )

    assert found_by_id is not None
    assert found_by_email is not None

    assert found_by_id.id == created_user.id
    assert found_by_email.id == created_user.id


@pytest.mark.asyncio
async def test_get_nonexistent_user(db_session):
    repository = UserRepository(db_session)

    assert await repository.get_by_id(uuid4()) is None

    assert await repository.get_by_email(
        "nonexistent@example.com",
    ) is None


@pytest.mark.asyncio
async def test_repository_does_not_commit(db_session):
    repository = UserRepository(db_session)

    user = User(
        email="rollback@example.com",
        hashed_password="test-hash",
        display_name="Rollback Test",
    )

    created_user = await repository.create(user)

    user_id = created_user.id

    await db_session.rollback()

    assert await repository.get_by_id(user_id) is None