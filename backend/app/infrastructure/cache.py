
import json
from typing import Any

from app.infrastructure.redis import RedisManager


class CacheService:
    """Provides JSON-based caching operations through Redis."""

    def __init__(self, redis_manager: RedisManager):
        self.redis_manager = redis_manager

    async def get(self, key: str) -> Any | None:
        redis = self.redis_manager.get_client()

        value = await redis.get(key)

        if value is None:
            return None

        return json.loads(value)

    async def set(
        self,
        key: str,
        value: Any,
        ttl: int = 300,
    ) -> None:
        redis = self.redis_manager.get_client()

        serialized = json.dumps(value)

        await redis.set(
            key,
            serialized,
            ex=ttl,
        )

    async def delete(self, key: str) -> None:
        redis = self.redis_manager.get_client()

        await redis.delete(key)

    async def delete_pattern(self, pattern: str) -> None:
        redis = self.redis_manager.get_client()

        # Scan avoids blocking Redis with the KEYS command.
        async for key in redis.scan_iter(
            match=pattern,
            count=100,
        ):
            await redis.delete(key)
