
import pytest

from fastapi import HTTPException
from starlette.requests import Request

from app.infrastructure.rate_limit import (
    RateLimiter,
    rate_limit,
)


class FakeRedis:
    def __init__(self):
        self.count = 0
        self.deleted_keys = []

    async def eval(self, script, numkeys, key, window_ms):
        self.count += 1
        return [self.count, window_ms]

    async def delete(self, key):
        self.deleted_keys.append(key)


class FakeRedisManager:
    def __init__(self):
        self.client = FakeRedis()

    def get_client(self):
        return self.client


def make_request():
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/test",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "scheme": "http",
        "query_string": b"",
        "root_path": "",
        "http_version": "1.1",
    }

    return Request(scope)


@pytest.mark.asyncio
async def test_rate_limit_allows_requests():
    manager = FakeRedisManager()
    limiter = RateLimiter(manager)

    dependency = rate_limit(
        name="test",
        requests=5,
        window_seconds=60,
        limiter=limiter,
    )

    for _ in range(5):
        await dependency(make_request())

    assert manager.client.count == 5


@pytest.mark.asyncio
async def test_rate_limit_rejects_excess_requests():
    manager = FakeRedisManager()
    limiter = RateLimiter(manager)

    dependency = rate_limit(
        name="test",
        requests=5,
        window_seconds=60,
        limiter=limiter,
    )

    for _ in range(5):
        await dependency(make_request())

    with pytest.raises(HTTPException) as exc:
        await dependency(make_request())

    assert exc.value.status_code == 429
    assert exc.value.headers["Retry-After"] == "60"


@pytest.mark.asyncio
async def test_rate_limit_reset():
    manager = FakeRedisManager()
    limiter = RateLimiter(manager)

    await limiter.reset(
        name="login-email",
        identity="user@example.com",
    )

    assert len(manager.client.deleted_keys) == 1
