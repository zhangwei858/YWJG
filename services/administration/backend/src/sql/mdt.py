"""MDT 会诊相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询
# =====================================================
MDT_LIST_SELECT = """
SELECT c.id, c.mdt_no, c.title, c.disease_diag,
       c.apply_dept_id, d.dept_name AS apply_dept_name,
       c.applicant_id, u.real_name AS applicant_name,
       c.scheduled_time, c.location, c.status,
       c.created_at
FROM t_admin_mdt c
LEFT JOIN `public`.`department` d ON c.apply_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.applicant_id = u.id
WHERE c.is_deleted = 0
"""

MDT_GET = """
SELECT c.id, c.mdt_no, c.title, c.disease_diag,
       c.apply_dept_id, d.dept_name AS apply_dept_name,
       c.applicant_id, u.real_name AS applicant_name,
       c.scheduled_time, c.actual_time, c.location,
       c.status, c.conclusion, c.follow_up_plan,
       c.created_by, c.updated_by,
       c.created_at, c.updated_at, c.org_id
FROM t_admin_mdt c
LEFT JOIN `public`.`department` d ON c.apply_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.applicant_id = u.id
WHERE c.id = $1 AND c.is_deleted = 0
"""

MDT_MEMBERS = """
SELECT m.id, m.mdt_consultation_id, m.physician_id,
       p.name AS physician_name, p.practitioner_no,
       m.dept_id, md.dept_name AS dept_name,
       m.role, m.opinions, m.confirmed_at, m.created_at
FROM t_admin_mdt_member m
LEFT JOIN t_admin_physician p ON m.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` md ON m.dept_id = md.id AND md.is_deleted = 0
WHERE m.mdt_consultation_id = $1 AND m.is_deleted = 0
ORDER BY m.created_at
"""

MDT_ORDER = " ORDER BY c.created_at DESC "
MDT_LIMIT = " LIMIT $%d OFFSET $%d "

# =====================================================
# 写入
# =====================================================
MDT_INSERT = """
INSERT INTO t_admin_mdt (
    mdt_no, title, disease_diag, apply_dept_id, applicant_id,
    consult_purpose, scheduled_time, location, status, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 0, $9, $10)
"""

# 完成会诊（P1-5 乐观锁：仅"已确认(3)"可完成；P1-1D：org 归属守卫）
MDT_UPDATE = """
UPDATE t_admin_mdt
SET status = $2, conclusion = $3, follow_up_plan = $4,
    updated_by = $5, updated_at = NOW()
WHERE id = $1 AND status = 3 AND (org_id = $6 OR org_id IS NULL)
"""

MDT_MEMBER_INSERT = """
INSERT INTO t_admin_mdt_member (
    mdt_consultation_id, physician_id, dept_id, role, opinions
) VALUES ($1, $2, $3, $4, $5)
"""

MDT_GENERATE_NO = "SELECT `public`.`fn_generate_mdt_no`()"

# =====================================================
# 单行读取（归属校验 / 乐观锁重查 / 成员前置校验）
# =====================================================
MDT_GET_STATUS = "SELECT id, org_id, status FROM t_admin_mdt WHERE id = $1 AND is_deleted = 0"

# 乐观锁 0 行重查（P1-5：区分 404/403/409）
MDT_GET_ORG_STATUS = "SELECT org_id, status FROM t_admin_mdt WHERE id = $1"

MDT_PHYSICIAN_GET = "SELECT id, name FROM t_admin_physician WHERE id = $1 AND is_deleted = 0"

MDT_MEMBER_EXISTS_CHECK = "SELECT id FROM t_admin_mdt_member WHERE mdt_consultation_id = $1 AND physician_id = $2 AND is_deleted = 0"

MDT_PHYSICIAN_DEPT = "SELECT dept_id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0"

# 审批（P1-5 乐观锁：仅待申请(0)/待审批(1)可审批；P1-1D：org 归属守卫）
MDT_APPROVE_UPDATE = """
            UPDATE t_admin_mdt
            SET status = $2, updated_by = $3, updated_at = NOW()
            WHERE id = $1 AND status IN (0, 1) AND (org_id = $4 OR org_id IS NULL)
            """


# =====================================================
# Builder：列表过滤渲染
# =====================================================
def build_list_filter(org_id: int | None = None, status: int | None = None,
                      apply_dept_id: int | None = None,
                      keyword: str | None = None) -> tuple[str, list[Any]]:
    """构造 MDT 列表 WHERE 追加条件与有序参数（MDT_LIST_SELECT 已含基础 WHERE）。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        status: 状态，非 None 时过滤。
        apply_dept_id: 申请科室 ID，非 None 时过滤。
        keyword: 关键词，真值时对标题/病种诊断做 LIKE 过滤（两个占位符共用同一参数）。

    Returns:
        (where 追加子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = ""
    args: list[Any] = []
    idx = 1

    # 机构隔离（口径对齐 V4 已修复模块：org_id = $n OR org_id IS NULL）
    if org_id is not None:
        where += f" AND (c.org_id = ${idx} OR c.org_id IS NULL)"; args.append(org_id); idx += 1
    if status is not None:
        where += f" AND c.status = ${idx}"; args.append(status); idx += 1
    if apply_dept_id is not None:
        where += f" AND c.apply_dept_id = ${idx}"; args.append(apply_dept_id); idx += 1
    if keyword:
        where += f" AND (c.title LIKE ${idx} OR c.disease_diag LIKE ${idx})"
        args.append(f"%{keyword}%"); idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染 MDT 计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 追加子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return f"SELECT COUNT(*) FROM t_admin_mdt c WHERE c.is_deleted = 0{where}"


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染 MDT 分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 追加子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return f"{MDT_LIST_SELECT} {where} {MDT_ORDER} " + (MDT_LIMIT % (limit_idx, offset_idx))
