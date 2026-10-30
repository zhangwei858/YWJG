"""通知公告服务：创建、查询、已阅追踪、撤回。

设计稿第4轮 §三 通知公告 API。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..database import db
from ..schemas.medadmin import NoticeCreate, NoticeQuery
from ..sql import notices as sql

logger = logging.getLogger(__name__)

TYPE_MAP = {"general": "普通", "urgent": "紧急", "policy": "政策", "red_header": "红头文件"}
SCOPE_MAP = {"all": "全员", "department": "指定科室", "role": "指定角色"}
STATUS_MAP = {1: "草稿", 2: "已发布", 3: "已撤回"}


async def list_notices(req: NoticeQuery, org_id: int | None = None) -> dict:
    """分页查询通知列表。"""
    where, args = sql.build_list_filter(org_id=org_id, notice_type=req.notice_type,
                                        status=req.status, keyword=req.keyword)

    total = await db.fetchval(sql.count_sql(where), *args)
    # 分页参数：args 已占用 $1..$n，LIMIT 绑定 $n+1=page_size，OFFSET 绑定 $n+2=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.list_sql(where, len(args) + 1, len(args) + 2),
        *args, req.page_size, offset,
    )
    items = [
        {
            "id": r["id"], "title": r["title"],
            "notice_type": r["notice_type"],
            "notice_type_name": TYPE_MAP.get(r["notice_type"], r["notice_type"]),
            "target_scope": r["target_scope"],
            "target_scope_name": SCOPE_MAP.get(r["target_scope"], r["target_scope"]),
            "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
            "published_at": r["published_at"].isoformat() if r["published_at"] else None,
            "expire_date": r["expire_date"].isoformat() if r["expire_date"] else None,
            "read_count": r["read_count"],
            "publisher_name": r["publisher_name"] or "",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def create_notice(req: NoticeCreate, user_id: int, org_id: int | None = None) -> dict:
    """创建通知（支持立即发布或保存草稿）。"""
    status = 2 if req.publish == 1 else 1
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_notice")
        # 注：published_at 用 SQL 表达式 NOW() 生成，不能作为参数传入；
        # P1-1A：写路径落 org_id，避免 NULL 行对所有机构可见
        new_id = await conn.insert(
            sql.NOTICE_INSERT,
            req.title, req.content, req.notice_type, req.target_scope,
            json.dumps(req.target_dept_ids) if req.target_dept_ids else None,
            json.dumps(req.target_role_codes) if req.target_role_codes else None,
            user_id,
            status, req.expire_date, user_id, org_id,
        )
    logger.info("通知创建: id=%s status=%s org=%s title=%s", new_id, status, org_id, req.title)
    return {"notice_id": new_id, "status": status, "status_name": STATUS_MAP.get(status, "")}


async def get_notice(notice_id: int) -> dict:
    """通知详情。"""
    row = await db.fetchrow(sql.NOTICE_DETAIL, notice_id)
    if not row:
        raise NotFoundError("通知不存在")
    return {
        "id": row["id"], "title": row["title"], "content": row["content"],
        "notice_type": row["notice_type"],
        "notice_type_name": TYPE_MAP.get(row["notice_type"], row["notice_type"]),
        "target_scope": row["target_scope"],
        "target_scope_name": SCOPE_MAP.get(row["target_scope"], row["target_scope"]),
        "target_dept_ids": row["target_dept_ids"] if row["target_dept_ids"] else [],
        "target_role_codes": row["target_role_codes"] if row["target_role_codes"] else [],
        "publisher_id": row["publisher_id"], "publisher_name": row["publisher_name"] or "",
        "published_at": row["published_at"].isoformat() if row["published_at"] else None,
        "status": row["status"], "status_name": STATUS_MAP.get(row["status"], ""),
        "expire_date": row["expire_date"].isoformat() if row["expire_date"] else None,
        "read_count": row["read_count"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


async def mark_read(notice_id: int, user_id: int) -> dict:
    """标记已阅（幂等）。"""
    async with db.transaction() as conn:
        # 通知不存在时返回 404（否则外键违反会裸 500）
        exists = await conn.fetchval(sql.NOTICE_EXIST_GET, notice_id)
        if not exists:
            raise NotFoundError("通知不存在")
        # 已阅记录（ADMIN-023）：软删行先复活并刷新 read_at；不存在再插入。
        # 计数只在实际命中一段时 +1，重复标记幂等。
        # 注意：连接池启用 CLIENT.FOUND_ROWS（SHR-009），UPDATE 的 rowcount 是匹配行数，
        # 所以复活语句必须带 is_deleted=1 条件，不能靠"值是否变化"判重。
        revived = await conn.execute(
            """
            UPDATE t_admin_notice_read
            SET is_deleted = 0, read_at = NOW(3)
            WHERE notice_id = $1 AND user_id = $2 AND is_deleted = 1
            """,
            notice_id, user_id,
        )
        first_read = int(revived.split()[-1]) > 0
        if not first_read:
            inserted = await conn.execute(
                """
                INSERT IGNORE INTO t_admin_notice_read (notice_id, user_id, is_deleted, read_at)
                VALUES ($1, $2, 0, NOW(3))
                """,
                notice_id, user_id,
            )
            first_read = int(inserted.split()[-1]) > 0
        if first_read:
            await conn.execute(
                "UPDATE t_admin_notice SET read_count = read_count + 1 WHERE id = $1",
                notice_id,
            )
    return {"notice_id": notice_id, "read": True}


async def get_read_stats(notice_id: int) -> dict:
    """已阅统计：返回已阅人数和已阅用户列表。"""
    t_admin_notice = await db.fetchrow(sql.NOTICE_ID_GET, notice_id)
    if not t_admin_notice:
        raise NotFoundError("通知不存在")
    rows = await db.fetch(sql.NOTICE_READ_LIST, notice_id)
    return {
        "notice_id": notice_id,
        "read_count": len(rows),
        "readers": [
            {
                "user_id": r["user_id"],
                "real_name": r["real_name"] or r["username"],
                "read_at": r["read_at"].isoformat() if r["read_at"] else None,
            }
            for r in rows
        ],
    }


async def revoke_notice(notice_id: int, user_id: int) -> dict:
    """撤回通知。"""
    t_admin_notice = await db.fetchrow(sql.NOTICE_STATUS_GET, notice_id)
    if not t_admin_notice:
        raise NotFoundError("通知不存在")
    if t_admin_notice["status"] != 2:
        raise ValidationError("仅已发布通知可撤回")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_notice")
        # P1-5：并发撤回乐观锁——仅"已发布(2)"可撤回，0 行即状态已被并发变更
        result = await conn.execute(sql.NOTICE_REVOKE_UPDATE, notice_id, user_id)
    if result == "UPDATE 0":
        raise ConflictError("通知状态已变更，请刷新后重试")
    logger.info("通知撤回: id=%s operator=%s", notice_id, user_id)
    return {"notice_id": notice_id, "status": 3, "status_name": "已撤回"}
