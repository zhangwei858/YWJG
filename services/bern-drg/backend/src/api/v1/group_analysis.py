"""病组分析 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.group_analysis import GroupAnalysisQuery
from ...services.group_analysis_service import get_analysis_detail, list_analyses_service

router = APIRouter(prefix="")


@router.get("/groups/analysis")
async def get_group_analyses(
    dept_id: int | None = Query(None, description="科室ID"),
    period: str | None = Query(None, max_length=8, description="分析周期 YYYY-MM"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页条数"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """分页查询病组分析列表，支持按科室和周期筛选。"""
    query = GroupAnalysisQuery(
        page=page,
        page_size=page_size,
        dept_id=dept_id,
        period=period,
    )
    result = await list_analyses_service(query)
    return success(result)


@router.get("/groups/analysis/{drg_code}")
async def get_group_analysis_detail(
    drg_code: str,
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """获取指定 DRG 编码的分析详情，含历史周期趋势数据。"""
    result = await get_analysis_detail(drg_code)
    return success(result)
