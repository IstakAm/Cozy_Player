from datetime import datetime, timezone
from uuid import uuid4

import pytest

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RefreshToken, User
from app.modules.auth.repository import UserRepository
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
    family_lock_key,
)
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    get_session_expirations,
)


async def create_test_user(db):
    repository = UserRepository(db)

    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-hash",
        display_name="Refresh Token Test",
    )

    return await repository.create(user)


async def create_test_token(
    repository,
    user_id,
    family_id,
):
    expires_at, absolute_expires_at = (
        get_session_expirations()
    )

    token = RefreshToken(
        user_id=user_id,
        family_id=family_id,
        token_hash=hash_refresh_token(
            generate_refresh_token()
        ),
        expires_at=expires_at,
        absolute_expires_at=absolute_expires_at,
    )

    return await repository.create(token)


@pytest.mark.asyncio
async def test_create_and_get_refresh_token(db_session):
    user = await create_test_user(db_session)

    repository = RefreshTokenRepository(db_session)

    family_id = uuid4()

    token = await create_test_token(
        repository,
        user.id,
        family_id,
    )

    found = await repository.get_by_hash(
        token.token_hash,
    )

    assert found is not None
    assert found.id == token.id
    assert found.user_id == user.id
    assert found.revoked_at is None

    found_family_id = await repository.get_family_id_by_hash(
        token.token_hash,
    )

    assert found_family_id == family_id


@pytest.mark.asyncio
async def test_unknown_refresh_token(db_session):
    repository = RefreshTokenRepository(db_session)

    unknown_hash = hash_refresh_token(
        generate_refresh_token()
    )

    assert await repository.get_by_hash(
        unknown_hash,
    ) is None

    assert await repository.get_family_id_by_hash(
        unknown_hash,
    ) is None


@pytest.mark.asyncio
async def test_mark_rotated(db_session):
    user = await create_test_user(db_session)

    repository = RefreshTokenRepository(db_session)

    family_id = uuid4()

    original = await create_test_token(
        repository,
        user.id,
        family_id,
    )

    replacement = await create_test_token(
        repository,
        user.id,
        family_id,
    )

    now = datetime.now(timezone.utc)

    await repository.mark_rotated(
        token=original,
        replacement_id=replacement.id,
        now=now,
    )

    found = await repository.get_by_hash(
        original.token_hash,
    )

    assert found is not None
    assert found.revoked_at is not None
    assert found.last_used_at is not None
    assert found.replaced_by_id == replacement.id
    assert replacement.revoked_at is None


@pytest.mark.asyncio
async def test_revoke_family(db_session):
    user = await create_test_user(db_session)

    repository = RefreshTokenRepository(db_session)

    first_family_id = uuid4()
    second_family_id = uuid4()

    first = await create_test_token(
        repository,
        user.id,
        first_family_id,
    )

    second = await create_test_token(
        repository,
        user.id,
        first_family_id,
    )

    unrelated = await create_test_token(
        repository,
        user.id,
        second_family_id,
    )

    await repository.revoke_family(
        first_family_id,
        datetime.now(timezone.utc),
    )

    first_found = await repository.get_by_hash(
        first.token_hash,
    )
    second_found = await repository.get_by_hash(
        second.token_hash,
    )
    unrelated_found = await repository.get_by_hash(
        unrelated.token_hash,
    )

    assert first_found.revoked_at is not None
    assert second_found.revoked_at is not None
    assert unrelated_found.revoked_at is None


@pytest.mark.asyncio
async def test_repository_does_not_commit(db_session):
    user = await create_test_user(db_session)

    repository = RefreshTokenRepository(db_session)

    token = await create_test_token(
        repository,
        user.id,
        uuid4(),
    )

    token_hash = token.token_hash

    await db_session.rollback()

    assert await repository.get_by_hash(
        token_hash,
    ) is None



@pytest.mark.asyncio
@pytest.mark.parametrize(
    "transaction_end",
    ["commit", "rollback"],
)
async def test_family_lock(db_session, transaction_end):

    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Advisory lock test requires PostgreSQL"
        )

    family_id = uuid4()

    repository = RefreshTokenRepository(db_session)

    await repository.lock_family(family_id)

    statement = text(
        "SELECT pg_try_advisory_xact_lock("
        "CAST(:lock_key AS bigint))"
    )

    params = {
        "lock_key": family_lock_key(family_id),
    }

    async with AsyncSession(
        bind=db_session.bind,
    ) as second_session:

        # Another session cannot acquire the same lock.
        result = await second_session.execute(
            statement,
            params,
        )

        assert result.scalar_one() is False

        # Release the lock by ending the first transaction.
        if transaction_end == "commit":
            await db_session.commit()
        else:
            await db_session.rollback()

        # The second session can now acquire the lock.
        result = await second_session.execute(
            statement,
            params,
        )

        assert result.scalar_one() is True

        await second_session.rollback()