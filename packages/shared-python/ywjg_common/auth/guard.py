"""认证依赖（共享实现）：Bearer 解析 → 吊销校验 → 用户加载 → 禁用/密码过期拦截。

原六服务各存一份 `core/dependencies.py`：uaca 版带黑名单、令牌世代与密码过期
拦截，其余四版只解码 JWT 就放行——同一张 access token 登出后在 8001 立即失效、
在 8003 却仍可用 30 分钟（SHR-002 消费缺口），过期密码也只拦得住 8002（SHR-022）。
本模块以 uaca 版为基准收敛，SQL 一律 `public` 库限定（cooperation 默认库即 public，
限定后语义不变）。

依赖注入（见 deps.py）：db / redis / auth_error / perm_error。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Optional

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..security import decode_token
from .deps import configure, dep  # noqa: F401

logger = logging.getLogger(__name__)

__all__ = [
    "CurrentUser", "CurrentUserDep", "bearer_scheme", "get_current_user", "require_permission",
]

bearer_scheme = HTTPBearer(auto_error=False)

# 密码过期后仍放行的路径片段：登录族接口 + 自助改密 + 管理员重置。
# 少了这一组，过期账号会被 403 挡在改密入口之外，只能由管理员重置（不可自助恢复）。
PASSWORD_EXPIRY_EXEMPT_MARKERS = (
    "/auth/",           # login / refresh / logout / me
    "/password",        # PUT /users/{id}/password（自助改密）
    "/reset-password",  # 管理员重置
)

BLACKLIST_KEY_PREFIX = "blacklist:"
EPOCH_KEY_PREFIX = "rt-epoch:"


def db_now_naive() -> datetime:
    """MySQL 会话时区 +08:00，DATETIME 列存取均为 naive 北京时间，比较须用同基准。"""
    return (datetime.now(timezone.utc) + timedelta(hours=8)).replace(tzinfo=None)


class CurrentUser:
    """当前登录用户上下文（从 JWT + sys_user 实时加载）。"""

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
        role_id: Optional[int] = None,
    ):
        self.user_id = user_id
        self.username = username
        self.real_name = real_name
        self.role_code = role_code
        self.role_name = role_name
        self.role_id = role_id
        self.dept_id = dept_id
        self.org_id = org_id
        self.permissions = set(permissions or [])
        self.is_admin = is_admin

    def has_perm(self, perm_code: str) -> bool:
        """是否拥有指定权限。admin 拥有全部权限。"""
        return self.is_admin or perm_code in self.permissions


def _password_expired(path: str, expired_at: Any) -> bool:
    """密码是否已过期（豁免路径外的请求才判定）。expired_at 为 NULL = 从未设置，不拦。"""
    if expired_at is None:
        return False
    if any(marker in path for marker in PASSWORD_EXPIRY_EXEMPT_MARKERS):
        return False
    try:
        return expired_at < db_now_naive()
    except TypeError:
        return False


async def get_current_user(
    request: Request,
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
) -> CurrentUser:
    db = dep("db")
    redis_client = dep("redis")
    AuthError = dep("auth_error")
    PermissionError_ = dep("perm_error")

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError("未提供有效的认证令牌")

    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise AuthError("令牌已过期，请重新登录")
    except jwt.PyJWTError:
        raise AuthError("令牌无效")

    if payload.get("type") != "access":
        raise AuthError("令牌类型错误")

    user_id = int(payload["sub"])
    jti = payload.get("jti")

    # SHR-002 / UACA-006：登出吊销。logout 以 jti 写 blacklist:{jti}（TTL=access 剩余期），
    # 六服务都必须在消费点查它，否则"登出"只是前端清 localStorage
    if jti and await redis_client.get(f"{BLACKLIST_KEY_PREFIX}{jti}"):
        raise AuthError("令牌已注销，请重新登录")

    # 令牌世代：改密/重置密码 bump rt-epoch:{uid}，旧 access token 随即失效。
    # 无 epoch 声明的历史 token 只靠黑名单兜底，自然过期（≤access 有效期）。
    token_epoch = payload.get("epoch")
    if token_epoch is not None:
        current_epoch = await redis_client.get(f"{EPOCH_KEY_PREFIX}{user_id}") or "0"
        if str(token_epoch) != str(current_epoch):
            raise AuthError("登录凭证已失效（密码已变更），请重新登录")

    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, u.role_id, u.password_expired_at,
               r.role_code, r.role_name,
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

    # SHR-022 / UACA-012：密码过期强制改密。用 403 与 401 区分——
    # 401 会让前端拦截器进入"刷新-重登"循环，而刷新只会拿到同样过期的身份
    if _password_expired(request.url.path, row["password_expired_at"]):
        raise PermissionError_("密码已过期，请先修改密码")

    return CurrentUser(
        user_id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_code=row["role_code"],
        role_name=row["role_name"],
        role_id=row["role_id"],
        dept_id=row["dept_id"],
        org_id=row["org_id"],
        permissions=[p for p in (row["perms"] or []) if p is not None],
        is_admin=(row["role_code"] == "admin"),
    )


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_permission(perm_code: str):
    """权限校验依赖（FastAPI Depends）：缺权限码 → 403。"""

    async def _checker(user: CurrentUserDep) -> CurrentUser:
        PermissionError_ = dep("perm_error")
        if not user.has_perm(perm_code):
            raise PermissionError_(f"缺少权限: {perm_code}")
        return user

    return _checker
