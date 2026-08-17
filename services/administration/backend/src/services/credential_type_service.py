"""资质类型配置服务。"""
from __future__ import annotations

from ..core.exceptions import ConflictError, NotFoundError
from ..database import db
from src.schemas.credential import CredentialTypeCreate, CredentialTypeUpdate


async def list_types() -> list[dict]:
    """查询所有资质类型。"""
    rows = await db.fetch(
        """
        SELECT id, type_code, type_name, parent_code, required_title,
               need_training, training_doc, validity_years, auto_expire,
               sort_order, is_active
        FROM t_admin_cred_type
        WHERE is_deleted = 0
        ORDER BY sort_order, id
        """
    )
    return [dict(r) for r in rows]


async def create_type(req: CredentialTypeCreate, operator_id: int) -> dict:
    """创建资质类型。"""
    exists = await db.fetchval(
        "SELECT id FROM t_admin_cred_type WHERE type_code = $1 AND is_deleted = 0",
        req.type_code,
    )
    if exists:
        raise ConflictError("类型代码已存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential_type")
        new_id = await conn.fetchval(
            """
            INSERT INTO t_admin_cred_type (
                type_code, type_name, parent_code, required_title,
                need_training, training_doc, validity_years, auto_expire, sort_order
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING id
            """,
            req.type_code, req.type_name, req.parent_code, req.required_title,
            req.need_training, req.training_doc, req.validity_years,
            req.auto_expire, req.sort_order,
        )
    return {"id": new_id, "type_code": req.type_code}


async def update_type(type_code: str, req: CredentialTypeUpdate, operator_id: int) -> None:
    """更新资质类型。"""
    exists = await db.fetchval(
        "SELECT id FROM t_admin_cred_type WHERE type_code = $1 AND is_deleted = 0",
        type_code,
    )
    if not exists:
        raise NotFoundError("资质类型不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential_type")
        await conn.execute(
            """
            UPDATE t_admin_cred_type
            SET type_name = COALESCE($2, type_name),
                required_title = COALESCE($3, required_title),
                need_training = COALESCE($4, need_training),
                training_doc = COALESCE($5, training_doc),
                validity_years = COALESCE($6, validity_years),
                auto_expire = COALESCE($7, auto_expire),
                sort_order = COALESCE($8, sort_order),
                is_active = COALESCE($9, is_active),
                updated_at = NOW()
            WHERE type_code = $1 AND is_deleted = 0
            """,
            type_code, req.type_name, req.required_title, req.need_training,
            req.training_doc, req.validity_years, req.auto_expire,
            req.sort_order, req.is_active,
        )
