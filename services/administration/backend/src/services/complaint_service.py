"""医疗纠纷管理服务：创建、查询、更新、转办。

对应数据库表 t_admin_complaint / t_admin_complaint_xfer。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from src.schemas.complaint import ComplaintCreate, ComplaintTransfer as TransferReq, ComplaintUpdate, ComplaintQuery

logger = logging.getLogger(__name__)

# 状态映射
STATUS_MAP: dict[int, str] = {
    0: "待登记",
    1: "处理中",
    2: "已结案",
    3: "已归档",
}

# 严重级别映射
SEVERITY_MAP: dict[int, str] = {
    1: "一般",
    2: "较重",
    3: "严重",
}

# 状态机：合法状态转移（待登记→处理中/已结案；处理中→已结案；已结案→已归档）
STATUS_TRANSITIONS: dict[int, set[int]] = {
    0: {1, 2},
    1: {2},
    2: {3},
}

# =====================================================
# SQL 常量（COMP-02：模块级常量集中定义）
# =====================================================
COMPLAINT_COUNT = """
SELECT COUNT(*)
FROM t_admin_complaint c
WHERE c.is_deleted = 0%(where)s
"""

COMPLAINT_LIST = """
SELECT c.id, c.complaint_no, c.title, c.complainant_name, c.complaint_type,
       c.severity_level, c.status, c.dept_id, d.dept_name,
       c.involved_physician_id, p.name AS physician_name,
       c.handler_id, u.real_name AS handler_name, c.created_at
FROM t_admin_complaint c
LEFT JOIN `public`.`department` d ON d.id = c.dept_id
LEFT JOIN t_admin_physician p ON p.id = c.involved_physician_id
LEFT JOIN `public`.`sys_user` u ON u.id = c.handler_id
WHERE c.is_deleted = 0%(where)s
ORDER BY c.created_at DESC, c.id DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

COMPLAINT_GET = """
SELECT c.id, c.complaint_no, c.title, c.complainant_name, c.complaint_type,
       c.severity_level, c.status, c.dept_id, d.dept_name,
       c.involved_physician_id, p.name AS physician_name,
       c.handler_id, u.real_name AS handler_name,
       c.description, c.result_summary, c.assigned_at, c.resolved_at,
       cb.real_name AS created_by_name, ub.real_name AS updated_by_name,
       c.created_at, c.updated_at
FROM t_admin_complaint c
LEFT JOIN `public`.`department` d ON d.id = c.dept_id
LEFT JOIN t_admin_physician p ON p.id = c.involved_physician_id
LEFT JOIN `public`.`sys_user` u ON u.id = c.handler_id
LEFT JOIN `public`.`sys_user` cb ON cb.id = c.created_by
LEFT JOIN `public`.`sys_user` ub ON ub.id = c.updated_by
WHERE c.id = $1 AND c.is_deleted = 0
"""

COMPLAINT_TRANSFERS = """
SELECT t.id, t.complaint_id,
       t.from_dept_id, fd.dept_name AS from_dept_name,
       t.to_dept_id, td.dept_name AS to_dept_name,
       t.to_handler_id, th.real_name AS to_handler_name,
       t.reason, t.transferred_by, tb.real_name AS transferred_by_name,
       t.transferred_at
FROM t_admin_complaint_xfer t
LEFT JOIN `public`.`department` fd ON fd.id = t.from_dept_id
LEFT JOIN `public`.`department` td ON td.id = t.to_dept_id
LEFT JOIN `public`.`sys_user` th ON th.id = t.to_handler_id
LEFT JOIN `public`.`sys_user` tb ON tb.id = t.transferred_by
WHERE t.complaint_id = $1 AND t.is_deleted = 0
ORDER BY t.transferred_at DESC, t.id DESC
"""


