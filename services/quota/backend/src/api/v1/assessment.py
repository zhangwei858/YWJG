"""三级公立医院绩效考核 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, success
from ...services import assessment_service

router = APIRouter(prefix="/ph-assessment")


@router.get("/overview")
async def get_overview(
    user: CurrentUser = Depends(require_permission("accreditation:read")),
):
    """考核总览。"""
    return success(await assessment_service.get_overview())


@router.get("/indicators")
async def get_indicators(
    dimension: str | None = Query(None, description="按维度过滤，不传则返回全部"),
    user: CurrentUser = Depends(require_permission("accreditation:read")),
):
    """指标列表（按维度分组）。"""
    return success(await assessment_service.get_indicators(dimension))


@router.get("/indicator/{indicator_id}")
async def get_indicator(
    indicator_id: int,
    user: CurrentUser = Depends(require_permission("accreditation:read")),
):
    """单个指标详情（含历史趋势）。"""
    result = await assessment_service.get_indicator(indicator_id)
    if result is None:
        raise NotFoundError(f"考核指标 {indicator_id} 不存在")
    return success(result)
