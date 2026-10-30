"""规则引擎原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

表：t_admin_rule_def（规则以 JSON 存储，热更新——每次从 DB 加载）。
"""
from __future__ import annotations

# 加载活跃规则（按优先级降序）
RULE_DEF_ACTIVE_LIST = """
SELECT rule_id, rule_name, rule_config, priority
FROM t_admin_rule_def
WHERE rule_group = $1 AND status = 1 AND is_deleted = 0
  AND (effective_date IS NULL OR effective_date <= CURRENT_DATE)
  AND (expiry_date IS NULL OR expiry_date >= CURRENT_DATE)
ORDER BY priority DESC
"""
