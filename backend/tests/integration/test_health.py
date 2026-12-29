from unittest.mock import AsyncMock

import pytest

from botocore.exceptions import ClientError
from redis.exceptions import ConnectionError

from app.infrastructure.redis import redis_manager
from app.infrastructure.storage import object_storage


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
    }


@pytest.mark.asyncio
async def test_database_health(client):
    response = await client.get("/health/database")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "connected",
        "result": 1,
    }


@pytest.mark.asyncio
async def test_redis_health(client):
    response = await client.get("/health/redis")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "redis": "connected",
    }


@pytest.mark.asyncio
async def test_redis_unavailable(client, monkeypatch):
    monkeypatch.setattr(
        redis_manager.get_client(),
        "ping",
        AsyncMock(
            side_effect=ConnectionError(
                "Redis unavailable",
            ),
        ),
    )

    response = await client.get("/health/redis")

    assert response.status_code == 503
    assert response.json()["detail"] == "Redis unavailable"


@pytest.mark.asyncio
async def test_storage_health(client, monkeypatch):
    monkeypatch.setattr(
        object_storage,
        "check_health",
        AsyncMock(return_value=True),
    )

    response = await client.get("/health/storage")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "storage": "connected",
    }


@pytest.mark.asyncio
async def test_storage_unavailable(client, monkeypatch):
    monkeypatch.setattr(
        object_storage,
        "check_health",
        AsyncMock(
            side_effect=ClientError(
                {
                    "Error": {
                        "Code": "503",
                        "Message": "Storage unavailable",
                    }
                },
                "HeadBucket",
            ),
        ),
    )

    response = await client.get("/health/storage")

    assert response.status_code == 503
    assert (
        response.json()["detail"]
        == "Object storage unavailable"
    )


@pytest.mark.asyncio
async def test_health_rate_limit(client):
    for _ in range(5):
        response = await client.get(
            "/health/rate-limit-demo",
        )

        assert response.status_code == 200

    response = await client.get(
        "/health/rate-limit-demo",
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers