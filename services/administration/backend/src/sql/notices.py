"""通知公告原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：列表查询的 WHERE 条件由 build_list_filter 动态拼装（仅参数化条件
片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 查询：列表 / 详情 / 存在性
# =====================================================
NOTICE_COUNT = "SELECT COUNT(*) FROM t_admin_notice n %(where)s"

NOTICE_LIST = """
SELECT n.id, n.title, n.notice_type, n.target_scope, n.status, n.published_at,
       n.expire_date, n.read_count, n.created_at, n.publisher_id,
       u.real_name AS publisher_name
FROM t_admin_notice n
LEFT JOIN `public`.`sys_user` u ON n.publisher_id = u.id
%(where)s
ORDER BY n.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

NOTICE_DETAIL = """
SELECT n.*, u.real_name AS publisher_name
FROM t_admin_notice n
LEFT JOIN `public`.`sys_user` u ON n.publisher_id = u.id
WHERE n.id = $1 AND n.is_deleted = 0
"""

NOTICE_EXIST_GET = "SELECT 1 FROM t_admin_notice WHERE id = $1 AND is_deleted = 0"

NOTICE_ID_GET = "SELECT id FROM t_admin_notice WHERE id = $1 AND is_deleted = 0"

NOTICE_STATUS_GET = "SELECT id, status FROM t_admin_notice WHERE id = $1 AND is_deleted = 0"

# =====================================================
# 已阅追踪
# =====================================================
# 已阅记录（ADMIN-023）：软删行先复活并刷新 read_at；不存在再走完整 INSERT IGNORE。
# 复活语句必须带 is_deleted=1 条件（连接池启用 CLIENT.FOUND_ROWS（SHR-009），
# UPDATE 的 rowcount 是匹配行数，不能靠"值是否变化"判重）。
NOTICE_READ_REVIVE = """
            UPDATE t_admin_notice_read
            SET is_deleted = 0, read_at = NOW(3)
            WHERE notice_id = $1 AND user_id = $2 AND is_deleted = 1
            """

NOTICE_READ_INSERT = """
                INSERT IGNORE INTO t_admin_notice_read (notice_id, user_id, is_deleted, read_at)
                VALUES ($1, $2, 0, NOW(3))
                """

NOTICE_READ_COUNT_INC = "UPDATE t_admin_notice SET read_count = read_count + 1 WHERE id = $1"

NOTICE_READ_LIST = """
SELECT nr.user_id, nr.read_at, u.real_name, u.username
FROM t_admin_notice_read nr
JOIN `public`.`sys_user` u ON nr.user_id = u.id
WHERE nr.notice_id = $1 AND nr.is_deleted = 0
ORDER BY nr.read_at DESC
"""

# =====================================================
# 写入
# =====================================================
# 注：published_at 用 SQL 表达式 NOW() 生成，不能作为参数传入；
# P1-1A：写路径落 org_id，避免 NULL 行对所有机构可见
NOTICE_INSERT = """
INSERT INTO t_admin_notice (title, content, notice_type, target_scope, target_dept_ids,
    target_role_codes, publisher_id, published_at, status, expire_date, created_by, org_id)
VALUES ($1, $2, $3, $4, $5, $6, $7,
        CASE WHEN $8 = 2 THEN NOW() ELSE NULL END,
        $8, $9, $10, $11)
"""

# P1-5：并发撤回乐观锁——仅"已发布(2)"可撤回，0 行即状态已被并发变更
NOTICE_REVOKE_UPDATE = """
UPDATE t_admin_notice SET status = 3, updated_by = $2, updated_at = NOW()
WHERE id = $1 AND status = 2
"""


def build_list_filter(org_id: int | None = None, notice_type: str | None = None,
                      status: int | None = None,
                      keyword: str | None = None) -> tuple[str, list[Any]]:
    """构造通知列表 WHERE 子句与有序参数。

    Args:
        org_id: 机构 ID，非 None 时追加 org 归属守卫（org_id = $n OR org_id IS NULL）。
        notice_type: 通知类型，真值时过滤。
        status: 通知状态，非 None 时过滤。
        keyword: 关键词，真值时对标题/内容做 LIKE 过滤（两个占位符共用同一参数）。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE n.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (n.org_id = ${idx} OR n.org_id IS NULL)"
        args.append(org_id)
        idx += 1
    if notice_type:
        where += f" AND n.notice_type = ${idx}"
        args.append(notice_type)
        idx += 1
    if status is not None:
        where += f" AND n.status = ${idx}"
        args.append(status)
        idx += 1
    if keyword:
        where += f" AND (n.title LIKE ${idx} OR n.content LIKE ${idx})"
        args.append(f"%{keyword}%")
        idx += 1
    return where, args


def count_sql(where: str) -> str:
    """渲染通知计数 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。

    Returns:
        完整计数控参数化 SQL。
    """
    return NOTICE_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染通知分页列表 SQL。

    Args:
        where: build_list_filter 返回的 WHERE 子句。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return NOTICE_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
