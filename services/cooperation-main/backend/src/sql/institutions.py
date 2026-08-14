"""医疗机构相关原生 SQL。"""
from __future__ import annotations

# 机构列表（含用户数量统计）
INSTITUTION_LIST = """
SELECT i.id, i.org_code, i.org_name, i.org_level, i.org_type,
       i.bed_count, i.contact_phone, i.address, i.logo_url,
       i.status, i.created_at, i.updated_at,
       COUNT(DISTINCT u.id) FILTER (WHERE u.is_deleted = 0) AS user_count
FROM institution i
LEFT JOIN sys_user u ON u.org_id = i.id AND u.is_deleted = 0
WHERE i.is_deleted = 0
GROUP BY i.id
ORDER BY i.id
"""

INSTITUTION_GET = """
SELECT id, org_code, org_name, org_level, org_type,
       bed_count, contact_phone, address, logo_url,
       status, created_at, updated_at
FROM institution
WHERE id = $1 AND is_deleted = 0
"""

INSTITUTION_EXISTS_BY_CODE = """
SELECT id FROM institution WHERE org_code = $1 AND is_deleted = 0
"""

INSTITUTION_INSERT = """
INSERT INTO institution (
    org_code, org_name, org_level, org_type, bed_count,
    contact_phone, address, logo_url, status, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
RETURNING id, org_code, org_name, org_level, org_type,
          bed_count, contact_phone, address, logo_url, status, created_at, updated_at
"""

INSTITUTION_UPDATE = """
UPDATE institution
SET org_name=$2, org_level=$3, org_type=$4, bed_count=$5,
    contact_phone=$6, address=$7, logo_url=$8, status=$9,
    updated_by=$10, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
RETURNING id, org_code, org_name, org_level, org_type,
          bed_count, contact_phone, address, logo_url, status, created_at, updated_at
"""

INSTITUTION_SOFT_DELETE = """
UPDATE institution SET is_deleted=1, updated_by=$2, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
"""
