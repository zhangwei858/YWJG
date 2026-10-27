"""科室服务：树形结构、医师列表、统计（写操作归 administration 服务）。"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError
from ..database import db
from ..schemas.department import DepartmentOut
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
    """按机构归属取科室（QUOTA-016：原 GET/PUT/DELETE 只认 id，跨机构可读写删）。"""
    row = await db.fetchrow(sql.DEPARTMENT_GET, dept_id, org_id)
    if row is None:
        raise NotFoundError("科室不存在")
    return row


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
    """获取科室的医师统计（按机构归属过滤，与列表口径一致）。"""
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
    _promote_cycle_roots(by_id, roots)
    return roots


def _promote_cycle_roots(by_id: dict[int, dict], roots: list[dict]) -> None:
    """成环子树的保底（QUOTA-011 的第二半）。

    写侧已拦新环，但存量数据若已有 A↔B 互指，环上节点既不算根也挂不上父，
    整条子树会从科室树里静默消失。这里在每个不可达分量里挑最小 id 断开父链
    升为根（只断一条，避免同一节点既在根里又出现在别人子树里被重复渲染）。
    """
    reachable: set[int] = set()

    def mark(root_ids: list[int]) -> None:
        stack = list(root_ids)
        while stack:
            nid = stack.pop()
            if nid in reachable:
                continue
            reachable.add(nid)
            stack.extend(c["id"] for c in by_id[nid]["children"])

    mark([n["id"] for n in roots])
    for nid in sorted(by_id):
        if nid in reachable:
            continue
        node = by_id[nid]
        parent = by_id.get(node.get("parent_id"))
        if parent is not None:
            parent["children"] = [c for c in parent["children"] if c["id"] != nid]
        node["parent_id"] = None
        roots.append(node)
        logger.warning("科室 %s 的隶属关系成环，已断开父链作为根节点输出，请修正 parent_id", nid)
        mark([nid])
