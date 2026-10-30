"""住院总医师申请 API 路由。

设计稿第4轮 §三 住院总医师 API。
路径前缀：/api/v1/residency-totals
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.medadmin import ResidencyApply, ResidencyApprove, ResidencyQuery
from ...services import residency_service

router = APIRouter(prefix="/residency-totals")


@router.get("")
async def list_residency(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=2),
    physician_id: int | None = None,
    user: CurrentUser = Depends(require_permission("residency:read")),
):
    """住院总申请列表。"""
    req = ResidencyQuery(
        page=page, page_size=page_size, status=status, physician_id=physician_id,
    )
    result = await residency_service.list_residency(req, user.org_id)
    return success(result)


@router.post("")
async def apply_residency(
    req: ResidencyApply,
    user: CurrentUser = Depends(require_permission("residency:apply")),
):
    """提交住院总申请。"""
    result = await residency_service.apply_residency(req, user.user_id, user.org_id)
    return success(result, "申请已提交")


@router.post("/{residency_id}/approve")
async def approve_residency(
    residency_id: int,
    req: ResidencyApprove,
    user: CurrentUser = Depends(require_permission("residency:approve")),
):
    """审批住院总申请。"""
    result = await residency_service.approve_residency(residency_id, req, user.user_id, user.org_id)
    return success(result, "审批完成")
