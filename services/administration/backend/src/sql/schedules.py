"""排班管理原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
冲突检测/软删行复活等写路径语句含状态条件，搬移时逐字保留。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询：列表 / 我的排班
# =====================================================
SCHEDULE_COUNT = """
SELECT COUNT(*) FROM t_admin_schedule s
LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
%(where)s
"""

SCHEDULE_LIST = """
SELECT s.id, s.physician_id, s.dept_id, s.schedule_date, s.shift_type,
       s.status, s.substitute_id, s.remark, s.created_at,
       p.name AS physician_name, p.physician_code,
       d.dept_name, p2.name AS substitute_name
FROM t_admin_schedule s
LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN `public`.`department` d ON s.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p2 ON s.substitute_id = p2.id AND p2.is_deleted = 0
%(where)s
ORDER BY s.schedule_date DESC, s.shift_type
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

# 注：t_admin_physician 表无 user_id 字段，关联关系存储在 sys_user.physician_id
MY_PHYSICIAN_ID_GET = "SELECT physician_id FROM `public`.`sys_user` WHERE id = $1 AND is_deleted = 0"

MY_SCHEDULE_LIST = """
SELECT s.id, s.physician_id, s.dept_id, s.schedule_date, s.shift_type,
       s.status, s.substitute_id, s.remark,
       d.dept_name, p2.name AS substitute_name
FROM t_admin_schedule s
LEFT JOIN `public`.`department` d ON s.dept_id = d.id
LEFT JOIN t_admin_physician p2 ON s.substitute_id = p2.id
WHERE s.physician_id = $1 AND s.is_deleted = 0
  AND s.schedule_date >= CURRENT_DATE
ORDER BY s.schedule_date ASC, s.shift_type
"""

# =====================================================
# 写入：创建（ADMIN-011 冲突检测 + 软删行复活；ADMIN-017 写路径落 org_id）
# =====================================================
# 同医师同日同班次唯一键冲突检测
SCHEDULE_CONFLICT_GET = """
SELECT id, is_deleted FROM t_admin_schedule
WHERE physician_id = $1 AND schedule_date = $2 AND shift_type = $3
"""

# 软删行占用唯一键：复活并覆写内容
SCHEDULE_REVIVE_UPDATE = """
UPDATE t_admin_schedule SET is_deleted = 0, dept_id = $2, status = $3,
    substitute_id = $4, remark = $5, updated_by = $6, updated_at = NOW()
WHERE id = $1
"""

SCHEDULE_INSERT = """
INSERT INTO t_admin_schedule (physician_id, dept_id, schedule_date, shift_type, status,
    substitute_id, remark, created_by, org_id)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
"""

# =====================================================
# 写入：更新（P2-7 软删行承载新内容；org_id 缺失行回填 ADMIN-017）
# =====================================================
SCHEDULE_TARGET_GET = "SELECT id, org_id, is_deleted FROM t_admin_schedule WHERE id = $1"

# 同 key 冲突检测（排除自身）
SCHEDULE_CONFLICT_OTHER_GET = """
SELECT id, org_id, is_deleted FROM t_admin_schedule
WHERE physician_id = $1 AND schedule_date = $2 AND shift_type = $3 AND id <> $4
"""

# P2-7：软删行占用唯一键——复活该行承载新内容（org 归属校验后覆写）
SCHEDULE_CONFLICT_REVIVE_UPDATE = """
UPDATE t_admin_schedule SET is_deleted = 0, physician_id = $2, dept_id = $3,
    schedule_date = $4, shift_type = $5, status = $6, substitute_id = $7,
    remark = $8, updated_by = $9, updated_at = NOW(),
    org_id = COALESCE(org_id, $10)
WHERE id = $1
"""

# 原"物理 DELETE"改为软删原目标行，替代删除
SCHEDULE_SOFT_DELETE_PLAIN = """
UPDATE t_admin_schedule SET is_deleted = 1, updated_by = $2, updated_at = NOW()
WHERE id = $1
"""

# 普通更新（P1-1D：org 归属守卫，0 行由 service 区分 404/403）
SCHEDULE_UPDATE = """
UPDATE t_admin_schedule SET physician_id = $2, dept_id = $3, schedule_date = $4,
    shift_type = $5, status = $6, substitute_id = $7, remark = $8,
    updated_by = $9, updated_at = NOW(),
    org_id = COALESCE(org_id, $10)
WHERE id = $1 AND is_deleted = 0 AND (org_id = $11 OR org_id IS NULL)
"""

# =====================================================
# 写入：删除（P1-1D：org 归属守卫）
# =====================================================
SCHEDULE_EXIST_GET = "SELECT id, org_id FROM t_admin_schedule WHERE id = $1 AND is_deleted = 0"

SCHEDULE_SOFT_DELETE = """
UPDATE t_admin_schedule SET is_deleted = 1
WHERE id = $1 AND is_deleted = 0 AND (org_id = $2 OR org_id IS NULL)
"""

SCHEDULE_ORG_GET = "SELECT org_id FROM t_admin_schedule WHERE id = $1"


def build_list_filter(org_id: int | None = None, dept_id: int | None = None,
                      physician_id: int | None = None, start_date: Any = None,
                      end_date: Any = None,
                      shift_type: str | None = None) -> tuple[str, list[Any]]:
    """构造排班列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        dept_id: 科室 ID，真值时过滤。
        physician_id: 医师 ID，真值时过滤。
        start_date: 排班日期下界，真值时过滤。
        end_date: 排班日期上界，真值时过滤。
        shift_type: 班次，真值时过滤。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE s.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (s.org_id = ${idx} OR s.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if dept_id:
        where += f" AND s.dept_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if physician_id:
        where += f" AND s.physician_id = ${idx}"
        args.append(physician_id)
        idx += 1
    if start_date:
        where += f" AND s.schedule_date >= ${idx}"
        args.append(start_date)
        idx += 1
    if end_date:
        where += f" AND s.schedule_date <= ${idx}"
        args.append(end_date)
        idx += 1
    if shift_type:
        where += f" AND s.shift_type = ${idx}"
        args.append(shift_type)
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染排班计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return SCHEDULE_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染排班分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return SCHEDULE_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
