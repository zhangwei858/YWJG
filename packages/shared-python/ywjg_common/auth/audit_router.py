"""/audit-logs 审计日志查询路由工厂：生成与各服务原 api/v1/audit_logs.py 一致的 router。

参数：
- current_user_cls    服务 src/core.dependencies.CurrentUser（仅用于参数注解，等价还原）
- require_permission  服务 src/core.dependencies.require_permission 工厂
- ok                  服务 src/core/exceptions.success（统一响应包装）
- perm_code           权限码，各服务均为 "system:audit:read"

注意：本模块刻意不使用 `from __future__ import annotations`（理由同 login_router）。
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from . import audit_service


def build_audit_logs_router(current_user_cls, require_permission, ok,
                            perm_code: str = "system:audit:read"):
    """构造与原实现逐端点等价的 /audit-logs 路由。"""
    router = APIRouter(prefix="/audit-logs")

    @router.get("")
    async def list_audit_logs(
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=100),
        user_id: Optional[int] = None,
        user_name: Optional[str] = None,
        module: Optional[str] = None,
        action: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        user: current_user_cls = Depends(require_permission(perm_code)),
    ):
        """审计日志查询。"""
        result = await audit_service.list_audit_logs(
            page=page, page_size=page_size,
            user_id=user_id, user_name=user_name,
            module=module, action=action,
            start_date=start_date, end_date=end_date,
        )
        return ok(result)

    return router
