
import pytest
import pytest_asyncio
import os
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.db.base import Base
from app.db.session import get_db
from app.main import app


from app.core.config import settings
from app.infrastructure import redis as redis_module


TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "sqlite+aiosqlite:///:memory:",
)

TEST_REDIS_URL = os.getenv(
    "TEST_REDIS_URL",
    "redis://redis:6379/1",
)


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    test_session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with test_session_factory() as session:
        yield session

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session, redis_client):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()



@pytest_asyncio.fixture
async def redis_client(monkeypatch):
    monkeypatch.setattr(
        settings,
        "REDIS_URL",
        TEST_REDIS_URL,
    )

    await redis_module.init_redis()

    redis = redis_module.get_redis()

    await redis.flushdb()

    yield redis

    await redis.flushdb()
    await redis_module.close_redis()