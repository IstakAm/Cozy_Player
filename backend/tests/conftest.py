
import pytest
import pytest_asyncio
import os
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from uuid import UUID

from sqlalchemy import insert

from app.db.models import Role

from app.db.base import Base
from app.db.session import get_db
from app.main import app


from app.core.config import settings
from app.infrastructure.redis import redis_manager
from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository
from app.modules.auth.role_service import RoleManagementService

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
        await connection.run_sync(
            Base.metadata.create_all
        )

        await connection.execute(
            insert(Role.__table__),
            [
                {
                    "id": UUID(
                        "00000000-0000-4000-8000-000000000001"
                    ),
                    "name": "user",
                    "description": (
                        "Standard music library access"
                    ),
                },
                {
                    "id": UUID(
                        "00000000-0000-4000-8000-000000000002"
                    ),
                    "name": "admin",
                    "description": (
                        "Shared music library administration"
                    ),
                },
            ],
        )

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

    await redis_manager.connect()

    redis = redis_manager.get_client()

    await redis.flushdb()

    yield redis

    await redis.flushdb()
    await redis_manager.disconnect()


async def create_test_access_token(
    client,
    db_session,
    email: str,
    admin: bool = False,
) -> str:

    password = "SecurePassword123!"

    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "Test User",
        },
    )

    assert register_response.status_code == 201, (
        register_response.text
    )

    if admin:
        service = RoleManagementService(
            db=db_session,
            user_repository=UserRepository(db_session),
            role_repository=RoleRepository(db_session),
        )

        await service.grant_admin(email)

    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
        headers={
            "X-CSRF-Protection": "1",
        },
    )

    assert login_response.status_code == 200, (
        login_response.text
    )

    return login_response.json()["access_token"]



@pytest_asyncio.fixture
async def authenticated_client(client, db_session):

    token = await create_test_access_token(
        client=client,
        db_session=db_session,
        email="listener@example.com",
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={
            "Authorization": f"Bearer {token}",
        },
    ) as test_client:

        yield test_client




@pytest_asyncio.fixture
async def admin_client(client, db_session):

    token = await create_test_access_token(
        client=client,
        db_session=db_session,
        email="admin@example.com",
        admin=True,
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={
            "Authorization": f"Bearer {token}",
        },
    ) as test_client:

        yield test_client