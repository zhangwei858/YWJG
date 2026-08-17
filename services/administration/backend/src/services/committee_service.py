"""委员会管理服务：CRUD、会议记录。"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError
from ..database import db
from src.schemas.committee import (
    CommitteeCreate,
    CommitteeMeetingCreate,
    CommitteeMeetingQuery,
    CommitteeQuery,
)

logger = logging.getLogger(__name__)

STATUS_MAP: dict[int, str] = {0: "停用", 1: "启用"}
MEETING_STATUS_MAP: dict[int, str] = {0: "草稿", 1: "已发布", 2: "已归档"}
MEETING_TYPE_MAP: dict[str, str] = {"regular": "定期", "special": "临时"}


async def create_committee(req: CommitteeCreate, creator_id: int) -> dict:
    """创建委员会。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, creator_id, None, "t_admin_committee")
        row = await conn.fetchrow(
            """
            INSERT INTO t_admin_committee (
                committee_code, committee_name, committee_type, description,
                chair_id, meeting_cycle, quorum_count, status, created_by, updated_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, 1, $8, $9)
            RETURNING id, committee_code, committee_name, status
            """,
            req.committee_code, req.committee_name, req.committee_type,
            req.description, req.chair_id, req.meeting_cycle,
            req.quorum_count, creator_id, creator_id,
        )
    logger.info("委员会创建: id=%s code=%s name=%s creator=%s", row["id"], row["committee_code"], row["committee_name"], creator_id)
    return {"id": row["id"], "committee_code": row["committee_code"], "committee_name": row["committee_name"]}


async def get_committee(committee_id: int) -> dict:
    """委员会详情。"""
    from ..sql import committees as sql
    row = await db.fetchrow(sql.COMMITTEE_DETAIL, committee_id)
    if not row:
        raise NotFoundError("委员会不存在")
    return _format_committee(row)


async def list_committees(req: CommitteeQuery) -> dict:
    """分页查询委员会列表。"""
    from ..sql import committees as sql
    parts: list[str] = []
    args: list[Any] = []

    if req.committee_type:
        parts.append("AND c.committee_type = $%d" % (len(args) + 1))
        args.append(req.committee_type)
    if req.keyword:
        parts.append("AND (c.committee_name ILIKE $%d OR c.committee_code ILIKE $%d)" % (len(args) + 1, len(args) + 2))
        args.extend([f"%{req.keyword}%", f"%{req.keyword}%"])

    # 基础 SQL 已含 WHERE，过滤条件以 AND 追加
    safe_where = ("\n" + " ".join(parts)) if parts else ""

    total = await db.fetchval(sql.COMMITTEE_COUNT % {"where": safe_where}, *args)
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.COMMITTEE_LIST % {
            "where": safe_where,
            "page_size": req.page_size,
            "offset": offset,
        },
        *args,
    )
    items = [_format_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def list_meetings(committee_id: int, req: CommitteeMeetingQuery) -> dict:
    """分页查询委员会会议记录。"""
    from ..sql import committees as sql
    parts: list[str] = []
    args: list[Any] = [committee_id]

    if req.meeting_type:
        parts.append("AND m.meeting_type = $%d" % (len(args) + 1))
        args.append(req.meeting_type)
    if req.keyword:
        parts.append("AND (m.title ILIKE $%d OR m.meeting_no ILIKE $%d)" % (len(args) + 1, len(args) + 2))
        args.extend([f"%{req.keyword}%", f"%{req.keyword}%"])

    # 基础 SQL 已含 WHERE，过滤条件以 AND 追加
    safe_where = ("\n" + " ".join(parts)) if parts else ""

    total = await db.fetchval(sql.MEETING_COUNT % {"where": safe_where}, *args)
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.MEETING_LIST % {
            "where": safe_where,
            "page_size": req.page_size,
            "offset": offset,
        },
        *args,
    )
    items = [_format_meeting_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def create_meeting(committee_id: int, req: CommitteeMeetingCreate, creator_id: int) -> dict:
    """创建会议记录。"""
    # 校验委员会存在
    t_admin_committee = await db.fetchrow(
        "SELECT id FROM t_admin_committee WHERE id = $1 AND is_deleted = 0", committee_id,
    )
    if not t_admin_committee:
        raise NotFoundError("委员会不存在")

    # 生成 meeting_no：CM-委员会ID-序号
    seq = await db.fetchval(
        "SELECT COUNT(*) FROM t_admin_committee_meet WHERE committee_id = $1 AND is_deleted = 0",
        committee_id,
    )
    meeting_no = f"CM-{committee_id:04d}-{seq + 1:03d}"

    async with db.transaction() as conn:
        await db.set_user_context(conn, creator_id, None, "t_admin_committee")
        row = await conn.fetchrow(
            """
            INSERT INTO t_admin_committee_meet (
                committee_id, meeting_no, title, meeting_date, meeting_type,
                location, attendees, agenda, minutes, decisions,
                status, created_by, updated_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 0, $11, $12)
            RETURNING id, meeting_no, status
            """,
            committee_id, meeting_no, req.title, req.meeting_date, req.meeting_type,
            req.location, req.attendees, req.agenda, req.minutes, req.decisions,
            creator_id, creator_id,
        )
    logger.info("委员会会议创建: id=%s meeting_no=%s committee_id=%s creator=%s",
                row["id"], meeting_no, committee_id, creator_id)
    return {"id": row["id"], "meeting_no": meeting_no, "status": 0, "status_name": "草稿"}


# =====================================================
# 格式化辅助函数
# =====================================================

def _format_committee(r) -> dict:
    return {
        "id": r["id"],
        "committee_code": r["committee_code"],
        "committee_name": r["committee_name"],
        "committee_type": r["committee_type"] or "学术",
        "description": r["description"] or "",
        "chair_id": r["chair_id"],
        "chair_name": r["chair_name"] or "",
        "meeting_cycle": r["meeting_cycle"] or "quarterly",
        "quorum_count": r["quorum_count"],
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_brief(r) -> dict:
    return {
        "id": r["id"],
        "committee_code": r["committee_code"],
        "committee_name": r["committee_name"],
        "committee_type": r["committee_type"] or "学术",
        "chair_name": r["chair_name"] or "",
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_meeting_brief(r) -> dict:
    return {
        "id": r["id"],
        "meeting_no": r["meeting_no"],
        "title": r["title"],
        "meeting_date": r["meeting_date"].isoformat() if isinstance(r["meeting_date"], str) else r["meeting_date"].strftime("%Y-%m-%d") if r["meeting_date"] else None,
        "meeting_type": r["meeting_type"] or "regular",
        "meeting_type_name": MEETING_TYPE_MAP.get(r["meeting_type"], r["meeting_type"] or ""),
        "location": r["location"] or "",
        "agenda": (r["agenda"] or "")[:120],
        "decisions": (r["decisions"] or "")[:120],
        "meeting_status": r["meeting_status"],
        "meeting_status_name": MEETING_STATUS_MAP.get(r["meeting_status"], ""),
        "creator_name": r["creator_name"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "committee_id": r["committee_id"],
        "committee_name": r["committee_name"],
    }
