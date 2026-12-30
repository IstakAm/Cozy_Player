import pytest

from app.db.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository
from uuid import UUID

@pytest.mark.asyncio
async def test_default_roles_exist(db_session):

    repository = RoleRepository(db_session)

    user_role = await repository.get_by_name("user")
    admin_role = await repository.get_by_name("admin")

    assert user_role is not None
    assert admin_role is not None

    assert user_role.name == "user"
    assert admin_role.name == "admin"


@pytest.mark.asyncio
async def test_unknown_role(db_session):

    repository = RoleRepository(db_session)

    role = await repository.get_by_name("unknown")

    assert role is None


@pytest.mark.asyncio
async def test_assign_role(db_session):

    user_repository = UserRepository(db_session)
    role_repository = RoleRepository(db_session)

    user = User(
        email="role-test@example.com",
        hashed_password="test-hash",
        display_name="Role Test",
    )

    user = await user_repository.create(user)

    role = await role_repository.get_by_name("user")

    assert role is not None

    assert not await role_repository.has_active_role(
        user.id,
        "user",
    )

    await role_repository.assign_role(
        user_id=user.id,
        role_id=role.id,
    )

    await db_session.commit()

    assert await role_repository.has_active_role(
        user.id,
        "user",
    )

    assert not await role_repository.has_active_role(
        user.id,
        "admin",
    )



@pytest.mark.asyncio
async def test_user_can_have_multiple_roles(db_session):

    user_repository = UserRepository(db_session)
    role_repository = RoleRepository(db_session)

    user = User(
        email="admin-test@example.com",
        hashed_password="test-hash",
        display_name="Admin Test",
    )

    user = await user_repository.create(user)

    user_role = await role_repository.get_by_name("user")
    admin_role = await role_repository.get_by_name("admin")

    assert user_role is not None
    assert admin_role is not None

    await role_repository.assign_role(
        user_id=user.id,
        role_id=user_role.id,
    )

    await role_repository.assign_role(
        user_id=user.id,
        role_id=admin_role.id,
    )

    await db_session.commit()

    assert await role_repository.has_active_role(
        user.id,
        "user",
    )

    assert await role_repository.has_active_role(
        user.id,
        "admin",
    )


@pytest.mark.asyncio
async def test_inactive_admin_has_no_permission(
    db_session,
):

    user_repository = UserRepository(db_session)
    role_repository = RoleRepository(db_session)

    user = User(
        email="inactive-admin@example.com",
        hashed_password="test-hash",
        display_name="Inactive Admin",
        is_active=True,
    )

    user = await user_repository.create(user)

    admin_role = await role_repository.get_by_name("admin")

    assert admin_role is not None

    await role_repository.assign_role(
        user_id=user.id,
        role_id=admin_role.id,
    )

    await db_session.commit()

    assert await role_repository.has_active_role(
        user.id,
        "admin",
    )

    user.is_active = False

    await db_session.commit()

    assert not await role_repository.has_active_role(
        user.id,
        "admin",
    )




@pytest.mark.asyncio
async def test_registration_assigns_user_role(
    client,
    db_session,
):

    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "new-user@example.com",
            "password": "SecurePassword123!",
            "display_name": "New User",
        },
    )

    assert response.status_code == 201

    user_id = UUID(response.json()["id"])

    repository = RoleRepository(db_session)

    assert await repository.has_active_role(
        user_id,
        "user",
    )

    assert not await repository.has_active_role(
        user_id,
        "admin",
    )