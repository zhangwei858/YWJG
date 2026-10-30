"""医疗纠纷管理 API 路由。

路径前缀：/api/v1/admin（由 __init__.py 统一设置）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.complaint import ComplaintCreate, ComplaintTransfer, ComplaintUpdate, ComplaintQuery
from ...services import complaint_service

router = APIRouter(prefix="/complaints")


@router.get("")
async def list_complaints(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=3),
    complaint_type: str | None = None,
    dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("t_admin_complaint:read")),
):
    """投诉列表（分页）。"""
    req = ComplaintQuery(
        page=page,
        page_size=page_size,
        status=status,
        complaint_type=complaint_type,
        dept_id=dept_id,
    )
    result = await complaint_service.list_complaints(req, user.org_id)
    return success(result)


@router.post("")
async def create_complaint(
    req: ComplaintCreate,
    user: CurrentUser = Depends(require_permission("t_admin_complaint:create")),
):
    """创建投诉记录。"""
    result = await complaint_service.create_complaint(req, user.user_id, user.org_id)
    return success(result, "投诉已创建")


@router.get("/{complaint_id}")
async def get_complaint(
    complaint_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_complaint:read")),
):
    """投诉详情（含转办记录）。"""
    result = await complaint_service.get_complaint(complaint_id, user.org_id)
    return success(result)


@router.put("/{complaint_id}")
async def update_complaint(
    complaint_id: int,
    req: ComplaintUpdate,
    user: CurrentUser = Depends(require_permission("t_admin_complaint:update")),
):
    """更新投诉信息。"""
    result = await complaint_service.update_complaint(complaint_id, req, user.user_id, user.org_id)
    return success(result, "投诉已更新")


@router.post("/{complaint_id}/transfer")
async def transfer_complaint(
    complaint_id: int,
    req: ComplaintTransfer,
    user: CurrentUser = Depends(require_permission("t_admin_complaint:transfer")),
):
    """转办投诉。"""
    result = await complaint_service.transfer_complaint(complaint_id, req, user.user_id, user.org_id)
    return success(result, "转办成功")
