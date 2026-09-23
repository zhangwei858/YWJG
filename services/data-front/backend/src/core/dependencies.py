"""data-front 认证依赖：JWT 解析 + df:* 权限码校验（角色由 uaca-pre 统一签发）。"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ywjg_common.security import decode_token

from ..database import db
from .exceptions import AuthError, PermissionError_

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    def __init__(self, user_id: int, username: str, real_name: str, role_code: str,
                 role_name: str, dept_id, org_id, permissions, is_admin: bool = False):
        self.user_id = user_id
        self.username = username
        self.real_name = real_name
        self.role_code = role_code
        self.role_name = role_name
        self.dept_id = dept_id
        self.org_id = org_id
        self.permissions = set(permissions or [])
        self.is_admin = is_admin

    def has_perm(self, perm_code: str) -> bool:
        return self.is_admin or perm_code in self.permissions


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> CurrentUser:
    if credentials is None:
        raise AuthError("未提供认证令牌")
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise AuthError("令牌无效或已过期")
    if not payload or payload.get("type") != "access":
        raise AuthError("令牌无效或已过期")
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError):
        raise AuthError("令牌无效")
    row = await db.fetchrow(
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
    if row is None:
        raise AuthError("用户不存在或已删除")
    if row["status"] != 1:
        raise AuthError("账户已被禁用")
    return CurrentUser(
        user_id=row["id"], username=row["username"], real_name=row["real_name"],
        role_code=row["role_code"], role_name=row["role_name"],
        dept_id=row["dept_id"], org_id=row["org_id"],
        permissions=[p for p in (row["perms"] or []) if p is not None],
        is_admin=(row["role_code"] == "admin"),
    )


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_permission(perm_code: str):
    """data-front 权限码：df:connection:write / df:view:write / df:task:write /
    df:batch:operate / df:import:write / df:monitor:read。admin 与 data_admin（挂全量 df:*）通过。"""

    async def _checker(user: CurrentUserDep) -> CurrentUser:
        if not user.has_perm(perm_code):
            raise PermissionError_(f"缺少权限: {perm_code}")
        return user

    return _checker
