"""工作台 Dashboard 原生 SQL（S7 收敛自 services/dashboard_service.py）。

org_id 过滤片段由 org_where builder 生成（返回片段+参数）；科室 EXISTS 条件、
status/severity 过滤片段与 LIMIT 序号由 service 层按业务分支构建后 format 注入。
常量与原内联语句逐字节一致（`` `库`.`表` `` 全限定写法原样）。
"""
from __future__ import annotations

from typing import Any


def org_where(table: str, org_id: int | None, idx: int) -> tuple[str, list[Any]]:
    """构建 org_id 过滤条件。admin 无 org_id 时返回空（不过滤）。"""
    if org_id is None:
        return "", []
    return f" AND ({table}.org_id = ${idx} OR {table}.org_id IS NULL)", [org_id]


# ---------------- 工作台概览 ----------------

CRED_PENDING_COUNT = (
    "SELECT COUNT(*) FROM `admin`.t_admin_credential c WHERE c.status = 0 AND c.is_deleted = 0{owhere}{dept_cond}"
)

# CM-004: t_admin_credential 无 dept_id 列，科室口径经医师表落实
DEPT_EXISTS_COND = """
          AND EXISTS (
            SELECT 1 FROM `admin`.t_admin_physician dp
            WHERE dp.id = c.physician_id AND dp.dept_id = ${dept_idx} AND dp.is_deleted = 0
          )
        """

CRED_EXPIRING_SOON = """
        SELECT COUNT(*) FROM `admin`.t_admin_credential
        WHERE status = 1 AND is_deleted = 0
          AND expiry_date IS NOT NULL
          AND expiry_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL 30 DAY
          {owhere}
        """

SUPREC_RECT_COUNT = (
    "SELECT COUNT(*) FROM `admin`.t_admin_superv_rec sr WHERE sr.status = 2 AND sr.is_deleted = 0{swhere}"
)

INCIDENT_PENDING_COUNT = (
    "SELECT COUNT(*) FROM `admin`.t_admin_incident ir WHERE ir.status IN (0, 1) AND ir.is_deleted = 0{iwhere}"
)

PHYSICIAN_ACTIVE_COUNT = (
    "SELECT COUNT(*) FROM `admin`.t_admin_physician p WHERE p.status = 1 AND p.is_deleted = 0{pwhere}"
)

INCIDENT_MONTHLY_COUNT = """
        SELECT COUNT(*) FROM `admin`.t_admin_incident ir
        WHERE ir.is_deleted = 0
          AND CAST(DATE_FORMAT(ir.created_at, '%Y-%m-01') AS DATE) = CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE)
          {iwhere}
        """

SUPREC_PASS_RATE = """
        SELECT
            COALESCE(SUM(CASE WHEN result IS NOT NULL THEN 1 ELSE 0 END), 0) AS total,
            COALESCE(SUM(CASE WHEN result = 1 THEN 1 ELSE 0 END), 0) AS passed
        FROM `admin`.t_admin_superv_rec sr
        WHERE sr.is_deleted = 0
          AND CAST(DATE_FORMAT(sr.check_date, '%Y-%m-01') AS DATE) = CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE)
          {swhere}
        """

# ---------------- 待办事项 ----------------

TASK_APPROVAL_LIST = """
            SELECT c.id, c.physician_id, p.name, p.physician_code,
                   ct.type_name AS credential_type_name,
                   c.apply_date, c.status
            FROM `admin`.t_admin_credential c
            LEFT JOIN `admin`.t_admin_physician p ON c.physician_id = p.id
            LEFT JOIN `admin`.t_admin_cred_type ct ON c.credential_type = ct.type_code
            WHERE {st_cond} AND c.is_deleted = 0{owhere}
            ORDER BY c.apply_date ASC
            LIMIT ${limit_idx}
            """

