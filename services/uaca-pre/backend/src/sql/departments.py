"""科室相关原生 SQL。

P3（2026-10-28 审核）：department 归 administration 所有（约定 2.2），
非自有表一律 `public`.`表名` 全限定引用，显式表达跨域只读依赖。
"""
from __future__ import annotations

DEPARTMENT_ALL = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM `public`.`department`
WHERE is_deleted = 0
ORDER BY sort_order, id
"""

DEPARTMENT_GET = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM `public`.`department`
WHERE id = $1 AND is_deleted = 0
"""

DEPARTMENT_PHYSICIAN_COUNT = """
SELECT COUNT(*) FROM `admin`.t_admin_physician WHERE dept_id = $1 AND is_deleted = 0
"""

# UACA-026：一次聚合取医师计数（关联子查询避免 N+1），并支持机构过滤（$1 为空时不过滤）
DEPARTMENT_ALL_WITH_COUNT = """
SELECT d.id, d.dept_code, d.dept_name, d.parent_id, d.category, d.sort_order,
       d.contact_phone, d.contact_person, d.status, d.created_at, d.updated_at,
       (SELECT COUNT(*) FROM `admin`.t_admin_physician p
         WHERE p.dept_id = d.id AND p.is_deleted = 0) AS physician_count
FROM `public`.`department` d
WHERE d.is_deleted = 0 AND ($1 IS NULL OR d.org_id IS NULL OR d.org_id = $1)
ORDER BY d.sort_order, d.id
"""
