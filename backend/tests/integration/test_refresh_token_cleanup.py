from datetime import datetime, timedelta, timezone
from uuid import uuid4
import asyncio

from app.core.config import settings
from app.tasks.auth import cleanup_refresh_tokens
import pytest
import pytest_asyncio

from sqlalchemy import select

from app.db.models import RefreshToken, User
from app.modules.auth.cleanup_service import (
    RefreshTokenCleanupService,
)
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
)


@pytest_asyncio.fixture
async def cleanup_service(db_session):

    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip("Family locking requires PostgreSQL")

    return RefreshTokenCleanupService(
        db=db_session,
        repository=RefreshTokenRepository(db_session),
    )


async def create_user(db):

    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-hash",
        display_name="Test User",
    )

    db.add(user)
    await db.flush()

    return user


async def create_token(
    db,
    user_id,
    family_id,
    expires_at,
    absolute_expires_at,
    revoked_at=None,
):
    token = RefreshToken(
        user_id=user_id,
        family_id=family_id,
        token_hash=hash_refresh_token(
            generate_refresh_token()
        ),
        expires_at=expires_at,
        absolute_expires_at=absolute_expires_at,
        revoked_at=revoked_at,
    )

    db.add(token)
    await db.flush()

    return token


async def get_remaining_token_ids(db):

    result = await db.execute(
        select(RefreshToken.id)
    )

    return set(result.scalars().all())



@pytest.mark.asyncio
async def test_cleanup_deletes_expired_family(
    db_session,
    cleanup_service,
):
    now = datetime.now(timezone.utc)

    user = await create_user(db_session)

    family_id = uuid4()

    first = await create_token(
        db_session,
        user.id,
        family_id,
        expires_at=now - timedelta(days=10),
        absolute_expires_at=now - timedelta(days=1),
        revoked_at=now - timedelta(days=12),
    )

    second = await create_token(
        db_session,
        user.id,
        family_id,
        expires_at=now - timedelta(days=1),
        absolute_expires_at=now - timedelta(days=1),
    )

    first.replaced_by_id = second.id

    await db_session.commit()

    deleted = await cleanup_service.cleanup(now=now)

    assert deleted == 2

    assert await get_remaining_token_ids(
        db_session
    ) == set()




@pytest.mark.asyncio
async def test_cleanup_preserves_active_family(
    db_session,
    cleanup_service,
):
    now = datetime.now(timezone.utc)

    user = await create_user(db_session)

    family_id = uuid4()
    absolute_expiration = now + timedelta(days=15)

    old_token = await create_token(
        db_session,
        user.id,
        family_id,
        expires_at=now - timedelta(days=1),
        absolute_expires_at=absolute_expiration,
        revoked_at=now - timedelta(days=2),
    )

    active_token = await create_token(
        db_session,
        user.id,
        family_id,
        expires_at=now + timedelta(days=5),
        absolute_expires_at=absolute_expiration,
    )

    old_token.replaced_by_id = active_token.id

    expected_ids = {
        old_token.id,
        active_token.id,
    }

    await db_session.commit()

    deleted = await cleanup_service.cleanup(now=now)

    assert deleted == 0

    assert await get_remaining_token_ids(
        db_session
    ) == expected_ids


@pytest.mark.asyncio
async def test_cleanup_preserves_nonexpired_families(
    db_session,
    cleanup_service,
):
    now = datetime.now(timezone.utc)

    user = await create_user(db_session)

    idle_expired = await create_token(
        db_session,
        user.id,
        uuid4(),
        expires_at=now - timedelta(days=1),
        absolute_expires_at=now + timedelta(days=10),
    )

    revoked = await create_token(
        db_session,
        user.id,
        uuid4(),
        expires_at=now + timedelta(days=5),
        absolute_expires_at=now + timedelta(days=20),
        revoked_at=now,
    )

    expected_ids = {
        idle_expired.id,
        revoked.id,
    }

    await db_session.commit()

    deleted = await cleanup_service.cleanup(now=now)

    assert deleted == 0

    assert await get_remaining_token_ids(
        db_session
    ) == expected_ids

@pytest.mark.asyncio
async def test_cleanup_expiration_boundary(
    db_session,
    cleanup_service,
):
    now = datetime.now(timezone.utc)

    user = await create_user(db_session)

    await create_token(
        db_session,
        user.id,
        uuid4(),
        expires_at=now,
        absolute_expires_at=now,
    )

    valid = await create_token(
        db_session,
        user.id,
        uuid4(),
        expires_at=now + timedelta(seconds=1),
        absolute_expires_at=now + timedelta(seconds=1),
    )

    expected_ids = {valid.id}

    await db_session.commit()

    deleted = await cleanup_service.cleanup(now=now)

    assert deleted == 1

    assert await get_remaining_token_ids(
        db_session
    ) == expected_ids


@pytest.mark.asyncio
async def test_cleanup_batches_and_idempotency(
    db_session,
    cleanup_service,
):
    now = datetime.now(timezone.utc)

    user = await create_user(db_session)

    for _ in range(5):

        await create_token(
            db_session,
            user.id,
            uuid4(),
            expires_at=now - timedelta(days=2),
            absolute_expires_at=now - timedelta(days=1),
        )

    await db_session.commit()

    first_result = await cleanup_service.cleanup(
        batch_size=2,
        now=now,
    )

    second_result = await cleanup_service.cleanup(
        batch_size=2,
        now=now,
    )

    assert first_result == 5
    assert second_result == 0

    assert await get_remaining_token_ids(
        db_session
    ) == set()


@pytest.mark.asyncio
async def test_celery_cleanup_task(
    db_session,
    cleanup_service,
    monkeypatch,
):
    now = datetime.now(timezone.utc)

    # Ensure the task uses the test database.
    test_database_url = (
        db_session.get_bind()
        .url.render_as_string(hide_password=False)
    )

    monkeypatch.setattr(
        settings,
        "DATABASE_URL",
        test_database_url,
    )

    user = await create_user(db_session)

    await create_token(
        db_session,
        user.id,
        uuid4(),
        expires_at=now - timedelta(days=2),
        absolute_expires_at=now - timedelta(days=1),
    )

    await db_session.commit()

    first_result = await asyncio.to_thread(
        cleanup_refresh_tokens.run
    )

    second_result = await asyncio.to_thread(
        cleanup_refresh_tokens.run
    )

    assert first_result == 1
    assert second_result == 0

    assert await get_remaining_token_ids(
        db_session
    ) == set()