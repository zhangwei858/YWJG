"""用户相关原生 SQL（S7 收敛自 services/user_service.py）。

常量与原内联语句逐字节一致；动态条件（列表过滤/动态 UPDATE 字段）由 service 层
构建片段后 format 注入——密码哈希、RBAC 级别校验、软删 deleted_at 语义全部留在 service 层。
"""
from __future__ import annotations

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
        LEFT JOIN `public`.`department` d ON u.dept_id = d.id AND d.is_deleted = 0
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

# ---- 用户分页列表（UACA-002 机构过滤片段由 service 层拼入 {where_sql}） ----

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
        LEFT JOIN `public`.`department` d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE {where_sql}
        ORDER BY u.id
        LIMIT ${limit_idx} OFFSET ${offset_idx}
        """

# ---- 关联字段存在性校验（UACA-003/UACA-032） ----

ROLE_ID_EXISTS = "SELECT id FROM sys_role WHERE id = $1 AND is_deleted = 0"

DEPT_ID_EXISTS = "SELECT id FROM `public`.`department` WHERE id = $1 AND is_deleted = 0"

ORG_ID_EXISTS = "SELECT id FROM `public`.`institution` WHERE id = $1 AND is_deleted = 0"

# ---- 创建（UACA-P1C：唯一键冲突由 service 层捕获 IntegrityError 转 409） ----

USERNAME_TAKEN = "SELECT id FROM sys_user WHERE username = $1 AND is_deleted = 0"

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

# ---- 状态 / 软删（UACA-P1C：deleted_at=id 让出唯一键组合位） ----

USER_STATUS_UPDATE = """
            UPDATE sys_user SET status = $2, updated_at = NOW(), updated_by = $3
            WHERE id = $1 AND is_deleted = 0
            """

USER_SOFT_DELETE = """
            UPDATE sys_user SET is_deleted = 1, deleted_at = id,
                   updated_at = NOW(), updated_by = $2
            WHERE id = $1 AND is_deleted = 0
            """
