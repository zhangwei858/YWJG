"""通知公告服务：创建、查询、已阅追踪、撤回。

设计稿第4轮 §三 通知公告 API。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.medadmin import NoticeCreate, NoticeQuery

logger = logging.getLogger(__name__)

TYPE_MAP = {"general": "普通", "urgent": "紧急", "policy": "政策", "red_header": "红头文件"}
SCOPE_MAP = {"all": "全员", "department": "指定科室", "role": "指定角色"}
STATUS_MAP = {1: "草稿", 2: "已发布", 3: "已撤回"}


async def list_notices(req: NoticeQuery, org_id: int | None = None) -> dict:
    """分页查询通知列表。"""
    where = "WHERE n.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (n.org_id = ${idx} OR n.org_id IS NULL)"; args.append(org_id); idx += 1
    if req.notice_type:
        where += f" AND n.notice_type = ${idx}"; args.append(req.notice_type); idx += 1
    if req.status is not None:
        where += f" AND n.status = ${idx}"; args.append(req.status); idx += 1
    if req.keyword:
        where += f" AND (n.title LIKE ${idx} OR n.content LIKE ${idx})"
        args.append(f"%{req.keyword}%"); idx += 1

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_notice n {where}", *args
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT n.id, n.title, n.notice_type, n.target_scope, n.status, n.published_at,
               n.expire_date, n.read_count, n.created_at, n.publisher_id,
               u.real_name AS publisher_name
        FROM t_admin_notice n
        LEFT JOIN `public`.`sys_user` u ON n.publisher_id = u.id
        {where}
        ORDER BY n.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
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


async def create_notice(req: NoticeCreate, user_id: int) -> dict:
    """创建通知（支持立即发布或保存草稿）。"""
    status = 2 if req.publish == 1 else 1
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_notice")
        # 注：published_at 用 SQL 表达式 NOW() 生成，不能作为参数传入
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_notice (title, content, notice_type, target_scope, target_dept_ids,
                target_role_codes, publisher_id, published_at, status, expire_date, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7,
                    CASE WHEN $8 = 2 THEN NOW() ELSE NULL END,
                    $8, $9, $10)
            """,
            req.title, req.content, req.notice_type, req.target_scope,
            json.dumps(req.target_dept_ids) if req.target_dept_ids else None,
            json.dumps(req.target_role_codes) if req.target_role_codes else None,
            user_id,
            status, req.expire_date, user_id,
        )
    logger.info("通知创建: id=%s status=%s title=%s", new_id, status, req.title)
    return {"notice_id": new_id, "status": status, "status_name": STATUS_MAP.get(status, "")}


async def get_notice(notice_id: int) -> dict:
    """通知详情。"""
    row = await db.fetchrow(
        """
        SELECT n.*, u.real_name AS publisher_name
        FROM t_admin_notice n
        LEFT JOIN `public`.`sys_user` u ON n.publisher_id = u.id
        WHERE n.id = $1 AND n.is_deleted = 0
        """,
        notice_id,
    )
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
        exists = await conn.fetchval(
            "SELECT 1 FROM t_admin_notice WHERE id = $1 AND is_deleted = 0",
            notice_id,
        )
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
    t_admin_notice = await db.fetchrow(
        "SELECT id FROM t_admin_notice WHERE id = $1 AND is_deleted = 0", notice_id,
    )
    if not t_admin_notice:
        raise NotFoundError("通知不存在")
    rows = await db.fetch(
        """
        SELECT nr.user_id, nr.read_at, u.real_name, u.username
        FROM t_admin_notice_read nr
        JOIN `public`.`sys_user` u ON nr.user_id = u.id
        WHERE nr.notice_id = $1 AND nr.is_deleted = 0
        ORDER BY nr.read_at DESC
        """,
        notice_id,
    )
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
    t_admin_notice = await db.fetchrow(
        "SELECT id, status FROM t_admin_notice WHERE id = $1 AND is_deleted = 0", notice_id,
    )
    if not t_admin_notice:
        raise NotFoundError("通知不存在")
    if t_admin_notice["status"] != 2:
        raise ValidationError("仅已发布通知可撤回")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_notice")
        await conn.execute(
            """
            UPDATE t_admin_notice SET status = 3, updated_by = $2, updated_at = NOW()
            WHERE id = $1
            """,
            notice_id, user_id,
        )
    logger.info("通知撤回: id=%s operator=%s", notice_id, user_id)
    return {"notice_id": notice_id, "status": 3, "status_name": "已撤回"}
