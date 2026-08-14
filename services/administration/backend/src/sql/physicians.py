"""医师相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 service 层动态拼接（仅拼接条件片段常量，
不拼接用户输入），参数顺序通过 args 列表维护。
"""
from __future__ import annotations

# =====================================================
# 查询：列表基础（使用视图）
# =====================================================
PHYSICIAN_LIST_SELECT = """
SELECT id, physician_code, practitioner_no, name, gender,
       title_code, title_name, practice_category, practice_scope,
       practice_location, photo_url, physician_status,
       hire_date, leave_date, dept_id, dept_code, dept_name,
       title_change_count_this_year,
       created_at, updated_at
FROM v_physician_profile
WHERE 1=1
"""

PHYSICIAN_COUNT_SELECT = "SELECT COUNT(*) FROM v_physician_profile WHERE 1=1"

# 条件片段（service 层按需追加，参数顺序由 args 列表保证）
PHYSICIAN_FILTER_KEYWORD = (
    " AND (name ILIKE $%d OR physician_code ILIKE $%d OR practitioner_no ILIKE $%d) "
)
PHYSICIAN_FILTER_DEPT = " AND dept_id = $%d "
PHYSICIAN_FILTER_TITLE = " AND title_code = $%d "
PHYSICIAN_FILTER_STATUS = " AND physician_status = $%d "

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
       p.created_at, p.updated_at
FROM physician p
LEFT JOIN department d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.id = $1 AND p.is_deleted = 0
"""

EDUCATION_LIST_BY_PHYSICIAN = """
SELECT id, physician_id, education_level, school, major, degree,
       start_date, graduate_date, is_primary, created_at, updated_at
FROM physician_education
WHERE physician_id = $1 AND is_deleted = 0
ORDER BY is_primary DESC, graduate_date DESC
"""

EDUCATION_GET = """
SELECT id, physician_id, education_level, school, major, degree,
       start_date, graduate_date, is_primary, created_at, updated_at
FROM physician_education
WHERE id = $1 AND physician_id = $2 AND is_deleted = 0
"""

# 唯一性校验
PHYSICIAN_EXISTS_BY_CODE = """
SELECT id FROM physician WHERE physician_code = $1 AND is_deleted = 0
"""
PHYSICIAN_EXISTS_BY_PRACTITIONER = """
SELECT id FROM physician WHERE practitioner_no = $1 AND is_deleted = 0
"""

# =====================================================
# 写入
# =====================================================
PHYSICIAN_INSERT = """
INSERT INTO physician (
    physician_code, practitioner_no, name, gender, birth_date,
    id_card_encrypted, phone_encrypted, dept_id, title_code, title_name,
    practice_category, practice_scope, practice_location, photo_url,
    status, hire_date, created_by, updated_by, org_id
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
    $11, $12, $13, $14, $15, $16, $17, $18, $19
)
RETURNING id, physician_code
"""

# 状态变更（调用数据库函数）
PHYSICIAN_CHANGE_STATUS = "SELECT fn_change_physician_status($1, $2, $3, $4)"

# 软删除
PHYSICIAN_SOFT_DELETE = """
UPDATE physician SET is_deleted = 1, updated_at = NOW(), updated_by = $2
WHERE id = $1 AND is_deleted = 0
"""

# 教育经历
EDUCATION_INSERT = """
INSERT INTO physician_education (
    physician_id, education_level, school, major, degree,
    start_date, graduate_date, is_primary
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
RETURNING id
"""
EDUCATION_UPDATE = """
UPDATE physician_education
SET education_level=$2, school=$3, major=$4, degree=$5,
    start_date=$6, graduate_date=$7, is_primary=$8, updated_at=NOW()
WHERE id=$1 AND physician_id=$9 AND is_deleted=0
RETURNING id
"""
EDUCATION_SOFT_DELETE = """
UPDATE physician_education SET is_deleted=1, updated_at=NOW()
WHERE id=$1 AND physician_id=$2 AND is_deleted=0
"""

# 自动工号
PHYSICIAN_GENERATE_CODE = "SELECT fn_generate_physician_code()"

# 导出（不分页，限制最大 5000 行）
PHYSICIAN_EXPORT_SELECT = """
SELECT physician_code, practitioner_no, name, gender,
       dept_name, title_code, title_name, practice_category, practice_scope,
       practice_location, physician_status, hire_date, leave_date
FROM v_physician_profile
WHERE 1=1
"""
PHYSICIAN_EXPORT_LIMIT = " LIMIT 5000"
