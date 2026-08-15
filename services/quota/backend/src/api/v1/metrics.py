"""指标监控中心 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.metrics import (
    MetricCreate,
    MetricUpdate,
    MetricDataCreate,
    MetricDataQuery,
    MetricTargetCreate,
    MetricTargetUpdate,
    DashboardQuery,
)
from ...services import metrics_service

router = APIRouter(prefix="/metrics")


# =====================================================
# 指标配置 CRUD
# =====================================================
@router.get("/config")
async def list_config(
    category: str | None = Query(None, description="分类过滤"),
    user: CurrentUser = Depends(require_permission("metrics:read")),
):
    """指标配置列表。"""
    result = await metrics_service.list_metrics(category=category)
    return success(result)


@router.post("/config")
async def create_config(
    req: MetricCreate,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """创建指标配置。"""
    result = await metrics_service.create_metric(req, user.user_id)
    return success(result, "指标配置创建成功")


@router.put("/config/{code}")
async def update_config(
    code: str,
    req: MetricUpdate,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """更新指标配置。"""
    result = await metrics_service.update_metric(code, req, user.user_id)
    return success(result, "指标配置更新成功")


# =====================================================
# 指标数据 CRUD
# =====================================================
@router.get("/data")
async def list_data(
    metric_code: str | None = Query(None),
    dept_id: int | None = Query(None),
    category: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("metrics:read")),
):
    """指标数据列表（分页）。"""
    req = MetricDataQuery(
        metric_code=metric_code,
        dept_id=dept_id,
        category=category,
        page=page,
        page_size=page_size,
    )
    result = await metrics_service.list_metric_data(req)
    return success(result)


@router.post("/data")
async def create_data(
    req: MetricDataCreate,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """录入指标数据。"""
    result = await metrics_service.create_metric_data(req, user.user_id)
    return success(result, "指标数据录入成功")


@router.delete("/data/{data_id}")
async def delete_data(
    data_id: int,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """删除指标数据。"""
    result = await metrics_service.delete_metric_data(data_id, user.user_id)
    return success(result, "指标数据删除成功")


# =====================================================
# 指标目标 CRUD
# =====================================================
@router.get("/targets")
async def list_targets(
    metric_code: str | None = Query(None),
    dept_id: int | None = Query(None),
    user: CurrentUser = Depends(require_permission("metrics:read")),
):
    """指标目标列表。"""
    result = await metrics_service.list_targets(metric_code=metric_code, dept_id=dept_id)
    return success(result)


@router.post("/targets")
async def create_target(
    req: MetricTargetCreate,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """创建/更新指标目标。"""
    result = await metrics_service.create_target(req, user.user_id)
    return success(result, "指标目标创建成功")


@router.put("/targets/{target_id}")
async def update_target(
    target_id: int,
    req: MetricTargetUpdate,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """更新指标目标。"""
    result = await metrics_service.update_target(target_id, req, user.user_id)
    return success(result, "指标目标更新成功")


@router.delete("/targets/{target_id}")
async def delete_target(
    target_id: int,
    user: CurrentUser = Depends(require_permission("metrics:write")),
):
    """删除指标目标。"""
    result = await metrics_service.delete_target(target_id, user.user_id)
    return success(result, "指标目标删除成功")


# =====================================================
# 看板
# =====================================================
@router.get("/dashboard")
async def get_dashboard(
    dept_id: int | None = Query(None, description="科室ID，不传表示全院"),
    user: CurrentUser = Depends(require_permission("metrics:read")),
):
    """指标看板：聚合当前值+达标判定。"""
    req = DashboardQuery(dept_id=dept_id)
    result = await metrics_service.get_dashboard(req)
    return success(result)
