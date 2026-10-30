"""重大手术报告 API 路由。

设计稿第4轮 §三 重大手术 API。
路径前缀：/api/v1/surgery-reports
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.medadmin import (
    SurgeryApprove,
    SurgeryQuery,
    SurgeryReportApply,
)
from ...services import surgery_service

router = APIRouter(prefix="/surgery-reports")


@router.get("")
async def list_surgery_reports(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=3),
    physician_id: int | None = None,
    surgery_level: int | None = Query(None, ge=1, le=4),
    user: CurrentUser = Depends(require_permission("surgery:read")),
):
    """手术报告列表。"""
    req = SurgeryQuery(
        page=page, page_size=page_size, status=status,
        physician_id=physician_id, surgery_level=surgery_level,
        org_id=user.org_id,
    )
    result = await surgery_service.list_surgery_reports(req, user.org_id)
    return success(result)


@router.post("")
async def apply_surgery_report(
    req: SurgeryReportApply,
    user: CurrentUser = Depends(require_permission("surgery:apply")),
):
    """提交重大手术报告。"""
    result = await surgery_service.apply_surgery_report(req, user.user_id, user.org_id)
    return success(result, "手术报告已提交")


@router.get("/{report_id}")
async def get_surgery_report(
    report_id: int,
    user: CurrentUser = Depends(require_permission("surgery:read")),
):
    """手术报告详情。"""
    result = await surgery_service.get_surgery_report(report_id)
    return success(result)


@router.post("/{report_id}/approve")
async def approve_surgery_report(
    report_id: int,
    req: SurgeryApprove,
    user: CurrentUser = Depends(require_permission("surgery:approve")),
):
    """审批手术报告。"""
    result = await surgery_service.approve_surgery_report(
        report_id, req, user.user_id, user.org_id
    )
    return success(result, "审批完成")
