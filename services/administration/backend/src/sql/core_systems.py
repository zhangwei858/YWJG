"""核心制度相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 service 层动态拼接，参数顺序通过 args 列表维护。
"""
from __future__ import annotations

import json
from typing import Any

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

# =====================================================
# 执行记录创建回读
# =====================================================
CORE_SYSTEM_EXEC_CREATED_GET = "SELECT id, system_config_id, exec_date, check_result, created_at FROM t_admin_core_exec WHERE id = $1"

# =====================================================
# 配置更新（动态 SET，含 check_items JSON 合并）
# =====================================================
# 可直接按列更新的字段（service 层逐字段判断是否入参）
CONFIG_UPDATABLE_FIELDS = ("system_name", "category", "sort_order", "is_active")

# 检查频次/要求无独立列，合并进 check_items JSON；
# 会话开启 PIPES_AS_CONCAT，|| 是字符串拼接而非 PG 的 jsonb 合并，改用 JSON_MERGE_PATCH
CONFIG_UPDATE_JSON_MERGE_SET = (
    "check_items = JSON_MERGE_PATCH("
    "CASE WHEN JSON_TYPE(check_items) = 'OBJECT' THEN check_items "
    "ELSE CAST('{}' AS JSON) END, ${idx})"
)

CONFIG_UPDATE_GET = """
SELECT id, system_code, system_name, category, sort_order, is_active,
       created_at, updated_at FROM t_admin_core_cfg WHERE id = $1 AND is_deleted = 0
"""


def build_config_update(config_id: int, updates: dict,
                        user_id: int) -> tuple[str, list[Any]] | None:
    """构造核心制度配置动态 UPDATE 语句与有序参数。

    仅拼接参数化 SET 片段（占位符编号自增），不拼接用户输入；
    updated_at 用 SQL 表达式 NOW() 生成，不作为参数传入。

    Args:
        config_id: 配置 ID（对应 WHERE id = $1）。
        updates: 请求字段字典；可更新列取 CONFIG_UPDATABLE_FIELDS，
            check_frequency/requirement 合并写入 check_items JSON。
        user_id: 操作人 ID（恒更新，占位符编排在各字段之后）。

    Returns:
        (UPDATE 语句, 有序参数列表)；无任何有效更新字段时返回 None，
        由调用方决定业务提示。
    """
    set_clauses: list[str] = []
    args: list[Any] = [config_id]
    idx = 2

    for key in CONFIG_UPDATABLE_FIELDS:
        if key in updates and updates[key] is not None:
            set_clauses.append(f"{key} = ${idx}")
            args.append(updates[key])
            idx += 1

    json_merge = {k: updates[k] for k in ("check_frequency", "requirement")
                  if updates.get(k) is not None}
    if json_merge:
        set_clauses.append(CONFIG_UPDATE_JSON_MERGE_SET.replace("${idx}", "$" + str(idx)))
        args.append(json.dumps(json_merge, ensure_ascii=False))
        idx += 1

    if not set_clauses:
        return None

    set_clauses.append(f"updated_by = ${idx}")
    set_clauses.append("updated_at = NOW()")
    args.append(user_id)

    set_clause_str = ", ".join(set_clauses)
    sql_text = f"UPDATE t_admin_core_cfg SET {set_clause_str} WHERE id = $1 AND is_deleted = 0"
    return sql_text, args
