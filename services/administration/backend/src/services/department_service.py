"""科室服务：树形结构、CRUD、医师列表、统计。"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..database import db
from ..schemas.department import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentTreeNode,
    DepartmentUpdate,
)
from ..sql import departments as sql

logger = logging.getLogger(__name__)


async def list_departments_tree(org_id: int | None = None) -> list[dict]:
    """获取全部科室，构造树。"""
    rows = await db.fetch(sql.DEPARTMENT_ALL, org_id)
    nodes = [_row_to_dept_out(r) for r in rows]
    return _build_tree([n.model_dump() for n in nodes])


async def list_departments_flat(org_id: int | None = None) -> list[dict]:
    """获取全部科室扁平列表。"""
    rows = await db.fetch(sql.DEPARTMENT_ALL, org_id)
    return [_row_to_dept_out(r).model_dump() for r in rows]


async def get_department(dept_id: int, org_id: int | None = None) -> DepartmentOut:
    return _row_to_dept_out(await _get_scoped(dept_id, org_id))


async def _get_scoped(dept_id: int, org_id: int | None) -> dict:
    """按机构归属取科室（QUOTA-016：只认 id 会跨机构读写删）。"""
    row = await db.fetchrow(sql.DEPARTMENT_GET, dept_id, org_id)
    if row is None:
        raise NotFoundError("科室不存在")
    return row


async def create_department(
    req: DepartmentCreate, operator_id: int, org_id: int
) -> DepartmentOut:
    # 唯一性
    if await db.fetchval(sql.DEPARTMENT_EXISTS_BY_CODE, req.dept_code):
        raise ConflictError(f"科室代码已存在: {req.dept_code}")
    # 父科室存在性
    if req.parent_id:
        parent = await db.fetchval(sql.DEPARTMENT_GET, req.parent_id, org_id)
        if not parent:
            raise ValidationError("父科室不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "department")
        new_id = await conn.insert(
            sql.DEPARTMENT_INSERT,
            req.dept_code, req.dept_name, req.parent_id, req.category,
            req.sort_order, req.contact_phone, req.contact_person,
            req.status, org_id, operator_id,
        )
        row = await conn.fetchrow(sql.DEPARTMENT_GET, new_id, org_id)
    return _row_to_dept_out(row)


async def update_department(
    dept_id: int, req: DepartmentUpdate, operator_id: int, org_id: int | None = None
) -> DepartmentOut:
    changes = req.model_dump(exclude_unset=True)
    if not changes:
        raise ValidationError("未提供任何要更新的字段")
    # NOT NULL 列显式传 null 必须拒，否则 1048 冒 500（QUOTA-004）
    for field in sql.DEPARTMENT_REQUIRED_FIELDS:
        if field in changes and changes[field] is None:
            raise ValidationError(f"{field} 不能为空")
    if "parent_id" in changes and changes["parent_id"] is not None:
        await _assert_parent_valid(dept_id, changes["parent_id"], org_id)

    await _get_scoped(dept_id, org_id)  # 归属与存在性前置，避免 UPDATE 0 后假成功

    upd_sql, upd_args = sql.build_update(dept_id, changes, org_id, operator_id)
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "department")
        await conn.execute(upd_sql, *upd_args)
        row = await conn.fetchrow(sql.DEPARTMENT_GET, dept_id, org_id)
    if row is None:
        raise NotFoundError("科室不存在")
    return _row_to_dept_out(row)


async def _assert_parent_valid(dept_id: int, parent_id: int, org_id: int | None) -> None:
    """父科室校验：存在、不是自己、不在自己的子树里（QUOTA-011 的 A↔B 互指成环）。"""
    if parent_id == dept_id:
        raise ValidationError("父科室不能是自己")
    if not await db.fetchval(sql.DEPARTMENT_GET, parent_id, org_id):
        raise ValidationError("父科室不存在")
    subtree = await db.fetch(sql.DEPARTMENT_SUBTREE, dept_id, org_id)
    if parent_id in {r["id"] for r in subtree}:
        raise ValidationError("父科室不能是自己的下级科室（会形成循环隶属关系）")


async def delete_department(
    dept_id: int, operator_id: int, org_id: int | None = None
) -> None:
    await _get_scoped(dept_id, org_id)
    # 检查子科室
    if await db.fetchval(sql.DEPARTMENT_HAS_CHILDREN, dept_id, org_id):
        raise ValidationError("存在子科室，不能删除")
    # 检查关联医师
    if await db.fetchval(sql.DEPARTMENT_HAS_PHYSICIAN, dept_id):
        raise ValidationError("科室下存在医师，不能删除")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "department")
        result = await conn.execute(sql.DEPARTMENT_SOFT_DELETE, dept_id, org_id, operator_id)
    if result == "UPDATE 0":
        raise NotFoundError("科室不存在")


async def list_department_physicians(dept_id: int, org_id: int | None = None) -> list[dict]:
    if not await db.fetchval(sql.DEPARTMENT_GET, dept_id, org_id):
        raise NotFoundError("科室不存在")
    rows = await db.fetch(sql.DEPARTMENT_PHYSICIAN_LIST, dept_id)
    return [
        {
            "id": r["id"],
            "physician_code": r["physician_code"],
            "practitioner_no": r["practitioner_no"],
            "name": r["name"],
            "gender": r["gender"],
            "title_code": r.get("title_code"),
            "title_name": r.get("title_name"),
            "practice_scope": r.get("practice_scope"),
            "status": r["status"],
            "hire_date": r["hire_date"].isoformat() if r["hire_date"] else None,
        }
        for r in rows
    ]


async def get_department_summary(org_id: int | None = None) -> list[dict]:
    """获取所有科室的医师统计（按机构归属过滤，与列表口径一致）。"""
    rows = await db.fetch(sql.DEPARTMENT_SUMMARY, org_id)
    return [
        {
            "dept_id": r["dept_id"],
            "dept_code": r["dept_code"],
            "dept_name": r["dept_name"],
            "active_physician_count": r["active_physician_count"],
            "director_count": r["director_count"],
            "attending_count": r["attending_count"],
            "resident_count": r["resident_count"],
        }
        for r in rows
    ]


# =====================================================
# 工具
# =====================================================
def _row_to_dept_out(row: Any) -> DepartmentOut:
    return DepartmentOut(
        id=row["id"],
        dept_code=row["dept_code"],
        dept_name=row["dept_name"],
        parent_id=row.get("parent_id"),
        category=row["category"],
        sort_order=row["sort_order"],
        contact_phone=row.get("contact_phone"),
        contact_person=row.get("contact_person"),
        status=row["status"],
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


def _build_tree(items: list[dict]) -> list[dict]:
    """扁平列表 → 树。"""
    by_id = {item["id"]: {**item, "children": [], "physician_count": 0} for item in items}
    roots = []
    for item in items:
        node = by_id[item["id"]]
        parent_id = item.get("parent_id")
        if parent_id and parent_id in by_id:
            by_id[parent_id]["children"].append(node)
        else:
            roots.append(node)
    return roots
