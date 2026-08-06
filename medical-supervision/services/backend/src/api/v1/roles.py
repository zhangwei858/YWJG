"""角色管理 API。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, success
from ...database import db

router = APIRouter(prefix="/roles")


class RoleCreate(BaseModel):
    """创建角色。"""
    role_code: str = Field(..., max_length=32, description="角色代码")
    role_name: str = Field(..., max_length=64, description="角色名称")
    description: Optional[str] = Field(None, max_length=256)
    level: int = Field(0, ge=0, le=100, description="角色级别")


class RoleUpdate(BaseModel):
    """更新角色（系统预置角色不可改 code）。"""
    role_name: Optional[str] = Field(None, max_length=64)
    description: Optional[str] = Field(None, max_length=256)
    level: Optional[int] = Field(None, ge=0, le=100)


@router.get("")
async def list_roles(
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    rows = await db.fetch(
        """
        SELECT r.id, r.role_code, r.role_name, r.description, r.is_system,
               r.level, r.created_at,
               (SELECT COUNT(*) FROM sys_user u WHERE u.role_id = r.id AND u.is_deleted = 0) AS user_count
        FROM sys_role r
        WHERE r.is_deleted = 0
        ORDER BY r.level DESC, r.id
        """
    )
    return success([
        {
            "id": r["id"],
            "role_code": r["role_code"],
            "role_name": r["role_name"],
            "description": r.get("description"),
            "is_system": r["is_system"],
            "level": r["level"],
            "user_count": r["user_count"],
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ])


@router.post("")
async def create_role(
    req: RoleCreate,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    """创建角色。"""
    # 检查 role_code 唯一性
    exists = await db.fetchval(
        "SELECT id FROM sys_role WHERE role_code = $1 AND is_deleted = 0", req.role_code
    )
    if exists:
        from ...core.exceptions import ConflictError
        raise ConflictError("角色代码已存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role")
        role_id = await conn.fetchval(
            """
            INSERT INTO sys_role (role_code, role_name, description, level, is_system)
            VALUES ($1, $2, $3, $4, 0)
            RETURNING id
            """,
            req.role_code, req.role_name, req.description, req.level,
        )
    return success({"id": role_id}, "角色创建成功")


@router.get("/{role_id}")
async def get_role(
    role_id: int,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    row = await db.fetchrow(
        """
        SELECT r.id, r.role_code, r.role_name, r.description, r.is_system, r.level
        FROM sys_role r WHERE r.id = $1 AND r.is_deleted = 0
        """,
        role_id,
    )
    if row is None:
        raise NotFoundError("角色不存在")

    perms = await db.fetch(
        """
        SELECT p.id, p.perm_code, p.perm_name, p.module
        FROM sys_role_permission rp
        JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE rp.role_id = $1
        ORDER BY p.module, p.sort_order
        """,
        role_id,
    )
    return success({
        "id": row["id"],
        "role_code": row["role_code"],
        "role_name": row["role_name"],
        "description": row.get("description"),
        "is_system": row["is_system"],
        "level": row["level"],
        "permissions": [
            {
                "id": p["id"],
                "perm_code": p["perm_code"],
                "perm_name": p["perm_name"],
                "module": p["module"],
            }
            for p in perms
        ],
    })


@router.put("/{role_id}")
async def update_role(
    role_id: int,
    req: RoleUpdate,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    """更新角色信息（系统预置角色 is_system=1 不允许修改）。"""
    row = await db.fetchrow(
        "SELECT id, is_system FROM sys_role WHERE id = $1 AND is_deleted = 0", role_id
    )
    if row is None:
        raise NotFoundError("角色不存在")
    if row["is_system"] == 1:
        from ...core.exceptions import ValidationError
        raise ValidationError("系统预置角色不可修改")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role")
        await conn.execute(
            """
            UPDATE sys_role
            SET role_name = COALESCE($2, role_name),
                description = COALESCE($3, description),
                level = COALESCE($4, level),
                updated_at = NOW()
            WHERE id = $1 AND is_deleted = 0
            """,
            role_id, req.role_name, req.description, req.level,
        )
    return success(None, "角色已更新")


@router.patch("/{role_id}/permissions")
async def update_permissions(
    role_id: int,
    perm_codes: list[str],
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    """更新角色的权限（全量替换）。"""
    role = await db.fetchval(
        "SELECT id FROM sys_role WHERE id = $1 AND is_deleted = 0", role_id
    )
    if not role:
        raise NotFoundError("角色不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role_permission")
        # 先删除旧权限
        await conn.execute("DELETE FROM sys_role_permission WHERE role_id = $1", role_id)
        # 再插入新权限（用一条 INSERT...SELECT 代替 executemany，避免参数结构问题）
        if perm_codes:
            await conn.execute(
                """
                INSERT INTO sys_role_permission (role_id, perm_id)
                SELECT $1, p.id FROM sys_permission p
                WHERE p.perm_code = ANY($2::text[]) AND p.is_deleted = 0
                ON CONFLICT (role_id, perm_id) DO NOTHING
                """,
                role_id, perm_codes,
            )
    return success(None, "权限已更新")
