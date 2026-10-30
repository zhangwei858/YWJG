"""角色管理 API。

修复记录（2026-10-22 审计批次 B3）：
- UACA-004 [P0] 新增 GET /roles/permissions 全量权限清单（权限穿梭框数据源）
- UACA-009 [P1] PATCH /roles/{id}/permissions 校验权限码存在性 + 影响行数，
  非法码 422，不再静默清空角色权限
- UACA-011 [P1] 非管理员只能授予自己拥有的权限；系统内置角色仅超管可改
- UACA-010 [P1] sys_role_permission 变更审计由 V3 迁移触发器落库
- UACA-025 [P2] 补 DELETE /roles/{id}（内置角色、仍被账号引用的角色不可删），
  与前端角色新建/编辑/删除 UI 同批闭环
- UACA-037 [P2] role_code 格式约束（^[a-z][a-z0-9_]*$，2-32 位）+ 名称非空白校验
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ConflictError, ValidationError, PermissionError_, success
from ...database import db

router = APIRouter(prefix="/roles")


class RoleCreate(BaseModel):
    # UACA-037：role_code 需可被权限逻辑稳定识别——小写字母开头、仅 [a-z0-9_]、长度 2-32
    role_code: str = Field(
        ..., min_length=2, max_length=32, pattern=r"^[a-z][a-z0-9_]*$",
        description="角色代码（小写字母开头，仅含小写字母/数字/下划线，2-32 位）",
    )
    role_name: str = Field(..., min_length=1, max_length=64, description="角色名称")
    description: Optional[str] = Field(None, max_length=256)
    level: int = Field(0, ge=0, le=100, description="角色级别")


class RoleUpdate(BaseModel):
    role_name: Optional[str] = Field(None, min_length=1, max_length=64)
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


@router.get("/permissions")
async def list_all_permissions(
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    """全量权限清单（UACA-004/025：角色权限穿梭框数据源）。"""
    rows = await db.fetch(
        """
        SELECT id, perm_code, perm_name, module
        FROM sys_permission
        WHERE is_deleted = 0
        ORDER BY module, sort_order, id
        """
    )
    return success([
        {"id": r["id"], "perm_code": r["perm_code"], "perm_name": r["perm_name"], "module": r["module"]}
        for r in rows
    ])


@router.post("")
async def create_role(
    req: RoleCreate,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    if not req.role_name.strip():
        raise ValidationError("角色名称不能为空白")
    if req.role_code == "admin":
        raise ConflictError("admin 为系统保留角色代码")
    # UACA-005：sys_role.role_code 唯一索引不含 is_deleted，软删除角色仍占位
    existing = await db.fetchrow(
        "SELECT id, is_deleted FROM sys_role WHERE role_code = $1", req.role_code
    )
    if existing:
        if existing["is_deleted"]:
            raise ConflictError(
                f"角色代码 {req.role_code} 已被历史（已删除）角色占用，不可重复使用"
            )
        raise ConflictError("角色代码已存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role")
        role_id = await conn.insert(
            """
            INSERT INTO sys_role (role_code, role_name, description, level, is_system)
            VALUES ($1, $2, $3, $4, 0)
            """,
            req.role_code, req.role_name.strip(), req.description, req.level,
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
    row = await db.fetchrow(
        "SELECT id, is_system FROM sys_role WHERE id = $1 AND is_deleted = 0", role_id
    )
    if row is None:
        raise NotFoundError("角色不存在")
    if row["is_system"] == 1:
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


@router.delete("/{role_id}")
async def delete_role(
    role_id: int,
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    """软删除角色（UACA-025：补齐角色维护闭环）。

    守卫：内置角色不可删；仍有在用账号的角色不可删——
    sys_user 登录查询 INNER JOIN sys_role ON r.is_deleted=0，
    删掉正在被引用的角色会让这些账号瞬间无法登录。
    """
    row = await db.fetchrow(
        "SELECT id, role_code, is_system FROM sys_role WHERE id = $1 AND is_deleted = 0",
        role_id,
    )
    if row is None:
        raise NotFoundError("角色不存在")
    if row["is_system"] == 1:
        raise ValidationError("系统内置角色不可删除")

    bound = await db.fetchval(
        "SELECT COUNT(*) FROM sys_user WHERE role_id = $1 AND is_deleted = 0", role_id
    )
    if bound:
        raise ValidationError(f"该角色仍有 {bound} 个在用账号，请先调整账号角色后再删除")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user.user_id, user.username, "sys_role")
        await conn.execute(
            "UPDATE sys_role SET is_deleted = 1, updated_at = NOW() WHERE id = $1",
            role_id,
        )
        await conn.execute("DELETE FROM sys_role_permission WHERE role_id = $1", role_id)
    return success(None, "角色已删除")


@router.patch("/{role_id}/permissions")
async def update_permissions(
    role_id: int,
    perm_codes: list[str],
    user: CurrentUser = Depends(require_permission("system:role:manage")),
):
    role = await db.fetchrow(
        "SELECT id, is_system FROM sys_role WHERE id = $1 AND is_deleted = 0", role_id
    )
    if not role:
        raise NotFoundError("角色不存在")

    # UACA-011：系统内置角色仅超级管理员可维护权限
    if role["is_system"] == 1 and not user.is_admin:
        raise PermissionError_("系统内置角色仅超级管理员可维护权限")

    # UACA-025 残留：系统内置角色权限不可清空——空清单会让该角色全部账号瞬间失能，
    # 且超管误操作后无界面可回退（非内置角色仍可用 [] 主动清空）
    if role["is_system"] == 1 and not perm_codes:
        raise ValidationError("系统内置角色权限不可清空，请保留该角色必需的权限码")
    # ours 叠加 UACA-P2A：非 admin 提交空列表 = 一键清空任意角色全部权限，
    # 且绕过下方"只能授予自己拥有的权限"校验——直接拒绝（与上方内置角色守卫并存）
    if not perm_codes and not user.is_admin:
        raise ValidationError("不能清空角色权限，请逐项移除后提交")

    if perm_codes:
        # UACA-009：非法权限码直接拒绝（不再静默 INSERT 0 行清空角色）
        rows = await db.fetch(
            "SELECT perm_code FROM sys_permission WHERE is_deleted = 0",
        )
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
        await conn.execute("DELETE FROM sys_role_permission WHERE role_id = $1", role_id)
        if perm_codes:
            # 先 INSERT 再校验影响行数：数量不符即回滚（事务保护）
            status = await conn.execute(
                """
                INSERT IGNORE INTO sys_role_permission (role_id, perm_id)
                SELECT $1, p.id FROM sys_permission p
                WHERE JSON_CONTAINS($2, JSON_QUOTE(p.perm_code)) AND p.is_deleted = 0
                """,
                role_id, perm_codes,
            )
            inserted = int(status.rsplit(" ", 1)[-1]) if status.rsplit(" ", 1)[-1].isdigit() else 0
            if inserted != len(set(perm_codes)):
                raise ValidationError("权限写入数量与请求不符，已回滚")
    return success(None, "权限已更新")
