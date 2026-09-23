"""审计日志 API 路由。

设计稿第6轮 §三 操作日志查询 API（路由收敛进 ywjg_common.auth）。
"""
from __future__ import annotations

from ywjg_common.auth.audit_router import build_audit_logs_router

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import audit_service  # noqa: F401  导入即完成 configure 依赖注入

router = build_audit_logs_router(
    current_user_cls=CurrentUser,
    require_permission=require_permission,
    ok=success,
)
