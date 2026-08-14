from __future__ import annotations
import logging
import redis.asyncio as redis
from typing import Optional
from .config import get_settings

logger = logging.getLogger(__name__)


class RedisClient:
    def __init__(self):
        self._client = None

    async def connect(self):
        settings = get_settings()
        if not settings.redis_enabled:
            logger.warning("Redis 未启用（REDIS_ENABLED=false），跳过连接")
            return
        self._client = redis.Redis(host=settings.redis_host, port=settings.redis_port, password=settings.redis_password, decode_responses=True)
        await self._client.ping()
        logger.info("Redis 连接已建立")

    async def disconnect(self):
        if self._client:
            await self._client.close()
            self._client = None
            logger.info("Redis 连接已关闭")

    @property
    def client(self):
        if self._client is None:
            raise RuntimeError("Redis 未连接")
        return self._client

    async def get(self, key):
        if self._client is None:
            return None
        return await self._client.get(key)

    async def set(self, key, value, expire=None):
        if self._client is None:
            return
        if expire:
            await self._client.setex(key, expire, value)
        else:
            await self._client.set(key, value)

    async def delete(self, key):
        if self._client is None:
            return
        await self._client.delete(key)


redis_client = RedisClient()
