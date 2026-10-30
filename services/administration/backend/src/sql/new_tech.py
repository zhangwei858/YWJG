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

# =====================================================
# 写入 / 状态流转
# =====================================================
# 申请编号序列（原子递增，防并发撞号 ADMIN-015）
TECH_SEQ_NEXT = "SELECT `public`.`fn_nextval`('admin.seq_new_tech_no')"

TECH_INSERT = """
INSERT INTO t_admin_new_tech (
    apply_no, title, tech_category, apply_physician_id, dept_id,
    tech_description, literature_ref, risk_assessment,
    expected_benefit, status, created_by, updated_by, org_id
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 0, $10, $11, $12)
"""

TECH_EXIST_GET = "SELECT id, org_id, status FROM t_admin_new_tech WHERE id = $1 AND is_deleted = 0"

TECH_ORG_STATUS_GET = "SELECT org_id, status FROM t_admin_new_tech WHERE id = $1"

# P1-5 同口径：并发流转乐观锁——仅允许从校验通过的前置状态流转；P1-1D：org 归属守卫
TECH_STATUS_UPDATE = """
UPDATE t_admin_new_tech
SET status = $2,
    approved_by = COALESCE($3, approved_by),
    committee_opinion = COALESCE($4, committee_opinion),
    approved_at = CASE WHEN $2 IN (2, 3) THEN NOW() ELSE approved_at END,
    updated_by = $5, updated_at = NOW()
WHERE id = $1 AND status = $6 AND (org_id = $7 OR org_id IS NULL)
"""