TASK_SUPERVISION_LIST = """
            SELECT sr.id, sr.plan_id, sp.plan_name, p.name,
                   sr.check_date, sr.rectification_deadline,
                   CASE WHEN sr.rectification_deadline IS NOT NULL
                        AND sr.rectification_deadline < CURRENT_DATE THEN 1 ELSE 0 END AS is_overdue
            FROM `admin`.t_admin_superv_rec sr
            LEFT JOIN `admin`.t_admin_superv_plan sp ON sr.plan_id = sp.id
            LEFT JOIN `admin`.t_admin_physician p ON sr.physician_id = p.id
            WHERE {st_cond} AND sr.is_deleted = 0{swhere}
            ORDER BY (sr.rectification_deadline IS NULL), sr.rectification_deadline ASC
            LIMIT ${limit_idx}
            """

TASK_INCIDENT_LIST = """
            SELECT id, report_no, incident_type, incident_level, occur_time, created_at
            FROM `admin`.t_admin_incident ir
            WHERE {st_cond} AND ir.is_deleted = 0{iwhere}
            ORDER BY ir.incident_level DESC, ir.created_at ASC
            LIMIT ${limit_idx}
            """

TASK_CREDENTIAL_LIST = """
            SELECT c.id, ct.type_name, c.apply_date, c.status, c.status AS status_code
            FROM `admin`.t_admin_credential c
            LEFT JOIN `admin`.t_admin_cred_type ct ON c.credential_type = ct.type_code
            WHERE c.created_by = $1 AND c.is_deleted = 0 {st_cond}
            ORDER BY c.apply_date DESC
            LIMIT ${limit_idx}
            """

# ---------------- 预警通知 ----------------

ALERT_CREDENTIAL_LIST = """
            SELECT c.id, c.physician_id, p.name, p.physician_code,
                   ct.type_name AS credential_type_name,
                   d.dept_name,
                   c.expiry_date,
                   CASE
                       WHEN c.expiry_date < CURRENT_DATE THEN 'expired'
                       WHEN c.expiry_date <= CURRENT_DATE + INTERVAL 7 DAY THEN 'urgent'
                       WHEN c.expiry_date <= CURRENT_DATE + INTERVAL 30 DAY THEN 'warning'
                       ELSE 'notice'
                   END AS severity
            FROM `admin`.t_admin_credential c
            LEFT JOIN `admin`.t_admin_physician p ON c.physician_id = p.id
            LEFT JOIN `admin`.t_admin_cred_type ct ON c.credential_type = ct.type_code
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE c.status = 1 AND c.is_deleted = 0
              AND c.expiry_date IS NOT NULL
              AND c.expiry_date <= CURRENT_DATE + INTERVAL 90 DAY{owhere}{severity_filter}
            ORDER BY c.expiry_date ASC
            LIMIT ${limit_idx}
            """

ALERT_SUPERVISION_LIST = """
            SELECT sr.id, sp.plan_name, p.name, d.dept_name,
                   sr.rectification_deadline, sr.check_date
            FROM `admin`.t_admin_superv_rec sr
            LEFT JOIN `admin`.t_admin_superv_plan sp ON sr.plan_id = sp.id
            LEFT JOIN `admin`.t_admin_physician p ON sr.physician_id = p.id
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE sr.status = 2 AND sr.is_deleted = 0
              AND sr.rectification_deadline IS NOT NULL
              AND sr.rectification_deadline < CURRENT_DATE{swhere}
            ORDER BY sr.rectification_deadline ASC
            LIMIT ${limit_idx}
            """

ALERT_INCIDENT_LIST = """
                SELECT id, report_no, incident_type, incident_level, occur_time, created_at
                FROM `admin`.t_admin_incident ir
                WHERE ir.status IN (0, 1) AND ir.is_deleted = 0 AND ir.incident_level >= 2{iwhere}{level_filter}
                ORDER BY ir.incident_level DESC, ir.created_at DESC
                LIMIT ${limit_idx}
                """

# ---------------- 全局搜索 ----------------

SEARCH_PHYSICIANS = """
            SELECT p.id, p.name, p.physician_code,
                   p.title_code, p.status, d.dept_name
            FROM `admin`.t_admin_physician p
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE p.is_deleted = 0
              AND (p.name LIKE $1 OR p.physician_code LIKE $1)
            ORDER BY p.name
            LIMIT $2
            """

