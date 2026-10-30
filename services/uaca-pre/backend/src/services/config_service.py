"""系统配置管理服务。

设计稿第6轮 §三 系统配置 API。
所有 SQL 走原生参数化查询，禁止 ORM。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.audit_context import apply_audit_session
from ..core.exceptions import NotFoundError
from ..database import db
from ..sql import config as config_sql

logger = logging.getLogger(__name__)


async def list_configs(category: str | None = None) -> list[dict]:
    """配置列表。"""
    where = "c.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if category:
        where += f" AND c.category = ${idx}"; args.append(category); idx += 1

    rows = await db.fetch(
        config_sql.CONFIG_LIST.format(where=where),
        *args,
    )
    return [
        {
            "id": r["id"],
            "config_key": r["config_key"],
            "config_value": r["config_value"],
            "category": r["category"],
            "description": r["description"] or "",
            "updated_by": r["updated_by"],
            "updater_name": r["updater_name"] or "",
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def update_config(key: str, req_value: str, operator_id: int) -> dict:
    """更新配置值。"""
    existing = await db.fetchrow(config_sql.CONFIG_BY_KEY, key)
    if not existing:
        raise NotFoundError(f"配置项不存在: {key}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_config")
        await apply_audit_session(conn)
        await conn.execute(
            config_sql.CONFIG_VALUE_UPDATE,
            req_value, operator_id, key,
        )
    logger.info("系统配置更新: key=%s", key)
    return {"config_key": key, "config_value": req_value}
