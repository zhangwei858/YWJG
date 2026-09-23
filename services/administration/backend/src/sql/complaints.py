"""医疗纠纷相关原生 SQL 语句。"""
from __future__ import annotations

# 列表（分页）
COMPLAINT_LIST = """
SELECT
    c.id,
    c.complaint_no,
    c.title,
    c.complainant_name,
    c.complaint_type,
    c.severity_level,
    c.status,
    c.dept_id,
    c.involved_physician_id,
    d.dept_name AS dept_name,
    p.name AS physician_name,
    u.real_name AS handler_name,
    c.created_at
FROM t_admin_complaint c
LEFT JOIN `public`.`department` d ON c.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p ON c.involved_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.handler_id = u.id AND u.is_deleted = 0
WHERE c.is_deleted = 0
%(where)s
ORDER BY c.created_at DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

# 总数
COMPLAINT_COUNT = """
SELECT COUNT(*) FROM t_admin_complaint c
WHERE c.is_deleted = 0
%(where)s
"""

# 详情（含基本信息 + 处理人/科室/医师名）
COMPLAINT_GET = """
SELECT
    c.*,
    d.dept_name AS dept_name,
    p.name AS physician_name,
    u.real_name AS handler_name,
    u2.real_name AS created_by_name,
    u3.real_name AS updated_by_name
FROM t_admin_complaint c
LEFT JOIN `public`.`department` d ON c.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p ON c.involved_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.handler_id = u.id AND u.is_deleted = 0
LEFT JOIN `public`.`sys_user` u2 ON c.created_by = u2.id AND u2.is_deleted = 0
LEFT JOIN `public`.`sys_user` u3 ON c.updated_by = u3.id AND u3.is_deleted = 0
WHERE c.id = $1 AND c.is_deleted = 0
"""

# 转办记录列表
COMPLAINT_TRANSFERS = """
SELECT
    t.id,
    t.complaint_id,
    t.from_dept_id,
    t.to_dept_id,
    t.to_handler_id,
    t.reason,
    t.transferred_by,
    t.transferred_at,
    d_from.dept_name AS from_dept_name,
    d_to.dept_name AS to_dept_name,
    u_handler.real_name AS to_handler_name,
    u_transferred.real_name AS transferred_by_name
FROM t_admin_complaint_xfer t
LEFT JOIN `public`.`department` d_from ON t.from_dept_id = d_from.id AND d_from.is_deleted = 0
LEFT JOIN `public`.`department` d_to ON t.to_dept_id = d_to.id AND d_to.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_handler ON t.to_handler_id = u_handler.id AND u_handler.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_transferred ON t.transferred_by = u_transferred.id AND u_transferred.is_deleted = 0
WHERE t.complaint_id = $1 AND t.is_deleted = 0
ORDER BY t.transferred_at ASC
"""
