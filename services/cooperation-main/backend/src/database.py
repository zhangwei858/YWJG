from __future__ import annotations
import logging
from contextlib import asynccontextmanager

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

    @asynccontextmanager
    async def transaction(self):
        """事务上下文：自动获取连接并开启事务，异常时回滚。"""
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                yield conn

    async def set_user_context(self, conn, user_id: Optional[int],
                               user_name: Optional[str] = None,
                               module: Optional[str] = None) -> None:
        """在事务连接上设置审计上下文（触发器 fn_audit_trigger 读取 app.* 配置）。"""
        await conn.execute(
            "SELECT set_config('app.user_id', $1, TRUE), "
            "set_config('app.user_name', $2, TRUE), "
            "set_config('app.module', $3, TRUE)",
            str(user_id) if user_id is not None else "",
            user_name or "",
            module or "",
        )


db = Database()
