"""住院总医师申请服务：申请、审批、查询。

设计稿第4轮 §三 住院总 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.medadmin import ResidencyApply, ResidencyApprove, ResidencyQuery

logger = logging.getLogger(__name__)

STATUS_MAP = {0: "待审批", 1: "已批准", 2: "已拒绝"}


async def list_residency(req: ResidencyQuery) -> dict:
    """分页查询住院总申请。"""
    where = "WHERE r.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.status is not None:
        where += f" AND r.status = ${idx}"; args.append(req.status); idx += 1
    if req.physician_id:
        where += f" AND r.physician_id = ${idx}"; args.append(req.physician_id); idx += 1

    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM t_admin_residency r
        LEFT JOIN t_admin_physician p ON r.physician_id = p.id AND p.is_deleted = 0
        {where}
        """,
        *args,
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT r.id, r.physician_id, r.dept_id, r.start_date, r.end_date, r.status,
               r.approve_comment, r.approved_by, r.approved_at, r.created_at,
               p.name AS physician_name, p.physician_code, d.dept_name,
               u.real_name AS approver_name
        FROM t_admin_residency r
        LEFT JOIN t_admin_physician p ON r.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN department d ON r.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN sys_user u ON r.approved_by = u.id
        {where}
        ORDER BY r.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )
    items = [_format(r) for r in rows]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def apply_residency(req: ResidencyApply, user_id: int) -> dict:
    """提交住院总申请。"""
    if req.end_date <= req.start_date:
        raise ValidationError("结束日期必须晚于开始日期")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "residency")
        row = await conn.fetchrow(
            """
            INSERT INTO t_admin_residency (physician_id, dept_id, start_date, end_date, status, created_by)
            VALUES ($1, $2, $3, $4, 0, $5)
            RETURNING id
            """,
            req.physician_id, req.dept_id, req.start_date, req.end_date, user_id,
        )
    logger.info("住院总申请: id=%s t_admin_physician=%s", row["id"], req.physician_id)
    return {"residency_id": row["id"], "status": 0, "status_name": "待审批"}


async def approve_residency(residency_id: int, req: ResidencyApprove, user_id: int) -> dict:
    """审批住院总申请。"""
    item = await db.fetchrow(
        "SELECT id, status FROM t_admin_residency WHERE id = $1 AND is_deleted = 0", residency_id,
    )
    if not item:
        raise NotFoundError("住院总申请不存在")
    if item["status"] != 0:
        raise ValidationError("该申请状态不允许审批")
    new_status = 1 if req.approved else 2
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "residency")
        # 注：status 列为 SMALLINT，显式 cast 避免类型推断冲突
        await conn.execute(
            """
            UPDATE t_admin_residency SET status = $2::smallint, approve_comment = $3, approved_by = $4,
                approved_at = NOW(), updated_by = $5, updated_at = NOW()
            WHERE id = $1
            """,
            residency_id, new_status, req.approve_comment, user_id, user_id,
        )
    logger.info("住院总审批: id=%s approved=%s operator=%s", residency_id, req.approved, user_id)
    return {"residency_id": residency_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


def _format(r) -> dict:
    return {
        "id": r["id"],
        "physician_id": r["physician_id"],
        "physician_name": r["physician_name"] or "",
        "physician_code": r["physician_code"] or "",
        "dept_id": r["dept_id"], "dept_name": r["dept_name"] or "",
        "start_date": r["start_date"].isoformat() if r["start_date"] else None,
        "end_date": r["end_date"].isoformat() if r["end_date"] else None,
        "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
        "approve_comment": r["approve_comment"] or "",
        "approved_by": r["approved_by"], "approver_name": r["approver_name"] or "",
        "approved_at": r["approved_at"].isoformat() if r["approved_at"] else None,
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
