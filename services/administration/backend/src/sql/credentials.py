"""资质授权相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

查询逻辑直接从底层表 JOIN 组装，不再依赖数据库视图。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 到期预警列表
# =====================================================
CREDENTIAL_EXPIRY_LIST = """
SELECT c.id AS credential_id,
       c.physician_id,
       p.name AS physician_name,
       p.physician_code,
       d.dept_name,
       c.credential_type,
       c.credential_subtype,
       c.scope AS credential_scope,
       c.expiry_date,
       c.effective_date,
       DATEDIFF(c.expiry_date, CURRENT_DATE) AS days_remaining,
       CASE
           WHEN c.expiry_date < CURRENT_DATE THEN 0
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 7 DAY) THEN 1
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 30 DAY) THEN 2
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY) THEN 3
           ELSE NULL
       END AS alert_level,
       CASE
           WHEN c.expiry_date < CURRENT_DATE THEN '已过期'
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 7 DAY) THEN '紧急预警'
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 30 DAY) THEN '警告预警'
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY) THEN '提醒预警'
           ELSE NULL
       END AS alert_level_name
FROM t_admin_credential c
JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE c.status = 1 AND c.is_deleted = 0
  AND c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY)
"""

CREDENTIAL_EXPIRY_COUNT = """
SELECT COUNT(*) FROM t_admin_credential c
JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
WHERE c.status = 1 AND c.is_deleted = 0
  AND c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY)
"""

# =====================================================
# 资质类型配置（t_admin_cred_type）
# =====================================================
CRED_TYPE_LIST = """
SELECT id, type_code, type_name, parent_code, required_title,
       need_training, training_doc, validity_years, auto_expire,
       sort_order, is_active
