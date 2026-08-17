"""合理用药服务。

融合 hospital-quality-platform 的 drug-usage 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


async def get_stats(
    dept_id: Optional[int] = None,
    drug_category: Optional[str] = None,
) -> list[dict[str, Any]]:
    """用药按类别统计。"""
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if drug_category is not None:
        where += f" AND drug_category = ${idx}"
        args.append(drug_category)
        idx += 1

    rows = await db.fetch(
        f"""
        SELECT
            drug_category,
            ROUND(AVG(usage_rate)::numeric, 1) as avg_usage,
            ROUND(AVG(ddd_value)::numeric, 1) as avg_ddd,
            SUM(audit_count) as total_audit,
            SUM(unreasonable_count) as total_unreasonable,
            ROUND(SUM(unreasonable_count)*100.0/NULLIF(SUM(audit_count), 0), 1) as unreasonable_rate
        FROM t_admin_drug_usage
        {where}
        GROUP BY drug_category
        ORDER BY total_audit DESC
        """,
        *args,
    )
    return [dict(r) for r in rows]


async def list_cases(
    page: int = 1,
    page_size: int = 20,
    dept_id: Optional[int] = None,
    drug_category: Optional[str] = None,
    month: Optional[str] = None,
    sort_field: str = "record_month",
    sort_order: str = "DESC",
) -> dict[str, Any]:
    """用药记录分页列表。"""
    where = "WHERE du.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND du.department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if drug_category is not None:
        where += f" AND du.drug_category = ${idx}"
        args.append(drug_category)
        idx += 1
    if month:
        where += f" AND du.record_month = ${idx}"
        args.append(month)
        idx += 1

    # 总数
    count_row = await db.fetch(
        f"SELECT COUNT(*) as c FROM t_admin_drug_usage du {where}",
        *args,
    )
    total = int(count_row[0]["c"]) if count_row else 0

    # 排序
    valid_sort_fields = {"record_month", "usage_rate", "ddd_value", "unreasonable_count"}
    if sort_field not in valid_sort_fields:
        sort_field = "record_month"
    sort_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"

    # 列表
    offset = (page - 1) * page_size
    rows = await db.fetch(
        f"""
        SELECT
            du.id,
            du.drug_category,
            du.usage_rate,
            du.ddd_value,
            du.audit_count,
            du.unreasonable_count,
            du.record_month,
            du.status,
            d.dept_name
        FROM t_admin_drug_usage du
        JOIN department d ON d.id = du.department_id AND d.is_deleted = 0
        {where}
        ORDER BY du."{sort_field}" {sort_dir}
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