SEARCH_DEPARTMENTS = """
            SELECT id, dept_code, dept_name, category, parent_id
            FROM department
            WHERE is_deleted = 0
              AND (dept_name LIKE $1 OR dept_code LIKE $1)
            ORDER BY dept_name
            LIMIT $2
            """

SEARCH_POLICIES = """
            SELECT id, title, doc_code, category, version
            FROM `admin`.t_admin_policy
            WHERE is_deleted = 0 AND is_active = 1
              AND (title LIKE $1 OR doc_code LIKE $1 OR content LIKE $1)
            ORDER BY updated_at DESC
            LIMIT $2
            """

# ---------------- 院领导驾驶舱 ----------------

LEADER_PHYSICIAN_TOTAL = (
    "SELECT COUNT(*) FROM `admin`.t_admin_physician p WHERE p.status = 1 AND p.is_deleted = 0{owhere}"
)

LEADER_CREDENTIAL_COMPLIANCE = """
        SELECT
            COALESCE(SUM(CASE WHEN status = 1 AND is_deleted = 0 THEN 1 ELSE 0 END), 0) AS total_valid,
            COALESCE(SUM(CASE WHEN status = 1 AND is_deleted = 0
                AND expiry_date IS NOT NULL AND expiry_date < CURRENT_DATE THEN 1 ELSE 0 END), 0) AS expired
        FROM `admin`.t_admin_credential c
        WHERE 1=1{cwhere}
        """

LEADER_SUPREC_PASS_RATE = """
        SELECT
            COALESCE(SUM(CASE WHEN result IS NOT NULL THEN 1 ELSE 0 END), 0) AS total,
            COALESCE(SUM(CASE WHEN result = 1 THEN 1 ELSE 0 END), 0) AS passed
        FROM `admin`.t_admin_superv_rec sr
        WHERE sr.is_deleted = 0
          AND CAST(DATE_FORMAT(sr.check_date, '%Y-%m-01') AS DATE) = CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE){swhere}
        """

LEADER_CREDENTIAL_ALERTS = """
        SELECT
            COALESCE(SUM(CASE WHEN expiry_date < CURRENT_DATE THEN 1 ELSE 0 END), 0) AS urgent,
            COALESCE(SUM(CASE WHEN expiry_date >= CURRENT_DATE
                AND expiry_date <= CURRENT_DATE + INTERVAL 30 DAY THEN 1 ELSE 0 END), 0) AS warning,
            COALESCE(SUM(CASE WHEN expiry_date > CURRENT_DATE + INTERVAL 30 DAY
                AND expiry_date <= CURRENT_DATE + INTERVAL 90 DAY THEN 1 ELSE 0 END), 0) AS notice
        FROM `admin`.t_admin_credential c
        WHERE c.status = 1 AND c.is_deleted = 0 AND c.expiry_date IS NOT NULL{cwhere}
        """

# 病历甲级率（quota 病案首页质控记录；甲级/全部）
LEADER_RECORD_GRADE_A = """
        SELECT
            COALESCE(SUM(CASE WHEN h.status = '甲级' THEN 1 ELSE 0 END), 0) AS grade_a,
            COUNT(*) AS total
        FROM `quota`.`t_quota_home_qc` h
        WHERE h.is_deleted = 0{owhere}
        """

# 手术安全核查率（quota 质控填报最新期 SURG_CHECK 各科均值）
LEADER_SURGERY_CHECK_RATE = """
        SELECT ROUND(AVG(q.value), 2) AS rate
        FROM `quota`.`t_quota_qc_data` q
        WHERE q.indicator_code = 'SURG_CHECK' AND q.is_deleted = 0
          AND q.period_start = (
              SELECT MAX(period_start) FROM `quota`.`t_quota_qc_data`
              WHERE indicator_code = 'SURG_CHECK' AND is_deleted = 0
          ){qwhere}
        """

