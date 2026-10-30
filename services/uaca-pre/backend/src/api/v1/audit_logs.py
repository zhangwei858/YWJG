"""审计日志 API 路由。

UACA-017：本服务为 audit_log owner（约定 2.2），改用本地查询实现
（共享 build_audit_logs_router 走共享 audit_service，`if user_id:` 会漏 user_id=0，
日期边界也在此归一），响应契约与原共享路由保持一致。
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
    user_id: Optional[int] = Query(None, description="按操作人过滤（0=系统操作）"),
    user_name: Optional[str] = None,
    module: Optional[str] = None,
    action: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    cursor: Optional[int] = Query(None, description="keyset 游标（上一页响应的 next_cursor），传入时忽略 page"),
    user: CurrentUser = Depends(require_permission("system:audit:read")),
):
    """审计日志查询（cursor 非空走 keyset 分页；未指定时间范围默认最近 90 天）。"""
    result = await audit_service.list_audit_logs(
        page=page, page_size=page_size,
        user_id=user_id, user_name=user_name,
        module=module, action=action,
        start_date=start_date, end_date=end_date,
        cursor=cursor,
    )
    return success(result)
