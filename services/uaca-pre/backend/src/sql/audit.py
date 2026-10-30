"""审计日志相关原生 SQL（S7 收敛自 services/audit_service.py）。

UACA-P2C2 keyset 分页模板：cursor 条件片段经 keyset_cursor_cond 生成，
拼接顺序与参数组装（cursor 位于全部过滤参数之后）由 service 层保持原样。
"""
from __future__ import annotations

AUDIT_COUNT_BASE = "SELECT COUNT(*) FROM audit_log"

AUDIT_COUNT_WHERE = " WHERE {where_sql}"

AUDIT_KEYSET_HEAD = """
            SELECT id, user_id, user_name, user_role,
                   module, action, target_type, target_id,
                   before_data, after_data,
                   request_ip, user_agent, result,
                   created_at
            FROM audit_log
            WHERE {cursor_where}
        """

AUDIT_KEYSET_FILTER = " AND ({where_sql}) "

AUDIT_KEYSET_TAIL = "ORDER BY id DESC LIMIT ${limit_idx}"

AUDIT_OFFSET_HEAD = """
        SELECT id, user_id, user_name, user_role,
               module, action, target_type, target_id,
               before_data, after_data,
               request_ip, user_agent, result,
               created_at
        FROM audit_log
    """

AUDIT_OFFSET_FILTER = " WHERE {where_sql} "

AUDIT_OFFSET_TAIL = """
        ORDER BY created_at DESC
        LIMIT ${limit_idx} OFFSET ${offset_idx}
    """


def keyset_cursor_cond(idx: int) -> str:
    """keyset 游标条件片段：``id < $n``（$n 序号位于全部过滤参数之后）。"""
    return f"id < ${idx}"
