"""科室相关原生 SQL。"""
from __future__ import annotations

# 全部科室（用于构造树）。$1=org_id，None 表示无机构上下文（超管）→ 全部可见
DEPARTMENT_ALL = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM `public`.`department`
WHERE is_deleted = 0
  AND ($1 IS NULL OR org_id = $1 OR org_id IS NULL)
ORDER BY sort_order, id
"""

# 子树（含自身）——也用于父子环路检测。$2=org_id，口径同 DEPARTMENT_ALL
DEPARTMENT_SUBTREE = """
WITH RECURSIVE sub AS (
    SELECT id, dept_code, dept_name, parent_id, category, sort_order,
           contact_phone, contact_person, status, created_at, updated_at
    FROM `public`.`department`
    WHERE id = $1 AND is_deleted = 0
      AND ($2 IS NULL OR org_id = $2 OR org_id IS NULL)
    UNION ALL
    SELECT d.id, d.dept_code, d.dept_name, d.parent_id, d.category, d.sort_order,
           d.contact_phone, d.contact_person, d.status, d.created_at, d.updated_at
    FROM `public`.`department` d JOIN sub s ON d.parent_id = s.id
    WHERE d.is_deleted = 0
)
SELECT * FROM sub ORDER BY sort_order, id
"""

# 归属过滤内联在 get/update/delete 三处，避免口径漂移（QUOTA-016：只认 id 会跨机构读写删）
DEPARTMENT_GET = """
SELECT id, dept_code, dept_name, parent_id, category, sort_order,
       contact_phone, contact_person, status, created_at, updated_at
FROM `public`.`department`
WHERE id = $1 AND is_deleted = 0
  AND ($2 IS NULL OR org_id = $2 OR org_id IS NULL)
"""

DEPARTMENT_EXISTS_BY_CODE = """
SELECT id FROM `public`.`department` WHERE dept_code = $1 AND is_deleted = 0
"""

DEPARTMENT_HAS_CHILDREN = """
SELECT EXISTS(SELECT 1 FROM `public`.`department`
              WHERE parent_id = $1 AND is_deleted = 0
                AND ($2 IS NULL OR org_id = $2 OR org_id IS NULL))
"""

DEPARTMENT_HAS_PHYSICIAN = """
SELECT EXISTS(SELECT 1 FROM t_admin_physician WHERE dept_id = $1 AND is_deleted = 0)
"""

DEPARTMENT_INSERT = """
INSERT INTO `public`.`department` (
    dept_code, dept_name, parent_id, category, sort_order,
    contact_phone, contact_person, status, org_id, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
"""

# PUT 是部分更新：SET 按请求实际出现的列动态拼（QUOTA-004：全列 SET 直传 None 会 1048 冒 500）
DEPARTMENT_REQUIRED_FIELDS = ("dept_name", "category", "sort_order", "status")
DEPARTMENT_OPTIONAL_FIELDS = ("parent_id", "contact_phone", "contact_person")
DEPARTMENT_UPDATABLE = DEPARTMENT_REQUIRED_FIELDS + DEPARTMENT_OPTIONAL_FIELDS


def build_update(dept_id: int, fields: dict, org_id, operator_id: int) -> tuple[str, list]:
    """按请求实际出现的列拼 UPDATE，返回 (SQL, 实参)；未出现的列保持原值。"""
    cols = [c for c in DEPARTMENT_UPDATABLE if c in fields]
    set_clause = ", ".join(f"{c}=${3 + i}" for i, c in enumerate(cols))
    values = [fields[c] for c in cols]
    holder = len(values)
    sql = (
        "UPDATE `public`.`department` SET "
        + set_clause
        + f", updated_by=${holder + 1}, updated_at=NOW() "
        + "WHERE id=$1 AND is_deleted=0 "
        + "AND ($2 IS NULL OR org_id = $2 OR org_id IS NULL)"
    )
    return sql, [dept_id, org_id] + values + [operator_id]


# 软删：$1=dept_id、$2=org_id、$3=operator_id
DEPARTMENT_SOFT_DELETE = """
UPDATE `public`.`department` SET is_deleted=1, updated_by=$3, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
  AND ($2 IS NULL OR org_id = $2 OR org_id IS NULL)
"""

# 科室下医师列表
DEPARTMENT_PHYSICIAN_LIST = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.title_code, p.title_name, p.practice_scope, p.status, p.hire_date
FROM t_admin_physician p
WHERE p.dept_id = $1 AND p.is_deleted = 0
ORDER BY p.title_code, p.name
"""

# 科室统计（直接聚合，不再依赖视图）。$1=org_id，口径同 DEPARTMENT_ALL
DEPARTMENT_SUMMARY = """
SELECT d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
       d.parent_id AS parent_dept_id,
       (SELECT COUNT(*) FROM t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1 AND p.is_deleted = 0)
           AS active_physician_count,
       (SELECT COUNT(*) FROM t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code IN ('071','072','073','081','082') AND p.is_deleted = 0)
           AS director_count,
       (SELECT COUNT(*) FROM t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code IN ('061','062') AND p.is_deleted = 0)
           AS attending_count,
       (SELECT COUNT(*) FROM t_admin_physician p WHERE p.dept_id = d.id AND p.status = 1
        AND p.title_code IN ('051','052','053') AND p.is_deleted = 0)
           AS resident_count
FROM `public`.`department` d
WHERE d.is_deleted = 0
  AND ($1 IS NULL OR d.org_id = $1 OR d.org_id IS NULL)
ORDER BY d.dept_code
"""