async def create_complaint(req: ComplaintCreate, user_id: int) -> dict:
    """创建投诉记录，返回编号与 id。"""
    complaint_no = await db.fetchval(
        "SELECT 'CPL' || DATE_FORMAT(NOW(), '%Y%m%d%H%i%s')"
    )
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_complaint")
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_complaint (
                complaint_no, title, complainant_name, complaint_type,
                dept_id, involved_physician_id, severity_level,
                description, status, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 0, $9)
            """,
            complaint_no,
            req.title,
            req.complainant_name,
            req.complaint_type,
            req.dept_id,
            req.involved_physician_id,
            req.severity_level,
            req.description,
            user_id,
        )
    logger.info(
        "创建投诉: id=%s no=%s creator=%s title=%s",
        new_id, complaint_no, user_id, req.title,
    )
    return {
        "id": new_id,
        "complaint_no": complaint_no,
        "status": 0,
        "status_name": STATUS_MAP[0],
    }


async def list_complaints(req: ComplaintQuery) -> dict:
    """分页查询投诉列表。"""
    conditions: list[str] = []
    args: list[Any] = []
    idx = 1

    if req.status is not None:
        conditions.append(f"c.status = ${idx}")
        args.append(req.status)
        idx += 1
    if req.complaint_type:
        conditions.append(f"c.complaint_type = ${idx}")
        args.append(req.complaint_type)
        idx += 1
    if req.dept_id is not None:
        conditions.append(f"c.dept_id = ${idx}")
        args.append(req.dept_id)
        idx += 1

    where_sql = (" AND " + " AND ".join(conditions)) if conditions else ""
    count_sql = COMPLAINT_COUNT % {"where": where_sql}
    total = await db.fetchval(count_sql, *args)

    offset = (req.page - 1) * req.page_size
    list_sql = COMPLAINT_LIST % {
        "where": where_sql,
        "page_size": req.page_size,
        "offset": offset,
    }
    rows = await db.fetch(list_sql, *args)

    items = [_format_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def get_complaint(complaint_id: int) -> dict:
    """获取投诉详情（含转办记录）。"""
    row = await db.fetchrow(COMPLAINT_GET, complaint_id)
    if not row:
        raise NotFoundError("投诉不存在")
    transfers = await db.fetch(COMPLAINT_TRANSFERS, complaint_id)
    result = _format_detail(row)
    result["transfers"] = [_format_transfer(t) for t in transfers]
    return result


async def update_complaint(complaint_id: int, req: ComplaintUpdate, user_id: int) -> dict:
    """更新投诉信息。"""
    existing = await db.fetchrow(
        "SELECT id, status FROM t_admin_complaint WHERE id = $1 AND is_deleted = 0",
        complaint_id,
    )
    if not existing:
        raise NotFoundError("投诉不存在")

    # 状态机校验：非法跳转直接拒绝（422），不落库
    if req.status is not None and req.status != existing["status"]:
        allowed = STATUS_TRANSITIONS.get(existing["status"], set())
        if req.status not in allowed:
            raise ValidationError(
                f"非法状态跳转: {STATUS_MAP.get(existing['status'])} → "
                f"{STATUS_MAP.get(req.status, req.status)}"
            )

    set_clauses: list[str] = ["updated_by = $1", "updated_at = NOW()"]
    params: list[Any] = [user_id]
    param_idx = 2

    if req.title is not None:
        set_clauses.append(f"title = ${param_idx}")
        params.append(req.title)
        param_idx += 1
    if req.description is not None:
        set_clauses.append(f"description = ${param_idx}")
        params.append(req.description)
        param_idx += 1
    if req.status is not None:
        set_clauses.append(f"status = ${param_idx}")
        params.append(req.status)
        param_idx += 1
        # 结案/归档时自动记录时间
        if req.status in (2, 3):
            set_clauses.append("resolved_at = NOW()")
    if req.severity_level is not None:
        set_clauses.append(f"severity_level = ${param_idx}")
        params.append(req.severity_level)
        param_idx += 1
    if req.handler_id is not None:
        set_clauses.append(f"handler_id = ${param_idx}")
        params.append(req.handler_id)
        param_idx += 1
        if existing["status"] == 0:
            set_clauses.append("status = 1")
            set_clauses.append("assigned_at = NOW()")

    params.append(complaint_id)
    await db.execute(
        f"UPDATE t_admin_complaint SET {', '.join(set_clauses)} WHERE id = ${param_idx} AND is_deleted = 0",
        *params,
    )
    logger.info("更新投诉: id=%s operator=%s", complaint_id, user_id)
    new_status = req.status if req.status is not None else existing["status"]
    return {
        "id": complaint_id,
        "status": new_status,
        "status_name": STATUS_MAP.get(new_status, ""),
    }


async def transfer_complaint(complaint_id: int, req: TransferReq, user_id: int) -> dict:
    """转办投诉。"""
    existing = await db.fetchrow(
        "SELECT id, status, dept_id FROM t_admin_complaint WHERE id = $1 AND is_deleted = 0",
        complaint_id,
    )
    if not existing:
        raise NotFoundError("投诉不存在")
    if existing["status"] not in (0, 1):
        raise ValidationError("仅待登记或处理中状态的投诉可以转办")

    from_dept_id = existing["dept_id"]
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_complaint")
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_complaint_xfer (
                complaint_id, from_dept_id, to_dept_id, to_handler_id,
                reason, transferred_by, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            complaint_id,
            from_dept_id,
            req.to_dept_id,
            req.to_handler_id,
            req.reason,
            user_id,
            user_id,
        )
        # 同事务同步主表：科室/处理人更新（ADMIN-004：此前仅写流水表，主表永不更新）；
        # 待登记(0)转办后视为派单 → 处理中(1)。与 update_complaint 指派处理人的规则保持一致。
        if req.to_handler_id is not None and existing["status"] == 0:
            await conn.execute(
                """
                UPDATE t_admin_complaint
                SET dept_id = $2, handler_id = $3, status = 1,
                    assigned_at = COALESCE(assigned_at, NOW()),
                    updated_by = $4, updated_at = NOW()
                WHERE id = $1 AND is_deleted = 0
                """,
                complaint_id, req.to_dept_id, req.to_handler_id, user_id,
            )
        else:
            await conn.execute(
                """
                UPDATE t_admin_complaint
                SET dept_id = $2,
                    handler_id = COALESCE($3, handler_id),
                    updated_by = $4, updated_at = NOW()
                WHERE id = $1 AND is_deleted = 0
                """,
                complaint_id, req.to_dept_id, req.to_handler_id, user_id,
            )
        # transferred_at 由库侧默认值生成，需在事务内回读
        row = await conn.fetchrow(
            "SELECT id, transferred_at FROM t_admin_complaint_xfer WHERE id = $1", new_id
        )
    logger.info(
        "转办投诉: id=%s from_dept=%s to_dept=%s operator=%s",
        complaint_id, from_dept_id, req.to_dept_id, user_id,
    )
    return {
        "transfer_id": row["id"],
        "transferred_at": row["transferred_at"].isoformat() if row["transferred_at"] else None,
    }


# =====================================================
# 格式化辅助函数
# =====================================================

def _format_brief(r: Any) -> dict:
    return {
        "id": r["id"],
        "complaint_no": r["complaint_no"],
        "title": r["title"],
        "complainant_name": r["complainant_name"] or "",
        "complaint_type": r["complaint_type"] or "",
        "severity_level": r["severity_level"],
        "severity_name": SEVERITY_MAP.get(r["severity_level"], ""),
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "dept_id": r["dept_id"],
        "dept_name": r["dept_name"] or "",
        "involved_physician_id": r["involved_physician_id"],
        "physician_name": r["physician_name"] or "",
        "handler_id": r["handler_id"],
        "handler_name": r["handler_name"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_detail(r: Any) -> dict:
    return {
        "id": r["id"],
        "complaint_no": r["complaint_no"],
        "title": r["title"],
        "complainant_name": r["complainant_name"] or "",
        "complaint_type": r["complaint_type"] or "",
        "severity_level": r["severity_level"],
        "severity_name": SEVERITY_MAP.get(r["severity_level"], ""),
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "dept_id": r["dept_id"],
        "dept_name": r["dept_name"] or "",
        "involved_physician_id": r["involved_physician_id"],
        "physician_name": r["physician_name"] or "",
        "handler_id": r["handler_id"],
        "handler_name": r["handler_name"] or "",
        "description": r["description"] or "",
        "result_summary": r["result_summary"] or "",
        "assigned_at": r["assigned_at"].isoformat() if r.get("assigned_at") else None,
        "resolved_at": r["resolved_at"].isoformat() if r.get("resolved_at") else None,
        "created_by_name": r["created_by_name"] or "",
        "updated_by_name": r["updated_by_name"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
    }


def _format_transfer(r: Any) -> dict:
    return {
        "id": r["id"],
        "complaint_id": r["complaint_id"],
        "from_dept_id": r["from_dept_id"],
        "from_dept_name": r["from_dept_name"] or "",
        "to_dept_id": r["to_dept_id"],
        "to_dept_name": r["to_dept_name"] or "",
        "to_handler_id": r["to_handler_id"],
        "to_handler_name": r["to_handler_name"] or "",
        "reason": r["reason"] or "",
        "transferred_by": r["transferred_by"],
        "transferred_by_name": r["transferred_by_name"] or "",
        "transferred_at": r["transferred_at"].isoformat() if r["transferred_at"] else None,
    }
