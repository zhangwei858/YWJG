"""审计日志 API 路由。

cooperation-main 服务 - 操作日志查询（路由收敛进 ywjg_common.auth）。
所有 SQL 走原生参数化查询，禁止 ORM。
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
