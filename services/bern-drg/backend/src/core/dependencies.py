"""FastAPI 依赖注入：当前用户、权限校验。"""
from __future__ import annotations

import logging
from typing import Annotated, Optional

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..core.exceptions import AuthError, PermissionError_
from ..core.security import decode_token
from ..database import db
from ..redis_client import redis_client
from ywjg_common.auth.blacklist import assert_jti_not_blacklisted

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    def __init__(self, user_id, username, real_name, role_code, role_name, dept_id, permissions, is_admin=False):
        self.user_id = user_id
        self.username = username
        self.real_name = real_name
        self.role_code = role_code
        self.role_name = role_name
        self.dept_id = dept_id
        self.permissions = set(permissions)
        self.is_admin = is_admin

    def has_perm(self, perm_code: str) -> bool:
        return self.is_admin or perm_code in self.permissions


async def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError("未提供有效的认证令牌")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise AuthError("令牌已过期")
    except jwt.PyJWTError:
        raise AuthError("令牌无效")
    if payload.get("type") != "access":
        raise AuthError("令牌类型错误")

    # sub 声明防护：非整数 sub 一律按无效令牌处理（避免 500）
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise AuthError("令牌无效")

    # S1：登出黑名单消费（logout 写入 blacklist:{jti}，命中即 401；
    # Redis 不可用时静默跳过，令牌仍有 exp 自然过期兜底）
    await assert_jti_not_blacklisted(redis_client, AuthError, payload["jti"])

    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, r.role_code, r.role_name,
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
        dept_id=row["dept_id"], permissions=[p for p in (row["perms"] or []) if p is not None],
        is_admin=(row["role_code"] == "admin"),
    )


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_permission(perm_code: str):
    async def _checker(user: CurrentUserDep) -> CurrentUser:
        if not user.has_perm(perm_code):
            raise PermissionError_(f"缺少权限: {perm_code}")
        return user
    return _checker
