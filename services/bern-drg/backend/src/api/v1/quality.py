"""质量分析 API 路由。"""
from __future__ import annotations
from fastapi import APIRouter, Depends, Query
from datetime import date
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import quality_service
from ...schemas.quality import QualityIndicatorQuery, QualityDataQuery, QualityTrendQuery, QualityDeptSummaryQuery

router = APIRouter(prefix="/quality")


@router.get("/indicators")
async def list_indicators(
    category: str | None = None,
    is_active: int | None = Query(None, ge=0, le=1),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    result = await quality_service.list_indicators(QualityIndicatorQuery(category=category, is_active=is_active))
    return success(result)


@router.get("/data")
async def list_data(
    indicator_code: str | None = None,
    dept_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    result = await quality_service.list_data(QualityDataQuery(indicator_code=indicator_code, dept_id=dept_id, start_date=start_date, end_date=end_date))
    return success(result)


@router.get("/trends")
async def get_trends(
    indicator_code: str = Query(..., max_length=32),
    dept_id: int | None = None,
    months: int = Query(6, ge=1, le=24),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    result = await quality_service.get_trends(QualityTrendQuery(indicator_code=indicator_code, dept_id=dept_id, months=months))
    return success(result)


@router.get("/dept-summary")
async def get_dept_summary(
    indicator_code: str | None = None,
    dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    result = await quality_service.get_dept_summary(QualityDeptSummaryQuery(indicator_code=indicator_code, dept_id=dept_id))
    return success(result)
