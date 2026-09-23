"""委员会及委员会会议相关原生 SQL 语句。"""
from __future__ import annotations

COMMITTEE_LIST = """
SELECT c.id, c.committee_code, c.committee_name, c.committee_type,
       c.description, c.chair_id, c.meeting_cycle, c.quorum_count,
       c.status, c.created_at,
       p.name AS chair_name
FROM t_admin_committee c
LEFT JOIN t_admin_physician p ON c.chair_id = p.id AND p.is_deleted = 0
WHERE c.is_deleted = 0
%(where)s
ORDER BY c.created_at DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

COMMITTEE_COUNT = """
SELECT COUNT(*) FROM t_admin_committee c
WHERE c.is_deleted = 0
%(where)s
"""

COMMITTEE_DETAIL = """
SELECT c.*, p.name AS chair_name
FROM t_admin_committee c
LEFT JOIN t_admin_physician p ON c.chair_id = p.id AND p.is_deleted = 0
WHERE c.id = $1 AND c.is_deleted = 0
"""

MEETING_LIST = """
SELECT m.id, m.committee_id, m.meeting_no, m.title, m.meeting_date,
       m.meeting_type, m.location, m.agenda, m.decisions,
       m.status AS meeting_status, m.created_at,
       c.committee_name,
       u.real_name AS creator_name
FROM t_admin_committee_meet m
JOIN t_admin_committee c ON m.committee_id = c.id AND c.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON m.created_by = u.id AND u.is_deleted = 0
WHERE m.is_deleted = 0 AND m.committee_id = $1
%(where)s
ORDER BY m.meeting_date DESC
LIMIT %(page_size)s OFFSET %(offset)s
"""

MEETING_COUNT = """
SELECT COUNT(*) FROM t_admin_committee_meet m
WHERE m.is_deleted = 0 AND m.committee_id = $1
%(where)s
"""

MEETING_DETAIL = """
SELECT m.*, c.committee_name, u.real_name AS creator_name
FROM t_admin_committee_meet m
JOIN t_admin_committee c ON m.committee_id = c.id AND c.is_deleted = 0
LEFT JOIN `public`.`sys_user` u ON m.created_by = u.id AND u.is_deleted = 0
WHERE m.id = $1 AND m.is_deleted = 0
"""
