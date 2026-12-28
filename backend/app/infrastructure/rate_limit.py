
import hashlib
from collections.abc import Callable
from math import ceil

from fastapi import HTTPException, Request

from app.infrastructure.redis import get_redis


RATE_LIMIT_SCRIPT = """
local current = redis.call('INCR', KEYS[1])

if current == 1 then
    redis.call('PEXPIRE', KEYS[1], ARGV[1])
end

local ttl = redis.call('PTTL', KEYS[1])

return {current, ttl}
"""


def _make_key(name: str, identity: str) -> str:
    # Avoid storing raw email addresses in Redis keys.
    identity_hash = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()

    return f"cozy-player:ratelimit:{name}:{identity_hash}"


async def enforce_rate_limit(
    *,
    name: str,
    identity: str,
    requests: int,
    window_seconds: int,
) -> None:
    key = _make_key(name, identity)

    redis = get_redis()

    current, ttl = await redis.eval(
        RATE_LIMIT_SCRIPT,
        1,
        key,
        window_seconds * 1000,
    )

    if current > requests:
        retry_after = max(1, ceil(int(ttl) / 1000))

        raise HTTPException(
            status_code=429,
            detail="Too many requests",
            headers={
                "Retry-After": str(retry_after),
            },
        )


async def reset_rate_limit(
    *,
    name: str,
    identity: str,
) -> None:
    redis = get_redis()

    await redis.delete(_make_key(name, identity))


def rate_limit(
    *,
    name: str,
    requests: int,
    window_seconds: int,
    identifier: Callable[[Request], str] | None = None,
):
    async def dependency(request: Request) -> None:
        client_ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        identity = (
            identifier(request)
            if identifier
            else client_ip
        )

        await enforce_rate_limit(
            name=name,
            identity=identity,
            requests=requests,
            window_seconds=window_seconds,
        )

    return dependency
