"""科室服务（只读）。"""
from __future__ import annotations

from ..database import db
from ..sql import departments as sql


async def list_departments_flat() -> list[dict]:
    """获取全部科室扁平列表。"""
    rows = await db.fetch(sql.DEPARTMENT_ALL)
    return [
        {
            "id": int(r["id"]),
            "dept_code": r["dept_code"],
            "dept_name": r["dept_name"],
            "parent_id": int(r["parent_id"]) if r["parent_id"] else None,
            "category": r["category"],
            "sort_order": int(r["sort_order"]),
            "contact_phone": r["contact_phone"],
            "contact_person": r["contact_person"],
            "status": int(r["status"]),
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
        }
        for r in rows
    ]


async def list_departments_tree() -> list[dict]:
    """获取全部科室树形列表。"""
    rows = await db.fetch(sql.DEPARTMENT_ALL)
    nodes = [
        {
            "id": int(r["id"]),
            "dept_code": r["dept_code"],
            "dept_name": r["dept_name"],
            "parent_id": int(r["parent_id"]) if r["parent_id"] else None,
            "category": r["category"],
            "sort_order": int(r["sort_order"]),
            "contact_phone": r["contact_phone"],
            "contact_person": r["contact_person"],
            "status": int(r["status"]),
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
            "children": [],
            "physician_count": 0,
        }
        for r in rows
    ]
    return _build_tree(nodes)


def _build_tree(nodes: list[dict]) -> list[dict]:
    """构建树形结构。"""
    by_id = {n["id"]: n for n in nodes}
    roots = []
    for n in nodes:
        if n["parent_id"] is None:
            roots.append(n)
        else:
            parent = by_id.get(n["parent_id"])
            if parent:
                parent.setdefault("children", []).append(n)
    return roots
