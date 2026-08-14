"""病案首页质控服务。

融合 hospital-quality-platform 的 homepage-qc 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


async def get_stats(
    dept_id: Optional[int] = None,
) -> dict[str, Any]:
    """首页质控统计概览。"""
    where = "WHERE hq.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND hq.department_id = ${idx}"
        args.append(dept_id)
        idx += 1

    # 总体统计
    overall_row = await db.fetch(
        f"""
        SELECT
            COUNT(*) as total,
            ROUND(AVG(hq.score)::numeric, 1) as avg_score,
            SUM(CASE WHEN hq.status = '甲级' THEN 1 ELSE 0 END) as grade_a,
            SUM(CASE WHEN hq.status = '乙级' THEN 1 ELSE 0 END) as grade_b,
            SUM(CASE WHEN hq.status = '丙级' THEN 1 ELSE 0 END) as grade_c,
            SUM(hq.defect_count) as total_defects
        FROM homepage_qc_records hq
        {where}
        """,
        *args,
    )
    overall = overall_row[0] if overall_row else {}

    # 科室统计
    dept_rows = await db.fetch(
        f"""
        SELECT
            d.id as dept_id,
            d.dept_name,
            COUNT(*) as total,
            ROUND(AVG(hq.score)::numeric, 1) as avg_score,
            SUM(CASE WHEN hq.status = '甲级' THEN 1 ELSE 0 END) as grade_a,
            SUM(hq.defect_count) as defects
        FROM homepage_qc_records hq
        JOIN department d ON d.id = hq.department_id AND d.is_deleted = 0
        {where}
        GROUP BY d.id, d.dept_name
        ORDER BY avg_score ASC
        """,
        *args,
    )
    dept_stats = [dict(r) for r in dept_rows]

    # 质控类型统计
    type_rows = await db.fetch(
        f"""
        SELECT
            hq.qc_type,
            COUNT(*) as count,
            ROUND(AVG(hq.score)::numeric, 1) as avg_score,
            SUM(hq.defect_count) as defects
        FROM homepage_qc_records hq
        {where}
        GROUP BY hq.qc_type
        ORDER BY count DESC
        """,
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
    where = "WHERE hq.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if qc_type:
        where += f" AND qc_type = ${idx}"
        args.append(qc_type)
        idx += 1
    if status:
        where += f" AND status = ${idx}"
        args.append(status)
        idx += 1
    if keyword:
        where += f" AND (patient_name ILIKE ${idx} OR record_id ILIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1

    # 总数
    count_row = await db.fetch(
        f"SELECT COUNT(*) as c FROM homepage_qc_records hq {where}",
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
        f"""
        SELECT
            hq.id,
            hq.patient_name,
            hq.record_id,
            d.dept_name,
            hq.qc_type,
            hq.score,
            hq.status,
            hq.defect_count,
            hq.defects,
            su.real_name as checker,
            hq.check_date
        FROM homepage_qc_records hq
        JOIN department d ON d.id = hq.department_id AND d.is_deleted = 0
        LEFT JOIN sys_user su ON su.id = hq.checker_id AND su.is_deleted = 0
        {where}
        ORDER BY hq."{sort_field}" {sort_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )
    data = [dict(r) for r in rows]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "data": data,
    }
