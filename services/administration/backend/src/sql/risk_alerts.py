"""风险预警相关原生 SQL 语句。"""
from __future__ import annotations

from typing import Any

RULE_LIST = """
SELECT
    r.id, r.rule_code, r.rule_name, r.rule_category,
    r.trigger_condition, r.alert_level, r.notify_roles,
    r.is_active, r.created_by, r.updated_by,
    r.created_at, r.updated_at
FROM t_admin_risk_rule r
%(where)s
ORDER BY r.id DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

RULE_COUNT = """
SELECT COUNT(*) FROM t_admin_risk_rule r
%(where)s
"""

RULE_GET = """
SELECT
    r.id, r.rule_code, r.rule_name, r.rule_category,
    r.trigger_condition, r.alert_level, r.notify_roles,
    r.is_active, r.created_by, r.updated_by,
    r.created_at, r.updated_at
FROM t_admin_risk_rule r
WHERE r.id = $1 AND r.is_deleted = 0
"""

ALERT_LIST = """
SELECT
    a.id, a.rule_id, a.triggered_by,
    a.entity_type, a.entity_id,
    a.alert_level, a.alert_message,
    a.status, a.handled_by, a.handled_at, a.handle_note,
    a.created_at,
    r.rule_code, r.rule_name,
    u_real.real_name AS triggered_by_name,
    u_handle.real_name AS handled_by_name
FROM t_admin_risk_alert a
LEFT JOIN t_admin_risk_rule r ON a.rule_id = r.id AND r.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_real ON a.triggered_by = u_real.id AND u_real.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_handle ON a.handled_by = u_handle.id AND u_handle.is_deleted = 0
%(where)s
ORDER BY a.created_at DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

ALERT_COUNT = """
SELECT COUNT(*) FROM t_admin_risk_alert a
%(where)s
"""

# =====================================================
# 预警规则写入
# =====================================================
RULE_INSERT = """
INSERT INTO t_admin_risk_rule (
    rule_code, rule_name, rule_category, trigger_condition,
    alert_level, notify_roles, is_active, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
"""

RULE_SOFT_DELETE = """
UPDATE t_admin_risk_rule SET is_deleted = 1, updated_by = $2 WHERE id = $1 AND is_deleted = 0
"""

# =====================================================
# 预警记录处理
# =====================================================
ALERT_EXIST_GET = "SELECT id, status FROM t_admin_risk_alert WHERE id = $1 AND is_deleted = 0"

ALERT_DETAIL_GET = """
SELECT
    a.id, a.rule_id, a.triggered_by,
    a.entity_type, a.entity_id,
    a.alert_level, a.alert_message,
    a.status, a.handled_by, a.handled_at, a.handle_note,
    a.created_at,
    r.rule_code, r.rule_name,
    u_real.real_name AS triggered_by_name,
    u_handle.real_name AS handled_by_name
FROM t_admin_risk_alert a
LEFT JOIN t_admin_risk_rule r ON a.rule_id = r.id AND r.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_real ON a.triggered_by = u_real.id AND u_real.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_handle ON a.handled_by = u_handle.id AND u_handle.is_deleted = 0
WHERE a.id = $1 AND a.is_deleted = 0
"""

# P1-5：并发处理乐观锁——仅"待处理(0)/已忽略(2)"可处理
ALERT_HANDLE_UPDATE = """
UPDATE t_admin_risk_alert
SET status = 1, handled_by = $2, handled_at = NOW(),
    handle_note = $3, updated_at = NOW()
WHERE id = $1 AND status IN (0, 2)
"""


def build_rule_update(rule_name: str | None, trigger_condition: Any,
                      alert_level: int | None, notify_roles: Any,
                      is_active: int | None, updated_by: int) -> tuple[str, list[Any]]:
    """构造预警规则动态 UPDATE 语句与有序字段参数。

    仅拼接参数化 SET 片段（占位符编号自增），不拼接用户输入；
    updated_at 用 SQL 表达式 NOW() 生成，不作为参数传入。

    Args:
        rule_name: 规则名称，非 None 时更新。
        trigger_condition: 触发条件，非 None 时更新。
        alert_level: 预警级别，非 None 时更新。
        notify_roles: 通知角色，非 None 时更新。
        is_active: 启用标志，非 None 时更新。
        updated_by: 操作人 ID（恒更新，占位符编排在各字段之后）。

    Returns:
        (UPDATE 语句, 字段参数列表)。WHERE id = $1 对应的 rule_id 不在列表内，
        由调用方以 ``conn.execute(sql_text, rule_id, *values)`` 传入。
    """
    set_clauses: list[str] = []
    values: list[Any] = []
    idx = 2  # $1 保留给 WHERE id

    def _set(column: str, val: Any) -> None:
        """按当前占位符编号追加一个 SET 片段并登记参数。"""
        nonlocal idx
        set_clauses.append(f"{column} = ${idx}")
        values.append(val)
        idx += 1

    if rule_name is not None:
        _set("rule_name", rule_name)
    if trigger_condition is not None:
        _set("trigger_condition", trigger_condition)
    if alert_level is not None:
        _set("alert_level", alert_level)
    if notify_roles is not None:
        _set("notify_roles", notify_roles)
    if is_active is not None:
        _set("is_active", is_active)
    _set("updated_by", updated_by)
    set_clauses.append("updated_at = NOW()")

    sql_text = f"UPDATE t_admin_risk_rule SET {', '.join(set_clauses)} WHERE id = $1 AND is_deleted = 0"
    return sql_text, values
