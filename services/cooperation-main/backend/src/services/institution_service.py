"""机构服务：CRUD + 当前用户所属机构查询。"""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Optional

from ..database import db
from ..schemas.institution import InstitutionCreate, InstitutionUpdate
from ..sql import institutions as sql

logger = logging.getLogger(__name__)

# 审计触发器额外读取的请求上下文会话变量（CM-010）
_REQUEST_CTX_VARS = ("@app_ip", "@app_ua", "@app_url", "@app_method", "@app_user_role")


async def list_institutions() -> list[dict]:
    """获取所有启用的机构列表。"""
    rows = await db.fetch(sql.INSTITUTION_LIST)
    return [dict(r) for r in rows]


async def get_institution(institution_id: int) -> dict | None:
    """获取单个机构详情。"""
    row = await db.fetchrow(sql.INSTITUTION_GET, institution_id)
    return dict(row) if row else None


async def _set_request_context(conn, request_ctx: Optional[dict[str, str]]) -> None:
    """设置审计触发器使用的请求上下文会话变量（CM-010）。

    事件结束后必须复位，防止连接回池后残留污染后续写的审计记录。
    """
    ctx = request_ctx or {}
    pos = {
        "@app_ip": ctx.get("ip"),
        "@app_ua": ctx.get("ua"),
        "@app_url": ctx.get("url"),
        "@app_method": ctx.get("method"),
        "@app_user_role": ctx.get("role"),
    }
    await conn.execute(
        "SET " + ", ".join(f"{k} = ${i + 1}" for i, k in enumerate(pos)),
        *pos.values(),
    )


async def _run_write(
    operator_id: int,
    request_ctx: Optional[dict[str, str]],
    write: Callable[[Any], Awaitable],
):
    """在事务内写审计上下文并执行写入（CM-009：补齐真实操作人）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "institution")
        await _set_request_context(conn, request_ctx)
        try:
            result = await write(conn)
        finally:
            await conn.execute(
                "SET " + ", ".join(f"{k} = NULL" for k in _REQUEST_CTX_VARS)
            )
    return result


async def create_institution(
    data: InstitutionCreate, created_by: int,
    request_ctx: Optional[dict[str, str]] = None,
) -> dict:
    """创建机构。"""
    # CM-005: 唯一性校验含软删除行（库级 UNIQUE 不区分 is_deleted，口径须一致）
    existing = await db.fetchrow(sql.INSTITUTION_EXISTS_BY_CODE, data.org_code)
    if existing:
        from ..core.exceptions import ValidationError
        if existing["is_deleted"]:
            raise ValidationError(
                f"机构编码 {data.org_code} 已被历史机构占用，不可重复使用"
            )
        raise ValidationError(f"机构编码 {data.org_code} 已存在")

    async def _do_insert(conn):
        return await conn.insert(
            sql.INSTITUTION_INSERT,
            data.org_code, data.org_name, data.org_level, data.org_type,
            data.bed_count, data.contact_phone, data.address,
            data.logo_url, data.status, created_by,
        )

    new_id = await _run_write(created_by, request_ctx, _do_insert)
    row = await db.fetchrow(sql.INSTITUTION_GET, new_id)
    return dict(row)


async def update_institution(
    institution_id: int, data: InstitutionUpdate, updated_by: int,
    request_ctx: Optional[dict[str, str]] = None,
) -> dict:
    """更新机构。"""

    async def _do_update(conn):
        result = await conn.execute(
            sql.INSTITUTION_UPDATE,
            institution_id,
            data.org_name, data.org_level, data.org_type,
            data.bed_count, data.contact_phone, data.address,
            data.logo_url, data.status, updated_by,
        )
        if result == "UPDATE 0":
            from ..core.exceptions import NotFoundError
            raise NotFoundError("机构不存在")
        return result

    await _run_write(updated_by, request_ctx, _do_update)
    row = await db.fetchrow(sql.INSTITUTION_GET, institution_id)
    return dict(row)


async def delete_institution(
    institution_id: int, updated_by: int,
    request_ctx: Optional[dict[str, str]] = None,
) -> bool:
    """软删除机构。"""

    async def _do_delete(conn):
        result = await conn.execute(sql.INSTITUTION_SOFT_DELETE, institution_id, updated_by)
        return result == "UPDATE 1"

    return await _run_write(updated_by, request_ctx, _do_delete)


async def get_user_current_org(user_id: int) -> dict | None:
    """获取当前用户所属机构。

    CM-014: 用户 org_id 悬挂（指向不存在/已删除机构）不再静默兜底为
    "第一个启用机构"——保留兜底会随新机构创建改变悬挂用户的归属口径。
    """
    row = await db.fetchrow(
        """
        SELECT i.id, i.org_code, i.org_name, i.org_level, i.org_type,
               i.bed_count, i.logo_url
        FROM sys_user u
        LEFT JOIN institution i ON u.org_id = i.id AND i.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        user_id,
    )
    if row and row["id"]:
        return dict(row)

    # 用户未分配机构或机构悬挂：返回 None（由上层按"未选择机构"处理）
    if row:
        user_row = await db.fetchrow(
            "SELECT org_id FROM sys_user WHERE id = $1", user_id
        )
        if user_row and user_row["org_id"]:
            logger.warning(
                "用户 %s 的 org_id=%s 指向不存在/已删除的机构（悬挂），按未选机构返回",
                user_id, user_row["org_id"],
            )
    return None
