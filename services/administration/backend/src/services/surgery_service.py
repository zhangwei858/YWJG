"""重大手术报告服务：提交、审批。

设计稿第4轮 §三 重大手术 API。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.medadmin import SurgeryApprove, SurgeryQuery, SurgeryReportApply

logger = logging.getLogger(__name__)

LEVEL_MAP = {1: "一级", 2: "二级", 3: "三级", 4: "四级"}
STATUS_MAP = {0: "待审批", 1: "已批准", 2: "已拒绝", 3: "已归档"}


async def apply_surgery_report(req: SurgeryReportApply, user_id: int, org_id: int) -> dict:
    """提交重大手术报告。"""
    report_no = await db.fetchval("SELECT fn_generate_surgery_report_no()")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "surgery")
        row = await conn.fetchrow(
            """
            INSERT INTO t_admin_surg_rep (
                report_no, physician_id, dept_id, surgery_name, surgery_level,
                surgery_date, anesthesiologist_id, assistant_ids, report_reason,
                status, org_id, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 0, $10, $11)
            RETURNING id, report_no
            """,
            report_no, req.physician_id, req.dept_id, req.surgery_name, req.surgery_level,
            req.surgery_date, req.anesthesiologist_id,
            json.dumps(req.assistant_ids) if req.assistant_ids else None,
            req.report_reason, org_id, user_id,
        )
    logger.info("手术报告提交: id=%s no=%s level=%s", row["id"], report_no, req.surgery_level)
    return {"report_id": row["id"], "report_no": report_no, "status": 0, "status_name": "待审批"}


async def get_surgery_report(report_id: int) -> dict:
    """手术报告详情。"""
    row = await db.fetchrow(
        """
        SELECT s.*, p.name AS physician_name, d.dept_name,
               p2.name AS anesthesiologist_name,
               u.real_name AS approver_name
        FROM t_admin_surg_rep s
        LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN department d ON s.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN t_admin_physician p2 ON s.anesthesiologist_id = p2.id AND p2.is_deleted = 0
        LEFT JOIN sys_user u ON s.approved_by = u.id
        WHERE s.id = $1 AND s.is_deleted = 0
        """,
        report_id,
    )
    if not row:
        raise NotFoundError("手术报告不存在")
    return _format(row)


async def list_surgery_reports(req: SurgeryQuery, org_id: int | None = None) -> dict:
    """分页查询手术报告。"""
    where = "WHERE s.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (s.org_id = ${idx} OR s.org_id IS NULL)"; args.append(org_id); idx += 1
    if req.status is not None:
        where += f" AND s.status = ${idx}"; args.append(req.status); idx += 1
    if req.physician_id:
        where += f" AND s.physician_id = ${idx}"; args.append(req.physician_id); idx += 1
    if req.surgery_level:
        where += f" AND s.surgery_level = ${idx}"; args.append(req.surgery_level); idx += 1

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_surg_rep s {where}", *args
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT s.id, s.report_no, s.physician_id, s.dept_id, s.surgery_name, s.surgery_level,
               s.surgery_date, s.status, s.approved_at, s.created_at,
               p.name AS physician_name, d.dept_name
        FROM t_admin_surg_rep s
        LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN department d ON s.dept_id = d.id AND d.is_deleted = 0
        {where}
        ORDER BY s.surgery_date DESC, s.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )
    items = [_format_brief(r) for r in rows]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def approve_surgery_report(report_id: int, req: SurgeryApprove, user_id: int) -> dict:
    """审批手术报告。"""
    report = await db.fetchrow(
        "SELECT id, status FROM t_admin_surg_rep WHERE id = $1 AND is_deleted = 0", report_id,
    )
    if not report:
        raise NotFoundError("手术报告不存在")
    if report["status"] != 0:
        raise ValidationError("该手术报告状态不允许审批")
    new_status = 1 if req.approved else 2
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "surgery")
        # 注：status 列为 SMALLINT，显式 cast 避免类型推断冲突
        await conn.execute(
            """
            UPDATE t_admin_surg_rep SET status = $2::smallint, approve_comment = $3, approved_by = $4,
                approved_at = NOW(), updated_by = $5, updated_at = NOW()
            WHERE id = $1
            """,
            report_id, new_status, req.approve_comment, user_id, user_id,
        )
    logger.info("手术报告审批: id=%s approved=%s operator=%s", report_id, req.approved, user_id)
    return {"report_id": report_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


def _format(r) -> dict:
    return {
        "id": r["id"], "report_no": r["report_no"],
        "physician_id": r["physician_id"], "physician_name": r["physician_name"] or "",
        "dept_id": r["dept_id"], "dept_name": r["dept_name"] or "",
        "surgery_name": r["surgery_name"],
        "surgery_level": r["surgery_level"],
        "surgery_level_name": LEVEL_MAP.get(r["surgery_level"], ""),
        "surgery_date": r["surgery_date"].isoformat() if r["surgery_date"] else None,
        "anesthesiologist_id": r["anesthesiologist_id"],
        "anesthesiologist_name": r["anesthesiologist_name"] or "",
        "assistant_ids": r["assistant_ids"] if r["assistant_ids"] else [],
        "report_reason": r["report_reason"] or "",
        "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
        "approve_comment": r["approve_comment"] or "",
        "approved_by": r["approved_by"], "approver_name": r["approver_name"] or "",
        "approved_at": r["approved_at"].isoformat() if r["approved_at"] else None,
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_brief(r) -> dict:
    return {
        "id": r["id"], "report_no": r["report_no"],
        "physician_name": r["physician_name"] or "",
        "dept_name": r["dept_name"] or "",
        "surgery_name": r["surgery_name"],
        "surgery_level": r["surgery_level"],
        "surgery_level_name": LEVEL_MAP.get(r["surgery_level"], ""),
        "surgery_date": r["surgery_date"].isoformat() if r["surgery_date"] else None,
        "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
        "approved_at": r["approved_at"].isoformat() if r["approved_at"] else None,
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
