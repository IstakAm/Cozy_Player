from typing import Annotated

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException
from fastapi_utils.cbv import cbv
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.infrastructure.rate_limit import rate_limit
from app.infrastructure.redis import redis_manager
from app.infrastructure.storage import object_storage


router = APIRouter(
    tags=["Health"],
)


DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


@cbv(router)
class HealthView:

    @router.get("/health")
    async def health_check(self):
        return {"status": "healthy"}

    @router.get("/health/database")
    async def database_health(
        self,
        db: DBSession,
    ):
        try:
            result = await db.execute(text("SELECT 1"))

            return {
                "status": "healthy",
                "database": "connected",
                "result": result.scalar_one(),
            }

        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=503,
                detail="Database unavailable",
            ) from exc

    @router.get("/health/redis")
    async def redis_health(self):
        try:
            await redis_manager.get_client().ping()

            return {
                "status": "healthy",
                "redis": "connected",
            }

        except RedisError as exc:
            raise HTTPException(
                status_code=503,
                detail="Redis unavailable",
            ) from exc

    @router.get(
        "/health/rate-limit-demo",
        dependencies=[
            Depends(
                rate_limit(
                    name="health-demo",
                    requests=5,
                    window_seconds=60,
                )
            )
        ],
    )
    async def rate_limit_demo(self):
        return {
            "message": "Request accepted",
            "limit": "5 requests per minute",
        }

    @router.get("/health/storage")
    async def storage_health(self):
        try:
            await object_storage.check_health()

            return {
                "status": "healthy",
                "storage": "connected",
            }

        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(
                status_code=503,
                detail="Object storage unavailable",
            ) from exc