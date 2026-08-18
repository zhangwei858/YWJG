"""data-front Redis shim：转发 ywjg_common（调度分布式锁依赖）。"""
from __future__ import annotations

from ywjg_common.redis_client import RedisClient, redis_client

__all__ = ["RedisClient", "redis_client"]
