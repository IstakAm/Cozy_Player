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


def rate_limit(
    *,
    name: str,
    requests: int,
    window_seconds: int,
):
    async def dependency(request: Request) -> None:
        client_ip = (
            request.client.host
            if request.client
            else "unknown"
        )

        key = f"cozy-player:ratelimit:{name}:{client_ip}"

        redis = get_redis()

        current, ttl = await redis.eval(
            RATE_LIMIT_SCRIPT,
            1,
            key,
            window_seconds * 1000,
        )

        if current > requests:
            retry_after = max(1, ceil(ttl / 1000))

            raise HTTPException(
                status_code=429,
                detail="Too many requests",
                headers={
                    "Retry-After": str(retry_after),
                },
            )

    return dependency