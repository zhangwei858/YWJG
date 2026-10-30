"""质控预警 API 路由。

融合 hospital-quality-platform 的 alerts 模块。
支持红/橙/黄三级预警处理流程。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import qc_alerts_service

router = APIRouter(prefix="/qc-alerts")


class HandleAlertRequest(BaseModel):
    handler: str = Field(..., max_length=64)
    status: str = Field(..., pattern="^(处理中|已关闭)$")


@router.get("/alerts")
async def list_alerts(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
    level: str | None = Query(None, regex="^(红色|橙色|黄色)$"),
    status: str | None = Query(None, regex="^(未处理|处理中|已关闭)$"),
    dept_id: int | None = Query(None, ge=1),
    user: CurrentUser = Depends(require_permission("qc_alert:read")),
):
    """预警列表分页。"""
    result = await qc_alerts_service.list_alerts(
        page=page,
        page_size=page_size,
        level=level,
        status=status,
        dept_id=dept_id,
        org_id=user.org_id,
    )
    return success(result)


@router.put("/alerts/{alert_id}/handle")
async def handle_alert(
    alert_id: int,
    req: HandleAlertRequest,
    user: CurrentUser = Depends(require_permission("qc_alert:write")),
):
    """处理预警。"""
    # service 内 UPDATE 0 行时自行区分 404/403/409，此处无需兜底判断
    await qc_alerts_service.handle_alert(
        alert_id=alert_id,
        handler=req.handler,
        status=req.status,
        user_id=user.user_id,
        org_id=user.org_id,
    )
    return success(None, "预警处理成功")
