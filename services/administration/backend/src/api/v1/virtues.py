"""医德医风 API 路由。

设计稿第3轮 §三 医德医风 API。
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.quality import VirtueCreate, VirtueQuery
from ...services import virtue_service

router = APIRouter(prefix="/virtues")


@router.get("")
async def list_virtues(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    physician_id: int | None = None,
    dept_id: int | None = None,
    event_type: str | None = None,
    start_date: date | None = Query(default=None, description="事件日期起"),
    end_date: date | None = Query(default=None, description="事件日期止"),
    user: CurrentUser = Depends(require_permission("virtue:read")),
):
    """医德医风记录列表。"""
    req = VirtueQuery(
        page=page, page_size=page_size, physician_id=physician_id,
        dept_id=dept_id, event_type=event_type,
        start_date=start_date, end_date=end_date,
    )
    result = await virtue_service.list_virtues(req, user.org_id)
    return success(result)


@router.post("")
async def create_virtue(
    req: VirtueCreate,
    user: CurrentUser = Depends(require_permission("virtue:write")),
):
    """登记医德医风事件。"""
    result = await virtue_service.create_virtue(req, user.user_id, user.org_id)
    return success(result, "登记成功")


@router.get("/{virtue_id}")
async def get_virtue(
    virtue_id: int,
    user: CurrentUser = Depends(require_permission("virtue:read")),
):
    """记录详情。"""
    result = await virtue_service.get_virtue(virtue_id)
    return success(result)


@router.delete("/{virtue_id}")
async def delete_virtue(
    virtue_id: int,
    user: CurrentUser = Depends(require_permission("virtue:write")),
):
    """删除记录。"""
    await virtue_service.delete_virtue(virtue_id, user.user_id, user.org_id)
    return success(None, "已删除")
