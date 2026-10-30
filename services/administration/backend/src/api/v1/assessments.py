"""医师考核 API 路由。

路径前缀：/api/v1/admin/assessments
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.assessment import AssessmentCreate, AssessmentQuery
from ...services import assessment_service

router = APIRouter(prefix="/assessments")


@router.get("")
async def list_assessments(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=500),
    physician_id: int | None = None,
    assessment_type: str | None = None,
    user: CurrentUser = Depends(require_permission("assessment:read")),
):
    """考核记录列表（分页）。"""
    req = AssessmentQuery(page=page, page_size=page_size, physician_id=physician_id, assessment_type=assessment_type)
    result = await assessment_service.list_assessments(req)
    return success(result)


@router.post("")
async def create_assessment(
    req: AssessmentCreate,
    user: CurrentUser = Depends(require_permission("assessment:write")),
):
    """创建考核记录。"""
    result = await assessment_service.create_assessment(req, user.user_id)
    return success(result, "考核记录创建成功")


@router.get("/{assessment_id}")
async def get_assessment(
    assessment_id: int,
    user: CurrentUser = Depends(require_permission("assessment:read")),
):
    """考核记录详情。"""
    result = await assessment_service.get_assessment(assessment_id)
    return success(result)


@router.get("/t_admin_physician/{physician_id}")
async def get_by_physician(
    physician_id: int,
    user: CurrentUser = Depends(require_permission("assessment:read")),
):
    """获取某医师所有考核记录。"""
    result = await assessment_service.get_by_physician(physician_id)
    return success(result)
