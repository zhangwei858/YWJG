"""用户相关原生 SQL（S7 收敛自 services/user_service.py）。

常量与原内联语句逐字节一致；动态条件（列表过滤/动态 UPDATE 字段）由本模块
builder 或 service 层构建后 format 注入——密码哈希、RBAC 级别校验、机构隔离
守卫等业务语义全部留在 service 层。
"""
from __future__ import annotations

from typing import Any, Optional

from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, like_contains

# ---- 角色级别约束（UACA-P0C：_assert_role_level_allowed） ----

ROLE_BY_ID_FULL = "SELECT id, role_code, role_name, level FROM sys_role WHERE id = $1 AND is_deleted = 0"

ROLE_LEVEL_BY_ID = "SELECT level, role_code FROM sys_role WHERE id = $1 AND is_deleted = 0"

# ---- 用户行读取 ----

USER_FULL_ROW = """
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id, u.org_id,
               u.status, u.is_deleted, u.email, u.phone_encrypted,
               u.last_login_at, u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """

# ---- 最后管理员保护（UACA-029） ----

ACTIVE_ADMIN_COUNT = """
        SELECT COUNT(*) FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.role_code = 'admin' AND r.is_deleted = 0
        WHERE u.is_deleted = 0 AND u.status = 1
        """

ACTIVE_ADMIN_EXISTS = """
        SELECT 1 FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.role_code = 'admin' AND r.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0 AND u.status = 1
        """

# ---- 用户分页列表（UACA-002 机构过滤片段由 list_users_where 拼入 {where_sql}） ----

USER_LIST_COUNT = (
    "SELECT COUNT(*) FROM sys_user u JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0"
    " WHERE {where_sql}"
)

USER_LIST_PAGE = """
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id,
               u.email, u.phone_encrypted, u.status, u.last_login_at,
               u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE {where_sql}
        ORDER BY u.id
        LIMIT ${limit_idx} OFFSET ${offset_idx}
        """


def list_users_where(*, view_org_id: Optional[int], keyword: Optional[str],
                     role_id: Optional[int], status: Optional[int]) -> tuple[str, list, int]:
    """列表动态条件构建：机构过滤（本机构 + 无机构归属的全局账号）、
    关键词（CM-023 同类：转义 %/_，避免 "keyword=%" 变成全表返回）、角色、状态。
    返回 (where_sql, 过滤参数, 下一个占位符序号)。
    """
    where = ["u.is_deleted = 0"]
    args: list[Any] = []
    idx = 1
    if view_org_id is not None:
        # 本机构 + 无机构归属的全局账号；跨机构账号不可见
        where.append(f"(u.org_id = ${idx} OR u.org_id IS NULL)")
        args.append(view_org_id)
        idx += 1
    if keyword:
        # CM-023 同类：转义关键词里的 %/_，避免 "keyword=%" 变成全表返回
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
    return " AND ".join(where), args, idx


# ---- 关联字段存在性校验（UACA-003/UACA-032） ----

ROLE_ID_EXISTS = "SELECT id FROM sys_role WHERE id = $1 AND is_deleted = 0"

DEPT_ID_EXISTS = "SELECT id FROM department WHERE id = $1 AND is_deleted = 0"

ORG_ID_EXISTS = "SELECT id FROM institution WHERE id = $1 AND is_deleted = 0"

# ---- 创建（UACA-005：查重与库唯一键 uk_sys_user_username_active 同口径，含软删除行） ----

USERNAME_TAKEN = "SELECT id, is_deleted FROM sys_user WHERE username = $1"

USER_INSERT = """
            INSERT INTO sys_user (
                username, password_hash, real_name, phone_encrypted, email,
                id_card_encrypted, role_id, physician_id, dept_id, org_id, status,
                password_expired_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 1,
                      DATE_ADD(NOW(), INTERVAL 90 DAY))
            """

# ---- 更新（UACA-P3H：显式 null 清空语义由 service 层构建 {fields} 片段） ----

USER_UPDATE_DYNAMIC = (
    "UPDATE sys_user SET {fields}, updated_at = NOW(), updated_by = ${updated_by_idx} "
    "WHERE id = ${id_idx} AND is_deleted = 0"
)

# ---- 密码管理 ----

PASSWORD_HASH_BY_ID = "SELECT password_hash FROM sys_user WHERE id = $1 AND is_deleted = 0"

PASSWORD_CHANGE_UPDATE = """
            UPDATE sys_user SET password_hash = $1,
                   password_expired_at = DATE_ADD(NOW(), INTERVAL 90 DAY),
                   login_fail_count = 0, locked_until = NULL,
                   updated_at = NOW(), updated_by = $2
            WHERE id = $3 AND is_deleted = 0
            """

PASSWORD_RESET_UPDATE = """
            UPDATE sys_user SET password_hash = $1,
                   login_fail_count = 0, locked_until = NULL,
                   password_expired_at = DATE_ADD(NOW(), INTERVAL 90 DAY),
                   updated_at = NOW(), updated_by = $2
            WHERE id = $3 AND is_deleted = 0
            """

# ---- 状态 / 软删 ----

USER_STATUS_UPDATE = """
            UPDATE sys_user SET status = $2, updated_at = NOW(), updated_by = $3
            WHERE id = $1 AND is_deleted = 0
            """

USER_SOFT_DELETE = """
            UPDATE sys_user SET is_deleted = 1, updated_at = NOW(), updated_by = $2
            WHERE id = $1 AND is_deleted = 0
            """
