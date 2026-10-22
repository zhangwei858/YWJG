"""cooperation-main 认证依赖 shim：转发 `ywjg_common.auth.guard` 共享实现。

模块导入时调用 configure() 注入本服务的 db/redis/异常类。收敛前本服务只解码 JWT
就放行：登出后的 access token 在有效期内仍可用（SHR-002 消费缺口）、密码过期账号
畅通无阻（SHR-022）——吊销与过期判定现在都落在共享实现里，六个服务行为一致。
"""
from __future__ import annotations

from ..database import db
from ..redis_client import redis_client
from .exceptions import AuthError, PermissionError_
from ywjg_common.auth.guard import (
    CurrentUser,
    CurrentUserDep,
    bearer_scheme,
    configure,
    get_current_user,
    require_permission,
)

configure(db=db, redis=redis_client, auth_error=AuthError, perm_error=PermissionError_)

__all__ = [
    "CurrentUser", "CurrentUserDep", "bearer_scheme",
    "get_current_user", "require_permission",
]
