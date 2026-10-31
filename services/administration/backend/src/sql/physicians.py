"""医师相关原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护。
查询逻辑直接从底层表 JOIN 组装，不再依赖数据库视图。
"""
from __future__ import annotations

from datetime import date
from typing import Any

# =====================================================
# 查询：列表基础
# =====================================================
PHYSICIAN_LIST_SELECT = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.title_code, p.title_name, p.practice_category, p.practice_scope,
       p.practice_location, p.photo_url, p.status AS physician_status,
       p.hire_date, p.leave_date,
       d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
       (SELECT COUNT(*) FROM t_admin_credential c
        WHERE c.physician_id = p.id AND c.status = 1 AND c.is_deleted = 0
       ) AS active_credential_count,
       (SELECT COUNT(*) FROM t_admin_phys_title_log l
        WHERE l.physician_id = p.id
          AND YEAR(l.created_at) = YEAR(CURRENT_DATE)
          AND l.is_deleted = 0
       ) AS title_change_count_this_year,
       p.created_at, p.updated_at, p.org_id
FROM t_admin_physician p
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.is_deleted = 0
"""

PHYSICIAN_COUNT_SELECT = """
SELECT COUNT(*) FROM t_admin_physician p
WHERE p.is_deleted = 0
"""

PHYSICIAN_ORDER = " ORDER BY created_at DESC "

# =====================================================
# 详情
# =====================================================
PHYSICIAN_DETAIL = """
SELECT p.id, p.physician_code, p.practitioner_no, p.name, p.gender,
       p.birth_date, p.id_card_encrypted, p.phone_encrypted,
       p.dept_id, d.dept_code, d.dept_name,
       p.title_code, p.title_name, p.practice_category, p.practice_scope,
       p.practice_location, p.photo_url, p.status, p.hire_date, p.leave_date,
       p.created_at, p.updated_at, p.org_id
FROM t_admin_physician p
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.id = $1 AND p.is_deleted = 0
"""

EDUCATION_LIST_BY_PHYSICIAN = """
SELECT id, physician_id, education_level, school, major, degree,
       start_date, graduate_date, is_primary, created_at, updated_at
FROM t_admin_phys_edu
WHERE physician_id = $1 AND is_deleted = 0
ORDER BY is_primary DESC, graduate_date DESC
"""

EDUCATION_GET = """
SELECT id, physician_id, education_level, school, major, degree,
       start_date, graduate_date, is_primary, created_at, updated_at
