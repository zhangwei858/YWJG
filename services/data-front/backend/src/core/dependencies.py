"""data-front 认证依赖：JWT 解析 + df:* 权限码校验（角色由 uaca-pre 统一签发）。"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ywjg_common.auth.blacklist import assert_jti_not_blacklisted
from ywjg_common.security import decode_token

from ..database import db
from ..redis_client import redis_client
from ..sql import auth as auth_sql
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

    # S1：登出黑名单消费（logout 写入 blacklist:{jti}，命中即 401；
    # Redis 不可用时静默跳过，令牌仍有 exp 自然过期兜底）
    await assert_jti_not_blacklisted(redis_client, AuthError, payload["jti"])

    row = await auth_sql.get_current_user_row(db, user_id)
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
