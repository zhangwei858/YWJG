"""病案首页质控 API 路由。

融合 hospital-quality-platform 的 homepage-qc 模块。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import homepage_qc_service

router = APIRouter(prefix="/homepage-qc")


@router.get("/stats")
async def get_stats(
    dept_id: int | None = Query(None, ge=1),
    user: CurrentUser = Depends(require_permission("homepage_qc:read")),
):
    """首页质控统计概览。"""
    result = await homepage_qc_service.get_stats(dept_id=dept_id)
    return success(result)


@router.get("/cases")
async def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    dept_id: int | None = Query(None, ge=1),
    qc_type: str | None = Query(None, max_length=32),
    status: str | None = Query(None, max_length=8),
    keyword: str | None = Query(None, max_length=64),
    sort_field: str = Query("check_date", regex="^(check_date|score|defect_count)$"),
    sort_order: str = Query("DESC", regex="^(ASC|DESC)$"),
    user: CurrentUser = Depends(require_permission("homepage_qc:read")),
):
    """首页质控病例分页列表。"""
    result = await homepage_qc_service.list_cases(
        page=page,
        page_size=page_size,
        dept_id=dept_id,
        qc_type=qc_type,
        status=status,
        keyword=keyword,
        sort_field=sort_field,
        sort_order=sort_order,
    )
    return success(result)
