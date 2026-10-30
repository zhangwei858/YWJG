"""制度文档服务：发布、查询、更新、撤回。

设计稿第4轮 §三 制度文档 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..database import db
from ..schemas.medadmin import PolicyCreate, PolicyQuery
from ..sql import policies as sql

logger = logging.getLogger(__name__)


async def list_policies(req: PolicyQuery, org_id: int | None = None) -> dict:
    """分页查询制度文档。"""
    where, args = sql.build_list_filter(org_id=org_id, category=req.category,
                                        is_active=req.is_active, keyword=req.keyword)

    total = await db.fetchval(sql.count_sql(where), *args)
    # 分页参数：args 已占用 $1..$n，LIMIT 绑定 $n+1=page_size，OFFSET 绑定 $n+2=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.list_sql(where, len(args) + 1, len(args) + 2),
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
    row = await db.fetchrow(sql.POLICY_DETAIL, policy_id)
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


async def create_policy(req: PolicyCreate, user_id: int, org_id: int | None = None) -> dict:
    """发布制度。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "policy")
        # P1-1A：写路径落 org_id
        new_id = await conn.insert(sql.POLICY_INSERT,
            req.doc_code, req.category, req.title, req.version, req.content,
            req.file_path, req.publish_date, req.expire_date, user_id, user_id, org_id,
        )
    logger.info("制度发布: id=%s code=%s org=%s title=%s", new_id, req.doc_code, org_id, req.title)
    return {"policy_id": new_id, "doc_code": req.doc_code}


async def update_policy(policy_id: int, req: PolicyCreate, user_id: int,
                        org_id: int | None = None) -> dict:
    """更新制度。"""
    existing = await db.fetchrow(sql.POLICY_EXIST_GET, policy_id)
    # P1-1D：归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(existing, "制度文档", org_id)

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "policy")
        result = await conn.execute(
            sql.POLICY_UPDATE,
            policy_id, req.category, req.title, req.version, req.content,
            req.file_path, req.publish_date, req.expire_date, user_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(sql.POLICY_ORG_GET, policy_id)
        raise_on_zero_update(row, "制度文档", org_id)
    return {"policy_id": policy_id}


async def revoke_policy(policy_id: int, user_id: int, org_id: int | None = None) -> dict:
    """撤回制度（软删除+置为无效）。"""
    existing = await db.fetchrow(sql.POLICY_EXIST_GET, policy_id)
    # P1-1D：归属校验（BOLA）
    ensure_accessible(existing, "制度文档", org_id)

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "policy")
        result = await conn.execute(
            sql.POLICY_REVOKE_UPDATE,
            policy_id, user_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(sql.POLICY_ORG_GET, policy_id)
        raise_on_zero_update(row, "制度文档", org_id)
    logger.info("制度撤回: id=%s operator=%s", policy_id, user_id)
    return {"policy_id": policy_id, "is_active": 0}
