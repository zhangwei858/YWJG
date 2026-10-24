"""核心制度相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 service 层动态拼接，参数顺序通过 args 列表维护。
"""
from __future__ import annotations

# =====================================================
# 配置列表（含执行统计）
# =====================================================
CORE_SYSTEM_LIST = """
SELECT
    c.id,
    c.system_code,
    c.system_name,
    c.category,
    COALESCE(c.check_items->>'$.frequency', '定期') AS check_frequency,
    COALESCE(c.check_items->>'$.requirement', '') AS requirement,
    c.sort_order,
    c.is_active,
    c.description,
    COALESCE(SUM(CASE WHEN e.is_deleted = 0 THEN 1 ELSE 0 END), 0) AS exec_count,
    ROUND(AVG(CASE WHEN e.is_deleted = 0 THEN (CASE WHEN e.check_result = 1 THEN 100.0 ELSE 0.0 END) END)
          , 1) AS avg_completion
FROM t_admin_core_cfg c
LEFT JOIN t_admin_core_exec e ON e.system_config_id = c.id AND e.is_deleted = 0
WHERE c.is_deleted = 0
GROUP BY c.id
ORDER BY c.sort_order, c.id
"""

# =====================================================
# 按类别统计（含平均完成率）
# =====================================================
CORE_SYSTEM_STATS_BY_CATEGORY = """
SELECT
    c.category,
    COUNT(c.id) AS system_count,
    ROUND(AVG(CASE WHEN e.is_deleted = 0 THEN (CASE WHEN e.check_result = 1 THEN 100.0 ELSE 0.0 END) END)
          , 1) AS avg_completion
FROM t_admin_core_cfg c
LEFT JOIN t_admin_core_exec e ON e.system_config_id = c.id AND e.is_deleted = 0
WHERE c.is_deleted = 0
GROUP BY c.category
ORDER BY c.category
"""

# =====================================================
# 配置详情
# =====================================================
CORE_SYSTEM_CONFIG_DETAIL = """
SELECT
    id, system_code, system_name, category, description,
    COALESCE(check_items->>'$.frequency', '定期') AS check_frequency,
    COALESCE(check_items->>'$.requirement', '') AS requirement,
    sort_order, is_active,
    created_at, updated_at
FROM t_admin_core_cfg
WHERE id = $1 AND is_deleted = 0
"""

# =====================================================
# 执行记录列表（含制度名称、科室名）
# =====================================================
CORE_SYSTEM_EXEC_LIST = """
SELECT
    e.id,
    e.system_config_id,
    c.system_name,
    c.system_code,
    e.exec_dept_id,
    d.dept_name,
    e.exec_physician_id,
    u.real_name AS executor_name,
    e.exec_date,
    e.exec_content,
    e.related_case_no,
    CASE WHEN e.check_result = 1 THEN 100.0 ELSE 0.0 END AS completion_rate,
    e.check_result,
    e.check_comment,
    e.check_date,
    e.created_at
FROM t_admin_core_exec e
JOIN t_admin_core_cfg c ON c.id = e.system_config_id AND c.is_deleted = 0
LEFT JOIN `public`.`department` d ON e.exec_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON e.exec_physician_id = u.id
WHERE e.is_deleted = 0
"""

CORE_SYSTEM_EXEC_COUNT = "SELECT COUNT(*) FROM t_admin_core_exec e WHERE e.is_deleted = 0"

CORE_SYSTEM_EXEC_FILTER_CONFIG = " AND e.system_config_id = $%d "
CORE_SYSTEM_EXEC_FILTER_DEPT = " AND e.exec_dept_id = $%d "
CORE_SYSTEM_EXEC_FILTER_START_DATE = " AND e.exec_date >= $%d "
CORE_SYSTEM_EXEC_FILTER_END_DATE = " AND e.exec_date <= $%d "
CORE_SYSTEM_EXEC_ORDER = " ORDER BY e.exec_date DESC "
CORE_SYSTEM_EXEC_LIMIT = " LIMIT $%d OFFSET $%d "

# =====================================================
# 执行记录写入
# =====================================================
CORE_SYSTEM_EXEC_INSERT = """
INSERT INTO t_admin_core_exec (
    system_config_id,
    exec_dept_id,
    exec_physician_id,
    exec_date,
    exec_content,
    related_case_no,
    check_result,
    created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
"""

# =====================================================
# 唯一性校验：同一制度同一天同一科室不重复执行记录
# 与 uk_core_exec_slot 同口径（COALESCE(is_deleted,0)=0 才算活跃行）；
# 唯一键是并发下的最终兜底，这里的预检只负责把常见情况变成可读的 422。
# =====================================================
CORE_SYSTEM_EXEC_DUPLICATE_CHECK = """
SELECT id FROM t_admin_core_exec
WHERE system_config_id = $1
  AND exec_dept_id = $2
  AND exec_date = $3
  AND COALESCE(is_deleted, 0) = 0
"""
