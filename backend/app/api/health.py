
from typing import Annotated
from fastapi import Depends
from app.infrastructure.rate_limit import rate_limit
from fastapi import APIRouter, Depends, HTTPException
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from botocore.exceptions import BotoCoreError, ClientError

from app.infrastructure.storage import object_storage


from app.db.session import get_db
from app.infrastructure.redis import redis_manager


router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get("")
async def health_check():
    return {"status": "healthy"}


@router.get("/database")
async def database_health(
    db: Annotated[AsyncSession, Depends(get_db)],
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


@router.get("/redis")
async def redis_health():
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
    "/rate-limit-demo",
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
async def rate_limit_demo():
    return {
        "message": "Request accepted",
        "limit": "5 requests per minute",
    }



@router.get("/storage")
async def storage_health():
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