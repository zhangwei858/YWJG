"""用户服务。"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..core.security import get_aes, hash_password, verify_password
from ..database import db
from ..redis_client import redis_client
from ..schemas.login import UserInfo
from ..schemas.user import UserCreate, UserOut, UserUpdate

logger = logging.getLogger(__name__)


async def _revoke_refresh_tokens(user_id: int) -> None:
    """吊销该用户全部 refresh token：bump 令牌世代（rt-epoch:{uid}）。

    所有服务的 auth_service 在 refresh 时校验世代，不一致即拒绝。
    """
    current = await redis_client.get(f"rt-epoch:{user_id}")
    await redis_client.set(f"rt-epoch:{user_id}", str(int(current or 0) + 1))


async def build_user_info(row: Any, perms: list[str]) -> UserInfo:
    """从数据库行构造 UserInfo。"""
    return UserInfo(
        id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_code=row["role_code"],
        role_name=row["role_name"],
        permissions=perms,
        dept_id=row.get("dept_id"),
        dept_name=row.get("dept_name"),
        org_id=row.get("org_id"),
        org_name=row.get("org_name"),
        org_level=row.get("org_level"),
        org_type=row.get("org_type"),
        org_bed_count=row.get("org_bed_count"),
        org_logo_url=row.get("org_logo_url"),
    )


def _row_to_user_out(row: Any, decrypt: bool = False) -> UserOut:
    """数据库行 → UserOut（脱敏）。"""
    aes = get_aes() if decrypt else None
    phone = None
    if row.get("phone_encrypted") and aes:
        try:
            phone = aes.mask_phone(aes.decrypt(row["phone_encrypted"]))
        except Exception:
            phone = "****"
    return UserOut(
        id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_id=row["role_id"],
        role_code=row.get("role_code"),
        role_name=row.get("role_name"),
        dept_id=row.get("dept_id"),
        dept_name=row.get("dept_name"),
        phone=phone,
        email=row.get("email"),
        status=row["status"],
        last_login_at=row.get("last_login_at"),
        password_expired_at=row.get("password_expired_at"),
        created_at=row.get("created_at"),
    )


async def list_users(
    page: int = 1,
    page_size: int = 20,
    keyword: Optional[str] = None,
    role_id: Optional[int] = None,
    status: Optional[int] = None,
) -> dict:
    """用户分页列表。"""
    where = ["u.is_deleted = 0"]
    args: list[Any] = []
    idx = 1
    if keyword:
        where.append(f"(u.username LIKE ${idx} OR u.real_name LIKE ${idx})")
        args.append(f"%{keyword}%")
        idx += 1
    if role_id:
        where.append(f"u.role_id = ${idx}")
        args.append(role_id)
        idx += 1
    if status is not None:
        where.append(f"u.status = ${idx}")
        args.append(status)
        idx += 1

    where_sql = " AND ".join(where)
    total = await db.fetchval(f"SELECT COUNT(*) FROM sys_user u WHERE {where_sql}", *args)

    offset = (page - 1) * page_size
    args.extend([page_size, offset])
    rows = await db.fetch(
        f"""
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id,
               u.email, u.phone_encrypted, u.status, u.last_login_at,
               u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE {where_sql}
        ORDER BY u.id
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
    )
    items = [_row_to_user_out(r, decrypt=True) for r in rows]
    return {"items": [i.model_dump() for i in items], "total": total, "page": page, "page_size": page_size}


async def get_user(user_id: int) -> UserOut:
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id,
               u.email, u.phone_encrypted, u.status, u.last_login_at,
               u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        user_id,
    )
    if row is None:
        raise NotFoundError("用户不存在")
    return _row_to_user_out(row, decrypt=True)


async def create_user(req: UserCreate, operator_id: int) -> UserOut:
    # 唯一性校验
    exists = await db.fetchval(
        "SELECT id FROM sys_user WHERE username = $1 AND is_deleted = 0",
        req.username,
    )
    if exists:
        raise ConflictError(f"用户名已存在: {req.username}")

    # 角色/科室存在性
    role_exists = await db.fetchval(
        "SELECT id FROM sys_role WHERE id = $1 AND is_deleted = 0", req.role_id
    )
    if not role_exists:
        raise ValidationError("角色不存在")
    if req.dept_id:
        dept_exists = await db.fetchval(
            "SELECT id FROM department WHERE id = $1 AND is_deleted = 0", req.dept_id
        )
        if not dept_exists:
            raise ValidationError("科室不存在")

    aes = get_aes()
    phone_enc = aes.encrypt(req.phone) if req.phone else None
    id_card_enc = aes.encrypt(req.id_card) if req.id_card else None
    password_hash = hash_password(req.password)

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_user")
        new_id = await conn.insert(
            """
            INSERT INTO sys_user (
                username, password_hash, real_name, phone_encrypted, email,
                id_card_encrypted, role_id, physician_id, dept_id, status
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 1)
            """,
            req.username, password_hash, req.real_name, phone_enc, req.email,
            id_card_enc, req.role_id, req.physician_id, req.dept_id,
        )
    logger.info("用户创建成功: id=%s username=%s operator=%s", new_id, req.username, operator_id)
    return await get_user(new_id)


