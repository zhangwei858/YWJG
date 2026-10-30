"""医师考核相关原生 SQL 语句。"""
from __future__ import annotations

ASSESSMENT_LIST = """
SELECT
    a.id, a.physician_id, a.assessment_period, a.assessment_type,
    a.clinical_skills, a.medical_quality, a.teaching_score,
    a.research_score, a.ethics_score, a.overall_score,
    a.assessment_result, a.comment, a.assessor_id, a.created_by,
    a.created_at,
    p.name AS physician_name,
    u_assess.real_name AS assessor_name,
    u_create.real_name AS created_by_name
FROM t_admin_phys_assess a
LEFT JOIN t_admin_physician p ON a.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_assess ON a.assessor_id = u_assess.id AND u_assess.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_create ON a.created_by = u_create.id AND u_create.is_deleted = 0
%(where)s
ORDER BY a.created_at DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

ASSESSMENT_COUNT = """
SELECT COUNT(*) FROM t_admin_phys_assess a
%(where)s
"""

ASSESSMENT_BY_PHYSICIAN = """
SELECT
    a.id, a.physician_id, a.assessment_period, a.assessment_type,
    a.clinical_skills, a.medical_quality, a.teaching_score,
    a.research_score, a.ethics_score, a.overall_score,
    a.assessment_result, a.comment, a.assessor_id, a.created_by,
    a.created_at,
    p.name AS physician_name,
    u_assess.real_name AS assessor_name,
    u_create.real_name AS created_by_name
FROM t_admin_phys_assess a
LEFT JOIN t_admin_physician p ON a.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_assess ON a.assessor_id = u_assess.id AND u_assess.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_create ON a.created_by = u_create.id AND u_create.is_deleted = 0
WHERE a.physician_id = $1 AND a.is_deleted = 0
ORDER BY a.created_at DESC
"""

ASSESSMENT_SUMMARY = """
SELECT
    physician_id,
    assessment_type,
    AVG(overall_score) AS avg_overall_score,
    COUNT(*) AS total_records
FROM t_admin_phys_assess
WHERE is_deleted = 0
  AND physician_id = $1
  AND assessment_type = $2
GROUP BY physician_id, assessment_type
"""

# =====================================================
# 写入
# =====================================================
ASSESSMENT_PHYSICIAN_EXIST_GET = "SELECT id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0"

ASSESSMENT_INSERT = """
INSERT INTO t_admin_phys_assess (
    physician_id, assessment_type, assessment_period,
    clinical_skills, medical_quality, teaching_score,
    research_score, ethics_score, overall_score,
    assessment_result, comment, assessor_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
"""

ASSESSMENT_GET = """
SELECT
    a.id, a.physician_id, a.assessment_period, a.assessment_type,
    a.clinical_skills, a.medical_quality, a.teaching_score,
    a.research_score, a.ethics_score, a.overall_score,
    a.assessment_result, a.comment, a.assessor_id, a.created_by,
    a.created_at,
    p.name AS physician_name,
    u_assess.real_name AS assessor_name,
    u_create.real_name AS created_by_name
FROM t_admin_phys_assess a
LEFT JOIN t_admin_physician p ON a.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_assess ON a.assessor_id = u_assess.id AND u_assess.is_deleted = 0
LEFT JOIN `public`.`sys_user` u_create ON a.created_by = u_create.id AND u_create.is_deleted = 0
WHERE a.id = $1 AND a.is_deleted = 0
"""
