"""会诊管理原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
审批 UPDATE 含 `AND status = 0` 乐观锁（P1-5），搬移时逐字保留。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 工具查询
# =====================================================
CONSULT_NO_GENERATE = "SELECT `public`.`fn_generate_consult_no`()"

CONSULT_EXIST_GET = "SELECT id, status FROM t_admin_consult WHERE id = $1 AND is_deleted = 0"

# =====================================================
# 查询：详情 / 列表 / 我的申请
# =====================================================
CONSULT_DETAIL = """
SELECT c.*, p.name AS target_physician_name, d.dept_name AS apply_dept_name,
       d2.dept_name AS target_dept_name, u.real_name AS applicant_name
FROM t_admin_consult c
LEFT JOIN t_admin_physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON c.apply_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`department` d2 ON c.target_dept_id = d2.id AND d2.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.applicant_id = u.id
WHERE c.id = $1 AND c.is_deleted = 0
"""

CONSULT_COUNT = "SELECT COUNT(*) FROM t_admin_consult c %(where)s"

CONSULT_LIST = """
SELECT c.id, c.consult_no, c.type, c.apply_dept_id, c.applicant_id,
       c.target_dept_id, c.target_physician_id, c.consult_reason, c.consult_type,
       c.required_time, c.status, c.consult_opinion, c.consulted_at, c.sms_notified,
       c.created_at, p.name AS target_physician_name,
       d.dept_name AS apply_dept_name, d2.dept_name AS target_dept_name,
       u.real_name AS applicant_name
FROM t_admin_consult c
LEFT JOIN t_admin_physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON c.apply_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`department` d2 ON c.target_dept_id = d2.id AND d2.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.applicant_id = u.id
%(where)s
ORDER BY c.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

MY_APPLICATIONS_LIST = """
SELECT c.id, c.consult_no, c.type, c.status, c.consult_reason, c.created_at,
       d.dept_name AS target_dept_name
FROM t_admin_consult c
LEFT JOIN `public`.`department` d ON c.target_dept_id = d.id
WHERE c.applicant_id = $1 AND c.is_deleted = 0
ORDER BY c.created_at DESC
"""

# =====================================================
# 写入
# =====================================================
CONSULT_INSERT = """
INSERT INTO t_admin_consult (
    consult_no, type, apply_dept_id, applicant_id, target_dept_id,
    target_physician_id, consult_reason, consult_type, required_time,
    status, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 0, $10, $11)
"""

# P1-5：并发审批乐观锁——仅"待审批(0)"可审批
CONSULT_APPROVE_UPDATE = """
UPDATE t_admin_consult SET status = $2, approve_comment = $3,
    sms_notified = CASE WHEN $2 = 1 THEN 1 ELSE sms_notified END,
    updated_by = $4, updated_at = NOW()
WHERE id = $1 AND status = 0
"""

# 完成会诊：已同意(1) → 已完成(3)（P1-5 同口径：AND status = 前置状态 + org 归属守卫，
# 0 行由 service 重查行区分 404/403/409）
CONSULT_COMPLETE_UPDATE = """
UPDATE t_admin_consult SET status = 3, consult_opinion = $2, consulted_at = NOW(),
    updated_by = $3, updated_at = NOW()
WHERE id = $1 AND status = 1 AND (org_id = $4 OR org_id IS NULL)
"""


def build_list_filter(org_id: int | None = None, status: int | None = None,
                      consult_type: str | None = None,
                      apply_dept_id: int | None = None) -> tuple[str, list[Any]]:
    """构造会诊列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        status: 会诊状态，非 None 时过滤。
        consult_type: 会诊类型（type 列），真值时过滤。
        apply_dept_id: 申请科室 ID，真值时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE c.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (c.org_id = ${idx} OR c.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if status is not None:
        where += f" AND c.status = ${idx}"
        args.append(status)
        idx += 1
    if consult_type:
        where += f" AND c.type = ${idx}"
        args.append(consult_type)
        idx += 1
    if apply_dept_id:
        where += f" AND c.apply_dept_id = ${idx}"
        args.append(apply_dept_id)
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染会诊计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return CONSULT_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染会诊分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return CONSULT_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
