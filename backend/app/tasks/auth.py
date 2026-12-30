import asyncio

from celery.utils.log import get_task_logger

from app.core.celery import celery_app
from app.core.config import settings
from app.db.manager import DatabaseManager
from app.modules.auth.cleanup_service import (
    RefreshTokenCleanupService,
)
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)


logger = get_task_logger(__name__)


async def run_refresh_token_cleanup() -> int:

    database_manager = DatabaseManager(
        database_url=settings.DATABASE_URL,
        pool_size=1,
        max_overflow=0,
    )

    try:
        async with database_manager.session() as db:

            repository = RefreshTokenRepository(db)

            service = RefreshTokenCleanupService(
                db=db,
                repository=repository,
            )

            return await service.cleanup()

    finally:
        await database_manager.disconnect()


@celery_app.task(name="auth.cleanup_refresh_tokens")
def cleanup_refresh_tokens() -> int:

    deleted = asyncio.run(
        run_refresh_token_cleanup()
    )

    logger.info(
        "Refresh token cleanup completed: %d tokens deleted",
        deleted,
    )

    return deleted