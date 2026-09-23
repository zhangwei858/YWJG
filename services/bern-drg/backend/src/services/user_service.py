"""用户服务（只读）shim：转发 ywjg_common.auth.user_service 共享实现。

configure() 为幂等合并，单独导入本模块同样完成依赖注入。
"""
from __future__ import annotations

from ..config import get_settings
from ..core.exceptions import AuthError, NotFoundError
from ..database import db
from ..redis_client import redis_client
from ..schemas.user import UserOut
from ywjg_common.auth.auth_service import configure
from ywjg_common.auth.user_service import build_user_info, get_user, list_users

configure(
    db=db,
    redis=redis_client,
    auth_error=AuthError,
    settings_getter=get_settings,
    not_found_error=NotFoundError,
    user_out_model=UserOut,
)

__all__ = ["build_user_info", "list_users", "get_user"]
