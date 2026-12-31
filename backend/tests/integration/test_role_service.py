import pytest

from app.db.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository
from app.modules.auth.role_service import (
    RoleManagementError,
    RoleManagementService,
)


@pytest.mark.asyncio
async def test_grant_and_revoke_admin(db_session):

    users = UserRepository(db_session)
    roles = RoleRepository(db_session)

    service = RoleManagementService(
        db=db_session,
        user_repository=users,
        role_repository=roles,
    )

    user = await users.create(
        User(
            email="alice@example.com",
            hashed_password="test-hash",
            display_name="Alice",
        )
    )

    default_role = await roles.get_by_name("user")

    assert default_role is not None

    await roles.assign_role(
        user_id=user.id,
        role_id=default_role.id,
    )

    await db_session.commit()

    # Grant admin.
    assert await service.grant_admin(user.email)

    assert await roles.has_active_role(
        user.id,
        "admin",
    )

    # Repeated grant changes nothing.
    assert not await service.grant_admin(user.email)

    # Revoke admin.
    assert await service.revoke_admin(user.email)

    assert not await roles.has_active_role(
        user.id,
        "admin",
    )

    # The regular role is preserved.
    assert await roles.has_active_role(
        user.id,
        "user",
    )

    # Repeated revoke changes nothing.
    assert not await service.revoke_admin(user.email)


@pytest.mark.asyncio
async def test_grant_admin_unknown_user(db_session):

    service = RoleManagementService(
        db=db_session,
        user_repository=UserRepository(db_session),
        role_repository=RoleRepository(db_session),
    )

    with pytest.raises(
        RoleManagementError,
        match="User not found",
    ):
        await service.grant_admin(
            "unknown@example.com"
        )


@pytest.mark.asyncio
async def test_cannot_promote_inactive_user(db_session):

    users = UserRepository(db_session)
    roles = RoleRepository(db_session)

    service = RoleManagementService(
        db=db_session,
        user_repository=users,
        role_repository=roles,
    )

    user = await users.create(
        User(
            email="inactive@example.com",
            hashed_password="test-hash",
            display_name="Inactive",
            is_active=False,
        )
    )

    await db_session.commit()

    with pytest.raises(
        RoleManagementError,
        match="Cannot promote an inactive user",
    ):
        await service.grant_admin(user.email)