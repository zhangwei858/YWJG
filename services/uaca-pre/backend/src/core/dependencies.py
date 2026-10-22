"""FastAPI 依赖注入：当前用户、权限校验。

修复记录（2026-10-22 审计批次 B3）：
- UACA-006 [P1] access token 吊销链：校验 Redis 黑名单 {blacklist:{jti}} 与
  令牌世代（epoch 与 rt-epoch:{uid} 不一致 = 改密/重置后旧 token 已吊销）
- UACA-002 [P0] CurrentUser 携带 org_id，服务层按机构隔离
- UACA-012 [P1] 密码过期拦截：除 /auth/*、改密/重置接口外，过期账号一律 403
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Optional

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import get_settings
from ..core.exceptions import AuthError, PermissionError_
from ..core.security import decode_token
from ..database import db
from ..redis_client import redis_client

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)

# 密码过期仍可访问的路径（登录/自身改密/登出/刷新/me）
_PASSWORD_EXPIRY_EXEMPT_MARKERS = (
    "/auth/",           # login/refresh/logout/me
    "/password",        # PUT /users/{id}/password（自助改密）
    "/reset-password",  # POST /users/reset-password（管理员重置）
)


class CurrentUser:
    def __init__(
        self,
        user_id: int,
        username: str,
        real_name: str,
        role_id: int,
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
        self.role_id = role_id
        self.role_code = role_code
        self.role_name = role_name
        self.dept_id = dept_id
        self.org_id = org_id
        self.permissions = set(permissions)
        self.is_admin = is_admin

    def has_perm(self, perm_code: str) -> bool:
        return self.is_admin or perm_code in self.permissions


def _db_now_naive() -> datetime:
    """MySQL 会话时区 +08:00，DATETIME 列存取均为 naive 北京时间。"""
    return (datetime.now(timezone.utc) + timedelta(hours=8)).replace(tzinfo=None)


def _password_expired(path: str, expired_at: Any) -> bool:
    if expired_at is None:
        return False
    if any(marker in path for marker in _PASSWORD_EXPIRY_EXEMPT_MARKERS):
        return False
    try:
        return expired_at < _db_now_naive()
    except TypeError:
        return False


async def get_current_user(
    request: Request,
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
) -> CurrentUser:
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

    user_id = int(payload["sub"])

    # UACA-006：登出黑名单（logout 时以 jti 写入 blacklist:{jti}，TTL=access 剩余期）
    jti = payload["jti"]
    if await redis_client.get(f"blacklist:{jti}"):
        raise AuthError("令牌已注销，请重新登录")

    # UACA-006：令牌世代校验。改密/重置密码 bump rt-epoch:{uid}，旧 access token
    # （携带 epoch 声明）与当前世代不一致即视为已吊销。无 epoch 声明的存量 token
    # 仅靠黑名单兜底，自然过期（≤30 分钟）。
    token_epoch = payload.get("epoch")
    if token_epoch is not None:
        current_epoch = await redis_client.get(f"rt-epoch:{user_id}") or "0"
        if str(token_epoch) != str(current_epoch):
            raise AuthError("登录凭证已失效（密码已变更），请重新登录")

    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, u.password_expired_at, u.role_id,
               r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN sys_role_permission rp ON rp.role_id = r.id
        LEFT JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        GROUP BY u.id, r.id
        """,
        user_id,
    )
    if row is None:
        raise AuthError("用户不存在或已删除")
    if row["status"] != 1:
        raise AuthError("账户已被禁用")

    # UACA-012：密码过期除豁免路径外全量拦截（403，与 401 有效区分）
    if _password_expired(request.url.path, row["password_expired_at"]):
        raise PermissionError_("密码已过期，请先修改密码")

    return CurrentUser(
        user_id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_id=row["role_id"],
        role_code=row["role_code"],
        role_name=row["role_name"],
        dept_id=row["dept_id"],
        org_id=row["org_id"],
        permissions=[p for p in (row["perms"] or []) if p is not None],
        is_admin=(row["role_code"] == "admin"),
    )


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_permission(perm_code: str):
    async def _checker(
        request: Request,
        credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
    ) -> CurrentUser:
        user = await get_current_user(request, credentials)
        if not user.has_perm(perm_code):
            raise PermissionError_(f"缺少权限: {perm_code}")
        return user
    return _checker
