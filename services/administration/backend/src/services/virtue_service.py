"""医德医风服务：锦旗/感谢信/拒收红包/投诉登记。

设计稿第3轮 §三 医德医风 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError
from ..database import db
from ..schemas.quality import VirtueCreate, VirtueQuery

logger = logging.getLogger(__name__)

EVENT_TYPE_MAP = {
    "banner": "锦旗",
    "thank_letter": "感谢信",
    "refuse_red_envelope": "拒收红包",
    "t_admin_complaint": "投诉",
}


async def list_virtues(req: VirtueQuery) -> dict:
    """分页查询医德医风记录。"""
    where = "WHERE v.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.physician_id:
        where += f" AND v.physician_id = ${idx}"
        args.append(req.physician_id)
        idx += 1
    if req.dept_id:
        where += f" AND v.dept_id = ${idx}"
        args.append(req.dept_id)
        idx += 1
    if req.event_type:
        where += f" AND v.event_type = ${idx}"
        args.append(req.event_type)
        idx += 1
    if req.start_date:
        where += f" AND v.event_date >= ${idx}"
        args.append(req.start_date)
        idx += 1
    if req.end_date:
        where += f" AND v.event_date <= ${idx}"
        args.append(req.end_date)
        idx += 1

    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM t_admin_virtue v
        LEFT JOIN t_admin_physician p ON v.physician_id = p.id AND p.is_deleted = 0
        {where}
        """,
        *args,
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT v.id, v.physician_id, v.dept_id, v.event_type, v.event_date,
               v.description, v.file_path, v.reported_by, v.created_at,
               p.name AS physician_name, p.physician_code,
               d.dept_name
        FROM t_admin_virtue v
        LEFT JOIN t_admin_physician p ON v.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON v.dept_id = d.id AND d.is_deleted = 0
        {where}
        ORDER BY v.event_date DESC, v.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )
    items = [
        {
            "id": r["id"],
            "physician_id": r["physician_id"],
            "physician_name": r["physician_name"] or "",
            "physician_code": r["physician_code"] or "",
            "dept_id": r["dept_id"],
            "dept_name": r["dept_name"] or "",
            "event_type": r["event_type"],
            "event_type_name": EVENT_TYPE_MAP.get(r["event_type"], r["event_type"]),
            "event_date": r["event_date"].isoformat() if r["event_date"] else None,
            "description": r["description"] or "",
            "file_path": r["file_path"] or "",
            "reported_by": r["reported_by"],
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def get_virtue(virtue_id: int) -> dict:
    """记录详情。"""
    row = await db.fetchrow(
        """
        SELECT v.id, v.physician_id, v.dept_id, v.event_type, v.event_date,
               v.description, v.file_path, v.reported_by, v.created_at,
               p.name AS physician_name, p.physician_code, d.dept_name
        FROM t_admin_virtue v
        LEFT JOIN t_admin_physician p ON v.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON v.dept_id = d.id AND d.is_deleted = 0
        WHERE v.id = $1 AND v.is_deleted = 0
        """,
        virtue_id,
    )
    if not row:
        raise NotFoundError("医德医风记录不存在")
    return {
        "id": row["id"],
        "physician_id": row["physician_id"],
        "physician_name": row["physician_name"] or "",
        "physician_code": row["physician_code"] or "",
        "dept_id": row["dept_id"],
        "dept_name": row["dept_name"] or "",
        "event_type": row["event_type"],
        "event_type_name": EVENT_TYPE_MAP.get(row["event_type"], row["event_type"]),
        "event_date": row["event_date"].isoformat() if row["event_date"] else None,
        "description": row["description"] or "",
        "file_path": row["file_path"] or "",
        "reported_by": row["reported_by"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


async def create_virtue(req: VirtueCreate, user_id: int) -> dict:
    """登记医德医风事件。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "virtue")
        virtue_id = await conn.insert(
            """
            INSERT INTO t_admin_virtue (
                physician_id, dept_id, event_type, event_date, description, file_path, reported_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            req.physician_id, req.dept_id, req.event_type, req.event_date,
            req.description, req.file_path, user_id,
        )
    logger.info("医德医风登记: id=%s type=%s t_admin_physician=%s", virtue_id, req.event_type, req.physician_id)
    return {"virtue_id": virtue_id, "event_type": req.event_type}


async def delete_virtue(virtue_id: int, user_id: int) -> None:
    """删除医德医风记录（软删除）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "virtue")
        result = await conn.execute(
            "UPDATE t_admin_virtue SET is_deleted = 1 WHERE id = $1 AND is_deleted = 0",
            virtue_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("记录不存在")
    logger.info("医德医风记录删除: id=%s operator=%s", virtue_id, user_id)
