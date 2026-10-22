"""审计日志服务（查询）。

修复记录（UACA-017，2026-10-22 审计批次 B3）：
- 不再直接转发共享 list_audit_logs：该实现 `if user_id:` 真值判断会漏掉
  user_id=0（系统操作）；本服务为 audit_log owner（约定 2.2），实现本地查询。
- start_date/end_date 用 date.fromisoformat 归一解析，非法日期 422；
  end_date 比较 < 次日 00:00（含结束日整天）。
- before_data/after_data 输出前仍做敏感键脱敏（复用共享掩码函数）。
"""
from __future__ import annotations

import logging
from datetime import date, datetime, time
from typing import Any, Optional

from ..core.exceptions import ValidationError
from ..database import db
from ywjg_common.auth.audit_service import _mask_audit_data
from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, like_contains

logger = logging.getLogger(__name__)

_PAGE_LIMIT = 1000


def _parse_boundary_start(value: str, field: str) -> datetime:
    """日期字符串 → datetime（开始边界：当天 00:00 或 ISO datetime 原值）。"""
    v = (value or "").strip().rstrip("Z")
    try:
        if "T" in v or " " in v:
            return datetime.fromisoformat(v).replace(tzinfo=None)
        return datetime.combine(date.fromisoformat(v), time.min)
    except ValueError:
        raise ValidationError(f"{field} 日期格式不正确（应 YYYY-MM-DD 或 ISO datetime）")


def _parse_boundary_end(value: str, field: str) -> datetime:
    """日期字符串 → datetime（结束边界：当天 23:59:59.999999，含整天）。"""
    v = (value or "").strip().rstrip("Z")
    try:
        if "T" in v or " " in v:
            return datetime.fromisoformat(v).replace(tzinfo=None)
        return datetime.combine(date.fromisoformat(v), time.max)
    except ValueError:
        raise ValidationError(f"{field} 日期格式不正确（应 YYYY-MM-DD 或 ISO datetime）")


async def list_audit_logs(
    page: int = 1,
    page_size: int = 20,
    user_id: Optional[int] = None,
    user_name: Optional[str] = None,
    module: Optional[str] = None,
    action: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> dict:
    """审计日志查询（user_id=0 表示系统操作，显式传入即生效）。"""
    if page > _PAGE_LIMIT:
        raise ValidationError(f"页码过大（最大 {_PAGE_LIMIT}）")

    where: list[str] = []
    args: list[Any] = []
    idx = 1
    if user_id is not None:
        where.append(f"user_id = ${idx}")
        args.append(user_id)
        idx += 1
    if user_name:
        # CM-023：通配符必须转义，否则 user_name=% 让过滤条件形同失效、直接返回全表
        where.append(f"user_name LIKE ${idx}{LIKE_ESCAPE_SQL}")
        args.append(like_contains(user_name))
        idx += 1
    if module:
        where.append(f"module = ${idx}")
        args.append(module)
        idx += 1
    if action:
        where.append(f"action = ${idx}")
        args.append(action)
        idx += 1
    if start_date:
        where.append(f"created_at >= ${idx}")
        args.append(_parse_boundary_start(start_date, "start_date"))
        idx += 1
    if end_date:
        # 结束日整天：created_at <= 当天 23:59:59.999999
        where.append(f"created_at <= ${idx}")
        args.append(_parse_boundary_end(end_date, "end_date"))
        idx += 1

    where_sql = " AND ".join(where)
    base_sql = "SELECT COUNT(*) FROM audit_log"
    if where_sql:
        base_sql += f" WHERE {where_sql}"
    total = await db.fetchval(base_sql, *args)

    offset = (page - 1) * page_size
    args.extend([page_size, offset])
    query_sql = """
        SELECT id, user_id, user_name, user_role,
               module, action, target_type, target_id,
               before_data, after_data,
               request_ip, user_agent, result,
               created_at
        FROM audit_log
    """
    if where_sql:
        query_sql += f" WHERE {where_sql} "
    query_sql += f"""
        ORDER BY created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
    """
    rows = await db.fetch(query_sql, *args)
    return {
        "items": [
            {
                "id": r["id"],
                "user_id": r["user_id"],
                "user_name": r["user_name"] or "",
                "user_role": r["user_role"] or "",
                "module": r["module"] or "",
                "action": r["action"] or "",
                "target_type": r["target_type"] or "",
                "target_id": r["target_id"],
                "before_data": _mask_audit_data(r["before_data"]) or {},
                "after_data": _mask_audit_data(r["after_data"]) or {},
                "ip_address": r["request_ip"] or "",
                "user_agent": (r["user_agent"] or "")[:80],
                "result": r["result"],
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in rows
        ],
        "total": total or 0,
        "page": page,
        "page_size": page_size,
    }