async def update_user(user_id: int, req: UserUpdate, operator_id: int) -> UserOut:
    fields = []
    args: list[Any] = []
    idx = 1

    if req.real_name is not None:
        fields.append(f"real_name = ${idx}")
        args.append(req.real_name)
        idx += 1
    if req.role_id is not None:
        fields.append(f"role_id = ${idx}")
        args.append(req.role_id)
        idx += 1
    if req.dept_id is not None:
        fields.append(f"dept_id = ${idx}")
        args.append(req.dept_id)
        idx += 1
    if req.email is not None:
        fields.append(f"email = ${idx}")
        args.append(req.email)
        idx += 1
    if req.physician_id is not None:
        fields.append(f"physician_id = ${idx}")
        args.append(req.physician_id)
        idx += 1
    if req.phone is not None:
        aes = get_aes()
        fields.append(f"phone_encrypted = ${idx}")
        args.append(aes.encrypt(req.phone))
        idx += 1

    if not fields:
        return await get_user(user_id)

    args.append(operator_id)
    args.append(user_id)
    sql = (
        f"UPDATE sys_user SET {', '.join(fields)}, updated_at = NOW(), updated_by = ${idx} "
        f"WHERE id = ${idx + 1} AND is_deleted = 0"
    )
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_user")
        result = await conn.execute(sql, *args)
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")
    return await get_user(user_id)


# =====================================================
# 密码管理
# =====================================================

async def change_password(user_id: int, old_password: str, new_password: str, operator_id: int) -> None:
    """用户修改自己的密码。"""
    user = await get_user(user_id)
    row = await db.fetchrow(
        "SELECT password_hash FROM sys_user WHERE id = $1 AND is_deleted = 0",
        user_id,
    )
    if not row:
        raise NotFoundError("用户不存在")
    if not verify_password(old_password, row["password_hash"]):
        raise ValidationError("原密码不正确")
    if len(new_password) < 6:
        raise ValidationError("新密码长度不能少于6位")
    new_hash = hash_password(new_password)
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_user")
        await conn.execute(
            """
            UPDATE sys_user SET password_hash = $1, updated_at = NOW(), updated_by = $2
            WHERE id = $3 AND is_deleted = 0
            """,
            new_hash, operator_id, user_id,
        )
    # 改密后吊销该用户全部已签发 refresh token
    await _revoke_refresh_tokens(user_id)
    logger.info("用户修改密码: user_id=%s", user_id)


async def reset_password(user_id: int, new_password: str, operator_id: int) -> UserOut:
    """管理员重置用户密码。"""
    if len(new_password) < 6:
        raise ValidationError("新密码长度不能少于6位")
    new_hash = hash_password(new_password)
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_user")
        result = await conn.execute(
            """
            UPDATE sys_user SET password_hash = $1, updated_at = NOW(), updated_by = $2
            WHERE id = $3 AND is_deleted = 0
            """,
            new_hash, operator_id, user_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")
    # 重置密码后吊销该用户全部已签发 refresh token
    await _revoke_refresh_tokens(user_id)
    logger.info("管理员重置密码: target=%s operator=%s", user_id, operator_id)
    return await get_user(user_id)


async def change_user_status(user_id: int, status: int, operator_id: int) -> None:
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_user")
        result = await conn.execute(
            """
            UPDATE sys_user SET status = $2, updated_at = NOW(), updated_by = $3
            WHERE id = $1 AND is_deleted = 0
            """,
            user_id, status, operator_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")


async def delete_user(user_id: int, operator_id: int) -> None:
    # 禁止删除自己
    if user_id == operator_id:
        raise ValidationError("不能删除自己")
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "sys_user")
        result = await conn.execute(
            """
            UPDATE sys_user SET is_deleted = 1, updated_at = NOW(), updated_by = $2
            WHERE id = $1 AND is_deleted = 0
            """,
            user_id, operator_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")
