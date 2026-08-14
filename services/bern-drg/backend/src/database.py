from __future__ import annotations
import logging
import asyncpg
from typing import Optional
from .config import get_settings

logger = logging.getLogger(__name__)


class Database:
    def __init__(self):
        self._pool = None

    async def connect(self):
        settings = get_settings()
        self._pool = await asyncpg.create_pool(
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
            user=settings.db_user,
            password=settings.db_password,
            min_size=2,
            max_size=20,
        )
        logger.info("数据库连接池已创建")

    async def disconnect(self):
        if self._pool:
            await self._pool.close()
            logger.info("数据库连接池已关闭")

    @property
    def pool(self):
        if self._pool is None:
            raise RuntimeError("数据库未连接")
        return self._pool

    async def fetch(self, query, *args):
        async with self._pool.acquire() as conn:
            return await conn.fetch(query, *args)

    async def fetchrow(self, query, *args):
        async with self._pool.acquire() as conn:
            return await conn.fetchrow(query, *args)

    async def fetchval(self, query, *args, column=0):
        async with self._pool.acquire() as conn:
            return await conn.fetchval(query, *args, column=column)

    async def execute(self, query, *args):
        async with self._pool.acquire() as conn:
            return await conn.execute(query, *args)


db = Database()
