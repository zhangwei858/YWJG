"""通知公告 API 路由。

设计稿第4轮 §三 通知公告 API。
路径前缀：/api/v1/notices
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.medadmin import NoticeCreate, NoticeQuery
from ...services import notice_service

router = APIRouter(prefix="/notices")


@router.get("")
async def list_notices(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    notice_type: str | None = None,
    status: int | None = Query(None, ge=1, le=3),
    keyword: str | None = None,
    user: CurrentUser = Depends(require_permission("t_admin_notice:read")),
):
    """通知列表。"""
    req = NoticeQuery(
        page=page, page_size=page_size, notice_type=notice_type,
        status=status, keyword=keyword,
    )
    result = await notice_service.list_notices(req, user.org_id)
    return success(result)


@router.post("")
async def create_notice(
    req: NoticeCreate,
    user: CurrentUser = Depends(require_permission("t_admin_notice:write")),
):
    """创建通知（支持立即发布或保存草稿）。"""
    result = await notice_service.create_notice(req, user.user_id, user.org_id)
    return success(result, "通知已创建")


@router.get("/{notice_id}")
async def get_notice(
    notice_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_notice:read")),
):
    """通知详情。"""
    result = await notice_service.get_notice(notice_id)
    return success(result)


@router.post("/{notice_id}/read")
async def mark_read(
    notice_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_notice:read")),
):
    """标记通知已阅（幂等）。"""
    result = await notice_service.mark_read(notice_id, user.user_id)
    return success(result)


@router.get("/{notice_id}/read-stats")
async def get_read_stats(
    notice_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_notice:write")),
):
    """已阅统计。"""
    result = await notice_service.get_read_stats(notice_id)
    return success(result)


@router.delete("/{notice_id}")
async def revoke_notice(
    notice_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_notice:write")),
):
    """撤回通知。"""
    result = await notice_service.revoke_notice(notice_id, user.user_id)
    return success(result, "通知已撤回")
