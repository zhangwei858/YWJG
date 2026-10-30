"""MDT 会诊相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。"""
from __future__ import annotations

# =====================================================
# 查询
# =====================================================
MDT_LIST_SELECT = """
SELECT c.id, c.mdt_no, c.title, c.disease_diag,
       c.apply_dept_id, d.dept_name AS apply_dept_name,
       c.applicant_id, u.real_name AS applicant_name,
       c.scheduled_time, c.location, c.status,
       c.created_at
FROM t_admin_mdt c
LEFT JOIN `public`.`department` d ON c.apply_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.applicant_id = u.id
WHERE c.is_deleted = 0
"""

MDT_COUNT_SELECT = """
SELECT COUNT(*) FROM t_admin_mdt c
WHERE c.is_deleted = 0
"""

MDT_GET = """
SELECT c.id, c.mdt_no, c.title, c.disease_diag,
       c.apply_dept_id, d.dept_name AS apply_dept_name,
       c.applicant_id, u.real_name AS applicant_name,
       c.scheduled_time, c.actual_time, c.location,
       c.status, c.conclusion, c.follow_up_plan,
       c.created_by, c.updated_by,
       c.created_at, c.updated_at, c.org_id
FROM t_admin_mdt c
LEFT JOIN `public`.`department` d ON c.apply_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON c.applicant_id = u.id
WHERE c.id = $1 AND c.is_deleted = 0
"""

MDT_MEMBERS = """
SELECT m.id, m.mdt_consultation_id, m.physician_id,
       p.name AS physician_name, p.practitioner_no,
       m.dept_id, md.dept_name AS dept_name,
       m.role, m.opinions, m.confirmed_at, m.created_at
FROM t_admin_mdt_member m
LEFT JOIN t_admin_physician p ON m.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` md ON m.dept_id = md.id AND md.is_deleted = 0
WHERE m.mdt_consultation_id = $1 AND m.is_deleted = 0
ORDER BY m.created_at
"""

# =====================================================
# 条件片段（service 层动态拼接）
# =====================================================
MDT_FILTER_STATUS = " AND c.status = $%d "
MDT_FILTER_DEPT = " AND c.apply_dept_id = $%d "
MDT_FILTER_KEYWORD = " AND (c.title LIKE $%d OR c.disease_diag LIKE $%d) "
MDT_ORDER = " ORDER BY c.created_at DESC "
MDT_LIMIT = " LIMIT $%d OFFSET $%d "

# =====================================================
# 写入
# =====================================================
MDT_INSERT = """
INSERT INTO t_admin_mdt (
    mdt_no, title, disease_diag, apply_dept_id, applicant_id,
    consult_purpose, scheduled_time, location, status, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 0, $9, $10)
"""

# 完成会诊（P1-5 乐观锁：仅"已确认(3)"可完成；P1-1D：org 归属守卫）
MDT_UPDATE = """
UPDATE t_admin_mdt
SET status = $2, conclusion = $3, follow_up_plan = $4,
    updated_by = $5, updated_at = NOW()
WHERE id = $1 AND status = 3 AND (org_id = $6 OR org_id IS NULL)
"""

MDT_MEMBER_INSERT = """
INSERT INTO t_admin_mdt_member (
    mdt_consultation_id, physician_id, dept_id, role, opinions
) VALUES ($1, $2, $3, $4, $5)
"""

MDT_GENERATE_NO = "SELECT `public`.`fn_generate_mdt_no`()"
