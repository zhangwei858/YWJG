"""cooperation-main Redis shim：转发 ywjg_common 共享客户端。"""
from __future__ import annotations

from ywjg_common.redis_client import RedisClient, redis_client

__all__ = ["RedisClient", "redis_client"]
