from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
import pytest_asyncio

from app.db.models import RefreshToken, User
from app.modules.auth.dependencies import get_auth_service
from app.modules.auth.repository import UserRepository
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    get_session_expirations,
)

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


@pytest_asyncio.fixture
async def auth_service(db_session):

    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Refresh rotation requires PostgreSQL"
        )

    return await get_auth_service(db_session)


async def create_session(
    db,
    expires_at=None,
    absolute_expires_at=None,
):
    user_repository = UserRepository(db)
    token_repository = RefreshTokenRepository(db)

    user = await user_repository.create(
        User(
            email=f"{uuid4().hex}@example.com",
            hashed_password="test-hash",
            display_name="Refresh Rotation Test",
        )
    )

    default_idle, default_absolute = (
        get_session_expirations()
    )

    raw_token = generate_refresh_token()

    token = RefreshToken(
        user_id=user.id,
        family_id=uuid4(),
        token_hash=hash_refresh_token(raw_token),
        expires_at=expires_at or default_idle,
        absolute_expires_at=(
            absolute_expires_at or default_absolute
        ),
    )

    token = await token_repository.create(token)

    await db.commit()

    return raw_token, token




@pytest.mark.asyncio
async def test_successful_rotation(
    db_session,
    auth_service,
):
    raw_token, original = await create_session(
        db_session,
    )

    family_id = original.family_id
    absolute_expiration = original.absolute_expires_at

    tokens = await auth_service.refresh_session(
        raw_token,
    )

    assert tokens is not None

    raw_replacement = tokens.refresh_token.get_secret_value()

    assert raw_replacement != raw_token

    repository = RefreshTokenRepository(db_session)

    old_token = await repository.get_by_hash(
        hash_refresh_token(raw_token),
    )

    new_token = await repository.get_by_hash(
        hash_refresh_token(raw_replacement),
    )

    assert old_token.revoked_at is not None
    assert old_token.last_used_at is not None
    assert old_token.replaced_by_id == new_token.id

    assert new_token.revoked_at is None
    assert new_token.family_id == family_id

    assert (
        new_token.absolute_expires_at
        == absolute_expiration
    )





@pytest.mark.asyncio
async def test_refresh_token_reuse(
    db_session,
    auth_service,
):
    raw_token, _ = await create_session(db_session)

    tokens = await auth_service.refresh_session(
        raw_token,
    )

    assert tokens is not None

    replacement = tokens.refresh_token.get_secret_value()

    reused = await auth_service.refresh_session(
        raw_token,
    )

    assert reused is None

    repository = RefreshTokenRepository(db_session)

    replacement_record = await repository.get_by_hash(
        hash_refresh_token(replacement),
    )

    assert replacement_record.revoked_at is not None

    # Even the latest token must no longer work.
    result = await auth_service.refresh_session(
        replacement,
    )

    assert result is None



@pytest.mark.asyncio
async def test_expired_idle_token(
    db_session,
    auth_service,
):
    now = datetime.now(timezone.utc)

    raw_token, _ = await create_session(
        db_session,
        expires_at=now - timedelta(seconds=1),
        absolute_expires_at=now + timedelta(days=10),
    )

    tokens = await auth_service.refresh_session(
        raw_token,
    )

    assert tokens is None


@pytest.mark.asyncio
async def test_expired_session(
    db_session,
    auth_service,
):
    expired_at = (
        datetime.now(timezone.utc)
        - timedelta(seconds=1)
    )

    raw_token, _ = await create_session(
        db_session,
        expires_at=expired_at,
        absolute_expires_at=expired_at,
    )

    tokens = await auth_service.refresh_session(
        raw_token,
    )

    assert tokens is None


@pytest.mark.asyncio
async def test_rotation_respects_absolute_expiration(
    db_session,
    auth_service,
):
    now = datetime.now(timezone.utc)

    absolute_expiration = now + timedelta(days=2)

    raw_token, _ = await create_session(
        db_session,
        expires_at=now + timedelta(days=1),
        absolute_expires_at=absolute_expiration,
    )

    tokens = await auth_service.refresh_session(
        raw_token,
    )

    assert tokens is not None

    assert (
        tokens.refresh_expires_at
        == absolute_expiration
    )



@pytest.mark.asyncio
async def test_unknown_refresh_token(auth_service):

    result = await auth_service.refresh_session(
        generate_refresh_token(),
    )

    assert result is None


