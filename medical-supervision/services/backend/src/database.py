"""数据库连接管理：asyncpg 连接池。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional

import asyncpg
from asyncpg.exceptions import PostgresError

from .config import Settings, get_settings

logger = logging.getLogger(__name__)


class Database:
    """asyncpg 连接池封装。所有 SQL 走原生参数化查询，禁止 ORM。"""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._pool: Optional[asyncpg.Pool] = None

    async def connect(self) -> None:
        """初始化连接池。"""
        if self._pool is not None:
            return
        self._pool = await asyncpg.create_pool(
            host=self._settings.db_host,
            port=self._settings.db_port,
            database=self._settings.db_name,
            user=self._settings.db_user,
            password=self._settings.db_password,
            min_size=self._settings.db_pool_min,
            max_size=self._settings.db_pool_max,
            command_timeout=30,
        )
        logger.info(
            "数据库连接池已建立: %s@%s:%s/%s",
            self._settings.db_user,
            self._settings.db_host,
            self._settings.db_port,
            self._settings.db_name,
        )

    async def disconnect(self) -> None:
        """关闭连接池。"""
        if self._pool is None:
            return
        await self._pool.close()
        self._pool = None
        logger.info("数据库连接池已关闭")

    @property
    def pool(self) -> asyncpg.Pool:
        if self._pool is None:
            raise RuntimeError("数据库连接池未初始化，请先调用 connect()")
        return self._pool

    @asynccontextmanager
    async def acquire(self) -> AsyncIterator[asyncpg.Connection]:
        """获取连接（上下文管理）。"""
        async with self.pool.acquire() as conn:
            yield conn

    async def fetch(self, sql: str, *args: Any) -> list[asyncpg.Record]:
        """查询多行。"""
        async with self.acquire() as conn:
            return await conn.fetch(sql, *args)

    async def fetchrow(self, sql: str, *args: Any) -> Optional[asyncpg.Record]:
        """查询单行。"""
        async with self.acquire() as conn:
            return await conn.fetchrow(sql, *args)

    async def fetchval(self, sql: str, *args: Any) -> Any:
        """查询单值。"""
        async with self.acquire() as conn:
            return await conn.fetchval(sql, *args)

    async def execute(self, sql: str, *args: Any) -> str:
        """执行写操作（INSERT/UPDATE/DELETE），返回状态字符串。"""
        async with self.acquire() as conn:
            return await conn.execute(sql, *args)

    async def execute_many(self, sql: str, args_list: list[tuple]) -> None:
        """批量执行。"""
        async with self.acquire() as conn:
            await conn.executemany(sql, args_list)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[asyncpg.Connection]:
        """事务上下文（自动提交/回滚）。"""
        async with self.acquire() as conn:
            async with conn.transaction():
                yield conn

    async def set_user_context(
        self,
        conn: asyncpg.Connection,
        user_id: int | None,
        user_name: str | None,
        module: str | None,
    ) -> None:
        """注入审计触发器上下文（app.user_id / app.user_name / app.module）。

        使用 set_config() 函数而非 SET LOCAL，因为 SET LOCAL 不支持参数化占位符。
        参数通过 $1 传递，避免 SQL 注入风险。
        """
        await conn.execute(
            "SELECT set_config('app.user_id', $1, true)",
            str(user_id) if user_id else "",
        )
        await conn.execute(
            "SELECT set_config('app.user_name', $1, true)",
            user_name if user_name else "",
        )
        await conn.execute(
            "SELECT set_config('app.module', $1, true)", module if module else ""
        )


# 全局数据库实例
db = Database(get_settings())
