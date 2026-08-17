"""共享 Redis 客户端：连接管理 + 未启用时进程内存降级。

AUTH-01/02 降级：Redis 未启用时的进程内存存储 key -> (value, expire_at)，
get/set/delete 语义与 Redis 一致，保证 refresh 白名单与 logout 吊销
在单进程内可用（多 worker / 多实例必须启用 Redis）。
"""
from __future__ import annotations
import logging
import time
from typing import Optional

import redis.asyncio as redis

from .config import get_settings

logger = logging.getLogger(__name__)


class RedisClient:
    def __init__(self):
        self._client = None
        # 内存降级存储：key -> (value, expire_at)；expire_at=0 表示永不过期
        self._memory: dict[str, tuple[str, float]] = {}

    async def connect(self):
        settings = get_settings()
        if not settings.redis_enabled:
            logger.warning("Redis 未启用（REDIS_ENABLED=false），降级为进程内存存储")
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

    def _mem_get(self, key: str) -> Optional[str]:
        item = self._memory.get(key)
        if item is None:
            return None
        value, expire_at = item
        if expire_at and time.time() >= expire_at:
            self._memory.pop(key, None)
            return None
        return value

    async def get(self, key):
        if self._client is None:
            return self._mem_get(key)
        return await self._client.get(key)

    async def set(self, key, value, expire=None):
        if self._client is None:
            self._memory[key] = (value, time.time() + expire if expire else 0.0)
            return
        if expire:
            await self._client.setex(key, expire, value)
        else:
            await self._client.set(key, value)

    async def delete(self, key):
        if self._client is None:
            self._memory.pop(key, None)
            return
        await self._client.delete(key)


redis_client = RedisClient()
