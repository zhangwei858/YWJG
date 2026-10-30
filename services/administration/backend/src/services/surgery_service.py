"""重大手术报告服务：提交、审批。

设计稿第4轮 §三 重大手术 API。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..database import db
from ..schemas.medadmin import SurgeryApprove, SurgeryQuery, SurgeryReportApply
from ..sql import surgeries as sql

logger = logging.getLogger(__name__)

LEVEL_MAP = {1: "一级", 2: "二级", 3: "三级", 4: "四级"}
STATUS_MAP = {0: "待审批", 1: "已批准", 2: "已拒绝", 3: "已归档"}


async def apply_surgery_report(req: SurgeryReportApply, user_id: int, org_id: int) -> dict:
    """提交重大手术报告。"""
    report_no = await db.fetchval(sql.SURGERY_NO_GENERATE)
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "surgery")
        report_id = await conn.insert(sql.SURGERY_INSERT,
            report_no, req.physician_id, req.dept_id, req.surgery_name, req.surgery_level,
            req.surgery_date, req.anesthesiologist_id,
            json.dumps(req.assistant_ids) if req.assistant_ids else None,
            req.report_reason, org_id, user_id,
        )
    logger.info("手术报告提交: id=%s no=%s level=%s", report_id, report_no, req.surgery_level)
    return {"report_id": report_id, "report_no": report_no, "status": 0, "status_name": "待审批"}


async def get_surgery_report(report_id: int) -> dict:
    """手术报告详情。"""
    row = await db.fetchrow(sql.SURGERY_DETAIL, report_id)
    if not row:
        raise NotFoundError("手术报告不存在")
    return _format(row)


async def list_surgery_reports(req: SurgeryQuery, org_id: int | None = None) -> dict:
    """分页查询手术报告。"""
    where, args = sql.build_list_filter(org_id=org_id, status=req.status,
                                        physician_id=req.physician_id,
                                        surgery_level=req.surgery_level)

    total = await db.fetchval(sql.count_sql(where), *args)
    # 分页参数：args 已占用 $1..$n，LIMIT 绑定 $n+1=page_size，OFFSET 绑定 $n+2=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.list_sql(where, len(args) + 1, len(args) + 2),
        *args, req.page_size, offset,
    )
    items = [_format_brief(r) for r in rows]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def approve_surgery_report(report_id: int, req: SurgeryApprove, user_id: int,
                                 org_id: int | None = None) -> dict:
    """审批手术报告。"""
    report = await db.fetchrow(sql.SURGERY_EXIST_GET, report_id)
    # P1-1D：归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(report, "手术报告", org_id)
    if report["status"] != 0:
        raise ValidationError("该手术报告状态不允许审批")
    new_status = 1 if req.approved else 2
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "surgery")
        # P1-5：并发审批乐观锁——仅"待审批(0)"可审批；P1-1D：org 归属守卫
        result = await conn.execute(
            sql.SURGERY_APPROVE_UPDATE,
            report_id, new_status, req.approve_comment, user_id, user_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(sql.SURGERY_ORG_STATUS_GET, report_id)
        raise_on_zero_update(row, "手术报告", org_id)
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
