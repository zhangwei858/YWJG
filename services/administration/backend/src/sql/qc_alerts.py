"""质控预警原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
处理 UPDATE 含 org 归属守卫（2026-10-29 修复成果），逐字保留。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询
# =====================================================
QC_ALERT_COUNT = "SELECT COUNT(*) as c FROM t_admin_qc_alert qa %(where)s"

# 列表（按级别优先级排序：红色>橙色>黄色，再按创建时间倒序）
QC_ALERT_LIST = """
SELECT
    qa.id, qa.level, qa.title, qa.message, qa.status,
    qa.handler, qa.handled_at, qa.created_at,
    d.dept_name
FROM t_admin_qc_alert qa
LEFT JOIN `public`.`department` d ON d.id = qa.department_id AND d.is_deleted = 0
%(where)s
ORDER BY
    CASE qa.level WHEN '红色' THEN 1 WHEN '橙色' THEN 2 WHEN '黄色' THEN 3 END,
    qa.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

# =====================================================
# 写入
# =====================================================
# P1-1D：org 归属守卫；P1-5 同口径：状态机前置守卫——目标"处理中"要求当前
# "未处理"，目标"已关闭"要求当前"处理中"（流程：未处理→处理中→已关闭），
# 0 行由 service 重查行区分 404/403/409
QC_ALERT_HANDLE_UPDATE = """
UPDATE t_admin_qc_alert
SET handler = $1, status = $2, handled_at = NOW()
WHERE id = $3 AND is_deleted = 0 AND (org_id = $4 OR org_id IS NULL)
  AND status = CASE WHEN $2 = '处理中' THEN '未处理' ELSE '处理中' END
"""


def build_list_filter(org_id: int | None = None, level: str | None = None,
                      status: str | None = None,
                      dept_id: int | None = None) -> tuple[str, list[Any]]:
    """构造质控预警列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        level: 预警级别，真值时过滤。
        status: 处理状态，真值时过滤。
        dept_id: 科室 ID，真值时过滤（本科室或全院通发 department_id IS NULL）。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE qa.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (qa.org_id = ${idx} OR qa.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if level:
        where += f" AND qa.level = ${idx}"
        args.append(level)
        idx += 1
    if status:
        where += f" AND qa.status = ${idx}"
        args.append(status)
        idx += 1
    if dept_id:
        where += f" AND (qa.department_id = ${idx} OR qa.department_id IS NULL)"
        args.append(dept_id)
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染质控预警计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return QC_ALERT_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染质控预警分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return QC_ALERT_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
