"""督导检查原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：计划/记录列表的 WHERE 条件由 builder 函数动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
执行/复核等状态机 UPDATE 含 `AND status = 前置状态` 乐观锁条件，逐字保留。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 督导计划
# =====================================================
SUPERV_REPORTER_ORG_GET = "SELECT org_id FROM `public`.`sys_user` WHERE id = $1"

SUPERV_PLAN_LIST = """
SELECT id, plan_name, check_type, frequency, start_date, end_date,
       target_dept_ids, inspector_ids, status, created_at
FROM t_admin_superv_plan
%(where)s
ORDER BY created_at DESC
"""

SUPERV_PLAN_INSERT = """
INSERT INTO t_admin_superv_plan (
    plan_name, check_type, frequency, start_date, end_date,
    target_dept_ids, inspector_ids, status, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, 1, $8, $9)
"""

# 启用/停用互为前置状态（P1-5 同口径推广）：目标 1(启用) 要求当前 0(停用)，
# 目标 0(停用) 要求当前 1(启用)；org 归属守卫，0 行由 service 重查行区分 404/403/409
SUPERV_PLAN_TOGGLE_UPDATE = """
UPDATE t_admin_superv_plan
SET status = $2
WHERE id = $1 AND is_deleted = 0
  AND status = CASE WHEN $2 = 1 THEN 0 ELSE 1 END
  AND (org_id = $3 OR org_id IS NULL)
"""


def build_plan_filter(org_id: int | None = None) -> tuple[str, list[Any]]:
    """构造督导计划列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。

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
    return where, args


# =====================================================
# 督导记录：列表
# =====================================================
SUPERV_REC_COUNT = "SELECT COUNT(*) FROM t_admin_superv_rec r %(where)s"

SUPERV_REC_LIST = """
SELECT r.id, r.plan_id, r.physician_id, r.dept_id, r.check_type, r.check_date,
       r.status, r.result, r.issue_desc, r.rectification_deadline,
       r.rectification_result, r.rectified_at, r.inspector_id, r.created_at,
       p.name AS physician_name, p.physician_code,
       d.dept_name, sp.plan_name
FROM t_admin_superv_rec r
LEFT JOIN t_admin_physician p ON r.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON r.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_superv_plan sp ON r.plan_id = sp.id
%(where)s
ORDER BY r.check_date DESC, r.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""


def build_record_filter(org_id: int | None = None, plan_id: int | None = None,
                        dept_id: int | None = None, check_type: str | None = None,
                        status: int | None = None, start_date: Any = None,
                        end_date: Any = None) -> tuple[str, list[Any]]:
    """构造督导记录列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        plan_id: 督导计划 ID，真值时过滤。
        dept_id: 科室 ID，真值时过滤。
        check_type: 督导类型，真值时过滤。
        status: 记录状态，非 None 时过滤。
        start_date: 检查日期下界，真值时过滤。
        end_date: 检查日期上界，真值时过滤。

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
    if plan_id:
        where += f" AND r.plan_id = ${idx}"
        args.append(plan_id)
        idx += 1
    if dept_id:
        where += f" AND r.dept_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if check_type:
        where += f" AND r.check_type = ${idx}"
        args.append(check_type)
        idx += 1
    if status is not None:
        where += f" AND r.status = ${idx}"
        args.append(status)
        idx += 1
    if start_date:
        where += f" AND r.check_date >= ${idx}"
        args.append(start_date)
        idx += 1
    if end_date:
        where += f" AND r.check_date <= ${idx}"
        args.append(end_date)
        idx += 1
    return where, args


def record_count_sql(where: str) -> str:
    """渲染督导记录计数 SQL。

    Args:
        where: build_record_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return SUPERV_REC_COUNT % {"where": where}


def record_list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染督导记录分页列表 SQL。

    Args:
        where: build_record_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return SUPERV_REC_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}


# =====================================================
# 督导记录：状态机
# =====================================================
SUPERV_REC_STATUS_GET = "SELECT id, status FROM t_admin_superv_rec WHERE id = $1 AND is_deleted = 0"

# P1-5：并发乐观锁——仅"待执行(0)/执行中(1)"可执行
SUPERV_REC_EXECUTE_UPDATE = """
UPDATE t_admin_superv_rec
SET status = $2, result = $3, issue_desc = $4,
    rectification_deadline = $5, inspector_id = $6,
    updated_by = $7, updated_at = NOW()
WHERE id = $1 AND status IN (0, 1)
"""

# 提交整改：待整改(2) → 已整改(3)（P1-5 同口径：AND status = 前置状态 + org 归属守卫）
SUPERV_REC_RECTIFY_UPDATE = """
UPDATE t_admin_superv_rec
SET status = 3, rectification_result = $2, rectification_file = $3,
    rectified_at = NOW(), updated_by = $4, updated_at = NOW()
WHERE id = $1 AND status = 2 AND (org_id = $5 OR org_id IS NULL)
"""

# P1-5：并发乐观锁——仅"已整改(3)"可复核
SUPERV_REC_VERIFY_UPDATE = """
UPDATE t_admin_superv_rec
SET status = $2, updated_by = $3, updated_at = NOW()
WHERE id = $1 AND status = 3
"""

# =====================================================
# 我的任务 / 待整改
# =====================================================
MY_TASKS_LIST = """
SELECT r.id, r.plan_id, r.physician_id, r.dept_id, r.check_type, r.check_date,
       r.status, p.name AS physician_name, d.dept_name, sp.plan_name
FROM t_admin_superv_rec r
LEFT JOIN t_admin_physician p ON r.physician_id = p.id
LEFT JOIN `public`.`department` d ON r.dept_id = d.id
LEFT JOIN t_admin_superv_plan sp ON r.plan_id = sp.id
WHERE r.inspector_id = $1 AND r.status IN (0, 1) AND r.is_deleted = 0
ORDER BY r.check_date ASC
"""

PENDING_RECTIFY_LIST = """
SELECT r.id, r.plan_id, r.physician_id, r.dept_id, r.check_type, r.check_date,
       r.result, r.issue_desc, r.rectification_deadline, r.status,
       p.name AS physician_name, d.dept_name, sp.plan_name,
       (r.rectification_deadline < CURRENT_DATE) AS is_overdue
FROM t_admin_superv_rec r
LEFT JOIN t_admin_physician p ON r.physician_id = p.id
LEFT JOIN `public`.`department` d ON r.dept_id = d.id
LEFT JOIN t_admin_superv_plan sp ON r.plan_id = sp.id
WHERE r.status = 2 AND r.is_deleted = 0
ORDER BY r.rectification_deadline ASC
"""

# =====================================================
# 统计
# =====================================================
STAT_BY_STATUS = """
SELECT status, COUNT(*) AS cnt
FROM t_admin_superv_rec WHERE is_deleted = 0
GROUP BY status ORDER BY status
"""

STAT_BY_TYPE = """
SELECT check_type, COUNT(*) AS cnt
FROM t_admin_superv_rec WHERE is_deleted = 0
GROUP BY check_type ORDER BY cnt DESC
"""

STAT_TOTAL_CHECKED = "SELECT COUNT(*) FROM t_admin_superv_rec WHERE is_deleted = 0 AND result IS NOT NULL"

STAT_PASS_COUNT = "SELECT COUNT(*) FROM t_admin_superv_rec WHERE is_deleted = 0 AND result = 1"
