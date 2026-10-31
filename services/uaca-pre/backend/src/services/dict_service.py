"""字典管理服务。"""
from __future__ import annotations

import logging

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
    # UACA-005：dict_item 的 UNIQUE(dict_code, dict_value) 不含 is_deleted，
    # 软删除项同样占位；查重与库约束同口径，避免撞 1062 冒成 500
    existing = await db.fetchrow(
        dict_sql.DICT_ITEM_EXISTS,
        req.dict_code, req.dict_value,
    )
    if existing:
        if existing["is_deleted"]:
            raise ConflictError(
                f"字典项 {req.dict_code}={req.dict_value} 已被历史（已删除）记录占用，不可重复使用"
            )
        raise ConflictError(f"字典项已存在: {req.dict_code}={req.dict_value}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        new_id = await conn.insert(
            dict_sql.DICT_ITEM_INSERT,
            req.dict_code, req.dict_value, req.dict_label,
            req.parent_code, req.sort_order, req.remark,
        )
        row = await conn.fetchrow(
            dict_sql.DICT_ITEM_BRIEF_BY_ID,
            new_id,
        )
    logger.info("字典项创建: id=%s code=%s value=%s", row["id"], req.dict_code, req.dict_value)
    return {"id": row["id"], "dict_code": row["dict_code"], "dict_value": row["dict_value"]}


async def update_dict_item(item_id: int, req: DictItemUpdate, operator_id: int) -> dict:
    existing = await db.fetchrow(
        dict_sql.DICT_ITEM_BY_ID,
        item_id,
    )
    if not existing:
        raise NotFoundError("字典项不存在")

    # UACA-023：dict_value 可修改，但需保证组内唯一（与库唯一键同口径，含软删除行）
    new_value = req.dict_value
    if new_value is not None and new_value != existing["dict_value"]:
        dup = await db.fetchrow(
            dict_sql.DICT_VALUE_DUP,
            existing["dict_code"], new_value, item_id,
        )
        if dup:
            if dup["is_deleted"]:
                raise ConflictError(
                    f"字典值 {new_value} 已被历史（已删除）记录占用，不可重复使用"
                )
            raise ConflictError(f"字典项已存在: {existing['dict_code']}={new_value}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        await conn.execute(
            dict_sql.DICT_ITEM_UPDATE,
            req.dict_label, new_value, req.parent_code, req.sort_order,
            req.remark, req.is_active, item_id,
        )
    logger.info("字典项更新: id=%s", item_id)
    return {"id": item_id}


async def delete_dict_item(item_id: int, operator_id: int) -> dict:
    existing = await db.fetchrow(
        dict_sql.DICT_ITEM_EXISTS_BY_ID,
        item_id,
    )
    if not existing:
        raise NotFoundError("字典项不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "dict_item")
        # dict_item 没有 updated_by 列：操作人由审计上下文 @app_user_id 记录
        await conn.execute(
            dict_sql.DICT_ITEM_SOFT_DELETE,
            item_id,
        )
    logger.info("字典项删除: id=%s", item_id)
    return {"id": item_id}
