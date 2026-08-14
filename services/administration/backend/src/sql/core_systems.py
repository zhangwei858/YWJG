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
    COALESCE(c.check_frequency, '定期') AS check_frequency,
    COALESCE(c.requirement, '') AS requirement,
    c.sort_order,
    c.is_active,
    c.description,
    COUNT(e.id) FILTER (WHERE e.is_deleted = 0) AS exec_count,
    ROUND(AVG(e.completion_rate) FILTER (WHERE e.is_deleted = 0), 1) AS avg_completion
FROM core_system_config c
LEFT JOIN core_system_execution e ON e.system_config_id = c.id AND e.is_deleted = 0
WHERE c.is_deleted = 0
  AND (c.org_id = $1 OR c.org_id IS NULL)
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
    ROUND(AVG(e.completion_rate) FILTER (WHERE e.is_deleted = 0 AND e.completion_rate IS NOT NULL), 1) AS avg_completion
FROM core_system_config c
LEFT JOIN core_system_execution e ON e.system_config_id = c.id AND e.is_deleted = 0
WHERE c.is_deleted = 0
  AND (c.org_id = $1 OR c.org_id IS NULL)
GROUP BY c.category
ORDER BY c.category
"""

# =====================================================
# 配置详情
# =====================================================
CORE_SYSTEM_CONFIG_DETAIL = """
SELECT
    id, system_code, system_name, category, description,
    check_frequency, requirement, sort_order, is_active,
    created_at, updated_at
FROM core_system_config
WHERE id = $1 AND is_deleted = 0
"""

# =====================================================
# 配置更新
# =====================================================
CORE_SYSTEM_CONFIG_UPDATE = """
UPDATE core_system_config
SET system_name      = COALESCE($2, system_name),
    category         = COALESCE($3, category),
    check_frequency  = COALESCE($4, check_frequency),
    requirement      = COALESCE($5, requirement),
    sort_order       = COALESCE($6, sort_order),
    is_active        = COALESCE($7, is_active),
    updated_by       = $8,
    updated_at       = NOW()
WHERE id = $1 AND is_deleted = 0
RETURNING id, system_code, system_name, category, description,
          sort_order, is_active, created_at, updated_at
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
    e.completion_rate,
    e.check_result,
    e.check_comment,
    e.check_date,
    e.created_at
FROM core_system_execution e
JOIN core_system_config c ON c.id = e.system_config_id AND c.is_deleted = 0
LEFT JOIN department d ON e.exec_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN sys_user u ON e.exec_physician_id = u.id
WHERE e.is_deleted = 0
"""

CORE_SYSTEM_EXEC_COUNT = "SELECT COUNT(*) FROM core_system_execution e WHERE e.is_deleted = 0"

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
INSERT INTO core_system_execution (
    system_config_id,
    exec_dept_id,
    exec_physician_id,
    exec_date,
    exec_content,
    related_case_no,
    completion_rate,
    check_result,
    created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, 1, $8)
RETURNING id, system_config_id, exec_date, completion_rate, created_at
"""

# =====================================================
# 唯一性校验：同一制度同一天同一科室不重复执行记录
# =====================================================
CORE_SYSTEM_EXEC_DUPLICATE_CHECK = """
SELECT id FROM core_system_execution
WHERE system_config_id = $1
  AND exec_dept_id = $2
  AND exec_date = $3
  AND is_deleted = 0
"""
