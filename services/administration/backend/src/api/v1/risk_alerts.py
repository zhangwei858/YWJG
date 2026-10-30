"""风险预警 API 路由。

路径前缀：/api/v1/admin/risks
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.risk import (
    RiskRuleCreate, RiskRuleUpdate, RiskRuleQuery,
    RiskAlertQuery, RiskAlertHandle,
)
from ...services import risk_service

router = APIRouter(prefix="/risks")


# =====================================================
# 规则管理
# =====================================================
@router.get("/rules")
async def list_rules(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=500),
    rule_category: str | None = None,
    is_active: int | None = Query(None, ge=0, le=1),
    user: CurrentUser = Depends(require_permission("risk:read")),
):
    """预警规则列表（分页）。"""
    req = RiskRuleQuery(page=page, page_size=page_size, rule_category=rule_category, is_active=is_active)
    result = await risk_service.list_rules(req)
    return success(result)


@router.post("/rules")
async def create_rule(
    req: RiskRuleCreate,
    user: CurrentUser = Depends(require_permission("risk:write")),
):
    """创建预警规则。"""
    result = await risk_service.create_rule(req, user.user_id)
    return success(result, "规则创建成功")


@router.put("/rules/{rule_id}")
async def update_rule(
    rule_id: int,
    req: RiskRuleUpdate,
    user: CurrentUser = Depends(require_permission("risk:write")),
):
    """更新预警规则。"""
    result = await risk_service.update_rule(rule_id, req, user.user_id)
    return success(result, "规则更新成功")


@router.delete("/rules/{rule_id}")
async def delete_rule(
    rule_id: int,
    user: CurrentUser = Depends(require_permission("risk:write")),
):
    """删除预警规则。"""
    await risk_service.delete_rule(rule_id, user.user_id)
    return success({"rule_id": rule_id}, "规则删除成功")


# =====================================================
# 预警记录
# =====================================================
@router.get("/alerts")
async def list_alerts(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=500),
    rule_id: int | None = None,
    status: int | None = Query(None, ge=0, le=2),
    alert_level: int | None = Query(None, ge=1, le=3),
    user: CurrentUser = Depends(require_permission("risk:read")),
):
    """预警记录列表（分页+过滤）。"""
    req = RiskAlertQuery(page=page, page_size=page_size, rule_id=rule_id, status=status, alert_level=alert_level)
    result = await risk_service.list_alerts(req)
    return success(result)


@router.post("/alerts/{alert_id}/handle")
async def handle_alert(
    alert_id: int,
    req: RiskAlertHandle,
    user: CurrentUser = Depends(require_permission("risk:write")),
):
    """处理预警记录。"""
    result = await risk_service.handle_alert(alert_id, req, user.user_id)
    return success(result, "预警已处理")
