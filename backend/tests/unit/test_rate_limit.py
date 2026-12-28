
import pytest

from fastapi import HTTPException
from starlette.requests import Request

from app.infrastructure.rate_limit import rate_limit


class FakeRedis:
    def __init__(self):
        self.count = 0

    async def eval(self, script, numkeys, key, window_ms):
        self.count += 1
        return [self.count, window_ms]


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
async def test_rate_limit_allows_requests(monkeypatch):
    fake_redis = FakeRedis()

    monkeypatch.setattr(
        "app.infrastructure.rate_limit.get_redis",
        lambda: fake_redis,
    )

    dependency = rate_limit(
        name="test",
        requests=5,
        window_seconds=60,
    )

    for _ in range(5):
        await dependency(make_request())


@pytest.mark.asyncio
async def test_rate_limit_rejects_excess_requests(monkeypatch):
    fake_redis = FakeRedis()

    monkeypatch.setattr(
        "app.infrastructure.rate_limit.get_redis",
        lambda: fake_redis,
    )

    dependency = rate_limit(
        name="test",
        requests=5,
        window_seconds=60,
    )

    for _ in range(5):
        await dependency(make_request())

    with pytest.raises(HTTPException) as exc:
        await dependency(make_request())

    assert exc.value.status_code == 429
    assert "Retry-After" in exc.value.headers
