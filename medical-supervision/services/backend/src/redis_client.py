"""Redis 客户端：Demo 阶段可选，未启用时使用内存 fallback。"""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)


class MemoryBackend:
    """内存字典作为 Redis fallback（仅 Demo 阶段使用，进程重启失效）。"""

    def __init__(self) -> None:
        self._store: dict[str, tuple[Any, float | None]] = {}

    def _expire_key(self, key: str) -> bool:
        """检查并清理过期键，返回键是否仍有效。"""
        item = self._store.get(key)
        if item is None:
            return False
        value, expire_at = item
        if expire_at is not None and time.time() > expire_at:
            self._store.pop(key, None)
            return False
        return True

    async def get(self, key: str) -> Optional[Any]:
        if not self._expire_key(key):
            return None
        return self._store[key][0]

    async def set(self, key: str, value: Any, expire: Optional[int] = None) -> None:
        expire_at = (time.time() + expire) if expire else None
        self._store[key] = (value, expire_at)

    async def delete(self, key: str) -> bool:
        return self._store.pop(key, None) is not None

    async def exists(self, key: str) -> bool:
        return self._expire_key(key)


class RedisClient:
    """Redis 客户端封装：启用时连真实 Redis，否则用 MemoryBackend。"""

    def __init__(self) -> None:
        self._redis: Any = None
        self._fallback: MemoryBackend = MemoryBackend()
        self._enabled: bool = False

    async def connect(self) -> None:
        from .config import get_settings

        settings = get_settings()
        if not settings.redis_enabled:
            logger.warning("Redis 未启用，使用内存 fallback（仅 Demo 适用）")
            self._enabled = False
            return

        try:
            import redis.asyncio as aioredis

            self._redis = aioredis.from_url(
                f"redis://{':' + settings.redis_password + '@' if settings.redis_password else ''}"
                f"{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
                decode_responses=True,
            )
            await self._redis.ping()
            self._enabled = True
            logger.info("Redis 已连接: %s:%s", settings.redis_host, settings.redis_port)
        except Exception as e:
            logger.warning("Redis 连接失败，降级到内存 fallback: %s", e)
            self._enabled = False
            self._redis = None

    async def disconnect(self) -> None:
        if self._redis is not None:
            await self._redis.close()
            self._redis = None

    async def get(self, key: str) -> Optional[Any]:
        if self._enabled and self._redis is not None:
            return await self._redis.get(key)
        return await self._fallback.get(key)

    async def set(self, key: str, value: Any, expire: Optional[int] = None) -> None:
        if self._enabled and self._redis is not None:
            if expire:
                await self._redis.set(key, value, ex=expire)
            else:
                await self._redis.set(key, value)
        else:
            await self._fallback.set(key, value, expire)

    async def delete(self, key: str) -> bool:
        if self._enabled and self._redis is not None:
            return bool(await self._redis.delete(key))
        return await self._fallback.delete(key)

    async def exists(self, key: str) -> bool:
        if self._enabled and self._redis is not None:
            return bool(await self._redis.exists(key))
        return await self._fallback.exists(key)


# 全局 Redis 实例
redis_client = RedisClient()