# 指标达标率（最新报告期：实际值按指标方向对比科室年度目标阈值）
LEADER_METRIC_PASS_RATE = """
        SELECT
            COALESCE(SUM(CASE
                WHEN m.direction = '越高越好' AND d.actual_value >= t.passing_threshold THEN 1
                WHEN m.direction = '越低越好' AND d.actual_value <= t.passing_threshold THEN 1
                WHEN m.direction = '适中'
                     AND ABS(d.actual_value - t.target_value)
                         <= ABS(t.target_value - t.passing_threshold) THEN 1
                ELSE 0 END), 0) AS passed,
            COUNT(*) AS judged
        FROM `quota`.`t_quota_metric_data` d
        JOIN `quota`.`t_quota_metric` m ON m.id = d.metric_id AND m.is_deleted = 0
        JOIN `quota`.`t_quota_metric_tgt` t
          ON t.metric_id = d.metric_id AND t.report_dept_id = d.report_dept_id
         AND t.target_year = CAST(LEFT(d.report_period, 4) AS UNSIGNED)
         AND t.is_deleted = 0
        WHERE d.is_deleted = 0
          AND d.actual_value IS NOT NULL AND t.passing_threshold IS NOT NULL
          AND d.report_period = (
              SELECT MAX(report_period) FROM `quota`.`t_quota_metric_data` WHERE is_deleted = 0
          )
        """

# 不合理用药率（合理用药统计最新月：不合理例数/审核例数）
LEADER_DRUG_UNREASONABLE = """
        SELECT
            COALESCE(SUM(du.unreasonable_count), 0) AS unreasonable,
            COALESCE(SUM(du.audit_count), 0) AS audited
        FROM `admin`.`t_admin_drug_usage` du
        WHERE du.is_deleted = 0
          AND du.record_month = (
              SELECT MAX(record_month) FROM `admin`.`t_admin_drug_usage` WHERE is_deleted = 0
          ){duwhere}
        """

LEADER_INCIDENT_TREND = """
        SELECT
            CAST(DATE_FORMAT(occur_time, '%Y-%m-01') AS DATE) AS month,
            COUNT(*) AS count,
            COALESCE(SUM(CASE WHEN incident_level >= 3 THEN 1 ELSE 0 END), 0) AS severe_count
        FROM `admin`.t_admin_incident ir
        WHERE ir.is_deleted = 0
          AND occur_time >= CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE) - INTERVAL 5 MONTH{iwhere}
        GROUP BY CAST(DATE_FORMAT(occur_time, '%Y-%m-01') AS DATE)
        ORDER BY month ASC
        """

LEADER_DEPT_RANKING = """
        SELECT
            d.id AS dept_id,
            d.dept_name,
            SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) AS total_checks,
            SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END) AS passed_checks,
            CASE WHEN SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) > 0
                 THEN ROUND(
                    SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END)
                    / SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) * 100, 2
                 )
                 ELSE 0
            END AS pass_rate
        FROM department d
        LEFT JOIN `admin`.t_admin_superv_rec sr ON sr.dept_id = d.id AND sr.is_deleted = 0{swhere}
        WHERE d.is_deleted = 0 AND d.status = 1{owhere}
        GROUP BY d.id, d.dept_name
        HAVING SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) > 0
        ORDER BY pass_rate DESC
        LIMIT 10
        """

LEADER_CORE_TREND = """
        SELECT
            CAST(DATE_FORMAT(check_date, '%Y-%m-01') AS DATE) AS month,
            sp.check_type,
            COUNT(*) AS count
        FROM `admin`.t_admin_superv_rec sr
        LEFT JOIN `admin`.t_admin_superv_plan sp ON sr.plan_id = sp.id
        WHERE sr.is_deleted = 0
          AND sr.check_date >= CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE) - INTERVAL 5 MONTH{swhere}
        GROUP BY CAST(DATE_FORMAT(check_date, '%Y-%m-01') AS DATE), sp.check_type
        ORDER BY month ASC, sp.check_type
        """
