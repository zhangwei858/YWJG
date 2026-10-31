"""源库（Oracle / SQL Server）查询模板与 builder（S7 收敛自 engine/source_adapter.py）。

安全底线：对象名/列名一律走 IDENT 白名单正则校验后拼接，值全部走绑定变量
（Oracle :pN 具名绑定 / MSSQL %s 位置绑定）。keyset 分页语句为纯函数，可直接单测。

DF-001：白名单大小写。HIS 视图名/字段名在 Oracle 数据字典里就是大写，本层是源端
唯一权威：标识符允许大小写，但**只允许单段标识符**（不含点、引号、空白、分号）。

DF-005：试跑取样走独立语句——对象名照旧校验，列用通配（不经过列白名单），
`"*"` 不再被逐列 `_assert_ident` 拒掉。
"""
from __future__ import annotations

import re

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")


class AdapterError(Exception):
    """源库侧失败（连不上、对象不存在、标识符非法、驱动缺失）。"""


def assert_ident(name: str) -> str:
    if not name or not IDENT_RE.match(name):
        raise AdapterError(f"非法标识符: {name!r}")
    return name


def bind(db_type: str, index: int) -> str:
    """第 index（1 起）个占位符的方言写法；oracle 用具名绑定，mssql 用位置绑定。"""
    return f":p{index}" if db_type == "oracle" else "%s"


# ---------------- 元数据发现 ----------------

DISCOVER_SQL = {
    "oracle": """
        SELECT column_name, data_type ||
               CASE WHEN char_length IS NOT NULL THEN '(' || char_length || ')'
                    WHEN data_precision IS NOT NULL THEN '(' || data_precision ||
                         CASE WHEN data_scale > 0 THEN ',' || data_scale ELSE '' END || ')'
                    ELSE '' END AS full_type
        FROM all_tab_columns
        WHERE owner = USER AND table_name = :1
        ORDER BY column_id
    """,
    "mssql": """
        SELECT c.name AS column_name,
               t.name + CASE WHEN c.max_length > 0 AND t.name IN ('varchar','nvarchar','char','nchar')
                             THEN '(' + CAST(c.max_length AS varchar) + ')' ELSE '' END AS full_type
        FROM sys.columns c
        JOIN sys.types t ON t.user_type_id = c.user_type_id
        WHERE c.object_id = OBJECT_ID(%s)
        ORDER BY c.column_id
    """,
}

# ---------------- 连接探针 ----------------

PROBE_ORACLE = "SELECT banner FROM v$version FETCH FIRST 1 ROWS ONLY"
PROBE_MSSQL = "SELECT @@VERSION"

# ---------------- 取样 ----------------

SAMPLE_SQL = {
    "oracle": "SELECT * FROM {obj} FETCH FIRST {take} ROWS ONLY",
    "mssql": "SELECT TOP {take} * FROM {obj}",
}


def sample_sql(db_type: str, object_name: str, take: int) -> str:
    obj = assert_ident(object_name)
    tpl = SAMPLE_SQL.get(db_type)
    if tpl is None:
        raise AdapterError(f"不支持的数据库类型: {db_type}")
    n = max(1, min(int(take), 500))
    return tpl.format(obj=obj, take=n)


# ---------------- keyset 分页拉取 ----------------

def page_sql(db_type: str, object_name: str, columns: list[str], *,
             wm_field: str | None = None, wm_value=None,
             key_field: str | None = None, key_value=None,
             take: int = 1000) -> tuple[str, list]:
    """keyset（游标式）分页语句 + 实参（DF-002）。

    - 有水位列：`WHERE wm > :v OR (wm = :v AND key > :k) ORDER BY wm, key`
    - 无水位列（full / 首轮）：`WHERE key > :k ORDER BY key`

    改前是 `WHERE wm > :v … ORDER BY wm … OFFSET n ROWS FETCH NEXT m`：同一水位值
    的多行跨页时，下一页从 OFFSET 起算，而"等于当前水位"的行已被 `>` 排除，于是
    这些行既不在本页也不在下一页——永久漏拉。OFFSET 也没有稳定排序前提，源库返回
    顺序一变就重复或跳过。keyset 用 (水位, 唯一键) 复合游标，每行恰好拉取一次。
    """
    obj = assert_ident(object_name)
    if not columns:
        raise AdapterError("至少需要一列")
    cols = ", ".join(assert_ident(c) for c in columns)
    wm = assert_ident(wm_field) if wm_field else None
    key = assert_ident(key_field) if key_field else None
    if not (wm or key):
        raise AdapterError("分页拉取必须有游标列（水位列或唯一键列）")

    conds: list[str] = []
    params: list = []
    if wm and wm_value is not None:
        if key and key_value is not None:
            conds.append(
                f"({wm} > {bind(db_type, len(params) + 1)}"
                f" OR ({wm} = {bind(db_type, len(params) + 2)}"
                f" AND {key} > {bind(db_type, len(params) + 3)}))")
            params += [wm_value, wm_value, key_value]
        else:
            conds.append(f"{wm} > {bind(db_type, len(params) + 1)}")
            params.append(wm_value)
    elif key and key_value is not None:
        conds.append(f"{key} > {bind(db_type, len(params) + 1)}")
        params.append(key_value)

    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    order_cols = [c for c in (wm, key) if c]
    order = " ORDER BY " + ", ".join(order_cols)
    n = max(1, min(int(take), 100000))
    sql = (f"SELECT {cols} FROM {obj}{where}{order} "
           f"OFFSET 0 ROWS FETCH NEXT {n} ROWS ONLY")
    return sql, params


# ---------------- 按关系清单整组拉取 ----------------

def relations_in_sql(db_type: str, obj: str, rel: str, count: int) -> str:
    """按 relation 清单分批 IN 查询（调用侧按块切分，避开 SQL Server 绑定变量上限）。"""
    binds = ", ".join(bind(db_type, i + 1) for i in range(count))
    return f"SELECT * FROM {obj} WHERE {rel} IN ({binds})"
