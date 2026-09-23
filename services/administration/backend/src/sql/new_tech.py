"""新技术准入相关原生 SQL 语句。"""
from __future__ import annotations

TECH_LIST = """
SELECT t.id, t.apply_no, t.title, t.tech_category, t.apply_physician_id,
       t.dept_id, t.status, t.created_at, t.approved_at,
       p.name AS physician_name, d.dept_name
FROM t_admin_new_tech t
LEFT JOIN t_admin_physician p ON t.apply_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON t.dept_id = d.id AND d.is_deleted = 0
WHERE t.is_deleted = 0
%(where)s
ORDER BY t.created_at DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

TECH_COUNT = """
SELECT COUNT(*) FROM t_admin_new_tech t
WHERE t.is_deleted = 0
%(where)s
"""

TECH_DETAIL = """
SELECT t.*,
       p.name AS physician_name,
       d.dept_name,
       u.created_by_name,
       u2.real_name AS approved_by_name
FROM t_admin_new_tech t
LEFT JOIN t_admin_physician p ON t.apply_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON t.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN (
    SELECT id, real_name AS created_by_name FROM `public`.`sys_user` WHERE is_deleted = 0
) u ON t.created_by = u.id
LEFT JOIN `public`.`sys_user` u2 ON t.approved_by = u2.id AND u2.is_deleted = 0
WHERE t.id = $1 AND t.is_deleted = 0
"""

TECH_EXISTS_CODE = """
SELECT COUNT(*) FROM t_admin_new_tech WHERE apply_no = $1 AND is_deleted = 0
"""
