"""角色/权限管理原生 SQL（S7 收敛自 api/v1/roles.py）。

UACA-009 影响行数校验、UACA-011 授予权限约束逻辑留在 API 层，只收敛 SQL 文本。
"""
from __future__ import annotations

ROLE_LIST = """
        SELECT r.id, r.role_code, r.role_name, r.description, r.is_system,
               r.level, r.created_at,
               (SELECT COUNT(*) FROM sys_user u WHERE u.role_id = r.id AND u.is_deleted = 0) AS user_count
        FROM sys_role r
        WHERE r.is_deleted = 0
        ORDER BY r.level DESC, r.id
        """

PERMISSION_ALL = """
        SELECT id, perm_code, perm_name, module
        FROM sys_permission
        WHERE is_deleted = 0
        ORDER BY module, sort_order, id
        """

ROLE_CODE_TAKEN = "SELECT id FROM sys_role WHERE role_code = $1 AND is_deleted = 0"

ROLE_INSERT = """
            INSERT INTO sys_role (role_code, role_name, description, level, is_system)
            VALUES ($1, $2, $3, $4, 0)
            """

ROLE_BY_ID_BRIEF = """
        SELECT r.id, r.role_code, r.role_name, r.description, r.is_system, r.level
        FROM sys_role r WHERE r.id = $1 AND r.is_deleted = 0
        """

ROLE_PERMS = """
        SELECT p.id, p.perm_code, p.perm_name, p.module
        FROM sys_role_permission rp
        JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE rp.role_id = $1
        ORDER BY p.module, p.sort_order
        """

ROLE_ID_SYSTEM = "SELECT id, is_system FROM sys_role WHERE id = $1 AND is_deleted = 0"

ROLE_UPDATE = """
            UPDATE sys_role
            SET role_name = COALESCE($2, role_name),
                description = COALESCE($3, description),
                level = COALESCE($4, level),
                updated_at = NOW()
            WHERE id = $1 AND is_deleted = 0
            """

PERMISSION_ALL_CODES = "SELECT perm_code FROM sys_permission WHERE is_deleted = 0"

ROLE_PERM_DELETE = "DELETE FROM sys_role_permission WHERE role_id = $1"

# 先 INSERT 再校验影响行数：数量不符即回滚（事务保护）
ROLE_PERM_INSERT = """
                INSERT IGNORE INTO sys_role_permission (role_id, perm_id)
                SELECT $1, p.id FROM sys_permission p
                WHERE JSON_CONTAINS($2, JSON_QUOTE(p.perm_code)) AND p.is_deleted = 0
                """
