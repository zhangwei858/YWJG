"""职称变更记录 SQL。"""
from __future__ import annotations

# 创建职称变更申请
TITLE_LOG_INSERT = """
INSERT INTO t_admin_phys_title_log (
    physician_id, old_title_code, old_title_name,
    new_title_code, new_title_name, change_reason, status
) VALUES ($1, $2, $3, $4, $5, $6, 0)
RETURNING id
"""

# 列表
TITLE_LOG_LIST_BY_PHYSICIAN = """
SELECT id, physician_id, old_title_code, old_title_name,
       new_title_code, new_title_name, change_reason,
       approved_by, approved_at, status, created_at, updated_at
FROM t_admin_phys_title_log
WHERE physician_id = $1 AND is_deleted = 0
ORDER BY created_at DESC
"""

# 审核
TITLE_LOG_APPROVE = """
UPDATE t_admin_phys_title_log
SET status = 1, approved_by = $2, approved_at = NOW(), updated_at = NOW()
WHERE id = $1 AND status = 0 AND is_deleted = 0
RETURNING physician_id, new_title_code, new_title_name
"""

# 同步医师职称（审核通过后）
PHYSICIAN_UPDATE_TITLE = """
UPDATE t_admin_physician SET title_code=$2, title_name=$3, updated_at=NOW(), updated_by=$4
WHERE id=$1 AND is_deleted=0
"""
