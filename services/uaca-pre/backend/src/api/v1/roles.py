"""角色管理 API。

修复记录（2026-10-22 审计批次 B3）：
- UACA-004 [P0] 新增 GET /roles/permissions 全量权限清单（权限穿梭框数据源）
- UACA-009 [P1] PATCH /roles/{id}/permissions 校验权限码存在性 + 影响行数，
  非法码 422，不再静默清空角色权限
- UACA-011 [P1] 非管理员只能授予自己拥有的权限；系统内置角色仅超管可改
- UACA-010 [P1] sys_role_permission 变更审计由 V3 迁移触发器落库
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.audit_context import apply_audit_session
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ConflictError, ValidationError, PermissionError_, success
from ...database import db
from ...sql import roles as role_sql

router = APIRouter(prefix="/roles")


class RoleCreate(BaseModel):
    role_code: str = Field(..., max_length=32, description="角色代码")
    role_name: str = Field(..., max_length=64, description="角色名称")
    description: Optional[str] = Field(None, max_length=256)
    level: int = Field(0, ge=0, le=100, description="角色级别")


class RoleUpdate(BaseModel):
    role_name: Optional[str] = Field(None, max_length=64)
    description: Optional[str] = Field(None, max_length=256)
    level: Optional[int] = Field(None, ge=0, le=100)


@router.get("")
async def list_roles(
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    rows = await db.fetch(role_sql.ROLE_LIST)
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


@router.get("/permissions")
async def list_all_permissions(
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    """全量权限清单（UACA-004/025：角色权限穿梭框数据源）。"""
    rows = await db.fetch(role_sql.PERMISSION_ALL)
    return success([
        {"id": r["id"], "perm_code": r["perm_code"], "perm_name": r["perm_name"], "module": r["module"]}
        for r in rows
    ])


@router.post("")
async def create_role(
    req: RoleCreate,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    if not req.role_code.strip():
        raise ValidationError("角色代码不能为空")
    if req.role_code == "admin":
        raise ConflictError("admin 为系统保留角色代码")
    exists = await db.fetchval(role_sql.ROLE_CODE_TAKEN, req.role_code)
    if exists:
        raise ConflictError("角色代码已存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role")
        await apply_audit_session(conn, user.role_name)
        role_id = await conn.insert(
            role_sql.ROLE_INSERT,
            req.role_code, req.role_name, req.description, req.level,
        )
    return success({"id": role_id}, "角色创建成功")


@router.get("/{role_id}")
async def get_role(
    role_id: int,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    row = await db.fetchrow(role_sql.ROLE_BY_ID_BRIEF, role_id)
    if row is None:
        raise NotFoundError("角色不存在")

    perms = await db.fetch(role_sql.ROLE_PERMS, role_id)
    return success({
        "id": row["id"],
        "role_code": row["role_code"],
        "role_name": row["role_name"],
        "description": row.get("description"),
        "is_system": row["is_system"],
        "level": row["level"],
        "permissions": [
            {"id": p["id"], "perm_code": p["perm_code"], "perm_name": p["perm_name"], "module": p["module"]}
            for p in perms
        ],
    })


@router.put("/{role_id}")
async def update_role(
    role_id: int,
    req: RoleUpdate,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    row = await db.fetchrow(role_sql.ROLE_ID_SYSTEM, role_id)
    if row is None:
        raise NotFoundError("角色不存在")
    if row["is_system"] == 1:
        raise ValidationError("系统预置角色不可修改")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role")
        await apply_audit_session(conn, user.role_name)
        await conn.execute(
            role_sql.ROLE_UPDATE,
            role_id, req.role_name, req.description, req.level,
        )
    return success(None, "角色已更新")


@router.patch("/{role_id}/permissions")
async def update_permissions(
    role_id: int,
    perm_codes: list[str],
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    role = await db.fetchrow(role_sql.ROLE_ID_SYSTEM, role_id)
    if not role:
        raise NotFoundError("角色不存在")

    # UACA-011：系统内置角色仅超级管理员可维护权限
    if role["is_system"] == 1 and not user.is_admin:
        raise PermissionError_("系统内置角色仅超级管理员可维护权限")

    # UACA-P2A（2026-10-28 审核）：非 admin 提交空列表 = 一键清空任意角色全部权限，
    # 且绕过下方"只能授予自己拥有的权限"校验——直接拒绝；admin 仍可整表清空
    if not perm_codes and not user.is_admin:
        raise ValidationError("不能清空角色权限，请逐项移除后提交")

    if perm_codes:
        # UACA-009：非法权限码直接拒绝（不再静默 INSERT 0 行清空角色）
        rows = await db.fetch(role_sql.PERMISSION_ALL_CODES)
        known = {r["perm_code"] for r in rows}
        unknown = [c for c in perm_codes if c not in known]
        if unknown:
            raise ValidationError(
                f"以下权限码不存在: {', '.join(unknown)}",
                details={"invalid_perm_codes": unknown},
            )
        # UACA-011：非超管只能授予自己拥有的权限
        if not user.is_admin:
            missing = [c for c in perm_codes if c not in user.permissions]
            if missing:
                raise PermissionError_(f"无权授予以下权限: {', '.join(missing)}")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role_permission")
        await apply_audit_session(conn, user.role_name)
        await conn.execute(role_sql.ROLE_PERM_DELETE, role_id)
        if perm_codes:
            # 先 INSERT 再校验影响行数：数量不符即回滚（事务保护）
            status = await conn.execute(
                role_sql.ROLE_PERM_INSERT,
                role_id, perm_codes,
            )
            inserted = int(status.rsplit(" ", 1)[-1]) if status.rsplit(" ", 1)[-1].isdigit() else 0
            if inserted != len(set(perm_codes)):
                raise ValidationError("权限写入数量与请求不符，已回滚")
    return success(None, "权限已更新")
