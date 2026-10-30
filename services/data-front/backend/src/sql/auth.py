"""认证域 SQL：df 侧当前用户/刷新令牌查询（S7 收敛自 core/dependencies.py、api/v1/auth.py）。

`public`.`sys_user` 等共享表全限定引用，显式表达跨域只读依赖。
"""
from __future__ import annotations


async def get_current_user_row(db, user_id):
    """当前用户 + 角色 + 权限聚合（JWT 解析后按 id 取，含软删/禁用判定所需字段）。"""
    return await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms
        FROM `public`.`sys_user` u
        JOIN `public`.`sys_role` r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN `public`.`sys_role_permission` rp ON rp.role_id = r.id
        LEFT JOIN `public`.`sys_permission` p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        GROUP BY u.id, r.id
        """,
        user_id,
    )


async def get_user_role_row(db, user_id):
    """刷新令牌轮换时的用户 + 角色简表。"""
    return await db.fetchrow(
        """
        SELECT u.id, u.username, u.status, r.role_code
        FROM `public`.`sys_user` u JOIN `public`.`sys_role` r ON u.role_id = r.id
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        user_id,
    )
