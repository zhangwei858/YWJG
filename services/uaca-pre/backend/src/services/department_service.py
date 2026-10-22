"""科室服务（只读）。

修复记录（2026-10-22 审计批次 B3）：
- UACA-026 [P2] physician_count 不再硬编码 0：一次关联子查询聚合医师数（无 N+1）
- UACA-002 配套：科室列表按当前用户机构过滤（无机构/全局账号返回全部）
"""
from __future__ import annotations

from typing import Optional

from ..database import db
from ..sql import departments as sql


def _row_to_dict(r: dict) -> dict:
    return {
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


async def list_departments_flat(org_id: Optional[int] = None) -> list[dict]:
    """获取全部科室扁平列表。"""
    rows = await db.fetch(sql.DEPARTMENT_ALL_WITH_COUNT, org_id)
    result = []
    for r in rows:
        d = _row_to_dict(r)
        d["physician_count"] = int(r["physician_count"] or 0)
        result.append(d)
    return result


async def list_departments_tree(org_id: Optional[int] = None) -> list[dict]:
    """获取全部科室树形列表。"""
    rows = await db.fetch(sql.DEPARTMENT_ALL_WITH_COUNT, org_id)
    nodes = []
    for r in rows:
        d = _row_to_dict(r)
        d["physician_count"] = int(r["physician_count"] or 0)
        d["children"] = []
        nodes.append(d)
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
