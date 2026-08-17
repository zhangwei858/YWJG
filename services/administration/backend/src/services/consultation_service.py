"""会诊管理服务：申请、审批、完成。

设计稿第4轮 §三 会诊管理 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.medadmin import (
    ConsultationApply,
    ConsultationApprove,
    ConsultationComplete,
    ConsultationQuery,
)

logger = logging.getLogger(__name__)

TYPE_MAP = {"internal": "院内会诊", "external": "院外会诊", "multidisciplinary": "多学科会诊"}
STATUS_MAP = {0: "待审批", 1: "已同意", 2: "已拒绝", 3: "已完成", 4: "已取消"}


async def apply_consultation(req: ConsultationApply, user_id: int, org_id: int) -> dict:
    """发起会诊申请。"""
    consult_no = await db.fetchval("SELECT fn_generate_consult_no()")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_consult")
        row = await conn.fetchrow(
            """
            INSERT INTO t_admin_consult (
                consult_no, type, apply_dept_id, applicant_id, target_dept_id,
                target_physician_id, consult_reason, consult_type, required_time,
                status, org_id, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 0, $10, $11)
            RETURNING id, consult_no
            """,
            consult_no, req.type, req.apply_dept_id, user_id, req.target_dept_id,
            req.target_physician_id, req.consult_reason, req.consult_type, req.required_time,
            org_id, user_id,
        )
    logger.info("会诊申请: id=%s no=%s type=%s applicant=%s", row["id"], consult_no, req.type, user_id)
    return {"consult_id": row["id"], "consult_no": consult_no, "status": 0, "status_name": "待审批"}


async def get_consultation(consult_id: int) -> dict:
    """会诊详情。"""
    row = await db.fetchrow(
        """
        SELECT c.*, p.name AS target_physician_name, d.dept_name AS apply_dept_name,
               d2.dept_name AS target_dept_name, u.real_name AS applicant_name
        FROM t_admin_consult c
        LEFT JOIN t_admin_physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN department d ON c.apply_dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN department d2 ON c.target_dept_id = d2.id AND d2.is_deleted = 0
        LEFT JOIN sys_user u ON c.applicant_id = u.id
        WHERE c.id = $1 AND c.is_deleted = 0
        """,
        consult_id,
    )
    if not row:
        raise NotFoundError("会诊不存在")
    return _format(row)


async def list_consultations(req: ConsultationQuery, org_id: int | None = None) -> dict:
    """分页查询会诊列表。"""
    where = "WHERE c.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (c.org_id = ${idx} OR c.org_id IS NULL)"; args.append(org_id); idx += 1
    if req.status is not None:
        where += f" AND c.status = ${idx}"; args.append(req.status); idx += 1
    if req.type:
        where += f" AND c.type = ${idx}"; args.append(req.type); idx += 1
    if req.apply_dept_id:
        where += f" AND c.apply_dept_id = ${idx}"; args.append(req.apply_dept_id); idx += 1

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_consult c {where}", *args
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT c.id, c.consult_no, c.type, c.apply_dept_id, c.applicant_id,
               c.target_dept_id, c.target_physician_id, c.consult_reason, c.consult_type,
               c.required_time, c.status, c.consult_opinion, c.consulted_at, c.sms_notified,
               c.created_at, p.name AS target_physician_name,
               d.dept_name AS apply_dept_name, d2.dept_name AS target_dept_name,
               u.real_name AS applicant_name
        FROM t_admin_consult c
        LEFT JOIN t_admin_physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN department d ON c.apply_dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN department d2 ON c.target_dept_id = d2.id AND d2.is_deleted = 0
        LEFT JOIN sys_user u ON c.applicant_id = u.id
        {where}
        ORDER BY c.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )
    items = [_format_brief(r) for r in rows]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def approve_consultation(consult_id: int, req: ConsultationApprove, user_id: int) -> dict:
    """审批会诊。"""
    consult = await db.fetchrow(
        "SELECT id, status FROM t_admin_consult WHERE id = $1 AND is_deleted = 0", consult_id,
    )
    if not consult:
        raise NotFoundError("会诊不存在")
    if consult["status"] != 0:
        raise ValidationError("该会诊状态不允许审批")
    new_status = 1 if req.approved else 2
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_consult")
        # 注：status 列为 SMALLINT，需显式 cast 避免 "integer versus smallint" 类型推断错误
        await conn.execute(
            """
            UPDATE t_admin_consult SET status = $2::smallint, approve_comment = $3,
                sms_notified = CASE WHEN $2 = 1 THEN 1 ELSE sms_notified END,
                updated_by = $4, updated_at = NOW()
            WHERE id = $1
            """,
            consult_id, new_status, req.approve_comment, user_id,
        )
    logger.info("会诊审批: id=%s approved=%s operator=%s", consult_id, req.approved, user_id)
    return {"consult_id": consult_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


async def complete_consultation(consult_id: int, req: ConsultationComplete, user_id: int) -> dict:
    """完成会诊。"""
    consult = await db.fetchrow(
        "SELECT id, status FROM t_admin_consult WHERE id = $1 AND is_deleted = 0", consult_id,
    )
    if not consult:
        raise NotFoundError("会诊不存在")
    if consult["status"] != 1:
        raise ValidationError("该会诊状态不允许完成")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_consult")
        await conn.execute(
            """
            UPDATE t_admin_consult SET status = 3, consult_opinion = $2, consulted_at = NOW(),
                updated_by = $3, updated_at = NOW()
            WHERE id = $1
            """,
            consult_id, req.consult_opinion, user_id,
        )
    logger.info("会诊完成: id=%s operator=%s", consult_id, user_id)
    return {"consult_id": consult_id, "status": 3, "status_name": "已完成"}


async def my_applications(user_id: int) -> list[dict]:
    """我的申请。"""
    rows = await db.fetch(
        """
        SELECT c.id, c.consult_no, c.type, c.status, c.consult_reason, c.created_at,
               d.dept_name AS target_dept_name
        FROM t_admin_consult c
        LEFT JOIN department d ON c.target_dept_id = d.id
        WHERE c.applicant_id = $1 AND c.is_deleted = 0
        ORDER BY c.created_at DESC
        """,
        user_id,
    )
    return [
        {
            "id": r["id"], "consult_no": r["consult_no"],
            "type": r["type"], "type_name": TYPE_MAP.get(r["type"], r["type"]),
            "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
            "consult_reason": r["consult_reason"],
            "target_dept_name": r["target_dept_name"] or "",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


def _format(r) -> dict:
    return {
        "id": r["id"], "consult_no": r["consult_no"],
        "type": r["type"], "type_name": TYPE_MAP.get(r["type"], r["type"]),
        "apply_dept_id": r["apply_dept_id"], "apply_dept_name": r["apply_dept_name"] or "",
        "applicant_id": r["applicant_id"], "applicant_name": r["applicant_name"] or "",
        "target_dept_id": r["target_dept_id"], "target_dept_name": r["target_dept_name"] or "",
        "target_physician_id": r["target_physician_id"],
        "target_physician_name": r["target_physician_name"] or "",
        "consult_reason": r["consult_reason"],
        "consult_type": r["consult_type"] or "",
        "required_time": r["required_time"].isoformat() if r["required_time"] else None,
        "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
        "approve_comment": r["approve_comment"] or "",
        "consult_opinion": r["consult_opinion"] or "",
        "consulted_at": r["consulted_at"].isoformat() if r["consulted_at"] else None,
        "sms_notified": r["sms_notified"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_brief(r) -> dict:
    return {
        "id": r["id"], "consult_no": r["consult_no"],
        "type": r["type"], "type_name": TYPE_MAP.get(r["type"], r["type"]),
        "apply_dept_name": r["apply_dept_name"] or "",
        "applicant_name": r["applicant_name"] or "",
        "target_dept_name": r["target_dept_name"] or "",
        "target_physician_name": r["target_physician_name"] or "",
        "consult_reason": (r["consult_reason"] or "")[:80],
        "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
        "consult_type": r["consult_type"] or "",
        "required_time": r["required_time"].isoformat() if r["required_time"] else None,
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
