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
