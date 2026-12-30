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
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError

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


@celery_app.task(
    name="auth.cleanup_refresh_tokens",

    autoretry_for=(
        OperationalError,
        SQLAlchemyTimeoutError,
        ConnectionError,
        TimeoutError,
    ),

    max_retries=3,

    retry_backoff=10,
    retry_backoff_max=60,
    retry_jitter=True,

    acks_late=True,
    reject_on_worker_lost=False,
)
def cleanup_refresh_tokens() -> int:

    deleted = asyncio.run(
        run_refresh_token_cleanup()
    )

    logger.info(
        "Refresh token cleanup completed: %d tokens deleted",
        deleted,
    )

    return deleted