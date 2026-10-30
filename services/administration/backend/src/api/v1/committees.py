"""委员会管理 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.committee import (
    CommitteeCreate,
    CommitteeMeetingCreate,
    CommitteeMeetingQuery,
    CommitteeQuery,
)
from ...services import committee_service

router = APIRouter(prefix="/committees")


@router.get("")
async def list_committees(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    committee_type: str | None = None,
    keyword: str | None = None,
    user: CurrentUser = Depends(require_permission("t_admin_committee:read")),
):
    """委员会列表（分页）。"""
    req = CommitteeQuery(page=page, page_size=page_size, committee_type=committee_type, keyword=keyword)
    result = await committee_service.list_committees(req)
    return success(result)


@router.post("")
async def create_committee(
    req: CommitteeCreate,
    user: CurrentUser = Depends(require_permission("t_admin_committee:create")),
):
    """创建委员会。"""
    result = await committee_service.create_committee(req, user.user_id)
    return success(result, "委员会创建成功")


@router.get("/{committee_id}")
async def get_committee(
    committee_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_committee:read")),
):
    """委员会详情。"""
    result = await committee_service.get_committee(committee_id)
    return success(result)


@router.get("/{committee_id}/meetings")
async def list_meetings(
    committee_id: int,
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    meeting_type: str | None = None,
    keyword: str | None = None,
    user: CurrentUser = Depends(require_permission("t_admin_committee:read")),
):
    """委员会会议记录列表。"""
    req = CommitteeMeetingQuery(page=page, page_size=page_size, meeting_type=meeting_type, keyword=keyword)
    result = await committee_service.list_meetings(committee_id, req)
    return success(result)


@router.post("/{committee_id}/meetings")
async def create_meeting(
    committee_id: int,
    req: CommitteeMeetingCreate,
    user: CurrentUser = Depends(require_permission("t_admin_committee:create")),
):
    """创建委员会会议记录。"""
    result = await committee_service.create_meeting(committee_id, req, user.user_id)
    return success(result, "会议记录创建成功")
