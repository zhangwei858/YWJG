"""满意度调查 API 路由。

路径前缀：/api/v1/admin/surveys
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.survey import (
    SatisfactionResponseSubmit,
    SatisfactionSurveyCreate,
)
from ...services import survey_service

router = APIRouter(prefix="/surveys")


# =====================================================
# 问卷 CRUD
# =====================================================
@router.get("")
async def list_surveys(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
    survey_type: str | None = None,
    status: int | None = None,
    user: CurrentUser = Depends(require_permission("survey:read")),
):
    """问卷列表（分页）。"""
    result = await survey_service.list_surveys(
        page=page, page_size=page_size,
        survey_type=survey_type, status=status,
    )
    return success(result)


@router.post("")
async def create_survey(
    req: SatisfactionSurveyCreate,
    user: CurrentUser = Depends(require_permission("survey:create")),
):
    """创建问卷。"""
    result = await survey_service.create_survey(req, user.user_id)
    return success(result, "问卷创建成功")


@router.get("/{survey_id}")
async def get_survey(
    survey_id: int,
    user: CurrentUser = Depends(require_permission("survey:read")),
):
    """问卷详情。"""
    result = await survey_service.get_survey(survey_id)
    return success(result)


@router.post("/{survey_id}/publish")
async def publish_survey(
    survey_id: int,
    user: CurrentUser = Depends(require_permission("survey:create")),
):
    """发布问卷（草稿 → 进行中），发布后答卷方可提交。"""
    result = await survey_service.publish_survey(survey_id, user.user_id)
    return success(result, "问卷已发布")


@router.delete("/{survey_id}")
async def delete_survey(
    survey_id: int,
    user: CurrentUser = Depends(require_permission("survey:delete")),
):
    """删除问卷（软删除，进行中的问卷不可删）。"""
    result = await survey_service.delete_survey(survey_id, user.user_id)
    return success(result, "问卷已删除")


# =====================================================
# 答卷提交
# =====================================================
@router.post("/{survey_id}/submit")
async def submit_response(
    survey_id: int,
    req: SatisfactionResponseSubmit,
    user: CurrentUser = Depends(require_permission("survey:submit")),
):
    """提交答卷。"""
    result = await survey_service.submit_response(survey_id, req, user.user_id)
    return success(result, "答卷提交成功")


# =====================================================
# 统计分析
# =====================================================
@router.get("/{survey_id}/statistics")
async def get_statistics(
    survey_id: int,
    user: CurrentUser = Depends(require_permission("survey:read")),
):
    """问卷统计（各题平均分 + 满意度分布）。"""
    result = await survey_service.get_statistics(survey_id)
    return success(result)
