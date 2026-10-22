"""审计日志服务（共享实现）。

设计稿第6轮 §三 操作日志查询 API。
所有 SQL 走原生参数化查询，禁止 ORM。

owner 说明（约定 2.2）：public.audit_log 属 uaca-pre，仅允许经触发器写入；
本模块只做只读查询，cooperation-main（默认库 public，跨库读依赖见 3.1）
与 uaca-pre 共用。SQL 保持裸表名 `audit_log`（两服务默认库即 public）。

依赖注入（见 deps.py）：db。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..sqlbind import LIKE_ESCAPE_SQL, like_contains
from .deps import configure, dep  # noqa: F401  (configure 供各 shim 统一导入)

logger = logging.getLogger(__name__)

# SHR-007：before_data/after_data 由触发器全列 JSON 写入，含 password_hash 与
# 手机号/身份证等 PII 密文。查询侧只做敏感键剔除/摘要化（写入侧脱敏归触发器批次）。
_AUDIT_DATA_MASK_KEYS = (
    "password_hash",
    "password",
    "phone_encrypted",
    "id_card_encrypted",
    "password_expired_at",
    "token",
)


def _mask_audit_data(data: Any) -> Any:
    """对审计快照里的敏感键做脱敏（保留键存在性，值替换为固定占位）。"""
    if not isinstance(data, dict):
        return data
    masked = dict(data)
    for key in _AUDIT_DATA_MASK_KEYS:
        if key in masked and masked[key]:
            masked[key] = "******(已脱敏)"
    return masked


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
    """审计日志查询。"""
    db = dep("db")
    # 审计日志不软删除，不过滤is_deleted
    where: list[str] = []
    args: list[Any] = []
    idx = 1

    if user_id:
        where.append(f"user_id = ${idx}"); args.append(user_id); idx += 1
    if user_name:
        # CM-023：实参里的 %/_ 必须先转义，否则 user_name=% 会匹配全表（过滤条件形同失效）
        where.append(f"user_name LIKE ${idx}{LIKE_ESCAPE_SQL}")
        args.append(like_contains(user_name))
        idx += 1
    if module:
        where.append(f"module = ${idx}"); args.append(module); idx += 1
    if action:
        where.append(f"action = ${idx}"); args.append(action); idx += 1
    if start_date:
        where.append(f"created_at >= ${idx}"); args.append(start_date); idx += 1
    if end_date:
        # SHR-018：纯日期入参比较 created_at <= 'YYYY-MM-DD' 会把当天 00:00 之后全部漏掉，
        # 必须用 < 次日 00:00 把结束日整天包含进来
        where.append(f"created_at < DATE_ADD(${idx}, INTERVAL 1 DAY)"); args.append(end_date); idx += 1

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
