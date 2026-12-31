from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository


class RoleManagementError(Exception):
    pass


class RoleManagementService:

    def __init__(
        self,
        db: AsyncSession,
        user_repository: UserRepository,
        role_repository: RoleRepository,
    ):
        self.db = db
        self.user_repository = user_repository
        self.role_repository = role_repository

    async def grant_admin(self, email: str) -> bool:

        return await self._change_admin_role(
            email=email,
            grant=True,
        )

    async def revoke_admin(self, email: str) -> bool:

        return await self._change_admin_role(
            email=email,
            grant=False,
        )

    async def _change_admin_role(
        self,
        email: str,
        grant: bool,
    ) -> bool:

        normalized_email = email.strip().lower()

        try:
            user = await self.user_repository.get_by_email(
                normalized_email,
            )

            if user is None:
                raise RoleManagementError("User not found")

            if grant and not user.is_active:
                raise RoleManagementError(
                    "Cannot promote an inactive user"
                )

            role = await self.role_repository.get_by_name(
                "admin",
            )

            if role is None:
                raise RoleManagementError(
                    "Administrator role is missing"
                )

            if grant:
                changed = (
                    await self.role_repository.assign_role_if_missing(
                        user_id=user.id,
                        role_id=role.id,
                    )
                )

            else:
                changed = await self.role_repository.remove_role(
                    user_id=user.id,
                    role_id=role.id,
                )

            await self.db.commit()

            return changed

        except Exception:
            await self.db.rollback()
            raise