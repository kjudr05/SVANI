"""SVANI — Redis Client"""
import redis.asyncio as aioredis
from app.core.config import settings
import structlog

logger = structlog.get_logger()
redis_client: aioredis.Redis = None


async def init_redis():
    global redis_client
    try:
        redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
        await redis_client.ping()
        logger.info("Redis connected", url=settings.REDIS_URL)
    except Exception as e:
        logger.warning("Redis unavailable — using in-memory fallback", error=str(e))
        redis_client = _MockRedis()


class _MockRedis:
    """In-memory Redis mock for development without Redis."""
    def __init__(self):
        self._store = {}

    async def ping(self): return True
    async def get(self, key): return self._store.get(key)
    async def set(self, key, val, **kw): self._store[key] = val; return True
    async def setex(self, key, ttl, val): self._store[key] = val; return True
    async def delete(self, *keys):
        for k in keys: self._store.pop(k, None)
    async def keys(self, pattern="*"):
        return list(self._store.keys())
