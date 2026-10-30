"""会诊管理服务：申请、审批、完成。

设计稿第4轮 §三 会诊管理 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..core.ownership import raise_on_zero_update
from ..database import db
from ..sql import consultations as sql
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
    consult_no = await db.fetchval(sql.CONSULT_NO_GENERATE)
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_consult")
        new_id = await conn.insert(sql.CONSULT_INSERT,
            consult_no, req.type, req.apply_dept_id, user_id, req.target_dept_id,
            req.target_physician_id, req.consult_reason, req.consult_type, req.required_time,
            org_id, user_id,
        )
    logger.info("会诊申请: id=%s no=%s type=%s applicant=%s", new_id, consult_no, req.type, user_id)
    return {"consult_id": new_id, "consult_no": consult_no, "status": 0, "status_name": "待审批"}


async def get_consultation(consult_id: int) -> dict:
    """会诊详情。"""
    row = await db.fetchrow(sql.CONSULT_DETAIL, consult_id)
    if not row:
        raise NotFoundError("会诊不存在")
    return _format(row)


async def list_consultations(req: ConsultationQuery, org_id: int | None = None) -> dict:
    """分页查询会诊列表。"""
    where, args = sql.build_list_filter(org_id=org_id, status=req.status,
                                        consult_type=req.type,
                                        apply_dept_id=req.apply_dept_id)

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


async def approve_consultation(consult_id: int, req: ConsultationApprove, user_id: int) -> dict:
    """审批会诊。"""
    consult = await db.fetchrow(sql.CONSULT_EXIST_GET, consult_id)
    if not consult:
        raise NotFoundError("会诊不存在")
    if consult["status"] != 0:
        raise ValidationError("该会诊状态不允许审批")
    new_status = 1 if req.approved else 2
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_consult")
        # P1-5：并发审批乐观锁——仅"待审批(0)"可审批
        result = await conn.execute(
            sql.CONSULT_APPROVE_UPDATE,
            consult_id, new_status, req.approve_comment, user_id,
        )
    if result == "UPDATE 0":
        raise ConflictError("会诊状态已变更，请刷新后重试")
    logger.info("会诊审批: id=%s approved=%s operator=%s", consult_id, req.approved, user_id)
    return {"consult_id": consult_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


async def complete_consultation(consult_id: int, req: ConsultationComplete, user_id: int,
                                org_id: int | None = None) -> dict:
    """完成会诊。"""
    consult = await db.fetchrow(sql.CONSULT_EXIST_GET, consult_id)
    if not consult:
        raise NotFoundError("会诊不存在")
    if consult["status"] != 1:
        raise ValidationError("该会诊状态不允许完成")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_consult")
        # P1-5 同口径：并发乐观锁——仅"已同意(1)"可完成 + org 归属守卫
        result = await conn.execute(
            sql.CONSULT_COMPLETE_UPDATE,
            consult_id, req.consult_opinion, user_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_consult WHERE id = $1", consult_id,
        )
        raise_on_zero_update(row, "会诊", org_id)
    logger.info("会诊完成: id=%s operator=%s", consult_id, user_id)
    return {"consult_id": consult_id, "status": 3, "status_name": "已完成"}


async def my_applications(user_id: int) -> list[dict]:
    """我的申请。"""
    rows = await db.fetch(sql.MY_APPLICATIONS_LIST, user_id)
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