FROM t_admin_cred_type
WHERE is_deleted = 0
ORDER BY sort_order, id
"""

CRED_TYPE_EXIST_BY_CODE = "SELECT id FROM t_admin_cred_type WHERE type_code = $1 AND is_deleted = 0"

CRED_TYPE_INSERT = """
INSERT INTO t_admin_cred_type (
    type_code, type_name, parent_code, required_title,
    need_training, training_doc, validity_years, auto_expire, sort_order
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
"""

CRED_TYPE_UPDATE = """
UPDATE t_admin_cred_type
SET type_name = COALESCE($2, type_name),
    required_title = COALESCE($3, required_title),
    need_training = COALESCE($4, need_training),
    training_doc = COALESCE($5, training_doc),
    validity_years = COALESCE($6, validity_years),
    auto_expire = COALESCE($7, auto_expire),
    sort_order = COALESCE($8, sort_order),
    is_active = COALESCE($9, is_active),
    updated_at = NOW()
WHERE type_code = $1 AND is_deleted = 0
"""

# =====================================================
# 资质申请 / 审批 / 撤销
# =====================================================
CREDENTIAL_PHYSICIAN_GET = """
        SELECT id, name, title_code, status
        FROM t_admin_physician
        WHERE id = $1 AND is_deleted = 0
        """

# R-CRE-004 重复申请校验（service 层实现的前置查询）
CREDENTIAL_APPLY_DUPLICATE_CHECK = """
        SELECT id FROM t_admin_credential
        WHERE physician_id = $1 AND credential_type = $2
          AND status IN (0, 1) AND is_deleted = 0
        """

CREDENTIAL_GENERATE_NO = "SELECT `public`.`fn_generate_credential_no`($1)"

SYS_USER_GET_ORG = "SELECT org_id FROM `public`.`sys_user` WHERE id = $1"

# status=0 待审批；org_id 落创建人所在机构（P1-1A）
CREDENTIAL_INSERT = """
                INSERT INTO t_admin_credential (
                    apply_no, physician_id, credential_type, credential_subtype,
                    scope, status, org_id, apply_date, created_by, updated_by
                ) VALUES ($1, $2, $3, $4, $5, 0, $6, NOW(), $7, $7)
                """

CREDENTIAL_GET_FULL = "SELECT * FROM t_admin_credential WHERE id = $1 AND is_deleted = 0"

CRED_TYPE_GET_VALIDITY = """
        SELECT type_code, type_name, validity_years
        FROM t_admin_cred_type WHERE type_code = $1 AND is_deleted = 0
        """

# P1-5：并发审批乐观锁——status = 0 守卫 + org 归属守卫
CREDENTIAL_APPROVE_UPDATE = """
                UPDATE t_admin_credential
                SET status = 1,
                    effective_date = $2,
                    expiry_date = $3,
                    approved_by = $4,
                    approved_at = NOW(),
                    approve_comment = $5,
                    updated_by = $6,
                    updated_at = NOW()
                WHERE id = $1 AND status = 0 AND (org_id = $7 OR org_id IS NULL)
                """

CREDENTIAL_REJECT_UPDATE = """
                UPDATE t_admin_credential
                SET status = 4,
                    approved_by = $2,
                    approve_comment = $3,
                    updated_by = $4,
                    updated_at = NOW()
                WHERE id = $1 AND status = 0 AND (org_id = $5 OR org_id IS NULL)
                """

CREDENTIAL_GET_ID_ORG = "SELECT id, org_id FROM t_admin_credential WHERE id = $1 AND is_deleted = 0"

# 乐观锁 0 行重查（P1-5：区分 404/403/409）
CREDENTIAL_GET_ORG_STATUS = "SELECT org_id, status FROM t_admin_credential WHERE id = $1"

CREDENTIAL_REVOKE_UPDATE = """
            UPDATE t_admin_credential
            SET status = 3,
                revoked_reason = $2,
                revoked_at = NOW(),
                updated_by = $3,
                updated_at = NOW()
            WHERE id = $1 AND status = 1 AND is_deleted = 0
              AND (org_id = $4 OR org_id IS NULL)
            """

# 批量撤销医师所有有效资质（离职联动）
CREDENTIAL_BATCH_REVOKE_UPDATE = """
            UPDATE t_admin_credential
            SET status = 3,
                revoked_reason = $2,
                revoked_at = NOW(),
                updated_by = $3,
                updated_at = NOW()
            WHERE physician_id = $1 AND status = 1 AND is_deleted = 0
            """

# =====================================================
# 我的申请 / 我的待审批
# =====================================================
CREDENTIAL_MY_APPLICATIONS = """
        SELECT c.id, c.apply_no, c.credential_type AS credential_type, ct.type_name,
               c.status, c.apply_date, c.effective_date, c.expiry_date,
               c.approve_comment
        FROM t_admin_credential c
        LEFT JOIN t_admin_cred_type ct ON c.credential_type = ct.type_code
        WHERE c.created_by = $1 AND c.is_deleted = 0
        ORDER BY c.created_at DESC
        """

CREDENTIAL_MY_PENDING = """
        SELECT c.id, c.apply_no, c.physician_id, p.name AS physician_name,
               p.physician_code, d.dept_name,
               c.credential_type AS credential_type, ct.type_name,
               c.scope, c.apply_date, c.created_by
        FROM t_admin_credential c
        JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN t_admin_cred_type ct ON c.credential_type = ct.type_code
        WHERE c.status = 0 AND c.is_deleted = 0
        ORDER BY c.apply_date ASC
        """

# =====================================================
# 资质列表（条件片段由 build_list_filter 拼装）
# =====================================================
CREDENTIAL_COUNT_FILTERED = """
        SELECT COUNT(*) FROM t_admin_credential c
        JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
        %(where)s
        """

CREDENTIAL_LIST_FILTERED = """
        SELECT c.id, c.apply_no, c.physician_id, p.name AS physician_name,
               p.physician_code, d.dept_name,
               c.credential_type AS credential_type, c.credential_subtype, c.scope,
               c.status, c.apply_date, c.effective_date, c.expiry_date,
               c.approved_by, c.approved_at, c.approve_comment,
               c.revoked_reason, c.revoked_at, c.created_at
        FROM t_admin_credential c
        JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
        %(where)s
        ORDER BY c.created_at DESC
        LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
        """

# =====================================================
# 统计看板（机构隔离口径：org_id = $1 OR org_id IS NULL）
# =====================================================
CREDENTIAL_STATUS_DIST = """
        SELECT status, COUNT(*) AS cnt
        FROM t_admin_credential c WHERE is_deleted = 0%(org_clause)s
        GROUP BY status ORDER BY status
        """

CREDENTIAL_TYPE_DIST = """
        SELECT c.credential_type AS credential_type, ct.type_name, COUNT(*) AS cnt
        FROM t_admin_credential c
        LEFT JOIN t_admin_cred_type ct ON c.credential_type = ct.type_code
        WHERE c.is_deleted = 0 AND c.status = 1%(org_clause)s
        GROUP BY c.credential_type, ct.type_name
        ORDER BY cnt DESC
        """


def _org_clause(org_id: int | None) -> str:
    """机构过滤片段（alert_level 等场景下占位符固定为 $1）。"""
    return " AND (c.org_id = $1 OR c.org_id IS NULL) " if org_id is not None else ""


def build_list_filter(org_id: int | None = None, physician_id: int | None = None,
                      credential_type: str | None = None, status: int | None = None,
                      keyword: str | None = None) -> tuple[str, list[Any]]:
    """构造资质列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫。
        physician_id: 医师 ID，真值时过滤。
        credential_type: 资质类型代码，真值时过滤。
        status: 状态，非 None 时过滤。
        keyword: 关键词，真值时对医师姓名/工号/申请单号做 LIKE 过滤。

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
    if physician_id:
        where += f" AND c.physician_id = ${idx}"
        args.append(physician_id)
        idx += 1
    if credential_type:
        where += f" AND c.credential_type = ${idx}"
        args.append(credential_type)
        idx += 1
    if status is not None:
        where += f" AND c.status = ${idx}"
        args.append(status)
        idx += 1
    if keyword:
        where += f" AND (p.name LIKE ${idx} OR p.physician_code LIKE ${idx} OR c.apply_no LIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染资质计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return CREDENTIAL_COUNT_FILTERED % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染资质分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return CREDENTIAL_LIST_FILTERED % {
        "where": where,
        "limit_idx": limit_idx,
        "offset_idx": offset_idx,
    }


