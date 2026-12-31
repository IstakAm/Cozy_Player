from uuid import UUID

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Role, User, user_roles
from sqlalchemy import delete

from sqlalchemy.dialects.postgresql import (
    insert as postgresql_insert,
)

from sqlalchemy.dialects.sqlite import (
    insert as sqlite_insert,
)

class RoleRepository:
    """Handles database operations related to user roles."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_name(
        self,
        name: str,
    ) -> Role | None:

        statement = select(Role).where(
            Role.name == name
        )

        result = await self.db.execute(statement)

        return result.scalar_one_or_none()

    async def assign_role(
        self,
        user_id: UUID,
        role_id: UUID,
    ) -> None:

        statement = insert(user_roles).values(
            user_id=user_id,
            role_id=role_id,
        )

        await self.db.execute(statement)

    async def has_active_role(
        self,
        user_id: UUID,
        role_name: str,
    ) -> bool:

        statement = select(
            select(user_roles.c.user_id)
            .join(
                Role,
                Role.id == user_roles.c.role_id,
            )
            .join(
                User,
                User.id == user_roles.c.user_id,
            )
            .where(
                user_roles.c.user_id == user_id,
                Role.name == role_name,
                User.is_active.is_(True),
            )
            .exists()
        )

        result = await self.db.execute(statement)

        return result.scalar_one()
    async def assign_role_if_missing(
    self,
    user_id: UUID,
    role_id: UUID,
    ) -> bool:

        dialect = self.db.get_bind().dialect.name

        if dialect == "postgresql":
            statement = postgresql_insert(user_roles)

        elif dialect == "sqlite":
            statement = sqlite_insert(user_roles)

        else:
            raise RuntimeError(
                f"Unsupported database dialect: {dialect}"
            )

        statement = (
            statement.values(
                user_id=user_id,
                role_id=role_id,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    user_roles.c.user_id,
                    user_roles.c.role_id,
                ],
            )
            .returning(user_roles.c.user_id)
        )

        result = await self.db.execute(statement)

        return result.scalar_one_or_none() is not None


    async def remove_role(
        self,
        user_id: UUID,
        role_id: UUID,
    ) -> bool:

        statement = (
            delete(user_roles)
            .where(
                user_roles.c.user_id == user_id,
                user_roles.c.role_id == role_id,
            )
            .returning(user_roles.c.user_id)
        )

        result = await self.db.execute(statement)

        return result.scalar_one_or_none() is not None