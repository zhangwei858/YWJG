"""共享数据库客户端：asyncpg 连接池 + 审计上下文。

服务差异（search_path）通过 create_database() 工厂注入，
由各服务 shim 持有自己的 db 实例。
"""
from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from typing import Optional

import asyncpg

from .config import get_settings

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, search_path: Optional[str] = None):
        self._pool = None
        self._search_path = search_path

    async def connect(self):
        settings = get_settings()
        kwargs: dict = dict(
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
            user=settings.db_user,
            password=settings.db_password,
            min_size=2,
            max_size=20,
        )
        if self._search_path:
            kwargs["server_settings"] = {"search_path": self._search_path}
        self._pool = await asyncpg.create_pool(**kwargs)
        logger.info(
            "数据库连接池已创建（search_path=%s）",
            self._search_path or "<默认>",
        )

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
        """在事务连接上设置审计上下文（触发器 fn_audit_trigger 读取 app.* 配置）。

        user_name 未显式传入时按 user_id 从 sys_user 自动补全，
        保证审计日志可追溯真实操作人（ISS-1 修复）。
        """
        if not user_name and user_id is not None:
            user_name = await conn.fetchval(
                "SELECT username FROM public.sys_user WHERE id = $1", user_id
            )
        await conn.execute(
            "SELECT set_config('app.user_id', $1, TRUE), "
            "set_config('app.user_name', $2, TRUE), "
            "set_config('app.module', $3, TRUE)",
            str(user_id) if user_id is not None else "",
            user_name or "",
            module or "",
        )


def create_database(search_path: Optional[str] = None) -> Database:
    """工厂：创建绑定服务 search_path 的 Database 实例。

    各服务 shim 调用，例如：
        db = create_database("quota, drg, public")
    """
    return Database(search_path=search_path)
