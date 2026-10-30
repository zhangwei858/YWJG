"""不良事件 API 路由。

设计稿第3轮 §三 不良事件 API。
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.quality import (
    IncidentDispatch,
    IncidentInvestigate,
    IncidentQuery,
    IncidentRectify,
    IncidentReport,
)
from ...services import incident_service

router = APIRouter(prefix="/incidents")


@router.get("")
async def list_incidents(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    dept_id: int | None = None,
    incident_type: str | None = None,
    incident_level: int | None = Query(None, ge=1, le=4),
    status: int | None = Query(None, ge=0, le=4),
    start_date: date | None = Query(default=None, description="发生日期起"),
    end_date: date | None = Query(default=None, description="发生日期止"),
    keyword: str | None = None,
    user: CurrentUser = Depends(require_permission("incident:read")),
):
    """事件列表。"""
    req = IncidentQuery(
        page=page, page_size=page_size, dept_id=dept_id,
        incident_type=incident_type, incident_level=incident_level,
        status=status, start_date=start_date, end_date=end_date, keyword=keyword,
    )
    result = await incident_service.list_incidents(req, user.org_id)
    return success(result)


@router.post("/report")
async def report_incident(
    req: IncidentReport,
    user: CurrentUser = Depends(require_permission("incident:report")),
):
    """上报事件（支持匿名）。"""
    result = await incident_service.report_incident(req, user.user_id)
    return success(result, "事件已上报")


@router.get("/statistics")
async def get_statistics(
    user: CurrentUser = Depends(require_permission("incident:read")),
):
    """事件统计。"""
    result = await incident_service.get_statistics()
    return success(result)


@router.get("/my-reports")
async def my_reports(
    user: CurrentUser = Depends(require_permission("incident:report")),
):
    """我的上报记录。"""
    result = await incident_service.my_reports(user.user_id)
    return success(result)


@router.get("/{incident_id}")
async def get_incident(
    incident_id: int,
    user: CurrentUser = Depends(require_permission("incident:read")),
):
    """事件详情。"""
    result = await incident_service.get_incident(incident_id, user.org_id)
    return success(result)


@router.post("/{incident_id}/investigate")
async def investigate(
    incident_id: int,
    req: IncidentInvestigate,
    user: CurrentUser = Depends(require_permission("incident:investigate")),
):
    """启动调查。"""
    result = await incident_service.investigate(incident_id, req, user.user_id, user.org_id)
    return success(result, "调查已启动")


@router.post("/{incident_id}/dispatch")
async def dispatch(
    incident_id: int,
    req: IncidentDispatch,
    user: CurrentUser = Depends(require_permission("incident:investigate")),
):
    """派发整改：调查中(1) → 待整改(2)。只有待整改状态才能提交整改完结。"""
    result = await incident_service.dispatch(incident_id, req, user.user_id, user.org_id)
    return success(result, "整改已派发")


@router.post("/{incident_id}/rectify")
async def rectify(
    incident_id: int,
    req: IncidentRectify,
    user: CurrentUser = Depends(require_permission("incident:rectify")),
):
    """提交整改（仅待整改状态；状态机 ADMIN-014）。"""
    result = await incident_service.rectify(incident_id, req, user.user_id, user.org_id)
    return success(result, "整改已提交")
