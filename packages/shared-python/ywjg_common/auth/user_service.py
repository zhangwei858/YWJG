"""用户服务（只读，共享实现）。

用户写操作（创建/更新/改密/禁用/删除）统一由 uaca-pre 用户管理服务承担，
各业务服务不再直接写 sys_user（跨服务写隔离，维度15）。

依赖注入（见 deps.py）：
- db             服务自己的 Database 实例
- not_found_error  服务 core.exceptions.NotFoundError
- user_out_model   服务 schemas.user.UserOut
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..security import get_aes
from ..sqlbind import LIKE_ESCAPE_SQL, like_contains
from .deps import configure, dep  # noqa: F401  (configure 供各 shim 统一导入)
from .schemas import UserInfo

logger = logging.getLogger(__name__)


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


def _row_to_user_out(row: Any, decrypt: bool = False) -> Any:
    """数据库行 → UserOut（脱敏）。"""
    UserOut = dep("user_out_model")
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
    db = dep("db")
    where = ["u.is_deleted = 0"]
    args: list[Any] = []
    idx = 1
    if keyword:
        # CM-023 同类：关键词里的通配符必须转义，否则 keyword=% 直接返回全表
        where.append(
            f"(u.username LIKE ${idx}{LIKE_ESCAPE_SQL} OR u.real_name LIKE ${idx}{LIKE_ESCAPE_SQL})"
        )
        args.append(like_contains(keyword))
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
    total = await db.fetchval(f"SELECT COUNT(*) FROM `public`.`sys_user` u WHERE {where_sql}", *args)

    offset = (page - 1) * page_size
    args.extend([page_size, offset])
    rows = await db.fetch(
        f"""
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id,
               u.email, u.phone_encrypted, u.status, u.last_login_at,
               u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM `public`.`sys_user` u
        JOIN `public`.`sys_role` r ON u.role_id = r.id
        LEFT JOIN `public`.`department` d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE {where_sql}
        ORDER BY u.id
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
    )
    items = [_row_to_user_out(r, decrypt=True) for r in rows]
    return {"items": [i.model_dump() for i in items], "total": total, "page": page, "page_size": page_size}


async def get_user(user_id: int) -> Any:
    db = dep("db")
    NotFoundError = dep("not_found_error")
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id,
               u.email, u.phone_encrypted, u.status, u.last_login_at,
               u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM `public`.`sys_user` u
        JOIN `public`.`sys_role` r ON u.role_id = r.id
        LEFT JOIN `public`.`department` d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        user_id,
    )
    if row is None:
        raise NotFoundError("用户不存在")
    return _row_to_user_out(row, decrypt=True)
