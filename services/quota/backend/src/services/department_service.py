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
    if org_id is not None:
        rows = await db.fetch(sql.DEPARTMENT_ALL, org_id)
    else:
        rows = await db.fetch(sql.DEPARTMENT_ALL.replace("AND (org_id = $1 OR org_id IS NULL)", ""))
    nodes = [_row_to_dept_out(r) for r in rows]
    return _build_tree([n.model_dump() for n in nodes])


async def list_departments_flat(org_id: int | None = None) -> list[dict]:
    """获取全部科室扁平列表。"""
    if org_id is not None:
        rows = await db.fetch(sql.DEPARTMENT_ALL, org_id)
    else:
        rows = await db.fetch(sql.DEPARTMENT_ALL.replace("AND (org_id = $1 OR org_id IS NULL)", ""))
    return [_row_to_dept_out(r).model_dump() for r in rows]


async def get_department(dept_id: int) -> DepartmentOut:
    row = await db.fetchrow(sql.DEPARTMENT_GET, dept_id)
    if row is None:
        raise NotFoundError("科室不存在")
    return _row_to_dept_out(row)


async def create_department(
    req: DepartmentCreate, operator_id: int, org_id: int
) -> DepartmentOut:
    # 唯一性
    if await db.fetchval(sql.DEPARTMENT_EXISTS_BY_CODE, req.dept_code):
        raise ConflictError(f"科室代码已存在: {req.dept_code}")
    # 父科室存在性
    if req.parent_id:
        parent = await db.fetchval(sql.DEPARTMENT_GET, req.parent_id)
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
        row = await conn.fetchrow(sql.DEPARTMENT_GET, new_id)
    return _row_to_dept_out(row)


async def update_department(
    dept_id: int, req: DepartmentUpdate, operator_id: int
) -> DepartmentOut:
    if req.parent_id == dept_id:
        raise ValidationError("父科室不能是自己")
    # P3：跨级环校验——沿新 parent 链上溯，不得回到自身（防 A→B→C→A 死环）
    if req.parent_id:
        parent = await db.fetchrow(sql.DEPARTMENT_GET, req.parent_id)
        if not parent:
            raise ValidationError("父科室不存在")
        seen: set[int] = {dept_id}
        cursor = parent
        while cursor is not None:
            current_id = cursor["id"]
            if current_id in seen:
                raise ValidationError("父科室链路形成环，禁止该层级调整")
            seen.add(current_id)
            next_parent_id = cursor.get("parent_id")
            cursor = (
                await db.fetchrow(sql.DEPARTMENT_GET, next_parent_id)
                if next_parent_id
                else None
            )

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "department")
        await conn.execute(
            sql.DEPARTMENT_UPDATE,
            dept_id, req.dept_name, req.parent_id, req.category,
            req.sort_order, req.contact_phone, req.contact_person,
            req.status, operator_id,
        )
        row = await conn.fetchrow(sql.DEPARTMENT_GET, dept_id)
    if row is None:
        raise NotFoundError("科室不存在")
    return _row_to_dept_out(row)


async def delete_department(dept_id: int, operator_id: int) -> None:
    # 检查子科室
    if await db.fetchval(sql.DEPARTMENT_HAS_CHILDREN, dept_id):
        raise ValidationError("存在子科室，不能删除")
    # 检查关联医师
    if await db.fetchval(sql.DEPARTMENT_HAS_PHYSICIAN, dept_id):
        raise ValidationError("科室下存在医师，不能删除")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "department")
        result = await conn.execute(sql.DEPARTMENT_SOFT_DELETE, dept_id, operator_id)
    if result == "UPDATE 0":
        raise NotFoundError("科室不存在")


async def list_department_physicians(dept_id: int) -> list[dict]:
    dept = await db.fetchval(sql.DEPARTMENT_GET, dept_id)
    if not dept:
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


async def get_department_summary() -> list[dict]:
    """获取所有科室的医师统计。"""
    rows = await db.fetch(sql.DEPARTMENT_SUMMARY)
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
    """扁平列表 → 树（P3：环检测防死循环）。

    脏数据可能形成 parent 环（A→B→A）：沿环引用的节点不属于任何根，
    用「可回溯到根」判定丢弃断链节点，避免树遍历方死循环/节点丢失不可见。
    """
    by_id = {item["id"]: {**item, "children": [], "physician_count": 0} for item in items}

    def _reaches_root(item: dict, visited: set[int]) -> bool:
        """沿 parent 链上溯能否到达根节点（visited 断环）。"""
        node_id = item["id"]
        if node_id in visited:
            return False
        visited.add(node_id)
        parent_id = item.get("parent_id")
        if not parent_id or parent_id not in by_id:
            return True
        return _reaches_root(by_id[parent_id], visited)

    roots = []
    for item in items:
        node = by_id[item["id"]]
        parent_id = item.get("parent_id")
        if parent_id and parent_id in by_id and _reaches_root(item, set()):
            by_id[parent_id]["children"].append(node)
        else:
            roots.append(node)
    return roots
