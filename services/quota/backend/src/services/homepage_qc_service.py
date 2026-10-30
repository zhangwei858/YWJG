"""病案首页质控服务。

融合 hospital-quality-platform 的 homepage-qc 模块。
SQL 集中在 sql/homepage_qc（S7 起），本模块只做编排与脱敏编排。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db
from ..sql import homepage_qc as sql
from ..utils.patient_privacy import mask_patient_name

logger = logging.getLogger(__name__)


async def get_stats(
    dept_id: Optional[int] = None,
) -> dict[str, Any]:
    """首页质控统计概览。"""
    where, args = sql.filter_where(dept_id)

    # 总体统计
    overall_row = await db.fetch(
        sql.stats_overall_sql(where),
        *args,
    )
    overall = overall_row[0] if overall_row else {}

    # 科室统计
    dept_rows = await db.fetch(
        sql.stats_dept_sql(where),
        *args,
    )
    dept_stats = [dict(r) for r in dept_rows]

    # 质控类型统计
    type_rows = await db.fetch(
        sql.stats_type_sql(where),
        *args,
    )
    type_stats = [dict(r) for r in type_rows]

    return {
        "overall": {
            "total": int(overall.get("total") or 0),
            "avg_score": float(overall.get("avg_score") or 0),
            "grade_a": int(overall.get("grade_a") or 0),
            "grade_b": int(overall.get("grade_b") or 0),
            "grade_c": int(overall.get("grade_c") or 0),
            "total_defects": int(overall.get("total_defects") or 0),
        },
        "dept_stats": dept_stats,
        "type_stats": type_stats,
    }


async def list_cases(
    page: int = 1,
    page_size: int = 20,
    dept_id: Optional[int] = None,
    qc_type: Optional[str] = None,
    status: Optional[str] = None,
    keyword: Optional[str] = None,
    sort_field: str = "check_date",
    sort_order: str = "DESC",
) -> dict[str, Any]:
    """首页质控病例分页列表。"""
    where, args = sql.filter_where(dept_id, qc_type, status, keyword)

    # 总数
    count_row = await db.fetch(
        sql.count_sql(where),
        *args,
    )
    total = int(count_row[0]["c"]) if count_row else 0

    # 排序
    valid_sort_fields = {"check_date", "score", "defect_count"}
    if sort_field not in valid_sort_fields:
        sort_field = "check_date"
    sort_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"

    # 列表
    offset = (page - 1) * page_size
    rows = await db.fetch(
        sql.list_sql(where, sort_field, sort_dir, idx=len(args) + 1),
        *args,
        page_size,
        offset,
    )
    # P0-D：读出口统一解密+脱敏（存量明文行按明文脱敏兜底），不暴露密文/明文姓名
    data = [dict(r) for r in rows]
    for item in data:
        item["patient_name"] = mask_patient_name(item.get("patient_name"))

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "data": data,
    }
