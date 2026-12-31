
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import settings
from app.db.session import database_manager
from app.infrastructure.redis import redis_manager
from app.infrastructure.storage import object_storage

from app.modules.artists.router import router as artists_router
from app.modules.albums.router import router as albums_router
from app.modules.tracks.router import router as tracks_router
from app.modules.streaming.router import router as streaming_router
from app.modules.auth.router import router as auth_router
from app.modules.playlists.router import (
    router as playlists_router,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await redis_manager.connect()

    try:
        await object_storage.connect()
        yield

    finally:
        await object_storage.disconnect()
        await redis_manager.disconnect()
        await database_manager.disconnect()


app = FastAPI(
    title=settings.APP_NAME,
    description="A self-hosted music streaming platform",
    version="0.1.0",
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.include_router(health_router)


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Welcome to Cozy Player API",
        "docs": "/docs",
    }



app.include_router(
    artists_router,
    prefix="/api/v1",
)

app.include_router(
    albums_router,
    prefix="/api/v1",
)

app.include_router(
    tracks_router,
    prefix="/api/v1",
)


app.include_router(
    streaming_router,
    prefix="/api/v1",
)


app.include_router(
    auth_router,
    prefix="/api/v1",
)


app.include_router(
    playlists_router,
    prefix="/api/v1",
)