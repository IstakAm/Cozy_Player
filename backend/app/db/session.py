from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.manager import DatabaseManager


database_manager = DatabaseManager(
    database_url=settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=10,
    max_overflow=20,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:

    async with database_manager.session() as session:
        yield session