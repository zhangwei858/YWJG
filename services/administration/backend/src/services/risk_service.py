"""风险预警管理服务。

风险预警规则 CRUD + 预警记录查询与处理。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..database import db
from ..schemas.risk import RiskRuleCreate, RiskRuleUpdate, RiskRuleQuery, RiskAlertQuery, RiskAlertHandle
from ..sql import risk_alerts as sql_risk

logger = logging.getLogger(__name__)

ALERT_LEVEL_MAP = {1: "低", 2: "中", 3: "高"}
ALERT_STATUS_MAP = {0: "待处理", 1: "已处理", 2: "已忽略"}


async def list_rules(req: RiskRuleQuery) -> dict:
    """分页查询规则列表。"""
    where_parts = ["r.is_deleted = 0"]
    args: list[Any] = []
    if req.rule_category:
        args.append(req.rule_category)
        where_parts.append(f"r.rule_category = ${len(args)}")
    if req.is_active is not None:
        args.append(req.is_active)
        where_parts.append(f"r.is_active = ${len(args)}")

    where_sql = "WHERE " + " AND ".join(where_parts)
    offset = (req.page - 1) * req.page_size

    total = await db.fetchval(sql_risk.RULE_COUNT % {"where": where_sql}, *args)
    rows = await db.fetch(sql_risk.RULE_LIST % {"where": where_sql, "page_size": req.page_size, "offset": offset}, *args)

    items = [_format_rule(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def create_rule(req: RiskRuleCreate, user_id: int) -> dict:
    """创建预警规则。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_risk_rule")
        new_id = await conn.insert(
            sql_risk.RULE_INSERT,
            req.rule_code, req.rule_name, req.rule_category,
            req.trigger_condition, req.alert_level,
            req.notify_roles, req.is_active, user_id,
        )
    logger.info("创建风险预警规则: id=%s code=%s name=%s operator=%s", new_id, req.rule_code, req.rule_name, user_id)
    return await get_rule(new_id)


async def update_rule(rule_id: int, req: RiskRuleUpdate, user_id: int) -> dict:
    """更新预警规则。"""
    existing = await get_rule(rule_id)
    if not existing:
        raise NotFoundError("规则不存在")

    update_sql, values = sql_risk.build_rule_update(
        req.rule_name, req.trigger_condition, req.alert_level,
        req.notify_roles, req.is_active, user_id,
    )
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_risk_rule")
        await conn.execute(update_sql, rule_id, *values)
    logger.info("更新风险预警规则: id=%s operator=%s", rule_id, user_id)
    return await get_rule(rule_id)


async def delete_rule(rule_id: int, user_id: int) -> None:
    """软删除预警规则。"""
    existing = await get_rule(rule_id)
    if not existing:
        raise NotFoundError("规则不存在")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_risk_rule")
        await conn.execute(sql_risk.RULE_SOFT_DELETE, rule_id, user_id)
    logger.info("删除风险预警规则: id=%s operator=%s", rule_id, user_id)


async def get_rule(rule_id: int) -> dict:
    """获取单条规则详情。"""
    row = await db.fetchrow(sql_risk.RULE_GET, rule_id)
    if not row:
        raise NotFoundError("规则不存在")
    return _format_rule(row)


async def list_alerts(req: RiskAlertQuery) -> dict:
    """分页查询预警记录。"""
    where_parts = ["a.is_deleted = 0"]
    args: list[Any] = []
    if req.rule_id is not None:
        args.append(req.rule_id)
        where_parts.append(f"a.rule_id = ${len(args)}")
    if req.status is not None:
        args.append(req.status)
        where_parts.append(f"a.status = ${len(args)}")
    if req.alert_level is not None:
        args.append(req.alert_level)
        where_parts.append(f"a.alert_level = ${len(args)}")

    where_sql = "WHERE " + " AND ".join(where_parts)
    offset = (req.page - 1) * req.page_size

    total = await db.fetchval(sql_risk.ALERT_COUNT % {"where": where_sql}, *args)
    rows = await db.fetch(sql_risk.ALERT_LIST % {"where": where_sql, "page_size": req.page_size, "offset": offset}, *args)

    items = [_format_alert(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def handle_alert(alert_id: int, req: RiskAlertHandle, user_id: int) -> dict:
    """处理预警记录。"""
    existing = await db.fetchrow(sql_risk.ALERT_EXIST_GET, alert_id)
    if not existing:
        raise NotFoundError("预警记录不存在")
    if existing["status"] == 1:
        raise ValidationError("该预警已处理，无需重复操作")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_risk_alert")
        # P1-5：并发处理乐观锁——仅"待处理(0)/已忽略(2)"可处理
        result = await conn.execute(
            sql_risk.ALERT_HANDLE_UPDATE,
            alert_id, user_id, req.handle_note,
        )
    if result == "UPDATE 0":
        raise ConflictError("预警状态已变更，请刷新后重试")
    logger.info("处理风险预警: id=%s operator=%s", alert_id, user_id)
    return await get_alert(alert_id)


async def get_alert(alert_id: int) -> dict:
    """获取单条预警详情。"""
    row = await db.fetchrow(sql_risk.ALERT_DETAIL_GET, alert_id)
    if not row:
        raise NotFoundError("预警记录不存在")
    return _format_alert(row)


def _format_rule(r) -> dict:
    notify = r["notify_roles"]
    if isinstance(notify, str):
        import json
        try:
            notify = json.loads(notify)
        except Exception:
            notify = ["admin"]
    return {
        "id": r["id"],
        "rule_code": r["rule_code"],
        "rule_name": r["rule_name"],
        "rule_category": r["rule_category"],
        "trigger_condition": r["trigger_condition"],
        "alert_level": r["alert_level"],
        "alert_level_name": ALERT_LEVEL_MAP.get(r["alert_level"], ""),
        "notify_roles": notify if isinstance(notify, list) else [],
        "is_active": r["is_active"],
        "is_active_name": "启用" if r["is_active"] == 1 else "禁用",
        "created_by": r["created_by"],
        "updated_by": r["updated_by"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
    }


def _format_alert(r) -> dict:
    return {
        "id": r["id"],
        "rule_id": r["rule_id"],
        "rule_code": r["rule_code"],
        "rule_name": r["rule_name"],
        "triggered_by": r["triggered_by"],
        "triggered_by_name": r["triggered_by_name"] or "",
        "entity_type": r["entity_type"],
        "entity_id": r["entity_id"],
        "alert_level": r["alert_level"],
        "alert_level_name": ALERT_LEVEL_MAP.get(r["alert_level"], ""),
        "alert_message": r["alert_message"] or "",
        "status": r["status"],
        "status_name": ALERT_STATUS_MAP.get(r["status"], ""),
        "handled_by": r["handled_by"],
        "handled_by_name": r["handled_by_name"] or "",
        "handled_at": r["handled_at"].isoformat() if r["handled_at"] else None,
        "handle_note": r["handle_note"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
