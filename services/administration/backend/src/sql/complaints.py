"""医疗纠纷相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入）；更新语句由 build_update 渲染（SET 子句按固定列序
组装，占位符编号自增），参数顺序通过 args 列表维护。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询：列表 / 详情 / 转办记录
# =====================================================
COMPLAINT_COUNT = """
SELECT COUNT(*)
FROM t_admin_complaint c
WHERE c.is_deleted = 0%(where)s
"""

COMPLAINT_LIST = """
SELECT c.id, c.complaint_no, c.title, c.complainant_name, c.complaint_type,
       c.severity_level, c.status, c.dept_id, d.dept_name,
       c.involved_physician_id, p.name AS physician_name,
       c.handler_id, u.real_name AS handler_name, c.created_at
FROM t_admin_complaint c
LEFT JOIN `public`.`department` d ON d.id = c.dept_id
LEFT JOIN t_admin_physician p ON p.id = c.involved_physician_id
LEFT JOIN `public`.`sys_user` u ON u.id = c.handler_id
WHERE c.is_deleted = 0%(where)s
ORDER BY c.created_at DESC, c.id DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

COMPLAINT_GET = """
SELECT c.id, c.complaint_no, c.title, c.complainant_name, c.complaint_type,
       c.severity_level, c.status, c.dept_id, d.dept_name,
       c.involved_physician_id, p.name AS physician_name,
       c.handler_id, u.real_name AS handler_name,
       c.complainant_phone_encrypted, c.patient_id_card_encrypted,
       c.description, c.result_summary, c.assigned_at, c.resolved_at,
       cb.real_name AS created_by_name, ub.real_name AS updated_by_name,
       c.created_at, c.updated_at
FROM t_admin_complaint c
LEFT JOIN `public`.`department` d ON d.id = c.dept_id
LEFT JOIN t_admin_physician p ON p.id = c.involved_physician_id
LEFT JOIN `public`.`sys_user` u ON u.id = c.handler_id
LEFT JOIN `public`.`sys_user` cb ON cb.id = c.created_by
LEFT JOIN `public`.`sys_user` ub ON ub.id = c.updated_by
WHERE c.id = $1 AND c.is_deleted = 0
"""

COMPLAINT_TRANSFERS = """
SELECT t.id, t.complaint_id,
       t.from_dept_id, fd.dept_name AS from_dept_name,
       t.to_dept_id, td.dept_name AS to_dept_name,
       t.to_handler_id, th.real_name AS to_handler_name,
       t.reason, t.transferred_by, tb.real_name AS transferred_by_name,
       t.transferred_at
FROM t_admin_complaint_xfer t
LEFT JOIN `public`.`department` fd ON fd.id = t.from_dept_id
LEFT JOIN `public`.`department` td ON td.id = t.to_dept_id
LEFT JOIN `public`.`sys_user` th ON th.id = t.to_handler_id
LEFT JOIN `public`.`sys_user` tb ON tb.id = t.transferred_by
WHERE t.complaint_id = $1 AND t.is_deleted = 0
ORDER BY t.transferred_at DESC, t.id DESC
"""

# =====================================================
# 单行读取（归属校验 / 乐观锁重查）
# =====================================================
COMPLAINT_GET_STATUS = "SELECT id, status, org_id FROM t_admin_complaint WHERE id = $1 AND is_deleted = 0"

COMPLAINT_GET_TRANSFER_BASE = "SELECT id, status, dept_id, org_id FROM t_admin_complaint WHERE id = $1 AND is_deleted = 0"

COMPLAINT_GET_ORG_STATUS = "SELECT org_id, status FROM t_admin_complaint WHERE id = $1"

# =====================================================
# 编号生成（fn_nextval 原子序列，防并发撞号 P1-6）
# =====================================================
COMPLAINT_GENERATE_NO = "SELECT `public`.`fn_nextval`('admin.seq_complaint_no')"

# =====================================================
# 写入
# =====================================================
COMPLAINT_INSERT = """
                INSERT INTO t_admin_complaint (
                    complaint_no, title, complainant_name, complainant_phone_encrypted,
                    patient_id_card_encrypted, complaint_type,
                    dept_id, involved_physician_id, severity_level,
                    description, status, org_id, created_by
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 0, $11, $12)
                """

XFER_INSERT = """
            INSERT INTO t_admin_complaint_xfer (
                complaint_id, from_dept_id, to_dept_id, to_handler_id,
                reason, transferred_by, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7)
            """

# 同事务同步主表：待登记(0)转办后视为派单 → 处理中(1)（ADMIN-004）
XFER_APPLY_WITH_HANDLER = """
                UPDATE t_admin_complaint
                SET dept_id = $2, handler_id = $3, status = 1,
                    assigned_at = COALESCE(assigned_at, NOW()),
                    updated_by = $4, updated_at = NOW()
                WHERE id = $1 AND is_deleted = 0
                """

XFER_APPLY_KEEP_HANDLER = """
                UPDATE t_admin_complaint
                SET dept_id = $2,
                    handler_id = COALESCE($3, handler_id),
                    updated_by = $4, updated_at = NOW()
                WHERE id = $1 AND is_deleted = 0
                """

