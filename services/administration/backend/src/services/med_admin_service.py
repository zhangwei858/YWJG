"""医务管理模块服务。

融合 hospital-quality-platform 的 medical-admin 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


async def get_modules() -> dict[str, Any]:
    """获取医务管理功能模块清单。"""
    # 模块列表
    modules = await db.fetch(
        "SELECT * FROM medical_admin_modules ORDER BY version, sort_order"
    )
    module_list = [dict(r) for r in modules]

    # 功能子项
    functions = await db.fetch(
        "SELECT * FROM medical_admin_functions ORDER BY module_id, sort_order"
    )
    func_list = [dict(r) for r in functions]

    # 按模块分组
    module_map: dict[int, dict] = {}
    for m in module_list:
        module_map[m["id"]] = {
            **m,
            "functions": [],
        }
    for f in func_list:
        mid = f.get("module_id")
        if mid is not None and mid in module_map:
            module_map[mid]["functions"].append({
                "function_name": f.get("function_name", ""),
                "sub_function_name": f.get("sub_function_name", ""),
                "quote": f.get("quote", ""),
                "is_yunnan_first": bool(f.get("is_yunnan_first", False)),
                "is_required": bool(f.get("is_required", False)),
            })

    # 统计
    flagship = [m for m in module_map.values() if m.get("version") == "flagship"]
    safety = [m for m in module_map.values() if m.get("version") == "safety"]
    total_funcs = sum(len(m.get("functions", [])) for m in module_list)
    total_subs = sum(
        sum(len(f.get("sub_function_name", "")) for f in m.get("functions", [])) for m in module_list
    )
    yunnan_first = sum(
        1 for m in module_list
        for f in m.get("functions", [])
        if f.get("is_yunnan_first")
    )

    return {
        "stats": {
            "totalModules": len(module_list),
            "totalFunctions": total_funcs,
            "totalSubFunctions": total_subs,
            "yunnanFirst": yunnan_first,
            "flagshipModules": len(flagship),
            "safetyModules": len(safety),
        },
        "flagship": flagship,
        "safety": safety,
    }


async def get_module_activities(
    module_index: int,
    version: str = "flagship",
    dept_id: Optional[int] = None,
) -> dict[str, Any]:
    """获取模块活动数据。"""
    mod = await db.fetch(
        "SELECT id, module_name FROM medical_admin_modules WHERE module_index=$1 AND version=$2",
        module_index, version,
    )
    if not mod:
        return {"moduleName": "", "stats": [], "activities": []}
    mod_id = mod[0]["id"]
    module_name = mod[0]["module_name"]

    where = "WHERE module_id = $1"
    args: list[Any] = [mod_id]
    idx = 2
    if dept_id:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    where += " AND is_deleted = 0"

    activities = await db.fetch(
        f"SELECT * FROM medical_admin_activities {where} ORDER BY created_date DESC",
        *args,
    )
    act_list = [dict(r) for r in activities]

    # 统计
    status_counts: dict[str, int] = {}
    for a in act_list:
        s = a["status"]
        status_counts[s] = status_counts.get(s, 0) + 1
    total = len(act_list)
    completed = sum(v for k, v in status_counts.items() if k in {"已完成", "已整改", "已干预", "已处理"})
    in_progress = sum(v for k, v in status_counts.items() if k in {"进行中", "分析中", "调解中", "诉讼中"})
    high_priority = sum(1 for a in act_list if a["priority"] == "高")
    completion_rate = round(completed / max(total, 1) * 1000) / 10

    type_stats: dict[str, int] = {}
    for a in act_list:
        t = a["activity_type"]
        type_stats[t] = type_stats.get(t, 0) + 1

    return {
        "moduleName": module_name,
        "stats": [
            {"label": "活动总数", "value": total, "color": "#3b82f6"},
            {"label": "已完成", "value": completed, "color": "#10b981"},
            {"label": "进行中", "value": in_progress, "color": "#f59e0b"},
            {"label": "高优先级", "value": high_priority, "color": "#ef4444"},
            {"label": "完成率", "value": completion_rate, "suffix": "%", "color": "#8b5cf6"},
        ],
        "typeStats": [{"type": k, "count": v} for k, v in type_stats.items()],
        "activities": act_list,
    }
