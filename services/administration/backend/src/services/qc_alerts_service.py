"""质控预警服务。

融合 hospital-quality-platform 的 alerts 模块。
支持红/橙/黄三级预警，处理流程（未处理→处理中→已关闭）。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db
from ..core.ownership import raise_on_zero_update
from ..sql import qc_alerts as sql

logger = logging.getLogger(__name__)


async def list_alerts(
    page: int = 1,
    page_size: int = 20,
    level: Optional[str] = None,
    status: Optional[str] = None,
    dept_id: Optional[int] = None,
    org_id: Optional[int] = None,
) -> dict[str, Any]:
    """预警列表分页。"""
    where, args = sql.build_list_filter(org_id=org_id, level=level,
                                        status=status, dept_id=dept_id)

    # 总数
    count_row = await db.fetch(sql.count_sql(where), *args)
    total = int(count_row[0]["c"]) if count_row else 0

    # 列表（按级别优先级排序：红色>橙色>黄色，再按创建时间倒序）
    offset = (page - 1) * page_size
    rows = await db.fetch(
        sql.list_sql(where, len(args) + 1, len(args) + 2),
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


async def handle_alert(
    alert_id: int,
    handler: str,
    status: str,
    user_id: int,
    org_id: Optional[int] = None,
) -> bool:
    """处理预警（更新处理人和状态）。

    P1-5 同口径：UPDATE 0 行时重查行区分 404（不存在）/ 403（跨机构）/
    409（状态已变更），由 raise_on_zero_update 统一抛出。
    """
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_qc_alert")
        # P1-1D：org 归属守卫；P1-5：状态机前置守卫（见 sql.QC_ALERT_HANDLE_UPDATE）
        result = await conn.execute(
            sql.QC_ALERT_HANDLE_UPDATE,
            handler, status, alert_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_qc_alert WHERE id = $1", alert_id,
        )
        raise_on_zero_update(row, "质控预警", org_id)
    return True
