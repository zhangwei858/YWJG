"""MDT 会诊管理 API 路由。

状态机：0=待申请 → 1=待审批 → 2=已拒绝 → 3=已确认 → 4=已完成 → 5=已取消
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.mdt import MdtApprove, MdtComplete, MdtMemberAdd, MdtCreate
from ...services import mdt_service

router = APIRouter(prefix="/mdt")


# =====================================================
# 列表（必须在 /{id} 之前注册）
# =====================================================
@router.get("")
async def list_mdts(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=5),
    apply_dept_id: int | None = Query(None),
    keyword: str | None = Query(None),
    user: CurrentUser = Depends(require_permission("mdt:read")),
):
    """MDT 会诊列表。"""
    result = await mdt_service.list_mdts(
        page=page, page_size=page_size,
        status=status, apply_dept_id=apply_dept_id, keyword=keyword,
        org_id=user.org_id,
    )
    return success(result)


@router.post("")
async def create_mdt(
    req: MdtCreate,
    user: CurrentUser = Depends(require_permission("mdt:create")),
):
    """申请 MDT 会诊。"""
    result = await mdt_service.create_mdt(
        title=req.title,
        disease_type=req.disease_type,
        apply_dept_id=req.apply_dept_id,
        apply_reason=req.apply_reason,
        planned_time=req.planned_time,
        location=req.location,
        operator_id=user.user_id,
        org_id=user.org_id,
    )
    return success(result, "MDT 申请已提交")


# =====================================================
# 详情 + 审批 + 成员 + 完成
# =====================================================
@router.get("/{mdt_id}")
async def get_mdt(
    mdt_id: int,
    user: CurrentUser = Depends(require_permission("mdt:read")),
):
    """MDT 详情（含参与人员）。"""
    result = await mdt_service.get_mdt(mdt_id, user.org_id)
    return success(result)


@router.post("/{mdt_id}/approve")
async def approve_mdt(
    mdt_id: int,
    req: MdtApprove,
    user: CurrentUser = Depends(require_permission("mdt:approve")),
):
    """审批 MDT 申请。"""
    result = await mdt_service.approve_mdt(mdt_id, req, user.user_id, user.org_id)
    return success(result, "审批完成")


@router.post("/{mdt_id}/members")
async def add_member(
    mdt_id: int,
    req: MdtMemberAdd,
    user: CurrentUser = Depends(require_permission("mdt:member")),
):
    """添加 MDT 参与人员。"""
    result = await mdt_service.add_member(mdt_id, req, user.user_id, user.org_id)
    return success(result, "人员已添加")


@router.post("/{mdt_id}/complete")
async def complete_mdt(
    mdt_id: int,
    req: MdtComplete,
    user: CurrentUser = Depends(require_permission("mdt:complete")),
):
    """完成 MDT 会诊。"""
    result = await mdt_service.complete_mdt(mdt_id, req, user.user_id, user.org_id)
    return success(result, "MDT 会诊已完成")
