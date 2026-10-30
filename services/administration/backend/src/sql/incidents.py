"""不良事件原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
调查/派发/整改的状态机 UPDATE 含 `AND status = 前置状态` 乐观锁与
org 归属守卫（2026-10-29 修复成果），搬移时逐字保留条件与 $n 编号顺序。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 工具查询
# =====================================================
INCIDENT_NO_GENERATE = "SELECT `public`.`fn_generate_incident_no`()"

REPORTER_ORG_GET = "SELECT org_id FROM `public`.`sys_user` WHERE id = $1"

INCIDENT_ORG_GET = "SELECT org_id FROM t_admin_incident WHERE id = $1"

INCIDENT_ORG_STATUS_GET = "SELECT org_id, status FROM t_admin_incident WHERE id = $1"

INCIDENT_EXIST_GET = "SELECT id, org_id, status FROM t_admin_incident WHERE id = $1 AND is_deleted = 0"

# =====================================================
# 上报
# =====================================================
INCIDENT_INSERT = """
INSERT INTO t_admin_incident (
    report_no, reporter_id, physician_id, dept_id, incident_type, incident_level,
    occur_time, description, patient_influence, immediate_measure,
    status, is_anonymous, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 0, $11, $12, $13)
"""

# =====================================================
# 详情 / 列表
# =====================================================
INCIDENT_DETAIL = """
SELECT i.id, i.report_no, i.reporter_id, i.physician_id, i.dept_id,
       i.incident_type, i.incident_level, i.occur_time, i.description,
       i.patient_influence, i.immediate_measure, i.status,
       i.investigator_id, i.investigation_result, i.root_cause,
       i.rectification_plan, i.rectified_at, i.is_anonymous, i.created_at,
       p.name AS physician_name, d.dept_name
FROM t_admin_incident i
LEFT JOIN t_admin_physician p ON i.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON i.dept_id = d.id AND d.is_deleted = 0
WHERE i.id = $1 AND i.is_deleted = 0
"""

INCIDENT_COUNT = "SELECT COUNT(*) FROM t_admin_incident i %(where)s"

INCIDENT_LIST = """
SELECT i.id, i.report_no, i.reporter_id, i.physician_id, i.dept_id,
       i.incident_type, i.incident_level, i.occur_time, i.description,
       i.status, i.is_anonymous, i.created_at, i.rectified_at,
       p.name AS physician_name, d.dept_name
FROM t_admin_incident i
LEFT JOIN t_admin_physician p ON i.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON i.dept_id = d.id AND d.is_deleted = 0
%(where)s
ORDER BY i.occur_time DESC, i.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""


def build_list_filter(org_id: int | None = None, dept_id: int | None = None,
                      incident_type: str | None = None, incident_level: int | None = None,
                      status: int | None = None, start_date: Any = None,
                      end_date: Any = None,
                      keyword: str | None = None) -> tuple[str, list[Any]]:
    """构造不良事件列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        dept_id: 科室 ID，真值时过滤。
        incident_type: 事件类型，真值时过滤。
        incident_level: 事件等级，真值时过滤。
        status: 事件状态，非 None 时过滤。
        start_date: 发生时间下界（DATE(occur_time)），真值时过滤。
        end_date: 发生时间上界（DATE(occur_time)），真值时过滤。
        keyword: 关键词，真值时对编号/描述做 LIKE 过滤（两个占位符共用同一参数）。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE i.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (i.org_id = ${idx} OR i.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if dept_id:
        where += f" AND i.dept_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if incident_type:
        where += f" AND i.incident_type = ${idx}"
        args.append(incident_type)
        idx += 1
    if incident_level:
        where += f" AND i.incident_level = ${idx}"
        args.append(incident_level)
        idx += 1
    if status is not None:
        where += f" AND i.status = ${idx}"
        args.append(status)
        idx += 1
    if start_date:
        where += f" AND DATE(i.occur_time) >= ${idx}"
        args.append(start_date)
        idx += 1
    if end_date:
        where += f" AND DATE(i.occur_time) <= ${idx}"
        args.append(end_date)
        idx += 1
    if keyword:
        where += f" AND (i.report_no LIKE ${idx} OR i.description LIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染不良事件计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return INCIDENT_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染不良事件分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return INCIDENT_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}


# =====================================================
# 状态机（P1-5 乐观锁 + P1-1D org 归属守卫）
# =====================================================
# 启动调查：仅"已上报(0)"可启动；P1-1D：org 归属守卫
INCIDENT_INVESTIGATE_UPDATE = """
UPDATE t_admin_incident
SET status = 1, investigator_id = $2,
    investigation_result = $3, root_cause = $4,
    updated_by = $5, updated_at = NOW()
WHERE id = $1 AND status = 0 AND (org_id = $6 OR org_id IS NULL)
"""

# 调查记录同步创建
INCIDENT_INV_INSERT = """
INSERT INTO t_admin_incident_inv (
    report_id, investigator_id, investigation_date,
    investigation_result, root_cause_analysis, status
) VALUES ($1, $2, NOW(), $3, $4, 0)
"""

# 派发整改：仅"调查中(1)"可派发（ADMIN-014：避免 1 直达 3）
INCIDENT_DISPATCH_UPDATE = """
UPDATE t_admin_incident
SET status = 2, rectification_plan = COALESCE($2, rectification_plan),
    updated_by = $3, updated_at = NOW()
WHERE id = $1 AND status = 1 AND (org_id = $4 OR org_id IS NULL)
"""

# 提交整改：仅"待整改(2)"可提交整改（P1-5 同口径并发乐观锁）
INCIDENT_RECTIFY_UPDATE = """
UPDATE t_admin_incident
SET status = 3, rectification_plan = $2, rectified_at = NOW(),
    updated_by = $3, updated_at = NOW()
WHERE id = $1 AND status = 2 AND (org_id = $4 OR org_id IS NULL)
"""

# =====================================================
# 我的上报 / 统计
# =====================================================
MY_REPORTS_LIST = """
SELECT i.id, i.report_no, i.incident_type, i.incident_level, i.occur_time,
       i.description, i.status, i.created_at, d.dept_name
FROM t_admin_incident i
LEFT JOIN `public`.`department` d ON i.dept_id = d.id
WHERE i.reporter_id = $1 AND i.is_deleted = 0
ORDER BY i.created_at DESC
"""

STAT_BY_LEVEL = """
SELECT incident_level, COUNT(*) AS cnt
FROM t_admin_incident WHERE is_deleted = 0
GROUP BY incident_level ORDER BY incident_level
"""

STAT_BY_TYPE = """
SELECT incident_type, COUNT(*) AS cnt
FROM t_admin_incident WHERE is_deleted = 0
GROUP BY incident_type ORDER BY cnt DESC
"""

STAT_BY_STATUS = """
SELECT status, COUNT(*) AS cnt
FROM t_admin_incident WHERE is_deleted = 0
GROUP BY status ORDER BY status
"""
