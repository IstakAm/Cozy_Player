
import hashlib
from collections.abc import Callable
from math import ceil

from fastapi import HTTPException, Request

from app.infrastructure.redis import (
    RedisManager,
    redis_manager,
)


RATE_LIMIT_SCRIPT = """
local current = redis.call('INCR', KEYS[1])

if current == 1 then
    redis.call('PEXPIRE', KEYS[1], ARGV[1])
end

local ttl = redis.call('PTTL', KEYS[1])

return {current, ttl}
"""


class RateLimiter:
    """Manages request rate limiting through Redis."""

    def __init__(self, redis_manager: RedisManager):
        self.redis_manager = redis_manager

    @staticmethod
    def _make_key(name: str, identity: str) -> str:
        identity_hash = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        return f"cozy-player:ratelimit:{name}:{identity_hash}"

    async def enforce(
        self,
        *,
        name: str,
        identity: str,
        requests: int,
        window_seconds: int,
    ) -> None:
        key = self._make_key(name, identity)

        redis = self.redis_manager.get_client()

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

    async def reset(
        self,
        *,
        name: str,
        identity: str,
    ) -> None:
        redis = self.redis_manager.get_client()

        await redis.delete(
            self._make_key(name, identity)
        )


# Application-level instance.
rate_limiter = RateLimiter(redis_manager)


def rate_limit(
    *,
    name: str,
    requests: int,
    window_seconds: int,
    identifier: Callable[[Request], str] | None = None,
    limiter: RateLimiter = rate_limiter,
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

        await limiter.enforce(
            name=name,
            identity=identity,
            requests=requests,
            window_seconds=window_seconds,
        )

    return dependency