# transferred_at 由库侧默认值生成，需在事务内回读
XFER_GET_BY_ID = "SELECT id, transferred_at FROM t_admin_complaint_xfer WHERE id = $1"


# =====================================================
# Builder：列表过滤 / 更新语句渲染
# =====================================================
def build_list_filter(org_id: int | None = None, status: int | None = None,
                      complaint_type: str | None = None,
                      dept_id: int | None = None) -> tuple[str, list[Any]]:
    """构造投诉列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（c.org_id = $n OR c.org_id IS NULL）。
        status: 状态，非 None 时过滤。
        complaint_type: 投诉类型，真值时过滤。
        dept_id: 科室 ID，非 None 时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    conditions: list[str] = []
    args: list[Any] = []
    idx = 1

    # 机构隔离（口径对齐 V4/V6 已修复模块：org_id = $n OR org_id IS NULL）
    if org_id is not None:
        conditions.append(f"(c.org_id = ${idx} OR c.org_id IS NULL)")
        args.append(org_id)
        idx += 1
    if status is not None:
        conditions.append(f"c.status = ${idx}")
        args.append(status)
        idx += 1
    if complaint_type:
        conditions.append(f"c.complaint_type = ${idx}")
        args.append(complaint_type)
        idx += 1
    if dept_id is not None:
        conditions.append(f"c.dept_id = ${idx}")
        args.append(dept_id)
        idx += 1

    where_sql = (" AND " + " AND ".join(conditions)) if conditions else ""
    return where_sql, args


def count_sql(where: str) -> str:
    """渲染投诉计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return COMPLAINT_COUNT % {"where": where}


def list_sql(where: str, page_size: int, offset: int) -> str:
    """渲染投诉分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        page_size: 每页条数（内嵌 LIMIT，与既有口径一致）。
        offset: 偏移量。

    Returns:
        完整分页参数化 SQL。
    """
    return COMPLAINT_LIST % {
        "where": where,
        "page_size": page_size,
        "offset": offset,
    }


def build_update(
    *,
    user_id: int,
    title: str | None = None,
    description: str | None = None,
    status: int | None = None,
    mark_resolved: bool = False,
    severity_level: int | None = None,
    handler_id: int | None = None,
    auto_assign: bool = False,
    complainant_phone_encrypted: str | None = None,
    patient_id_card_encrypted: str | None = None,
) -> tuple[str, list[Any]]:
    """渲染投诉更新 SQL 与有序参数。

    Args:
        user_id: 操作人 ID（固定占位 updated_by = $1）。
        title: 标题，非 None 时更新。
        description: 描述，非 None 时更新。
        status: 状态，非 None 时更新。
        mark_resolved: 结案/归档时置 resolved_at = NOW()（由服务层状态机判定）。
        severity_level: 严重级别，非 None 时更新。
        handler_id: 处理人，非 None 时更新。
        auto_assign: 指派处理人且本次未显式设状态时追加 status = 1 与
            assigned_at = NOW()（由服务层状态机判定）。
        complainant_phone_encrypted: 投诉人手机号密文，非 None 时更新。
        patient_id_card_encrypted: 患者身份证密文，非 None 时更新。

    Returns:
        (UPDATE 语句, 参数列表)；调用方须依次追加 (id, org_id) 两个实参。
    """
    set_clauses: list[str] = ["updated_by = $1", "updated_at = NOW()"]
    params: list[Any] = [user_id]
    param_idx = 2

    if title is not None:
        set_clauses.append(f"title = ${param_idx}")
        params.append(title)
        param_idx += 1
    if description is not None:
        set_clauses.append(f"description = ${param_idx}")
        params.append(description)
        param_idx += 1
    if status is not None:
        set_clauses.append(f"status = ${param_idx}")
        params.append(status)
        param_idx += 1
        if mark_resolved:
            set_clauses.append("resolved_at = NOW()")
    if severity_level is not None:
        set_clauses.append(f"severity_level = ${param_idx}")
        params.append(severity_level)
        param_idx += 1
    if handler_id is not None:
        set_clauses.append(f"handler_id = ${param_idx}")
        params.append(handler_id)
        param_idx += 1
        if auto_assign:
            set_clauses.append("status = 1")
            set_clauses.append("assigned_at = NOW()")
    if complainant_phone_encrypted is not None:
        set_clauses.append(f"complainant_phone_encrypted = ${param_idx}")
        params.append(complainant_phone_encrypted)
        param_idx += 1
    if patient_id_card_encrypted is not None:
        set_clauses.append(f"patient_id_card_encrypted = ${param_idx}")
        params.append(patient_id_card_encrypted)
        param_idx += 1

    update_sql = (
        f"UPDATE t_admin_complaint SET {', '.join(set_clauses)} "
        f"WHERE id = ${param_idx} AND is_deleted = 0 "
        f"AND (org_id = ${param_idx + 1} OR org_id IS NULL)"
    )
    return update_sql, params
