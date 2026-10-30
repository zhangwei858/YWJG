"""合理用药原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：统计/列表查询的 WHERE 条件由 builder 函数动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
排序字段经白名单校验后由 builder 渲染，禁止外部输入直拼。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 统计（按类别）
# =====================================================
DRUG_USAGE_STATS = """
SELECT
    drug_category,
    ROUND(AVG(usage_rate), 1) as avg_usage,
    ROUND(AVG(ddd_value), 1) as avg_ddd,
    SUM(audit_count) as total_audit,
    SUM(unreasonable_count) as total_unreasonable,
    ROUND(SUM(unreasonable_count)*100.0/NULLIF(SUM(audit_count), 0), 1) as unreasonable_rate
FROM t_admin_drug_usage
%(where)s
GROUP BY drug_category
ORDER BY total_audit DESC
"""

# 允许的排序列白名单
STATS_VALID_SORT_FIELDS = frozenset({"record_month", "usage_rate", "ddd_value", "unreasonable_count"})

DRUG_USAGE_COUNT = "SELECT COUNT(*) as c FROM t_admin_drug_usage du %(where)s"

DRUG_USAGE_LIST = """
SELECT
    du.id,
    du.drug_category,
    du.usage_rate,
    du.ddd_value,
    du.audit_count,
    du.unreasonable_count,
    du.record_month,
    du.status,
    d.dept_name
FROM t_admin_drug_usage du
JOIN `public`.`department` d ON d.id = du.department_id AND d.is_deleted = 0
%(where)s
ORDER BY du.`%(sort_field)s` %(sort_dir)s
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""


def build_stats_filter(org_id: int | None = None, dept_id: int | None = None,
                       drug_category: str | None = None) -> tuple[str, list[Any]]:
    """构造用药统计 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        dept_id: 科室 ID，非 None 时过滤。
        drug_category: 药品类别，非 None 时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (org_id = ${idx} OR org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if dept_id is not None:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if drug_category is not None:
        where += f" AND drug_category = ${idx}"
        args.append(drug_category)
        idx += 1
    return where, args


def build_list_filter(org_id: int | None = None, dept_id: int | None = None,
                      drug_category: str | None = None,
                      month: str | None = None) -> tuple[str, list[Any]]:
    """构造用药记录列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        dept_id: 科室 ID，非 None 时过滤。
        drug_category: 药品类别，非 None 时过滤。
        month: 记录月份，真值时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE du.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (du.org_id = ${idx} OR du.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if dept_id is not None:
        where += f" AND du.department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if drug_category is not None:
        where += f" AND du.drug_category = ${idx}"
        args.append(drug_category)
        idx += 1
    if month:
        where += f" AND du.record_month = ${idx}"
        args.append(month)
        idx += 1
    return where, args


def stats_sql(where: str) -> str:
    """渲染用药按类别统计 SQL。

    Args:
        where: build_stats_filter 返回的 WHERE 子句。

    Returns:
        完整统计参数化 SQL。
    """
    return DRUG_USAGE_STATS % {"where": where}


def list_sql(where: str, sort_field: str, sort_order: str,
             limit_idx: int, offset_idx: int) -> str:
    """渲染用药记录分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        sort_field: 排序字段，不在白名单时回退 record_month。
        sort_order: 排序方向，非 ASC 一律按 DESC 处理。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    if sort_field not in STATS_VALID_SORT_FIELDS:
        sort_field = "record_month"
    sort_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"
    return DRUG_USAGE_LIST % {
        "where": where,
        "sort_field": sort_field,
        "sort_dir": sort_dir,
        "limit_idx": limit_idx,
        "offset_idx": offset_idx,
    }


def count_sql(where: str) -> str:
    """渲染用药记录计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return DRUG_USAGE_COUNT % {"where": where}
