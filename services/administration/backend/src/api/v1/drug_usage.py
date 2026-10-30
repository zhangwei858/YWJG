"""合理用药 API 路由。

融合 hospital-quality-platform 的 drug-usage 模块。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import drug_usage_service

router = APIRouter(prefix="/drug-usage")


@router.get("/stats")
async def get_stats(
    dept_id: int | None = Query(None, ge=1),
    drug_category: str | None = Query(None, max_length=64),
    user: CurrentUser = Depends(require_permission("drug_usage:read")),
):
    """用药按类别统计。"""
    result = await drug_usage_service.get_stats(
        dept_id=dept_id,
        drug_category=drug_category,
        org_id=user.org_id,
    )
    return success(result)


@router.get("/cases")
async def list_cases(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
    dept_id: int | None = Query(None, ge=1),
    drug_category: str | None = Query(None, max_length=64),
    month: str | None = Query(None, max_length=7, regex=r"^\d{4}-\d{2}$"),
    sort_field: str = Query("record_month", regex="^(record_month|usage_rate|ddd_value|unreasonable_count)$"),
    sort_order: str = Query("DESC", regex="^(ASC|DESC)$"),
    user: CurrentUser = Depends(require_permission("drug_usage:read")),
):
    """用药记录分页列表。"""
    result = await drug_usage_service.list_cases(
        page=page,
        page_size=page_size,
        dept_id=dept_id,
        drug_category=drug_category,
        month=month,
        sort_field=sort_field,
        sort_order=sort_order,
        org_id=user.org_id,
    )
    return success(result)