async def run_competing_operations(
    db_session,
    family_id,
    first_operation,
    second_operation,
):
    coordinator = RefreshTokenRepository(db_session)

    async with AsyncSession(
        bind=db_session.bind,
        expire_on_commit=False,
        autoflush=False,
    ) as first_db, AsyncSession(
        bind=db_session.bind,
        expire_on_commit=False,
        autoflush=False,
    ) as second_db:

        first_service = await get_auth_service(
            first_db,
        )

        second_service = await get_auth_service(
            second_db,
        )

        first_ready = asyncio.Event()
        second_ready = asyncio.Event()

        def signal_lock_attempt(service, ready):

            repository = service.refresh_token_repository
            original_lock = repository.lock_family

            async def wrapped_lock(family_id):
                ready.set()
                await original_lock(family_id)

            repository.lock_family = wrapped_lock

        signal_lock_attempt(
            first_service,
            first_ready,
        )

        signal_lock_attempt(
            second_service,
            second_ready,
        )

        tasks = []

        try:
            # Temporarily prevent both operations from
            # acquiring the family lock.
            await coordinator.lock_family(family_id)

            tasks = [
                asyncio.create_task(
                    first_operation(first_service)
                ),
                asyncio.create_task(
                    second_operation(second_service)
                ),
            ]

            # Wait until both operations have reached
            # the lock acquisition stage.
            await asyncio.wait_for(
                asyncio.gather(
                    first_ready.wait(),
                    second_ready.wait(),
                ),
                timeout=10,
            )

            # Release the coordinator's lock.
            await db_session.commit()

            return await asyncio.wait_for(
                asyncio.gather(*tasks),
                timeout=10,
            )

        finally:
            await db_session.rollback()

            for task in tasks:
                if not task.done():
                    task.cancel()

            if tasks:
                await asyncio.gather(
                    *tasks,
                    return_exceptions=True,
                )



async def get_family_tokens(
    db_session,
    family_id,
):
    result = await db_session.execute(
        select(RefreshToken)
        .where(
            RefreshToken.family_id == family_id
        )
        .execution_options(
            populate_existing=True,
        )
    )

    return list(result.scalars().all())




@pytest.mark.asyncio
async def test_concurrent_refresh_requests(
    db_session,
    auth_service,
):
    raw_token, original = await create_session(
        db_session,
    )

    family_id = original.family_id

    first, second = await run_competing_operations(
        db_session,
        family_id,
        lambda service: service.refresh_session(
            raw_token,
        ),
        lambda service: service.refresh_session(
            raw_token,
        ),
    )

    successful = [
        result
        for result in (first, second)
        if result is not None
    ]

    rejected = [
        result
        for result in (first, second)
        if result is None
    ]

    assert len(successful) == 1
    assert len(rejected) == 1

    family_tokens = await get_family_tokens(
        db_session,
        family_id,
    )

    # Original token and exactly one replacement.
    assert len(family_tokens) == 2

    # Strict reuse detection revokes both.
    assert all(
        token.revoked_at is not None
        for token in family_tokens
    )


@pytest.mark.asyncio
async def test_concurrent_refresh_and_logout(
    db_session,
    auth_service,
):
    raw_token, original = await create_session(
        db_session,
    )

    family_id = original.family_id

    refreshed, _ = await run_competing_operations(
        db_session,
        family_id,
        lambda service: service.refresh_session(
            raw_token,
        ),
        lambda service: service.logout_session(
            raw_token,
        ),
    )

    family_tokens = await get_family_tokens(
        db_session,
        family_id,
    )

    if refreshed is not None:
        # Refresh completed before logout.
        assert len(family_tokens) == 2

    else:
        # Logout completed before refresh.
        assert len(family_tokens) == 1

    assert all(
        token.revoked_at is not None
        for token in family_tokens
    )



@pytest.mark.asyncio
async def test_concurrent_replay_and_newer_rotation(
    db_session,
    auth_service,
):
    original_raw, original = await create_session(
        db_session,
    )

    family_id = original.family_id

    first_rotation = await auth_service.refresh_session(
        original_raw,
    )

    assert first_rotation is not None

    current_raw = (
        first_rotation.refresh_token.get_secret_value()
    )

    replay, rotated = await run_competing_operations(
        db_session,
        family_id,
        lambda service: service.refresh_session(
            original_raw,
        ),
        lambda service: service.refresh_session(
            current_raw,
        ),
    )

    # Replaying an already rotated token is always rejected.
    assert replay is None

    family_tokens = await get_family_tokens(
        db_session,
        family_id,
    )

    if rotated is not None:
        assert len(family_tokens) == 3

    else:
        assert len(family_tokens) == 2

    assert all(
        token.revoked_at is not None
        for token in family_tokens
    )


