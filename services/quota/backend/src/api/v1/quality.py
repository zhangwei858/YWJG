"""质量分析 API 路由。

设计稿第5轮 §三 质量分析 API。
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.quality_dashboard import (
    QualityDataCreate,
    QualityDataQuery,
    QualityDeptSummaryQuery,
    QualityIndicatorQuery,
    QualityTrendQuery,
)
from ...services import quality_service

router = APIRouter(prefix="/quality")


@router.get("/indicators")
async def list_indicators(
    category: str | None = None,
    is_active: int | None = Query(None, ge=0, le=1),
    user: CurrentUser = Depends(require_permission("quality:read")),
):
    """质量指标列表。"""
    req = QualityIndicatorQuery(category=category, is_active=is_active)
    result = await quality_service.list_indicators(req)
    return success(result)


@router.get("/data")
async def list_quality_data(
    indicator_code: str | None = Query(None, max_length=32),
    dept_id: int | None = Query(None, ge=1),
    start_date: date | None = Query(None, description="周期开始下限 YYYY-MM-DD"),
    end_date: date | None = Query(None, description="周期结束上限 YYYY-MM-DD"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("quality:read")),
):
    """指标数据查询（P2-7：入参类型注解 + 分页 LIMIT）。"""
    req = QualityDataQuery(
        indicator_code=indicator_code,
        dept_id=dept_id,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )
    result = await quality_service.list_quality_data(req)
    return success(result)


@router.post("/data")
async def create_quality_data(
    req: QualityDataCreate,
    user: CurrentUser = Depends(require_permission("quality:write")),
):
    """录入指标数据。"""
    result = await quality_service.create_quality_data(req, user.user_id)
    return success(result, "指标数据录入成功")


@router.get("/trends")
async def get_trends(
    indicator_code: str | None = Query(None, max_length=32),
    dept_id: int | None = None,
    months: int = Query(6, ge=1, le=24),
    user: CurrentUser = Depends(require_permission("quality:read")),
):
    """趋势分析。"""
    req = QualityTrendQuery(indicator_code=indicator_code, dept_id=dept_id, months=months)
    result = await quality_service.get_trends(req)
    return success(result)


@router.get("/dept-summary")
async def get_dept_summary(
    indicator_code: str | None = None,
    dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("quality:read")),
):
    """科室质量汇总。"""
    req = QualityDeptSummaryQuery(indicator_code=indicator_code, dept_id=dept_id)
    result = await quality_service.get_dept_summary(req)
    return success(result)
