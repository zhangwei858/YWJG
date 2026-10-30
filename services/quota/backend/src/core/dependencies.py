"""FastAPI 依赖注入：当前用户、权限校验、审计上下文。"""
from __future__ import annotations

import logging
from typing import Annotated, Optional

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import Settings, get_settings
from ..core.exceptions import AuthError, PermissionError_
from ..core.security import decode_token
from ..database import db
from ..redis_client import redis_client
from ywjg_common.auth.blacklist import assert_jti_not_blacklisted

logger = logging.getLogger(__name__)

# Bearer Token 提取器
bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    """当前登录用户上下文（从 JWT 解析）。"""

    def __init__(
        self,
        user_id: int,
        username: str,
        real_name: str,
        role_code: str,
        role_name: str,
        dept_id: Optional[int],
        org_id: Optional[int],
        permissions: list[str],
        is_admin: bool = False,
    ):
        self.user_id = user_id
        self.username = username
        self.real_name = real_name
        self.role_code = role_code
        self.role_name = role_name
        self.dept_id = dept_id
        self.org_id = org_id
        self.permissions = set(permissions)
        self.is_admin = is_admin

    def has_perm(self, perm_code: str) -> bool:
        """是否拥有指定权限。admin 拥有全部权限。"""
        return self.is_admin or perm_code in self.permissions


async def get_current_user(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
) -> CurrentUser:
    """从 Bearer Token 解析当前用户。"""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError("未提供有效的认证令牌")

    token = credentials.credentials
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise AuthError("令牌已过期，请重新登录")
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

    username = payload["username"]
    role_code = payload["role"]

    # 从数据库加载完整用户信息（含权限）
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
        user_id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_code=row["role_code"],
        role_name=row["role_name"],
        dept_id=row["dept_id"],
        org_id=row["org_id"],
        permissions=[p for p in (row["perms"] or []) if p is not None],
        is_admin=(row["role_code"] == "admin"),
    )


# 类型别名：FastAPI 依赖注入使用
CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_permission(perm_code: str):
    """权限校验装饰器（FastAPI 依赖）。"""

    async def _checker(user: CurrentUserDep) -> CurrentUser:
        if not user.has_perm(perm_code):
            raise PermissionError_(f"缺少权限: {perm_code}")
        return user

    return _checker


async def get_request_context(
    request: Request,
    user: CurrentUserDep,
) -> dict[str, str]:
    """构造审计上下文（IP、UA、用户信息）。"""
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = forwarded.split(",")[0].strip() if forwarded else (
        request.client.host if request.client else "unknown"
    )
    return {
        "user_id": str(user.user_id),
        "user_name": user.username,
        "role_code": user.role_code,
        "client_ip": client_ip,
        "user_agent": request.headers.get("user-agent", ""),
        "request_url": str(request.url),
        "request_method": request.method,
    }


RequestContextDep = Annotated[dict[str, str], Depends(get_request_context)]
