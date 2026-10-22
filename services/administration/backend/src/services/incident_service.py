"""不良事件服务：上报（支持匿名）、调查、整改、统计。

设计稿第3轮 §三 不良事件 API。
"""
from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Optional

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.quality import (
    IncidentDispatch,
    IncidentInvestigate,
    IncidentQuery,
    IncidentRectify,
    IncidentReport,
)

logger = logging.getLogger(__name__)

# 不良事件类型字典
INCIDENT_TYPE_MAP = {
    "medication": "用药错误",
    "surgery": "手术事件",
    "transfusion": "输血事件",
    "fall": "跌倒坠床",
    "infection": "院感事件",
    "safety": "安全事件",
    "equipment": "医疗器械",
    "environment": "环境事件",
    "other": "其他",
}

LEVEL_MAP = {1: "I级", 2: "II级", 3: "III级", 4: "IV级"}
STATUS_MAP = {0: "已上报", 1: "调查中", 2: "待整改", 3: "已整改", 4: "已归档"}


async def report_incident(req: IncidentReport, reporter_id: int) -> dict:
    """上报不良事件。"""
    # 匿名上报：reporter_id 存 -1
    actual_reporter = -1 if req.is_anonymous == 1 else reporter_id

    # 生成事件编号
    report_no = await db.fetchval("SELECT `public`.`fn_generate_incident_no`()")
    # 查询操作者的 org_id
    org_id = await db.fetchval("SELECT org_id FROM `public`.`sys_user` WHERE id = $1", reporter_id)

    async with db.transaction() as conn:
        await db.set_user_context(conn, actual_reporter if actual_reporter > 0 else None, None, "incident")
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_incident (
                report_no, reporter_id, physician_id, dept_id, incident_type, incident_level,
                occur_time, description, patient_influence, immediate_measure,
                status, is_anonymous, org_id, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 0, $11, $12, $13)
            """,
            report_no, actual_reporter, req.physician_id, req.dept_id,
            req.incident_type, req.incident_level, req.occur_time,
            req.description, req.patient_influence, req.immediate_measure,
            req.is_anonymous, actual_reporter if actual_reporter > 0 else None, org_id,
        )

    # I级/II级事件自动记录通知（通过审计日志，第4轮接入通知服务）
    if req.incident_level in (1, 2):
        logger.warning(
            "严重不良事件自动通知医务科: report_no=%s level=%s type=%s",
            report_no, LEVEL_MAP.get(req.incident_level), req.incident_type,
        )

    logger.info(
        "不良事件上报: id=%s report_no=%s level=%s anonymous=%s",
        new_id, report_no, req.incident_level, req.is_anonymous,
    )
    return {
        "incident_id": new_id,
        "report_no": report_no,
        "status": 0,
        "status_name": "已上报",
    }


async def get_incident(incident_id: int) -> dict:
    """事件详情。"""
    row = await db.fetchrow(
        """
        SELECT i.id, i.report_no, i.reporter_id, i.physician_id, i.dept_id,
               i.incident_type, i.incident_level, i.occur_time, i.description,
               i.patient_influence, i.immediate_measure, i.status,
               i.investigator_id, i.investigation_result, i.root_cause,
               i.rectification_plan, i.rectified_at, i.is_anonymous, i.created_at,
               p.name AS physician_name, d.dept_name
        FROM t_admin_incident i
        LEFT JOIN t_admin_physician p ON i.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON i.dept_id = d.id AND d.is_deleted = 0
        WHERE i.id = $1 AND i.is_deleted = 0
        """,
        incident_id,
    )
    if not row:
        raise NotFoundError("事件不存在")
    return _format_incident(row)


async def list_incidents(req: IncidentQuery, org_id: int | None = None) -> dict:
    """分页查询不良事件列表。"""
    where = "WHERE i.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    # 机构隔离
    if org_id is not None:
        where += f" AND (i.org_id = ${idx} OR i.org_id IS NULL)"
        args.append(org_id)
        idx += 1

    if req.dept_id:
        where += f" AND i.dept_id = ${idx}"
        args.append(req.dept_id)
        idx += 1
    if req.incident_type:
        where += f" AND i.incident_type = ${idx}"
        args.append(req.incident_type)
        idx += 1
    if req.incident_level:
        where += f" AND i.incident_level = ${idx}"
        args.append(req.incident_level)
        idx += 1
    if req.status is not None:
        where += f" AND i.status = ${idx}"
        args.append(req.status)
        idx += 1
    if req.start_date:
        where += f" AND DATE(i.occur_time) >= ${idx}"
        args.append(req.start_date)
        idx += 1
    if req.end_date:
        where += f" AND DATE(i.occur_time) <= ${idx}"
        args.append(req.end_date)
        idx += 1
    if req.keyword:
        where += f" AND (i.report_no LIKE ${idx} OR i.description LIKE ${idx})"
        args.append(f"%{req.keyword}%")
        idx += 1

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_incident i {where}", *args
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT i.id, i.report_no, i.reporter_id, i.physician_id, i.dept_id,
               i.incident_type, i.incident_level, i.occur_time, i.description,
               i.status, i.is_anonymous, i.created_at, i.rectified_at,
               p.name AS physician_name, d.dept_name
        FROM t_admin_incident i
        LEFT JOIN t_admin_physician p ON i.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON i.dept_id = d.id AND d.is_deleted = 0
        {where}
        ORDER BY i.occur_time DESC, i.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )
    items = [_format_incident_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def investigate(incident_id: int, req: IncidentInvestigate, user_id: int) -> dict:
    """启动调查。"""
    incident = await db.fetchrow(
        "SELECT id, status FROM t_admin_incident WHERE id = $1 AND is_deleted = 0",
        incident_id,
    )
    if not incident:
        raise NotFoundError("事件不存在")
    if incident["status"] != 0:
        raise ValidationError("该事件状态不允许启动调查")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "incident")
        await conn.execute(
            """
            UPDATE t_admin_incident
            SET status = 1, investigator_id = $2,
                investigation_result = $3, root_cause = $4,
                updated_by = $5, updated_at = NOW()
            WHERE id = $1
            """,
            incident_id, req.investigator_id or user_id,
            req.investigation_result, req.root_cause, user_id,
        )
        # 同步创建调查记录
        await conn.execute(
            """
            INSERT INTO t_admin_incident_inv (
                report_id, investigator_id, investigation_date,
                investigation_result, root_cause_analysis, status
            ) VALUES ($1, $2, NOW(), $3, $4, 0)
            """,
            incident_id, req.investigator_id or user_id,
            req.investigation_result, req.root_cause,
        )
    logger.info("不良事件启动调查: id=%s investigator=%s", incident_id, user_id)
    return {"incident_id": incident_id, "status": 1, "status_name": "调查中"}


async def dispatch(incident_id: int, req: IncidentDispatch, user_id: int) -> dict:
    """派发整改：调查中(1) → 待整改(2)（ADMIN-014：避免 1 直达 3，状态 2 从此可达）。"""
    incident = await db.fetchrow(
        "SELECT id, status FROM t_admin_incident WHERE id = $1 AND is_deleted = 0",
        incident_id,
    )
    if not incident:
        raise NotFoundError("事件不存在")
    if incident["status"] != 1:
        raise ValidationError("仅调查中的事件可以派发整改")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "incident")
        await conn.execute(
            """
            UPDATE t_admin_incident
            SET status = 2, rectification_plan = COALESCE($2, rectification_plan),
                updated_by = $3, updated_at = NOW()
            WHERE id = $1
            """,
            incident_id, req.rectification_plan, user_id,
        )
    logger.info("不良事件派发整改: id=%s operator=%s", incident_id, user_id)
    return {"incident_id": incident_id, "status": 2, "status_name": "待整改"}


async def rectify(incident_id: int, req: IncidentRectify, user_id: int) -> dict:
    """提交整改。"""
    incident = await db.fetchrow(
        "SELECT id, status FROM t_admin_incident WHERE id = $1 AND is_deleted = 0",
        incident_id,
    )
    if not incident:
        raise NotFoundError("事件不存在")
    # 状态机（ADMIN-014）：只有"待整改(2)"才能提交整改完结
    if incident["status"] != 2:
        raise ValidationError("该事件状态不允许提交整改（需先派发整改进入待整改状态）")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "incident")
        await conn.execute(
            """
            UPDATE t_admin_incident
            SET status = 3, rectification_plan = $2, rectified_at = NOW(),
                updated_by = $3, updated_at = NOW()
            WHERE id = $1
            """,
            incident_id, req.rectification_plan, user_id,
        )
    logger.info("不良事件整改完成: id=%s operator=%s", incident_id, user_id)
    return {"incident_id": incident_id, "status": 3, "status_name": "已整改"}


async def my_reports(reporter_id: int) -> list[dict]:
    """我的上报记录。"""
    rows = await db.fetch(
        """
        SELECT i.id, i.report_no, i.incident_type, i.incident_level, i.occur_time,
               i.description, i.status, i.created_at, d.dept_name
        FROM t_admin_incident i
        LEFT JOIN `public`.`department` d ON i.dept_id = d.id
        WHERE i.reporter_id = $1 AND i.is_deleted = 0
        ORDER BY i.created_at DESC
        """,
        reporter_id,
    )
    return [
        {
            "id": r["id"],
            "report_no": r["report_no"],
            "incident_type": r["incident_type"],
            "incident_type_name": INCIDENT_TYPE_MAP.get(r["incident_type"], r["incident_type"]),
            "incident_level": r["incident_level"],
            "incident_level_name": LEVEL_MAP.get(r["incident_level"], ""),
            "occur_time": r["occur_time"].isoformat() if r["occur_time"] else None,
            "description": r["description"],
            "status": r["status"],
            "status_name": STATUS_MAP.get(r["status"], ""),
            "dept_name": r["dept_name"] or "",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


async def get_statistics() -> dict:
    """不良事件统计。"""
    # 按级别统计
    level_rows = await db.fetch(
        """
        SELECT incident_level, COUNT(*) AS cnt
        FROM t_admin_incident WHERE is_deleted = 0
        GROUP BY incident_level ORDER BY incident_level
        """
    )
    level_dist = {r["incident_level"]: r["cnt"] for r in level_rows}

    # 按类型统计
    type_rows = await db.fetch(
        """
        SELECT incident_type, COUNT(*) AS cnt
        FROM t_admin_incident WHERE is_deleted = 0
        GROUP BY incident_type ORDER BY cnt DESC
        """
    )
    type_dist = [
        {
            "incident_type": r["incident_type"],
            "incident_type_name": INCIDENT_TYPE_MAP.get(r["incident_type"], r["incident_type"]),
            "count": r["cnt"],
        }
        for r in type_rows
    ]

    # 按状态统计
    status_rows = await db.fetch(
        """
        SELECT status, COUNT(*) AS cnt
        FROM t_admin_incident WHERE is_deleted = 0
        GROUP BY status ORDER BY status
        """
    )
    status_dist = {r["status"]: r["cnt"] for r in status_rows}

    total = sum(level_dist.values())
    return {
        "level_distribution": level_dist,
        "type_distribution": type_dist,
        "status_distribution": status_dist,
        "total": total,
    }


def _format_incident(r) -> dict:
    return {
        "id": r["id"],
        "report_no": r["report_no"],
        "reporter_id": r["reporter_id"],
        "physician_id": r["physician_id"],
        "physician_name": r["physician_name"] or "",
        "dept_id": r["dept_id"],
        "dept_name": r["dept_name"] or "",
        "incident_type": r["incident_type"],
        "incident_type_name": INCIDENT_TYPE_MAP.get(r["incident_type"], r["incident_type"]),
        "incident_level": r["incident_level"],
        "incident_level_name": LEVEL_MAP.get(r["incident_level"], ""),
        "occur_time": r["occur_time"].isoformat() if r["occur_time"] else None,
        "description": r["description"],
        "patient_influence": r["patient_influence"] or "",
        "immediate_measure": r["immediate_measure"] or "",
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "investigator_id": r["investigator_id"],
        "investigation_result": r["investigation_result"] or "",
        "root_cause": r["root_cause"] or "",
        "rectification_plan": r["rectification_plan"] or "",
        "rectified_at": r["rectified_at"].isoformat() if r["rectified_at"] else None,
        "is_anonymous": r["is_anonymous"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_incident_brief(r) -> dict:
    return {
        "id": r["id"],
        "report_no": r["report_no"],
        "physician_id": r["physician_id"],
        "physician_name": r["physician_name"] or "",
        "dept_id": r["dept_id"],
        "dept_name": r["dept_name"] or "",
        "incident_type": r["incident_type"],
        "incident_type_name": INCIDENT_TYPE_MAP.get(r["incident_type"], r["incident_type"]),
        "incident_level": r["incident_level"],
        "incident_level_name": LEVEL_MAP.get(r["incident_level"], ""),
        "occur_time": r["occur_time"].isoformat() if r["occur_time"] else None,
        "description": r["description"][:80] + "..." if r["description"] and len(r["description"]) > 80 else r["description"],
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "is_anonymous": r["is_anonymous"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
