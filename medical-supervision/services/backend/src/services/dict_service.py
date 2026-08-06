"""字典管理服务。

设计稿第6轮 §三 字典管理 API。
所有 SQL 走原生参数化查询，禁止 ORM。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import ConflictError, NotFoundError
from ..database import db
from ..schemas.system_management import DictItemCreate, DictItemUpdate

logger = logging.getLogger(__name__)


async def list_dicts() -> list[dict]:
    """获取所有字典分组。"""
    rows = await db.fetch(
        """
        SELECT DISTINCT dict_code, COUNT(*) AS item_count
        FROM dict_item
        WHERE is_deleted = 0
        GROUP BY dict_code
        ORDER BY dict_code
        """
    )
    return [{"dict_code": r["dict_code"], "item_count": r["item_count"]} for r in rows]


async def list_dict_items(dict_code: str) -> list[dict]:
    """获取指定字典编码下的所有有效项。"""
    rows = await db.fetch(
        """
        SELECT id, dict_code, dict_value, dict_label, parent_code,
               sort_order, is_active, remark, created_at, updated_at
        FROM dict_item
        WHERE dict_code = $1 AND is_deleted = 0
        ORDER BY sort_order, id
        """,
        dict_code,
    )
    return [
        {
            "id": r["id"],
            "dict_code": r["dict_code"],
            "dict_value": r["dict_value"],
            "dict_label": r["dict_label"],
            "parent_code": r["parent_code"],
            "sort_order": r["sort_order"],
            "is_active": r["is_active"],
            "remark": r["remark"] or "",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def create_dict_item(req: DictItemCreate, operator_id: int) -> dict:
    """新增字典项。"""
    # 唯一性校验
    exists = await db.fetchval(
        "SELECT id FROM dict_item WHERE dict_code = $1 AND dict_value = $2 AND is_deleted = 0",
        req.dict_code, req.dict_value,
    )
    if exists:
        raise ConflictError(f"字典项已存在: {req.dict_code}={req.dict_value}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        row = await conn.fetchrow(
            """
            INSERT INTO dict_item (dict_code, dict_value, dict_label, parent_code, sort_order, remark, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id, dict_code, dict_value, dict_label
            """,
            req.dict_code, req.dict_value, req.dict_label,
            req.parent_code, req.sort_order, req.remark, operator_id,
        )
    logger.info("字典项创建: id=%s code=%s value=%s", row["id"], req.dict_code, req.dict_value)
    return {"id": row["id"], "dict_code": row["dict_code"], "dict_value": row["dict_value"]}


async def update_dict_item(item_id: int, req: DictItemUpdate, operator_id: int) -> dict:
    """更新字典项。"""
    existing = await db.fetchrow(
        "SELECT id, dict_code, dict_value FROM dict_item WHERE id = $1 AND is_deleted = 0",
        item_id,
    )
    if not existing:
        raise NotFoundError("字典项不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        await conn.fetchrow(
            """
            UPDATE dict_item
            SET dict_label = COALESCE($1, dict_label),
                parent_code = COALESCE($2, parent_code),
                sort_order = COALESCE($3, sort_order),
                remark = COALESCE($4, remark),
                is_active = COALESCE($5, is_active),
                updated_at = NOW(),
                updated_by = $6
            WHERE id = $7 AND is_deleted = 0
            RETURNING id
            """,
            req.dict_label, req.parent_code, req.sort_order,
            req.remark, req.is_active, operator_id, item_id,
        )
    logger.info("字典项更新: id=%s", item_id)
    return {"id": item_id}


async def delete_dict_item(item_id: int, operator_id: int) -> dict:
    """软删除字典项。"""
    existing = await db.fetchrow(
        "SELECT id FROM dict_item WHERE id = $1 AND is_deleted = 0",
        item_id,
    )
    if not existing:
        raise NotFoundError("字典项不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        await conn.execute(
            "UPDATE dict_item SET is_deleted = 1, updated_at = NOW(), updated_by = $1 WHERE id = $2",
            operator_id, item_id,
        )
    logger.info("字典项删除: id=%s", item_id)
    return {"id": item_id}
