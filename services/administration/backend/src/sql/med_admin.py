"""医务管理功能模块原生 SQL。严禁字符串拼接业务参数，全部使用 $N 参数化占位符。

设计说明：活动列表的 WHERE 条件由 build_activity_filter 动态拼装（仅参数化
条件片段，不拼接用户输入），参数顺序通过 args 列表维护，占位符编号自增。
"""
from __future__ import annotations

from typing import Any

# =====================================================
# 功能模块清单
# =====================================================
MODULE_ALL = "SELECT * FROM t_admin_mod_modules ORDER BY version, sort_order"

FUNCTION_ALL = "SELECT * FROM t_admin_mod_functions ORDER BY module_id, sort_order"

MODULE_BY_INDEX = "SELECT id, module_name FROM t_admin_mod_modules WHERE module_index=$1 AND version=$2"

# =====================================================
# 模块活动
# =====================================================
MODULE_ACTIVITY_LIST = """
SELECT * FROM t_admin_mod_activities %(where)s ORDER BY created_date DESC
"""


def build_activity_filter(module_id: int,
                          dept_id: int | None = None) -> tuple[str, list[Any]]:
    """构造模块活动列表 WHERE 子句与有序参数。

    Args:
        module_id: 模块 ID（必填，占位符 $1）。
        dept_id: 科室 ID，真值时过滤（占位符 $2 起自增）。

    Returns:
        (where 子句字符串, 有序参数列表)；占位符编号从 $1 起自增。
    """
    where = "WHERE module_id = $1"
    args: list[Any] = [module_id]
    idx = 2
    if dept_id:
        where += f" AND department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    where += " AND is_deleted = 0"
    return where, args


def activity_list_sql(where: str) -> str:
    """渲染模块活动列表 SQL。

    Args:
        where: build_activity_filter 返回的 WHERE 子句。

    Returns:
        完整列表参数化 SQL。
    """
    return MODULE_ACTIVITY_LIST % {"where": where}
