"""认证域原生 SQL（S7 收敛自 core/dependencies.py）。

从数据库加载完整用户信息（含权限）供会话鉴权使用。
"""
from __future__ import annotations

SESSION_USER_FULL = """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN sys_role_permission rp ON rp.role_id = r.id
        LEFT JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        GROUP BY u.id, r.id
        """