FROM t_admin_phys_edu
WHERE id = $1 AND physician_id = $2 AND is_deleted = 0
"""

# 唯一性校验
PHYSICIAN_EXISTS_BY_CODE = """
SELECT id FROM t_admin_physician WHERE physician_code = $1 AND is_deleted = 0
"""
PHYSICIAN_EXISTS_BY_PRACTITIONER = """
SELECT id FROM t_admin_physician WHERE practitioner_no = $1 AND is_deleted = 0
"""

# =====================================================
# 写入
# =====================================================
PHYSICIAN_INSERT = """
INSERT INTO t_admin_physician (
    physician_code, practitioner_no, name, gender, birth_date,
    id_card_encrypted, phone_encrypted, dept_id, title_code, title_name,
    practice_category, practice_scope, practice_location, photo_url,
    status, hire_date, created_by, updated_by, org_id
) VALUES (
    $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
    $11, $12, $13, $14, $15, $16, $17, $18, $19
)
"""

# 状态变更（调用数据库函数）
PHYSICIAN_CHANGE_STATUS = "SELECT `public`.`fn_change_physician_status`($1, $2, $3, $4)"

# 软删除（P1-1D：org 归属守卫，0 行由 service 区分 404/403/409）
PHYSICIAN_SOFT_DELETE = """
UPDATE t_admin_physician SET is_deleted = 1, updated_at = NOW(), updated_by = $2
WHERE id = $1 AND is_deleted = 0 AND (org_id = $3 OR org_id IS NULL)
"""

# 教育经历
EDUCATION_INSERT = """
INSERT INTO t_admin_phys_edu (
    physician_id, education_level, school, major, degree,
    start_date, graduate_date, is_primary
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
"""
EDUCATION_UPDATE = """
UPDATE t_admin_phys_edu
SET education_level=$2, school=$3, major=$4, degree=$5,
    start_date=$6, graduate_date=$7, is_primary=$8, updated_at=NOW()
WHERE id=$1 AND physician_id=$9 AND is_deleted=0
"""
EDUCATION_SOFT_DELETE = """
UPDATE t_admin_phys_edu SET is_deleted=1, updated_at=NOW()
WHERE id=$1 AND physician_id=$2 AND is_deleted=0
"""

# =====================================================
# 单行读取（归属校验 / 乐观锁重查 / 职称变更前置）
# =====================================================
PHYSICIAN_GET_ACCESS = "SELECT id, org_id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0"

# 乐观锁 0 行重查（P1-5：区分 404/403/409）
PHYSICIAN_GET_ORG = "SELECT org_id FROM t_admin_physician WHERE id = $1"

PHYSICIAN_GET_ORG_STATUS = "SELECT id, org_id, status FROM t_admin_physician WHERE id = $1 AND is_deleted = 0"

PHYSICIAN_GET_TITLE = "SELECT id, org_id, title_code, title_name FROM t_admin_physician WHERE id = $1 AND is_deleted = 0"

# 今年职称变更次数（ADMIN-022：详情页口径与列表 SQL 一致）
TITLE_LOG_COUNT_YEAR = """
        SELECT COUNT(*) FROM t_admin_phys_title_log
        WHERE physician_id = $1
          AND YEAR(created_at) = YEAR(CURRENT_DATE)
          AND is_deleted = 0
        """

# 科室存在性校验
DEPARTMENT_EXISTS = "SELECT id FROM `public`.`department` WHERE id = $1 AND is_deleted = 0"

# Excel 批量导入插入（单事务整体写入，工号自动生成、状态固定在职）
PHYSICIAN_IMPORT_INSERT = """
                        INSERT INTO t_admin_physician (
                            physician_code, practitioner_no, name, gender, birth_date,
                            dept_id, title_code, title_name, practice_scope,
                            status, hire_date, created_by, updated_by, org_id
                        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                        """


# =====================================================
# Builder：列表过滤 / 更新语句渲染
# =====================================================
def build_list_filter(*, org_id: int | None = None, keyword: str | None = None,
                      dept_id: int | None = None, title_code: str | None = None,
                      status: int | None = None) -> tuple[str, list[Any]]:
    """构造医师列表 WHERE 追加条件与有序参数（列表/导出共用同一套条件）。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（p.org_id = $n OR p.org_id IS NULL）。
        keyword: 关键词，真值时对姓名/工号/执业证号做 LIKE 过滤（三个占位符共用同一参数）。
        dept_id: 科室 ID，非 None 时过滤。
        title_code: 职称代码，真值时过滤。
        status: 状态，非 None 时过滤。

    Returns:
        (where 追加子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = ""
    args: list[Any] = []
    idx = 1

    # 机构隔离
    if org_id is not None:
        where += f" AND (p.org_id = ${idx} OR p.org_id IS NULL) "
        args.append(org_id)
        idx += 1

    if keyword:
        # 注意：三个 LIKE 共用同一个参数（同名占位）
        where += f" AND (name LIKE ${idx} OR physician_code LIKE ${idx} OR practitioner_no LIKE ${idx}) "
        args.append(f"%{keyword}%")
        idx += 1

    if dept_id is not None:
        where += f" AND dept_id = ${idx} "
        args.append(dept_id)
        idx += 1
    if title_code:
        where += f" AND title_code = ${idx} "
        args.append(title_code)
        idx += 1
    if status is not None:
        where += f" AND p.status = ${idx} "
        args.append(status)
        idx += 1
    return where, args


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染医师分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 追加子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return (
        PHYSICIAN_LIST_SELECT
        + where
        + PHYSICIAN_ORDER
        + f" LIMIT ${limit_idx} OFFSET ${offset_idx}"
    )


def build_update(*, operator_id: int, name: str | None = None,
                 gender: int | None = None, birth_date: date | None = None,
                 dept_id: int | None = None, title_code: str | None = None,
                 title_name: str | None = None,
                 practice_category: str | None = None,
                 practice_scope: str | None = None,
                 practice_location: str | None = None,
                 photo_url: str | None = None, hire_date: date | None = None,
                 phone_encrypted: str | None = None,
                 id_card_encrypted: str | None = None) -> tuple[str, list[Any]] | None:
    """渲染医师更新 SQL 与有序参数。

    Args:
        operator_id: 操作人 ID（updated_by 占位符）。
        name/gender/birth_date/dept_id/title_code/title_name/practice_category/
            practice_scope/practice_location/photo_url/hire_date: 基础字段，
            非 None 时按固定列序进入 SET 子句。
        phone_encrypted: 手机号密文，非 None 时更新。
        id_card_encrypted: 身份证密文，非 None 时更新。

    Returns:
        (UPDATE 语句, 参数列表)；调用方须依次追加 (id, org_id) 两个实参。
        无任何可更新字段时返回 None。
    """
    fields: list[str] = []
    params: list[Any] = []
    idx = 1

    field_map = {
        "name": name,
        "gender": gender,
        "birth_date": birth_date,
        "dept_id": dept_id,
        "title_code": title_code,
        "title_name": title_name,
        "practice_category": practice_category,
        "practice_scope": practice_scope,
        "practice_location": practice_location,
        "photo_url": photo_url,
        "hire_date": hire_date,
    }
    for fname, val in field_map.items():
        if val is not None:
            fields.append(f"{fname} = ${idx}")
            params.append(val)
            idx += 1
    if phone_encrypted is not None:
        fields.append(f"phone_encrypted = ${idx}")
        params.append(phone_encrypted)
        idx += 1
    if id_card_encrypted is not None:
        fields.append(f"id_card_encrypted = ${idx}")
        params.append(id_card_encrypted)
        idx += 1

    if not fields:
        return None

    # P1-1D：UPDATE 追加 org 归属守卫（authoritative，防 SELECT/UPDATE 间隙越权）
    sql_text = (
        f"UPDATE t_admin_physician SET {', '.join(fields)}, updated_at = NOW(), "
        f"updated_by = ${idx} WHERE id = ${idx + 1} AND is_deleted = 0 "
        f"AND (org_id = ${idx + 2} OR org_id IS NULL)"
    )
    params.append(operator_id)
    return sql_text, params

# 自动工号
PHYSICIAN_GENERATE_CODE = "SELECT `public`.`fn_generate_physician_code`()"

# 导出（不分页，限制最大 5000 行）
PHYSICIAN_EXPORT_SELECT = """
SELECT p.physician_code, p.practitioner_no, p.name, p.gender,
       d.dept_name, p.title_code, p.title_name,
       p.practice_category, p.practice_scope,
       p.practice_location, p.status AS physician_status,
       p.hire_date, p.leave_date
FROM t_admin_physician p
LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.is_deleted = 0
"""
PHYSICIAN_EXPORT_LIMIT = " LIMIT 5000"
