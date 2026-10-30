"""制度文档原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
更新/撤回 UPDATE 含 org 归属守卫（2026-10-29 修复成果），逐字保留。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询
# =====================================================
POLICY_COUNT = "SELECT COUNT(*) FROM t_admin_policy p %(where)s"

# MySQL 的 DESC 排序本身把 NULL 排在末尾，等价于 PG 的 NULLS LAST
POLICY_LIST = """
SELECT p.id, p.doc_code, p.category, p.title, p.version, p.publish_date,
       p.expire_date, p.is_active, p.created_at, p.updated_at,
       u.real_name AS publisher_name
FROM t_admin_policy p
LEFT JOIN `public`.`sys_user` u ON p.publisher_id = u.id
%(where)s
ORDER BY p.publish_date DESC, p.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

POLICY_DETAIL = """
SELECT p.*, u.real_name AS publisher_name
FROM t_admin_policy p
LEFT JOIN `public`.`sys_user` u ON p.publisher_id = u.id
WHERE p.id = $1 AND p.is_deleted = 0
"""

POLICY_EXIST_GET = "SELECT id, org_id FROM t_admin_policy WHERE id = $1 AND is_deleted = 0"

POLICY_ORG_GET = "SELECT org_id FROM t_admin_policy WHERE id = $1"

# =====================================================
# 写入（P1-1A：写路径落 org_id）
# =====================================================
POLICY_INSERT = """
INSERT INTO t_admin_policy (doc_code, category, title, version, content, file_path,
    publish_date, expire_date, is_active, publisher_id, created_by, org_id)
VALUES ($1, $2, $3, $4, $5, $6, COALESCE($7, CURRENT_DATE), $8, 1, $9, $10, $11)
"""

# P1-1D：org 归属守卫（0 行由 service 区分 404/403）
POLICY_UPDATE = """
UPDATE t_admin_policy SET category = $2, title = $3, version = $4, content = $5,
    file_path = $6, publish_date = COALESCE($7, publish_date), expire_date = $8,
    updated_by = $9, updated_at = NOW()
WHERE id = $1 AND is_deleted = 0 AND (org_id = $10 OR org_id IS NULL)
"""

# 撤回 = 软删除 + 置为无效；P1-1D：org 归属守卫
POLICY_REVOKE_UPDATE = """
UPDATE t_admin_policy SET is_active = 0, is_deleted = 1,
    updated_by = $2, updated_at = NOW()
WHERE id = $1 AND is_deleted = 0 AND (org_id = $3 OR org_id IS NULL)
"""


def build_list_filter(org_id: int | None = None, category: str | None = None,
                      is_active: int | None = None,
                      keyword: str | None = None) -> tuple[str, list[Any]]:
    """构造制度文档列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        category: 文档分类，真值时过滤。
        is_active: 生效标志，非 None 时过滤。
        keyword: 关键词，真值时对标题/文档编号做 LIKE 过滤（两个占位符共用同一参数）。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE p.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (p.org_id = ${idx} OR p.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if category:
        where += f" AND p.category = ${idx}"
        args.append(category)
        idx += 1
    if is_active is not None:
        where += f" AND p.is_active = ${idx}"
        args.append(is_active)
        idx += 1
    if keyword:
        where += f" AND (p.title LIKE ${idx} OR p.doc_code LIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染制度文档计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return POLICY_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染制度文档分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return POLICY_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