def build_status_dist_sql(org_id: int | None) -> tuple[str, list[Any]]:
    """渲染状态分布统计 SQL 与参数。"""
    return CREDENTIAL_STATUS_DIST % {"org_clause": _org_clause(org_id)}, \
        [org_id] if org_id is not None else []


def build_type_dist_sql(org_id: int | None) -> tuple[str, list[Any]]:
    """渲染有效资质类型分布统计 SQL 与参数。"""
    return CREDENTIAL_TYPE_DIST % {"org_clause": _org_clause(org_id)}, \
        [org_id] if org_id is not None else []


def build_expiry_count(org_id: int | None) -> tuple[str, list[Any]]:
    """渲染到期预警计数 SQL 与参数。"""
    if org_id is None:
        return CREDENTIAL_EXPIRY_COUNT, []
    return CREDENTIAL_EXPIRY_COUNT + " AND (c.org_id = $1 OR c.org_id IS NULL)", [org_id]


def build_expiry_alerts(org_id: int | None,
                        alert_level: int | None) -> tuple[str, list[Any]]:
    """渲染到期预警列表 SQL 与参数。

    alert_level 是 SELECT 别名，MySQL 不能在 WHERE 引用，套派生表过滤。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫。
        alert_level: 预警级别，非 None 时在派生表外过滤。

    Returns:
        (SQL 语句, 有序参数列表)。
    """
    org_clause = _org_clause(org_id)
    org_args: list[Any] = [org_id] if org_id is not None else []
    if alert_level is not None:
        level_param = len(org_args) + 1
        sql_text = (f"SELECT * FROM ({CREDENTIAL_EXPIRY_LIST}{org_clause}) x "
                    f"WHERE x.alert_level = ${level_param} ORDER BY x.expiry_date ASC")
        return sql_text, org_args + [alert_level]
    return CREDENTIAL_EXPIRY_LIST + org_clause + " ORDER BY expiry_date ASC", org_args
