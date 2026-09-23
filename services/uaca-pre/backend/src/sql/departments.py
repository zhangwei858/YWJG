"""科室相关原生 SQL。"""
from __future__ import annotations

DEPARTMENT_ALL = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM department
WHERE is_deleted = 0
ORDER BY sort_order, id
"""

DEPARTMENT_GET = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM department
WHERE id = $1 AND is_deleted = 0
"""

DEPARTMENT_PHYSICIAN_COUNT = """
SELECT COUNT(*) FROM `admin`.t_admin_physician WHERE dept_id = $1 AND is_deleted = 0
"""
