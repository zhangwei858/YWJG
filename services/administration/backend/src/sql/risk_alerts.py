"""风险预警相关原生 SQL 语句。"""
from __future__ import annotations

RULE_LIST = """
SELECT
    r.id, r.rule_code, r.rule_name, r.rule_category,
    r.trigger_condition, r.alert_level, r.notify_roles,
    r.is_active, r.created_by, r.updated_by,
    r.created_at, r.updated_at
FROM risk_alert_rule r
WHERE r.is_deleted = 0
%(where)s
ORDER BY r.id DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

RULE_COUNT = """
SELECT COUNT(*) FROM risk_alert_rule r
WHERE r.is_deleted = 0
%(where)s
"""

RULE_GET = """
SELECT
    r.id, r.rule_code, r.rule_name, r.rule_category,
    r.trigger_condition, r.alert_level, r.notify_roles,
    r.is_active, r.created_by, r.updated_by,
    r.created_at, r.updated_at
FROM risk_alert_rule r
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
FROM risk_alert_record a
LEFT JOIN risk_alert_rule r ON a.rule_id = r.id AND r.is_deleted = 0
LEFT JOIN sys_user u_real ON a.triggered_by = u_real.id AND u_real.is_deleted = 0
LEFT JOIN sys_user u_handle ON a.handled_by = u_handle.id AND u_handle.is_deleted = 0
WHERE a.is_deleted = 0
%(where)s
ORDER BY a.created_at DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

ALERT_COUNT = """
SELECT COUNT(*) FROM risk_alert_record a
WHERE a.is_deleted = 0
%(where)s
"""
