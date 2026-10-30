"""医德医风服务：锦旗/感谢信/拒收红包/投诉登记。

设计稿第3轮 §三 医德医风 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..database import db
from ..schemas.quality import VirtueCreate, VirtueQuery
from ..sql import virtues as sql

logger = logging.getLogger(__name__)

# P3-②：键以前端实际传入值为准（VirtueList.vue 选项为 complaint，非表名）
EVENT_TYPE_MAP = {
    "banner": "锦旗",
    "thank_letter": "感谢信",
    "refuse_red_envelope": "拒收红包",
    "complaint": "投诉",
}


async def list_virtues(req: VirtueQuery, org_id: int | None = None) -> dict:
    """分页查询医德医风记录。"""
    where, args = sql.build_list_filter(org_id=org_id, physician_id=req.physician_id,
                                        dept_id=req.dept_id, event_type=req.event_type,
                                        start_date=req.start_date, end_date=req.end_date)

    total = await db.fetchval(sql.count_sql(where), *args)
    # 分页参数：args 已占用 $1..$n，LIMIT 绑定 $n+1=page_size，OFFSET 绑定 $n+2=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.list_sql(where, len(args) + 1, len(args) + 2),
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
    row = await db.fetchrow(sql.VIRTUE_DETAIL, virtue_id)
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


async def create_virtue(req: VirtueCreate, user_id: int, org_id: int | None = None) -> dict:
    """登记医德医风事件。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "virtue")
        # P1-1A：写路径落 org_id
        virtue_id = await conn.insert(sql.VIRTUE_INSERT,
            req.physician_id, req.dept_id, req.event_type, req.event_date,
            req.description, req.file_path, user_id, org_id,
        )
    logger.info("医德医风登记: id=%s type=%s org=%s physician=%s",
                virtue_id, req.event_type, org_id, req.physician_id)
    return {"virtue_id": virtue_id, "event_type": req.event_type}


async def delete_virtue(virtue_id: int, user_id: int, org_id: int | None = None) -> None:
    """删除医德医风记录（软删除）。"""
    existing = await db.fetchrow(sql.VIRTUE_EXIST_GET, virtue_id)
    # P1-1D：归属校验（BOLA）
    ensure_accessible(existing, "医德医风记录", org_id)
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "virtue")
        result = await conn.execute(sql.VIRTUE_SOFT_DELETE, virtue_id, org_id)
    if result == "UPDATE 0":
        row = await db.fetchrow(sql.VIRTUE_ORG_GET, virtue_id)
        raise_on_zero_update(row, "医德医风记录", org_id)
    logger.info("医德医风记录删除: id=%s operator=%s", virtue_id, user_id)
