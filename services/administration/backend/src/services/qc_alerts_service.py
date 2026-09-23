"""质控预警服务。

融合 hospital-quality-platform 的 alerts 模块。
支持红/橙/黄三级预警，处理流程（未处理→处理中→已关闭）。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


async def list_alerts(
    page: int = 1,
    page_size: int = 20,
    level: Optional[str] = None,
    status: Optional[str] = None,
    dept_id: Optional[int] = None,
) -> dict[str, Any]:
    """预警列表分页。"""
    where = "WHERE qa.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if level:
        where += f" AND qa.level = ${idx}"
        args.append(level)
        idx += 1
    if status:
        where += f" AND qa.status = ${idx}"
        args.append(status)
        idx += 1
    if dept_id:
        where += f" AND (qa.department_id = ${idx} OR qa.department_id IS NULL)"
        args.append(dept_id)
        idx += 1

    # 总数
    count_row = await db.fetch(
        f"SELECT COUNT(*) as c FROM t_admin_qc_alert qa {where}",
        *args,
    )
    total = int(count_row[0]["c"]) if count_row else 0

    # 列表（按级别优先级排序：红色>橙色>黄色，再按创建时间倒序）
    offset = (page - 1) * page_size
    rows = await db.fetch(
        f"""
        SELECT
            qa.id, qa.level, qa.title, qa.message, qa.status,
            qa.handler, qa.handled_at, qa.created_at,
            d.dept_name
        FROM t_admin_qc_alert qa
        LEFT JOIN `public`.`department` d ON d.id = qa.department_id AND d.is_deleted = 0
        {where}
        ORDER BY
            CASE qa.level WHEN '红色' THEN 1 WHEN '橙色' THEN 2 WHEN '黄色' THEN 3 END,
            qa.created_at DESC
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


async def handle_alert(
    alert_id: int,
    handler: str,
    status: str,
    user_id: int,
) -> bool:
    """处理预警（更新处理人和状态）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_qc_alert")
        result = await conn.execute(
            """
            UPDATE t_admin_qc_alert
            SET handler = $1, status = $2, handled_at = NOW()
            WHERE id = $3 AND is_deleted = 0
            """,
            handler, status, alert_id,
        )
    return result != "UPDATE 0"
