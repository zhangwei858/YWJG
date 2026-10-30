"""医德医风原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
删除 UPDATE 含 org 归属守卫（2026-10-29 修复成果），逐字保留。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询
# =====================================================
VIRTUE_COUNT = """
SELECT COUNT(*) FROM t_admin_virtue v
LEFT JOIN t_admin_physician p ON v.physician_id = p.id AND p.is_deleted = 0
%(where)s
"""

VIRTUE_LIST = """
SELECT v.id, v.physician_id, v.dept_id, v.event_type, v.event_date,
       v.description, v.file_path, v.reported_by, v.created_at,
       p.name AS physician_name, p.physician_code,
       d.dept_name
FROM t_admin_virtue v
LEFT JOIN t_admin_physician p ON v.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON v.dept_id = d.id AND d.is_deleted = 0
%(where)s
ORDER BY v.event_date DESC, v.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

VIRTUE_DETAIL = """
SELECT v.id, v.physician_id, v.dept_id, v.event_type, v.event_date,
       v.description, v.file_path, v.reported_by, v.created_at,
       p.name AS physician_name, p.physician_code, d.dept_name
FROM t_admin_virtue v
LEFT JOIN t_admin_physician p ON v.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON v.dept_id = d.id AND d.is_deleted = 0
WHERE v.id = $1 AND v.is_deleted = 0
"""

VIRTUE_EXIST_GET = "SELECT id, org_id FROM t_admin_virtue WHERE id = $1 AND is_deleted = 0"

VIRTUE_ORG_GET = "SELECT org_id FROM t_admin_virtue WHERE id = $1"

# =====================================================
# 写入（P1-1A：写路径落 org_id）
# =====================================================
VIRTUE_INSERT = """
INSERT INTO t_admin_virtue (
    physician_id, dept_id, event_type, event_date, description, file_path,
    reported_by, org_id
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
"""

# P1-1D：org 归属守卫（0 行由 service 区分 404/403）
VIRTUE_SOFT_DELETE = """
UPDATE t_admin_virtue SET is_deleted = 1
WHERE id = $1 AND is_deleted = 0 AND (org_id = $2 OR org_id IS NULL)
"""


def build_list_filter(org_id: int | None = None, physician_id: int | None = None,
                      dept_id: int | None = None, event_type: str | None = None,
                      start_date: Any = None,
                      end_date: Any = None) -> tuple[str, list[Any]]:
    """构造医德医风列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        physician_id: 医师 ID，真值时过滤。
        dept_id: 科室 ID，真值时过滤。
        event_type: 事件类型，真值时过滤。
        start_date: 事件日期下界，真值时过滤。
        end_date: 事件日期上界，真值时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE v.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (v.org_id = ${idx} OR v.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if physician_id:
        where += f" AND v.physician_id = ${idx}"
        args.append(physician_id)
        idx += 1
    if dept_id:
        where += f" AND v.dept_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if event_type:
        where += f" AND v.event_type = ${idx}"
        args.append(event_type)
        idx += 1
    if start_date:
        where += f" AND v.event_date >= ${idx}"
        args.append(start_date)
        idx += 1
    if end_date:
        where += f" AND v.event_date <= ${idx}"
        args.append(end_date)
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染医德医风计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return VIRTUE_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染医德医风分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return VIRTUE_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
