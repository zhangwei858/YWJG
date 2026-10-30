"""合理用药服务。

融合 hospital-quality-platform 的 drug-usage 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db
from ..sql import drug_usage as sql

logger = logging.getLogger(__name__)


async def get_stats(
    dept_id: Optional[int] = None,
    drug_category: Optional[str] = None,
    org_id: Optional[int] = None,
) -> list[dict[str, Any]]:
    """用药按类别统计。"""
    where, args = sql.build_stats_filter(org_id=org_id, dept_id=dept_id,
                                         drug_category=drug_category)

    rows = await db.fetch(sql.stats_sql(where), *args)
    return [dict(r) for r in rows]


async def list_cases(
    page: int = 1,
    page_size: int = 20,
    dept_id: Optional[int] = None,
    drug_category: Optional[str] = None,
    month: Optional[str] = None,
    sort_field: str = "record_month",
    sort_order: str = "DESC",
    org_id: Optional[int] = None,
) -> dict[str, Any]:
    """用药记录分页列表。"""
    where, args = sql.build_list_filter(org_id=org_id, dept_id=dept_id,
                                        drug_category=drug_category, month=month)

    # 总数
    count_row = await db.fetch(sql.count_sql(where), *args)
    total = int(count_row[0]["c"]) if count_row else 0

    # 排序（白名单校验在 sql.list_sql 内完成）
    offset = (page - 1) * page_size
    rows = await db.fetch(
        sql.list_sql(where, sort_field, sort_order, len(args) + 1, len(args) + 2),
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
