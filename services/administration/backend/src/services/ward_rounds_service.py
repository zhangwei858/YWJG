"""三级查房服务。

融合 hospital-quality-platform 的 ward-rounds 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


async def get_stats(
    dept_id: Optional[int] = None,
) -> list[dict[str, Any]]:
    """查房按级别统计。"""
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1

    rows = await db.fetch(
        f"""
        SELECT
            round_level,
            COUNT(*) as count,
            ROUND(AVG(record_quality)::numeric, 1) as avg_quality,
            SUM(CASE WHEN issues IS NOT NULL AND issues != '' THEN 1 ELSE 0 END) as issue_count
        FROM t_admin_ward_round
        {where}
        GROUP BY round_level
        ORDER BY
            CASE round_level
                WHEN '一级查房(住院医师)' THEN 1
                WHEN '二级查房(主治医师)' THEN 2
                WHEN '三级查房(主任/副主任医师)' THEN 3
            END
        """,
        *args,
    )
    return [dict(r) for r in rows]


async def list_cases(
    page: int = 1,
    page_size: int = 20,
    dept_id: Optional[int] = None,
    round_level: Optional[str] = None,
    keyword: Optional[str] = None,
    sort_field: str = "round_date",
    sort_order: str = "DESC",
) -> dict[str, Any]:
    """查房记录分页列表。"""
    where = "WHERE wr.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if round_level is not None:
        where += f" AND round_level = ${idx}"
        args.append(round_level)
        idx += 1
    if keyword:
        where += f" AND (doctor_name ILIKE ${idx} OR issues ILIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1

    # 总数
    count_row = await db.fetch(
        f"SELECT COUNT(*) as c FROM t_admin_ward_round wr {where}",
        *args,
    )
    total = int(count_row[0]["c"]) if count_row else 0

    # 排序
    valid_sort_fields = {"round_date", "record_quality", "patient_count"}
    if sort_field not in valid_sort_fields:
        sort_field = "round_date"
    sort_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"

    # 列表
    offset = (page - 1) * page_size
    rows = await db.fetch(
        f"""
        SELECT
            wr.id,
            wr.doctor_name,
            wr.round_level,
            wr.patient_count,
            wr.round_date,
            wr.record_quality,
            wr.issues,
            wr.status,
            d.dept_name
        FROM t_admin_ward_round wr
        JOIN department d ON d.id = wr.department_id AND d.is_deleted = 0
        {where}
        ORDER BY wr."{sort_field}" {sort_dir}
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
