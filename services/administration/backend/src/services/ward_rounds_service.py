"""三级查房服务。

融合 hospital-quality-platform 的 ward-rounds 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db
from ..sql import ward_rounds as sql

logger = logging.getLogger(__name__)


async def get_stats(
    dept_id: Optional[int] = None,
    org_id: Optional[int] = None,
) -> list[dict[str, Any]]:
    """查房按级别统计。"""
    where, args = sql.build_stats_filter(org_id=org_id, dept_id=dept_id)

    rows = await db.fetch(sql.stats_sql(where), *args)
    return [dict(r) for r in rows]


async def list_cases(
    page: int = 1,
    page_size: int = 20,
    dept_id: Optional[int] = None,
    round_level: Optional[str] = None,
    keyword: Optional[str] = None,
    sort_field: str = "round_date",
    sort_order: str = "DESC",
    org_id: Optional[int] = None,
) -> dict[str, Any]:
    """查房记录分页列表。"""
    where, args = sql.build_list_filter(org_id=org_id, dept_id=dept_id,
                                        round_level=round_level, keyword=keyword)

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
