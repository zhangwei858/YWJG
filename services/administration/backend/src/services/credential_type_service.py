"""资质类型配置服务。"""
from __future__ import annotations

from ..core.exceptions import ConflictError, NotFoundError
from ..database import db
from src.schemas.credential import CredentialTypeCreate, CredentialTypeUpdate
from ..sql import credentials as sql


async def list_types() -> list[dict]:
    """查询所有资质类型。"""
    rows = await db.fetch(sql.CRED_TYPE_LIST)
    return [dict(r) for r in rows]


async def create_type(req: CredentialTypeCreate, operator_id: int) -> dict:
    """创建资质类型。"""
    exists = await db.fetchval(sql.CRED_TYPE_EXIST_BY_CODE, req.type_code)
    if exists:
        raise ConflictError("类型代码已存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential_type")
        new_id = await conn.insert(sql.CRED_TYPE_INSERT,
            req.type_code, req.type_name, req.parent_code, req.required_title,
            req.need_training, req.training_doc, req.validity_years,
            req.auto_expire, req.sort_order,
        )
    return {"id": new_id, "type_code": req.type_code}


async def update_type(type_code: str, req: CredentialTypeUpdate, operator_id: int) -> None:
    """更新资质类型。"""
    exists = await db.fetchval(sql.CRED_TYPE_EXIST_BY_CODE, type_code)
    if not exists:
        raise NotFoundError("资质类型不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential_type")
        await conn.execute(sql.CRED_TYPE_UPDATE,
            type_code, req.type_name, req.required_title, req.need_training,
            req.training_doc, req.validity_years, req.auto_expire,
            req.sort_order, req.is_active,
        )
