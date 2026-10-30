"""科室相关原生 SQL。"""
from __future__ import annotations

# 全部科室（用于构造树）。$1=org_id，传 None 表示超管/无机构上下文 → 全部可见
DEPARTMENT_ALL = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM `public`.`department`
WHERE is_deleted = 0
  AND ($1 IS NULL OR org_id = $1 OR org_id IS NULL)
ORDER BY sort_order, id
"""

# 科室归属过滤（QUOTA-016）：$2 传 None 表示超管/无机构上下文，可见全部；
# 否则只允许本机构，org_id IS NULL 的行沿用列表接口既有的"全院共享"语义。
# 写成谓词内联在各语句里而不是拼串，避免同一条 SQL 在 get/list 两处口径漂移。
DEPARTMENT_GET = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM `public`.`department`
WHERE id = $1 AND is_deleted = 0
  AND ($2 IS NULL OR org_id = $2 OR org_id IS NULL)
"""


# 科室下医师列表
DEPARTMENT_PHYSICIAN_LIST = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.title_code, p.title_name, p.practice_scope, p.status, p.hire_date
FROM admin.t_admin_physician p
WHERE p.dept_id = $1 AND p.is_deleted = 0
ORDER BY p.title_code, p.name
"""

# 科室统计（直接聚合）。$1=org_id，同 DEPARTMENT_ALL 的归属口径
DEPARTMENT_SUMMARY = """
SELECT d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
       d.parent_id AS parent_dept_id,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1 AND p.is_deleted = 0)
           AS active_physician_count,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code IN ('071','072','073','081','082') AND p.is_deleted = 0)
           AS director_count,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code IN ('061','062') AND p.is_deleted = 0)
           AS attending_count,
       (SELECT COUNT(*) FROM admin.t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code IN ('051','052','053') AND p.is_deleted = 0)
           AS resident_count
FROM `public`.`department` d
WHERE d.is_deleted = 0
  AND ($1 IS NULL OR d.org_id = $1 OR d.org_id IS NULL)
ORDER BY d.dept_code
"""
