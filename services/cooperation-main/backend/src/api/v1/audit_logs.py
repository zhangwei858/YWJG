"""审计日志 API 路由。

cooperation-main 服务 - 操作日志查询
所有 SQL 走原生参数化查询，禁止 ORM。
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import audit_service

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
    user: CurrentUser = Depends(require_permission("system:audit:read")),
):
    """审计日志查询。"""
    result = await audit_service.list_audit_logs(
        page=page, page_size=page_size,
        user_id=user_id, user_name=user_name,
        module=module, action=action,
        start_date=start_date, end_date=end_date,
    )
    return success(result)
