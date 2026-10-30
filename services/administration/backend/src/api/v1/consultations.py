"""会诊管理 API 路由。

设计稿第4轮 §三 会诊管理 API。
路径前缀：/api/v1/consultations
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.medadmin import (
    ConsultationApply,
    ConsultationApprove,
    ConsultationComplete,
    ConsultationQuery,
)
from ...services import consultation_service

router = APIRouter(prefix="/consultations")


# =====================================================
# 列表 + 我的申请（必须在 /{id} 之前注册）
# =====================================================
@router.get("")
async def list_consultations(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=4),
    type: str | None = None,
    apply_dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("t_admin_consult:read")),
):
    """会诊列表。"""
    req = ConsultationQuery(
        page=page, page_size=page_size, status=status,
        type=type, apply_dept_id=apply_dept_id,
    )
    result = await consultation_service.list_consultations(req, user.org_id)
    return success(result)


@router.get("/my-apply")
async def my_apply(
    user: CurrentUser = Depends(require_permission("t_admin_consult:apply")),
):
    """我的会诊申请。"""
    result = await consultation_service.my_applications(user.user_id)
    return success(result)


@router.post("")
async def apply_consultation(
    req: ConsultationApply,
    user: CurrentUser = Depends(require_permission("t_admin_consult:apply")),
):
    """发起会诊申请。"""
    result = await consultation_service.apply_consultation(req, user.user_id, user.org_id)
    return success(result, "会诊申请已提交")


# =====================================================
# 详情 + 审批 + 完成
# =====================================================
@router.get("/{consult_id}")
async def get_consultation(
    consult_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_consult:read")),
):
    """会诊详情。"""
    result = await consultation_service.get_consultation(consult_id)
    return success(result)


@router.post("/{consult_id}/approve")
async def approve_consultation(
    consult_id: int,
    req: ConsultationApprove,
    user: CurrentUser = Depends(require_permission("t_admin_consult:approve")),
):
    """审批会诊。"""
    result = await consultation_service.approve_consultation(consult_id, req, user.user_id)
    return success(result, "审批完成")


@router.post("/{consult_id}/complete")
async def complete_consultation(
    consult_id: int,
    req: ConsultationComplete,
    user: CurrentUser = Depends(require_permission("t_admin_consult:complete")),
):
    """完成会诊（填写会诊意见）。"""
    result = await consultation_service.complete_consultation(consult_id, req, user.user_id, user.org_id)
    return success(result, "会诊已完成")
