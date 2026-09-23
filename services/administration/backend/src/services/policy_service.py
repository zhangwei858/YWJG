"""制度文档服务：发布、查询、更新、撤回。

设计稿第4轮 §三 制度文档 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.medadmin import PolicyCreate, PolicyQuery

logger = logging.getLogger(__name__)


async def list_policies(req: PolicyQuery) -> dict:
    """分页查询制度文档。"""
    where = "WHERE p.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.category:
        where += f" AND p.category = ${idx}"; args.append(req.category); idx += 1
    if req.is_active is not None:
        where += f" AND p.is_active = ${idx}"; args.append(req.is_active); idx += 1
    if req.keyword:
        where += f" AND (p.title LIKE ${idx} OR p.doc_code LIKE ${idx})"
        args.append(f"%{req.keyword}%"); idx += 1

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_policy p {where}", *args
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    # MySQL 的 DESC 排序本身把 NULL 排在末尾，等价于 PG 的 NULLS LAST
    rows = await db.fetch(
        f"""
        SELECT p.id, p.doc_code, p.category, p.title, p.version, p.publish_date,
               p.expire_date, p.is_active, p.created_at, p.updated_at,
               u.real_name AS publisher_name
        FROM t_admin_policy p
        LEFT JOIN `public`.`sys_user` u ON p.publisher_id = u.id
        {where}
        ORDER BY p.publish_date DESC, p.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )
    items = [
        {
            "id": r["id"], "doc_code": r["doc_code"], "category": r["category"],
            "title": r["title"], "version": r["version"],
            "publish_date": r["publish_date"].isoformat() if r["publish_date"] else None,
            "expire_date": r["expire_date"].isoformat() if r["expire_date"] else None,
            "is_active": r["is_active"],
            "publisher_name": r["publisher_name"] or "",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def get_policy(policy_id: int) -> dict:
    """制度详情。"""
    row = await db.fetchrow(
        """
        SELECT p.*, u.real_name AS publisher_name
        FROM t_admin_policy p
        LEFT JOIN `public`.`sys_user` u ON p.publisher_id = u.id
        WHERE p.id = $1 AND p.is_deleted = 0
        """,
        policy_id,
    )
    if not row:
        raise NotFoundError("制度文档不存在")
    return {
        "id": row["id"], "doc_code": row["doc_code"], "category": row["category"],
        "title": row["title"], "version": row["version"], "content": row["content"] or "",
        "file_path": row["file_path"] or "",
        "publish_date": row["publish_date"].isoformat() if row["publish_date"] else None,
        "expire_date": row["expire_date"].isoformat() if row["expire_date"] else None,
        "is_active": row["is_active"],
        "publisher_id": row["publisher_id"], "publisher_name": row["publisher_name"] or "",
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }


async def create_policy(req: PolicyCreate, user_id: int) -> dict:
    """发布制度。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "policy")
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_policy (doc_code, category, title, version, content, file_path,
                publish_date, expire_date, is_active, publisher_id, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, COALESCE($7, CURRENT_DATE), $8, 1, $9, $10)
            """,
            req.doc_code, req.category, req.title, req.version, req.content,
            req.file_path, req.publish_date, req.expire_date, user_id, user_id,
        )
    logger.info("制度发布: id=%s code=%s title=%s", new_id, req.doc_code, req.title)
    return {"policy_id": new_id, "doc_code": req.doc_code}


async def update_policy(policy_id: int, req: PolicyCreate, user_id: int) -> dict:
    """更新制度。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "policy")
        result = await conn.execute(
            """
            UPDATE t_admin_policy SET category = $2, title = $3, version = $4, content = $5,
                file_path = $6, publish_date = COALESCE($7, publish_date), expire_date = $8,
                updated_by = $9, updated_at = NOW()
            WHERE id = $1 AND is_deleted = 0
            """,
            policy_id, req.category, req.title, req.version, req.content,
            req.file_path, req.publish_date, req.expire_date, user_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("制度文档不存在")
    return {"policy_id": policy_id}


async def revoke_policy(policy_id: int, user_id: int) -> dict:
    """撤回制度（软删除+置为无效）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "policy")
        result = await conn.execute(
            """
            UPDATE t_admin_policy SET is_active = 0, is_deleted = 1,
                updated_by = $2, updated_at = NOW()
            WHERE id = $1 AND is_deleted = 0
            """,
            policy_id, user_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("制度文档不存在")
    logger.info("制度撤回: id=%s operator=%s", policy_id, user_id)
    return {"policy_id": policy_id, "is_active": 0}
