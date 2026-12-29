from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from app.db.models import User
from app.modules.auth.repository import UserRepository
from app.schemas.auth import UserRegister


class AuthService:
    """Handles authentication and user-related business logic."""

    def __init__(
        self,
        db: AsyncSession,
        repository: UserRepository,
    ):
        self.db = db
        self.repository = repository

    async def register_user(
        self,
        data: UserRegister,
    ) -> User:

        email = data.email.strip().lower()

        existing_user = await self.repository.get_by_email(
            email,
        )

        if existing_user:
            raise ValueError("Email already registered")

        user = User(
            email=email,
            hashed_password=hash_password(data.password),
            display_name=data.display_name,
        )

        try:
            user = await self.repository.create(user)

            await self.db.commit()

            return user

        except Exception:
            await self.db.rollback()
            raise

    async def authenticate_user(
        self,
        email: str,
        password: str,
    ) -> str | None:

        user = await self.repository.get_by_email(email)

        if user is None:
            return None

        if not verify_password(
            password,
            user.hashed_password,
        ):
            return None

        if not user.is_active:
            return None

        return create_access_token(str(user.id))

    async def get_user(
        self,
        user_id: UUID,
    ) -> User | None:

        return await self.repository.get_by_id(user_id)