"""字典管理服务。

修复记录（2026-10-28 代码审核批次）：
- UACA-P1C [P1] 软删+唯一索引冲突：删除置 deleted_at=id（V5 迁移唯一键改为
  (dict_code, dict_value, deleted_at)），删除后重建同值不再 500；
  INSERT/UPDATE 捕获 IntegrityError 转 ConflictError（并发撞键不再 500）
"""
from __future__ import annotations

import logging
from typing import Any, Optional

import aiomysql

from ..core.audit_context import apply_audit_session
from ..core.exceptions import ConflictError, NotFoundError
from ..database import db
from ..schemas.system_management import DictItemCreate, DictItemUpdate
from ..sql import dict as dict_sql

logger = logging.getLogger(__name__)


async def list_dicts() -> list[dict]:
    rows = await db.fetch(dict_sql.DICT_CODE_LIST)
    return [{"dict_code": r["dict_code"], "item_count": r["item_count"]} for r in rows]


async def list_dict_items(dict_code: str) -> list[dict]:
    rows = await db.fetch(dict_sql.DICT_ITEM_LIST, dict_code)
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
    exists = await db.fetchval(dict_sql.DICT_ITEM_EXISTS, req.dict_code, req.dict_value)
    if exists:
        raise ConflictError(f"字典项已存在: {req.dict_code}={req.dict_value}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        await apply_audit_session(conn)
        try:
            new_id = await conn.insert(
                dict_sql.DICT_ITEM_INSERT,
                req.dict_code, req.dict_value, req.dict_label,
                req.parent_code, req.sort_order, req.remark,
            )
        except aiomysql.IntegrityError:
            # UACA-P1C：并发创建撞唯一键（uk_dict_item_code_value 含 deleted_at）不再 500
            raise ConflictError(f"字典项已存在: {req.dict_code}={req.dict_value}")
        row = await conn.fetchrow(dict_sql.DICT_ITEM_BRIEF_BY_ID, new_id)
    logger.info("字典项创建: id=%s code=%s value=%s", row["id"], req.dict_code, req.dict_value)
    return {"id": row["id"], "dict_code": row["dict_code"], "dict_value": row["dict_value"]}


async def update_dict_item(item_id: int, req: DictItemUpdate, operator_id: int) -> dict:
    existing = await db.fetchrow(dict_sql.DICT_ITEM_BY_ID, item_id)
    if not existing:
        raise NotFoundError("字典项不存在")

    # UACA-023：dict_value 可修改，但需保证组内唯一
    new_value = req.dict_value
    if new_value is not None and new_value != existing["dict_value"]:
        dup = await db.fetchval(
            dict_sql.DICT_VALUE_DUP, existing["dict_code"], new_value, item_id,
        )
        if dup:
            raise ConflictError(f"字典项已存在: {existing['dict_code']}={new_value}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        await apply_audit_session(conn)
        try:
            await conn.execute(
                dict_sql.DICT_ITEM_UPDATE,
                req.dict_label, new_value, req.parent_code, req.sort_order,
                req.remark, req.is_active, item_id,
            )
        except aiomysql.IntegrityError:
            # UACA-P1C：并发修改 dict_value 撞唯一键不再 500
            raise ConflictError(f"字典项已存在: {existing['dict_code']}={new_value}")
    logger.info("字典项更新: id=%s", item_id)
    return {"id": item_id}


async def delete_dict_item(item_id: int, operator_id: int) -> dict:
    existing = await db.fetchrow(dict_sql.DICT_ITEM_BY_ID, item_id)
    if not existing:
        raise NotFoundError("字典项不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        await apply_audit_session(conn)
        # dict_item 没有 updated_by 列：操作人由审计上下文 @app_user_id 记录
        # UACA-P1C：软删置 deleted_at=id（与 sys_user 同策略），让出唯一键组合位
        await conn.execute(dict_sql.DICT_ITEM_SOFT_DELETE, item_id)
    logger.info("字典项删除: id=%s", item_id)
    return {"id": item_id}
