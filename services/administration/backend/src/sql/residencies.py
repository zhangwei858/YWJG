"""住院总医师申请原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
审批 UPDATE 含 `AND status = 0` 乐观锁与 org 归属守卫（2026-10-29 修复成果），
搬移时逐字保留条件与 $n 编号顺序。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询
# =====================================================
RESIDENCY_COUNT = """
SELECT COUNT(*) FROM t_admin_residency r
LEFT JOIN t_admin_physician p ON r.physician_id = p.id AND p.is_deleted = 0
%(where)s
"""

RESIDENCY_LIST = """
SELECT r.id, r.physician_id, r.dept_id, r.start_date, r.end_date, r.status,
       r.approve_comment, r.approved_by, r.approved_at, r.created_at,
       p.name AS physician_name, p.physician_code, d.dept_name,
       u.real_name AS approver_name
FROM t_admin_residency r
LEFT JOIN t_admin_physician p ON r.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON r.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON r.approved_by = u.id
%(where)s
ORDER BY r.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

RESIDENCY_EXIST_GET = "SELECT id, org_id, status FROM t_admin_residency WHERE id = $1 AND is_deleted = 0"

RESIDENCY_ORG_STATUS_GET = "SELECT org_id, status FROM t_admin_residency WHERE id = $1"

# =====================================================
# 写入（P1-1A：写路径落 org_id）
# =====================================================
RESIDENCY_INSERT = """
INSERT INTO t_admin_residency (physician_id, dept_id, start_date, end_date,
    status, created_by, org_id)
VALUES ($1, $2, $3, $4, 0, $5, $6)
"""

# P1-5：并发审批乐观锁——仅"待审批(0)"可审批；P1-1D：org 归属守卫
RESIDENCY_APPROVE_UPDATE = """
UPDATE t_admin_residency SET status = $2, approve_comment = $3, approved_by = $4,
    approved_at = NOW(), updated_by = $5, updated_at = NOW()
WHERE id = $1 AND status = 0 AND (org_id = $6 OR org_id IS NULL)
"""


def build_list_filter(org_id: int | None = None, status: int | None = None,
                      physician_id: int | None = None) -> tuple[str, list[Any]]:
    """构造住院总申请列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        status: 申请状态，非 None 时过滤。
        physician_id: 医师 ID，真值时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE r.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (r.org_id = ${idx} OR r.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if status is not None:
        where += f" AND r.status = ${idx}"
        args.append(status)
        idx += 1
    if physician_id:
        where += f" AND r.physician_id = ${idx}"
        args.append(physician_id)
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染住院总申请计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return RESIDENCY_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染住院总申请分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return RESIDENCY_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
