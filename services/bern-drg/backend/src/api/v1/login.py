"""认证 API：登录、登出、刷新、当前用户（路由收敛进 ywjg_common.auth）。"""
from __future__ import annotations

from ywjg_common.auth.login_router import build_login_router

from ...core.dependencies import CurrentUserDep
from ...core.exceptions import success
from ...services import auth_service  # noqa: F401  导入即完成 configure 依赖注入

router = build_login_router(current_user_dep=CurrentUserDep, ok=success)
