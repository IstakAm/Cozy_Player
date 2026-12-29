
from redis.asyncio import Redis

from app.core.config import settings


class RedisManager:
    """Manages the lifecycle of the application's Redis connection."""

    def __init__(
        self,
        redis_url: str | None = None,
        max_connections: int = 20,
        socket_connect_timeout: int = 5,
        socket_timeout: int = 5,
    ):
        self.redis_url = redis_url
        self.max_connections = max_connections
        self.socket_connect_timeout = socket_connect_timeout
        self.socket_timeout = socket_timeout

        self._client: Redis | None = None

    async def connect(self) -> None:
        if self._client is not None:
            return

        self._client = Redis.from_url(
            self.redis_url or settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=self.max_connections,
            socket_connect_timeout=self.socket_connect_timeout,
            socket_timeout=self.socket_timeout,
        )

        try:
            await self._client.ping()
        except Exception:
            await self._client.aclose()
            self._client = None
            raise

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def get_client(self) -> Redis:
        if self._client is None:
            raise RuntimeError(
                "RedisManager has not been connected"
            )

        return self._client


# Application-level manager.
redis_manager = RedisManager()


