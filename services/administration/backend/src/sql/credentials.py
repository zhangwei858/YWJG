"""资质授权相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

查询逻辑直接从底层表 JOIN 组装，不再依赖数据库视图。
"""
from __future__ import annotations

# =====================================================
# 到期预警列表
# =====================================================
CREDENTIAL_EXPIRY_LIST = """
SELECT c.id AS credential_id,
       c.physician_id,
       p.name AS physician_name,
       p.physician_code,
       d.dept_name,
       c.credential_type,
       c.credential_subtype,
       c.scope AS credential_scope,
       c.expiry_date,
       c.effective_date,
       DATEDIFF(c.expiry_date, CURRENT_DATE) AS days_remaining,
       CASE
           WHEN c.expiry_date < CURRENT_DATE THEN 0
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 7 DAY) THEN 1
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 30 DAY) THEN 2
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY) THEN 3
           ELSE NULL
       END AS alert_level,
       CASE
           WHEN c.expiry_date < CURRENT_DATE THEN '已过期'
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 7 DAY) THEN '紧急预警'
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 30 DAY) THEN '警告预警'
           WHEN c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY) THEN '提醒预警'
           ELSE NULL
       END AS alert_level_name
FROM t_admin_credential c
JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE c.status = 1 AND c.is_deleted = 0
  AND c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY)
"""

CREDENTIAL_EXPIRY_COUNT = """
SELECT COUNT(*) FROM t_admin_credential c
JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
WHERE c.status = 1 AND c.is_deleted = 0
  AND c.expiry_date <= DATE_ADD(CURRENT_DATE, INTERVAL 90 DAY)
"""

# =====================================================
# 资质类型配置（t_admin_cred_type）
# =====================================================
CRED_TYPE_LIST = """
SELECT id, type_code, type_name, parent_code, required_title,
       need_training, training_doc, validity_years, auto_expire,
       sort_order, is_active
FROM t_admin_cred_type
WHERE is_deleted = 0
ORDER BY sort_order, id
"""

CRED_TYPE_EXIST_BY_CODE = "SELECT id FROM t_admin_cred_type WHERE type_code = $1 AND is_deleted = 0"

CRED_TYPE_INSERT = """
INSERT INTO t_admin_cred_type (
    type_code, type_name, parent_code, required_title,
    need_training, training_doc, validity_years, auto_expire, sort_order
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
"""

CRED_TYPE_UPDATE = """
UPDATE t_admin_cred_type
SET type_name = COALESCE($2, type_name),
    required_title = COALESCE($3, required_title),
    need_training = COALESCE($4, need_training),
    training_doc = COALESCE($5, training_doc),
    validity_years = COALESCE($6, validity_years),
    auto_expire = COALESCE($7, auto_expire),
    sort_order = COALESCE($8, sort_order),
    is_active = COALESCE($9, is_active),
    updated_at = NOW()
WHERE type_code = $1 AND is_deleted = 0
"""
