from uuid import uuid4

import pytest

from fastapi import HTTPException

from app.db.models import User

from app.modules.auth.dependencies import (
    get_current_admin,
)
from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository
from app.modules.auth.role_service import RoleManagementService

from app.schemas.auth import AuthenticatedUser


async def create_test_user(db):

    repository = UserRepository(db)

    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-hash",
        display_name="Test User",
        is_active=True,
    )

    user = await repository.create(user)

    await db.commit()

    return user



@pytest.mark.asyncio
async def test_regular_user_denied_admin_access(
    db_session,
):

    user = await create_test_user(db_session)

    current_user = AuthenticatedUser(
        id=user.id,
    )

    with pytest.raises(HTTPException) as exc:

        await get_current_admin(
            current_user=current_user,
            db=db_session,
        )

    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_admin_access_allowed(db_session):

    user = await create_test_user(db_session)

    service = RoleManagementService(
        db=db_session,
        user_repository=UserRepository(db_session),
        role_repository=RoleRepository(db_session),
    )

    await service.grant_admin(user.email)

    current_user = AuthenticatedUser(
        id=user.id,
    )

    result = await get_current_admin(
        current_user=current_user,
        db=db_session,
    )

    assert result.id == user.id



@pytest.mark.asyncio
async def test_revoked_admin_access_denied(
    db_session,
):

    user = await create_test_user(db_session)

    service = RoleManagementService(
        db=db_session,
        user_repository=UserRepository(db_session),
        role_repository=RoleRepository(db_session),
    )

    await service.grant_admin(user.email)

    current_user = AuthenticatedUser(
        id=user.id,
    )

    result = await get_current_admin(
        current_user=current_user,
        db=db_session,
    )

    assert result.id == user.id

    await service.revoke_admin(user.email)

    with pytest.raises(HTTPException) as exc:

        await get_current_admin(
            current_user=current_user,
            db=db_session,
        )

    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_inactive_admin_access_denied(
    db_session,
):

    user = await create_test_user(db_session)

    service = RoleManagementService(
        db=db_session,
        user_repository=UserRepository(db_session),
        role_repository=RoleRepository(db_session),
    )

    await service.grant_admin(user.email)

    user.is_active = False

    await db_session.commit()

    with pytest.raises(HTTPException) as exc:

        await get_current_admin(
            current_user=AuthenticatedUser(id=user.id),
            db=db_session,
        )

    assert exc.value.status_code == 403



@pytest.mark.asyncio
async def test_nonexistent_user_denied_admin_access(
    db_session,
):

    current_user = AuthenticatedUser(
        id=uuid4(),
    )

    with pytest.raises(HTTPException) as exc:

        await get_current_admin(
            current_user=current_user,
            db=db_session,
        )

    assert exc.value.status_code == 403


