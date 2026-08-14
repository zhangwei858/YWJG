"""Dashboard API 路由：工作台概览、待办事项、预警通知、快捷入口、全局搜索、院领导驾驶舱。

设计稿第5轮 §三 Dashboard API + §五 全局搜索 + §六 院领导驾驶舱。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.dashboard import (
    AlertQuery,
    DashboardOverviewQuery,
    GlobalSearchQuery,
    PendingTaskQuery,
)
from ...services import dashboard_service

router = APIRouter(prefix="/dashboard")


@router.get("/overview")
async def get_overview(
    dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("dashboard:read")),
):
    """工作台概览：统计卡片 + 待办数 + 预警数。"""
    req = DashboardOverviewQuery(dept_id=dept_id)
    result = await dashboard_service.get_overview(req, user.user_id, user.role_code, user.dept_id, user.org_id)
    return success(result)


@router.get("/pending-tasks")
async def list_pending_tasks(
    task_type: str | None = None,
    status: int | None = None,
    limit: int = Query(10, ge=1, le=50),
    user: CurrentUser = Depends(require_permission("dashboard:read")),
):
    """待办事项列表。"""
    req = PendingTaskQuery(task_type=task_type, status=status, limit=limit)
    result = await dashboard_service.list_pending_tasks(req, user.user_id, user.role_code, user.dept_id, user.org_id)
    return success(result)


@router.get("/alerts")
async def list_alerts(
    alert_type: str | None = None,
    severity: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    user: CurrentUser = Depends(require_permission("dashboard:read")),
):
    """预警通知列表。"""
    req = AlertQuery(alert_type=alert_type, severity=severity, limit=limit)
    result = await dashboard_service.list_alerts(req, user.user_id, user.role_code, user.org_id)
    return success(result)


@router.get("/quick-actions")
async def get_quick_actions(
    user: CurrentUser = Depends(require_permission("dashboard:read")),
):
    """快捷入口配置。"""
    result = await dashboard_service.get_quick_actions(user.role_code, user.permissions)
    return success(result)


@router.get("/search")
async def global_search(
    keyword: str = Query(..., min_length=1, max_length=64),
    category: str | None = Query(None, description="physician/department/policy/all"),
    limit: int = Query(10, ge=1, le=50),
    user: CurrentUser = Depends(require_permission("dashboard:read")),
):
    """全局搜索：医师/科室/制度文档。"""
    req = GlobalSearchQuery(keyword=keyword, category=category, limit=limit)
    result = await dashboard_service.global_search(req)
    return success(result)


@router.get("/leader")
async def get_leader_dashboard(
    user: CurrentUser = Depends(require_permission("dashboard:read")),
):
    """院领导驾驶舱：大屏数据聚合。"""
    result = await dashboard_service.get_leader_dashboard(user.org_id)
    return success(result)
