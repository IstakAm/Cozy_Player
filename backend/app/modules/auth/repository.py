from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
import sqlite3

from sqlalchemy.exc import IntegrityError

from app.modules.auth.exceptions import (
    EmailAlreadyRegisteredError,
)

def is_duplicate_email_error(
    exc: IntegrityError,
) -> bool:

    original = exc.orig

    driver_error = (
        getattr(original, "driver_exception", None)
        or getattr(original, "__cause__", None)
        or original
    )

    sqlstate = (
        getattr(original, "sqlstate", None)
        or getattr(driver_error, "sqlstate", None)
    )

    constraint_name = (
        getattr(driver_error, "constraint_name", None)
        or getattr(original, "constraint_name", None)
    )

    # PostgreSQL / asyncpg.
    if sqlstate == "23505":
        return constraint_name == "ix_users_email"

    # SQLite / aiosqlite.
    if isinstance(original, sqlite3.IntegrityError):
        return (
            original.sqlite_errorcode
            == sqlite3.SQLITE_CONSTRAINT_UNIQUE
            and str(original)
            == "UNIQUE constraint failed: users.email"
        )

    return False

class UserRepository:
    """Handles database operations for users."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(
        self,
        user_id: UUID,
    ) -> User | None:

        result = await self.db.execute(
            select(User).where(User.id == user_id)
        )

        return result.scalar_one_or_none()

    async def get_by_email(
        self,
        email: str,
    ) -> User | None:

        result = await self.db.execute(
            select(User).where(User.email == email)
        )

        return result.scalar_one_or_none()

    async def create(
        self,
        user: User,
    ) -> User:

        self.db.add(user)

        try:
            await self.db.flush()

        except IntegrityError as exc:

            if is_duplicate_email_error(exc):
                raise EmailAlreadyRegisteredError() from exc

            raise

        await self.db.refresh(user)

        return user