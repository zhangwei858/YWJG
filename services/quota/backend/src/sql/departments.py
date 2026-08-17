"""科室相关原生 SQL。"""
from __future__ import annotations

# 全部科室（用于构造树）
DEPARTMENT_ALL = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM department
WHERE is_deleted = 0
  AND (org_id = $1 OR org_id IS NULL)
ORDER BY sort_order, id
"""

# 子树（含自身）
DEPARTMENT_SUBTREE = """
WITH RECURSIVE sub AS (
    SELECT id, dept_code, dept_name, parent_id, category, sort_order,
           contact_phone, contact_person, status, created_at, updated_at
    FROM department WHERE id = $1 AND is_deleted = 0
    UNION ALL
    SELECT d.id, d.dept_code, d.dept_name, d.parent_id, d.category, d.sort_order,
           d.contact_phone, d.contact_person, d.status, d.created_at, d.updated_at
    FROM department d JOIN sub s ON d.parent_id = s.id
    WHERE d.is_deleted = 0
)
SELECT * FROM sub ORDER BY sort_order, id
"""

DEPARTMENT_GET = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM department
WHERE id = $1 AND is_deleted = 0
"""

DEPARTMENT_EXISTS_BY_CODE = """
SELECT id FROM department WHERE dept_code = $1 AND is_deleted = 0
"""

DEPARTMENT_HAS_CHILDREN = """
SELECT EXISTS(SELECT 1 FROM department WHERE parent_id = $1 AND is_deleted = 0)
"""

DEPARTMENT_HAS_PHYSICIAN = """
SELECT EXISTS(SELECT 1 FROM admin.t_admin_physician WHERE dept_id = $1 AND is_deleted = 0)
"""

DEPARTMENT_INSERT = """
INSERT INTO department (
    dept_code, dept_name, parent_id, category, sort_order,
    contact_phone, contact_person, status, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
RETURNING id, dept_code, dept_name, parent_id, category, sort_order,
          contact_phone, contact_person, status, created_at, updated_at
"""

DEPARTMENT_UPDATE = """
UPDATE department
SET dept_name=$2, parent_id=$3, category=$4, sort_order=$5,
    contact_phone=$6, contact_person=$7, status=$8, updated_by=$9, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
RETURNING id, dept_code, dept_name, parent_id, category, sort_order,
          contact_phone, contact_person, status, created_at, updated_at
"""

DEPARTMENT_SOFT_DELETE = """
UPDATE department SET is_deleted=1, updated_by=$2, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
"""

# 科室下医师列表
DEPARTMENT_PHYSICIAN_LIST = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.title_code, p.title_name, p.practice_scope, p.status, p.hire_date
FROM admin.t_admin_physician p
WHERE p.dept_id = $1 AND p.is_deleted = 0
ORDER BY p.title_code, p.name
"""

# 科室统计（直接聚合）
DEPARTMENT_SUMMARY = """
SELECT d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
       d.parent_id AS parent_dept_id,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1 AND p.is_deleted = 0)
           AS active_physician_count,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code = ANY(ARRAY['071','072','073','081','082']) AND p.is_deleted = 0)
           AS director_count,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code = ANY(ARRAY['061','062']) AND p.is_deleted = 0)
           AS attending_count,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code = ANY(ARRAY['051','052','053']) AND p.is_deleted = 0)
           AS resident_count
FROM department d
WHERE d.is_deleted = 0
ORDER BY d.dept_code
"""
