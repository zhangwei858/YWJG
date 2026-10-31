"""认证域原生 SQL（S7 收敛自 services/auth_service.py）。

KNOWN-VIOLATION 写点：登录审计 audit_log 直写保持原语句原样搬移，不得增删
（schema_check TRIGGER_ONLY_KNOWN 登记路径由主会话同步更新到本文件）。
防枚举恒时校验、IP 限流、令牌世代校验逻辑留在 service 层。
"""
from __future__ import annotations

# ---- 登录审计（UACA-020 精简审计行；直插不经触发器，请求侧列由共享审计上下文取值） ----

AUDIT_LOGIN_INSERT = """
            INSERT INTO audit_log
                (user_id, user_name, user_role, module, action, target_type, target_id,
                 target_name, error_msg, request_url, request_method, request_ip,
                 user_agent, result, created_at, is_deleted)
            VALUES (COALESCE($1, 0), $2, $3, 'auth', $4, 'sys_user', $5, NULL, $6, $7, $8, $9, $10, $11, NOW(3), 0)
            """

# ---- 登录主流程 ----

LOGIN_USER_BY_USERNAME = """
        SELECT u.id, u.username, u.password_hash, u.real_name, u.status, u.is_deleted,
               u.login_fail_count, u.locked_until, u.last_login_at, u.password_expired_at,
               u.dept_id, u.org_id, r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN sys_role_permission rp ON rp.role_id = r.id
        LEFT JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.username = $1
        GROUP BY u.id, r.id
        """


def login_fail_bump_sql(max_fail: int, lock_minutes: int) -> str:
    """UACA-007：失败计数原子自增（用户变量取本次自增后计数），阈值/时长由
    settings 注入（与原 f-string 内联拼接逐字节同形）。"""
    return f"""
            UPDATE sys_user
            SET login_fail_count = @uaca_new_fail := login_fail_count + 1,
                locked_until = IF(@uaca_new_fail >= {max_fail},
                                  DATE_ADD(NOW(), INTERVAL {lock_minutes} MINUTE),
                                  locked_until)
            WHERE id = $1
            """


LOGIN_FAIL_STATE = "SELECT login_fail_count, locked_until FROM sys_user WHERE id = $1"

LOGIN_SUCCESS_RESET = """
            UPDATE sys_user
            SET login_fail_count = 0, locked_until = NULL, last_login_at = NOW()
            WHERE id = $1
            """

ORG_INFO_BY_ID = (
    "SELECT org_name, org_level, org_type, bed_count, logo_url "
    "FROM institution WHERE id = $1 AND is_deleted = 0"
)

# ---- 刷新令牌轮换（CM-027：LEFT JOIN 带 r.is_deleted = 0，软删角色刷新时干净拒绝；
#      CM-006：带 org_id，与 login 侧声明一致） ----

REFRESH_USER_BY_ID = """
        SELECT u.id, u.username, u.status, u.org_id, r.role_code
        FROM sys_user u
        LEFT JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """

# ---- /auth/me ----

ME_USER_FULL = """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, u.last_login_at, u.password_expired_at,
               r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms,
               d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN sys_role_permission rp ON rp.role_id = r.id
        LEFT JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        GROUP BY u.id, r.id, d.dept_name
        """
