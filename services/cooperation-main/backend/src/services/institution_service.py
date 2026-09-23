"""机构服务：CRUD + 当前用户所属机构查询。"""
from __future__ import annotations

import logging

from ..database import db
from ..schemas.institution import InstitutionCreate, InstitutionUpdate
from ..sql import institutions as sql

logger = logging.getLogger(__name__)


async def list_institutions() -> list[dict]:
    """获取所有启用的机构列表。"""
    rows = await db.fetch(sql.INSTITUTION_LIST)
    return [dict(r) for r in rows]


async def get_institution(institution_id: int) -> dict | None:
    """获取单个机构详情。"""
    row = await db.fetchrow(sql.INSTITUTION_GET, institution_id)
    return dict(row) if row else None


async def create_institution(data: InstitutionCreate, created_by: int) -> dict:
    """创建机构。"""
    # 检查编码是否重复
    existing = await db.fetchrow(sql.INSTITUTION_EXISTS_BY_CODE, data.org_code)
    if existing:
        from ..core.exceptions import ValidationError
        raise ValidationError(f"机构编码 {data.org_code} 已存在")

    new_id = await db.insert(
        sql.INSTITUTION_INSERT,
        data.org_code, data.org_name, data.org_level, data.org_type,
        data.bed_count, data.contact_phone, data.address,
        data.logo_url, data.status, created_by,
    )
    row = await db.fetchrow(sql.INSTITUTION_GET, new_id)
    return dict(row)


async def update_institution(institution_id: int, data: InstitutionUpdate, updated_by: int) -> dict:
    """更新机构。"""
    result = await db.execute(
        sql.INSTITUTION_UPDATE,
        institution_id,
        data.org_name, data.org_level, data.org_type,
        data.bed_count, data.contact_phone, data.address,
        data.logo_url, data.status, updated_by,
    )
    if result == "UPDATE 0":
        from ..core.exceptions import NotFoundError
        raise NotFoundError("机构不存在")
    row = await db.fetchrow(sql.INSTITUTION_GET, institution_id)
    return dict(row)


async def delete_institution(institution_id: int, updated_by: int) -> bool:
    """软删除机构。"""
    result = await db.execute(sql.INSTITUTION_SOFT_DELETE, institution_id, updated_by)
    return result == "UPDATE 1"


async def get_user_current_org(user_id: int) -> dict | None:
    """获取当前用户所属机构。用户无 org_id 时返回首个机构。"""
    row = await db.fetchrow(
        """
        SELECT i.id, i.org_code, i.org_name, i.org_level, i.org_type,
               i.bed_count, i.logo_url
        FROM sys_user u
        LEFT JOIN institution i ON u.org_id = i.id AND i.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        user_id,
    )
    if row and row["id"]:
        return dict(row)

    # 用户未分配机构，返回第一个启用的机构
    first = await db.fetchrow(
        "SELECT id, org_code, org_name, org_level, org_type, bed_count, logo_url "
        "FROM institution WHERE is_deleted = 0 AND status = 1 ORDER BY id LIMIT 1"
    )
    return dict(first) if first else None
