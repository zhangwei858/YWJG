"""三级查房原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：统计/列表查询的 WHERE 条件由 builder 函数动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
排序字段经白名单校验后由 builder 渲染，禁止外部输入直拼。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 统计（按级别）
# =====================================================
WARD_ROUND_STATS = """
SELECT
    round_level,
    COUNT(*) as count,
    ROUND(AVG(record_quality), 1) as avg_quality,
    SUM(CASE WHEN issues IS NOT NULL AND issues != '' THEN 1 ELSE 0 END) as issue_count
FROM t_admin_ward_round
%(where)s
GROUP BY round_level
ORDER BY
    CASE round_level
        WHEN '一级查房(住院医师)' THEN 1
        WHEN '二级查房(主治医师)' THEN 2
        WHEN '三级查房(主任/副主任医师)' THEN 3
    END
"""

WARD_ROUND_COUNT = "SELECT COUNT(*) as c FROM t_admin_ward_round wr %(where)s"

# 允许的排序列白名单
STATS_VALID_SORT_FIELDS = frozenset({"round_date", "record_quality", "patient_count"})

WARD_ROUND_LIST = """
SELECT
    wr.id,
    wr.doctor_name,
    wr.round_level,
    wr.patient_count,
    wr.round_date,
    wr.record_quality,
    wr.issues,
    wr.status,
    d.dept_name
FROM t_admin_ward_round wr
JOIN `public`.`department` d ON d.id = wr.department_id AND d.is_deleted = 0
%(where)s
ORDER BY wr.`%(sort_field)s` %(sort_dir)s
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""


def build_stats_filter(org_id: int | None = None,
                       dept_id: int | None = None) -> tuple[str, list[Any]]:
    """构造查房统计 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        dept_id: 科室 ID，非 None 时过滤。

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
    return where, args


def build_list_filter(org_id: int | None = None, dept_id: int | None = None,
                      round_level: str | None = None,
                      keyword: str | None = None) -> tuple[str, list[Any]]:
    """构造查房记录列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        dept_id: 科室 ID，非 None 时过滤。
        round_level: 查房级别，非 None 时过滤。
        keyword: 关键词，真值时对医师姓名/存在问题做 LIKE 过滤（两个占位符共用同一参数）。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE wr.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (wr.org_id = ${idx} OR wr.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if dept_id is not None:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if round_level is not None:
        where += f" AND round_level = ${idx}"
        args.append(round_level)
        idx += 1
    if keyword:
        where += f" AND (doctor_name LIKE ${idx} OR issues LIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1
    return where, args


def stats_sql(where: str) -> str:
    """渲染查房按级别统计 SQL。

    Args:
        where: build_stats_filter 返回的 WHERE 子句。

    Returns:
        完整统计参数化 SQL。
    """
    return WARD_ROUND_STATS % {"where": where}


def list_sql(where: str, sort_field: str, sort_order: str,
             limit_idx: int, offset_idx: int) -> str:
    """渲染查房记录分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        sort_field: 排序字段，不在白名单时回退 round_date。
        sort_order: 排序方向，非 ASC 一律按 DESC 处理。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    if sort_field not in STATS_VALID_SORT_FIELDS:
        sort_field = "round_date"
    sort_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"
    return WARD_ROUND_LIST % {
        "where": where,
        "sort_field": sort_field,
        "sort_dir": sort_dir,
        "limit_idx": limit_idx,
        "offset_idx": offset_idx,
    }


def count_sql(where: str) -> str:
    """渲染查房记录计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return WARD_ROUND_COUNT % {"where": where}
