"""认证服务 shim：转发 ywjg_common.auth.auth_service 共享实现。

模块导入时调用 configure() 注入本服务的 db/redis/异常类/配置单例；
共享实现与收敛前的本地版本逐行等价（SQL 统一为 `public`.`表名` 限定，
约定 2.4 V-4：登录态写路径整改）。
"""
from __future__ import annotations

from ..config import get_settings
from ..core.exceptions import AuthError, NotFoundError
from ..database import db
from ..redis_client import redis_client
from ..schemas.user import UserOut
from ywjg_common.auth.auth_service import (
    EPOCH_KEY_PREFIX,
    RT_KEY_PREFIX,
    configure,
    get_current_user_info,
    login,
    logout,
    refresh,
)

configure(
    db=db,
    redis=redis_client,
    auth_error=AuthError,
    settings_getter=get_settings,
    not_found_error=NotFoundError,
    user_out_model=UserOut,
)

__all__ = [
    "configure",
    "login",
    "refresh",
    "logout",
    "get_current_user_info",
    "RT_KEY_PREFIX",
    "EPOCH_KEY_PREFIX",
]
