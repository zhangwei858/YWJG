"""医师相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 service 层动态拼接（仅拼接条件片段常量，
不拼接用户输入），参数顺序通过 args 列表维护。
查询逻辑直接从底层表 JOIN 组装，不再依赖数据库视图。
"""
from __future__ import annotations

# =====================================================
# 查询：列表基础
# =====================================================
PHYSICIAN_LIST_SELECT = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.title_code, p.title_name, p.practice_category, p.practice_scope,
       p.practice_location, p.photo_url, p.status AS physician_status,
       p.hire_date, p.leave_date,
       d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
       (SELECT COUNT(*) FROM t_admin_credential c
        WHERE c.physician_id = p.id AND c.status = 1 AND c.is_deleted = 0
       ) AS active_credential_count,
       (SELECT COUNT(*) FROM t_admin_phys_title_log l
        WHERE l.physician_id = p.id
          AND YEAR(l.created_at) = YEAR(CURRENT_DATE)
          AND l.is_deleted = 0
       ) AS title_change_count_this_year,
       p.created_at, p.updated_at, p.org_id
FROM t_admin_physician p
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.is_deleted = 0
"""

PHYSICIAN_COUNT_SELECT = """
SELECT COUNT(*) FROM t_admin_physician p
WHERE p.is_deleted = 0
"""

# 条件片段（service 层按需追加，参数顺序由 args 列表保证）
PHYSICIAN_FILTER_KEYWORD = (
    " AND (p.name LIKE $%d OR p.physician_code LIKE $%d OR p.practitioner_no LIKE $%d) "
)
PHYSICIAN_FILTER_DEPT = " AND p.dept_id = $%d "
PHYSICIAN_FILTER_TITLE = " AND p.title_code = $%d "
PHYSICIAN_FILTER_STATUS = " AND p.status = $%d "

PHYSICIAN_ORDER = " ORDER BY created_at DESC "
PHYSICIAN_LIMIT = " LIMIT $%d OFFSET $%d "

# =====================================================
# 详情
# =====================================================
PHYSICIAN_DETAIL = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.birth_date, p.id_card_encrypted, p.phone_encrypted,
       p.dept_id, d.dept_code, d.dept_name,
       p.title_code, p.title_name, p.practice_category, p.practice_scope,
       p.practice_location, p.photo_url, p.status, p.hire_date, p.leave_date,
       p.created_at, p.updated_at, p.org_id
FROM t_admin_physician p
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.id = $1 AND p.is_deleted = 0
"""

EDUCATION_LIST_BY_PHYSICIAN = """
SELECT id, physician_id, education_level, school, major, degree,
       start_date, graduate_date, is_primary, created_at, updated_at
FROM t_admin_phys_edu
WHERE physician_id = $1 AND is_deleted = 0
ORDER BY is_primary DESC, graduate_date DESC
"""

EDUCATION_GET = """
SELECT id, physician_id, education_level, school, major, degree,
       start_date, graduate_date, is_primary, created_at, updated_at
FROM t_admin_phys_edu
WHERE id = $1 AND physician_id = $2 AND is_deleted = 0
"""

# 唯一性校验
PHYSICIAN_EXISTS_BY_CODE = """
SELECT id FROM t_admin_physician WHERE physician_code = $1 AND is_deleted = 0
"""
PHYSICIAN_EXISTS_BY_PRACTITIONER = """
SELECT id FROM t_admin_physician WHERE practitioner_no = $1 AND is_deleted = 0
"""

# =====================================================
# 写入
# =====================================================
PHYSICIAN_INSERT = """
INSERT INTO t_admin_physician (
    physician_code, practitioner_no, name, gender, birth_date,
    id_card_encrypted, phone_encrypted, dept_id, title_code, title_name,
    practice_category, practice_scope, practice_location, photo_url,
    status, hire_date, created_by, updated_by, org_id
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
    $11, $12, $13, $14, $15, $16, $17, $18, $19
)
"""

# 状态变更（调用数据库函数）
PHYSICIAN_CHANGE_STATUS = "SELECT `public`.`fn_change_physician_status`($1, $2, $3, $4)"

# 软删除（P1-1D：org 归属守卫，0 行由 service 区分 404/403/409）
PHYSICIAN_SOFT_DELETE = """
UPDATE t_admin_physician SET is_deleted = 1, updated_at = NOW(), updated_by = $2
WHERE id = $1 AND is_deleted = 0 AND (org_id = $3 OR org_id IS NULL)
"""

# 教育经历
EDUCATION_INSERT = """
INSERT INTO t_admin_phys_edu (
    physician_id, education_level, school, major, degree,
    start_date, graduate_date, is_primary
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
"""
EDUCATION_UPDATE = """
UPDATE t_admin_phys_edu
SET education_level=$2, school=$3, major=$4, degree=$5,
    start_date=$6, graduate_date=$7, is_primary=$8, updated_at=NOW()
WHERE id=$1 AND physician_id=$9 AND is_deleted=0
"""
EDUCATION_SOFT_DELETE = """
UPDATE t_admin_phys_edu SET is_deleted=1, updated_at=NOW()
WHERE id=$1 AND physician_id=$2 AND is_deleted=0
"""

# 自动工号
PHYSICIAN_GENERATE_CODE = "SELECT `public`.`fn_generate_physician_code`()"

# 导出（不分页，限制最大 5000 行）
PHYSICIAN_EXPORT_SELECT = """
SELECT p.physician_code, p.practitioner_no, p.name, p.gender,
       d.dept_name, p.title_code, p.title_name,
       p.practice_category, p.practice_scope,
       p.practice_location, p.status AS physician_status,
       p.hire_date, p.leave_date
FROM t_admin_physician p
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.is_deleted = 0
"""
PHYSICIAN_EXPORT_LIMIT = " LIMIT 5000"
