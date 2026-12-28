
import json
from typing import Any

from app.infrastructure.redis import get_redis


async def cache_get(key: str) -> Any | None:
    redis = get_redis()

    value = await redis.get(key)

    if value is None:
        return None

    return json.loads(value)


async def cache_set(
    key: str,
    value: Any,
    ttl: int = 300,
) -> None:
    redis = get_redis()

    serialized = json.dumps(value)

    await redis.set(
        key,
        serialized,
        ex=ttl,
    )


async def cache_delete(key: str) -> None:
    redis = get_redis()

    await redis.delete(key)


async def cache_delete_pattern(pattern: str) -> None:
    redis = get_redis()

    # Scan avoids blocking Redis with the KEYS command.
    async for key in redis.scan_iter(match=pattern, count=100):
        await redis.delete(key)
