"""三级查房 API 路由。

融合 hospital-quality-platform 的 ward-rounds 模块。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import ward_rounds_service

router = APIRouter(prefix="/ward-rounds")


@router.get("/stats")
async def get_stats(
    dept_id: int | None = Query(None, ge=1),
    user: CurrentUser = Depends(require_permission("ward_round:read")),
):
    """查房按级别统计。"""
    result = await ward_rounds_service.get_stats(dept_id=dept_id, org_id=user.org_id)
    return success(result)


@router.get("/cases")
async def list_cases(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
    dept_id: int | None = Query(None, ge=1),
    round_level: str | None = Query(None, max_length=64),
    keyword: str | None = Query(None, max_length=64),
    sort_field: str = Query("round_date", regex="^(round_date|record_quality|patient_count)$"),
    sort_order: str = Query("DESC", regex="^(ASC|DESC)$"),
    user: CurrentUser = Depends(require_permission("ward_round:read")),
):
    """查房记录分页列表。"""
    result = await ward_rounds_service.list_cases(
        page=page,
        page_size=page_size,
        dept_id=dept_id,
        round_level=round_level,
        keyword=keyword,
        sort_field=sort_field,
        sort_order=sort_order,
        org_id=user.org_id,
    )
    return success(result)
