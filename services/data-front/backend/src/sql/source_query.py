"""源库（Oracle / SQL Server）查询模板与 builder（S7 收敛自 engine/source_adapter.py）。

builder 只做拼接：对象名/列名必须由调用侧过 _src_ident 白名单校验后传入；
值全部走绑定变量（Oracle :n 命名绑定 / MSSQL %s 位置绑定）。
"""
from __future__ import annotations

# ---------------- 元数据发现 ----------------

DISCOVER_ORACLE = """
        SELECT column_name, data_type ||
               CASE WHEN char_length IS NOT NULL THEN '(' || char_length || ')'
                    WHEN data_precision IS NOT NULL THEN '(' || data_precision ||
                         CASE WHEN data_scale > 0 THEN ',' || data_scale ELSE '' END || ')'
                    ELSE '' END AS full_type
        FROM all_tab_columns
        WHERE owner = USER AND table_name = :1
        ORDER BY column_id
    """

DISCOVER_MSSQL = """
        SELECT c.name AS column_name,
               t.name + CASE WHEN c.max_length > 0 AND t.name IN ('varchar','nvarchar','char','nchar')
                             THEN '(' + CAST(c.max_length AS varchar) + ')' ELSE '' END AS full_type
        FROM sys.columns c
        JOIN sys.types t ON t.user_type_id = c.user_type_id
        WHERE c.object_id = OBJECT_ID(%s)
        ORDER BY c.column_id
    """

# ---------------- 连接探针 ----------------

PROBE_ORACLE = "SELECT banner FROM v$version FETCH FIRST 1 ROWS ONLY"
PROBE_MSSQL = "SELECT @@VERSION"

# MSSQL 的 OFFSET/FETCH 必须带 ORDER BY
ORDER_BY_NULL_MSSQL = " ORDER BY (SELECT NULL)"


def build_keyset_page_oracle(obj: str, cols_sql: str, wm: str, tie: str | None,
                             last_wm, last_tie, take: int) -> tuple[str, list]:
    """增量 keyset 分页（Oracle :n 命名绑定，同值游标可复用 :1）。"""
    params: list = []
    order = f" ORDER BY {wm}, {tie}" if tie else f" ORDER BY {wm}"
    if last_wm is None:
        where = ""
    elif last_tie is None:
        where = f" WHERE {wm} >= :1"  # 断点续跑：重拉同值组（幂等）
        params.append(last_wm)
    elif tie is None:
        where = f" WHERE {wm} > :1"  # 退化 tie：页内严格 >（防整页重读死循环）
        params.append(last_wm)
    else:
        # 同水位用 tie 列续读；:1 复用两次（Oracle 命名绑定）
        where = f" WHERE ({wm} > :1 OR ({wm} = :1 AND {tie} > :2))"
        params = [last_wm, last_tie]
    sql = f"SELECT {cols_sql} FROM {obj}{where}{order} FETCH NEXT {int(take)} ROWS ONLY"
    return sql, params


def build_keyset_page_mssql(obj: str, cols_sql: str, wm: str, tie: str | None,
                            last_wm, last_tie, take: int) -> tuple[str, list]:
    """增量 keyset 分页（MSSQL %s 位置绑定，同值游标参数重复出现）。"""
    params: list = []
    order = f" ORDER BY {wm}, {tie}" if tie else f" ORDER BY {wm}"
    if last_wm is None:
        where = ""
    elif last_tie is None:
        where = f" WHERE {wm} >= %s"  # 断点续跑：重拉同值组（幂等）
        params.append(last_wm)
    elif tie is None:
        where = f" WHERE {wm} > %s"  # 退化 tie：页内严格 >（防整页重读死循环）
        params.append(last_wm)
    else:
        where = f" WHERE ({wm} > %s OR ({wm} = %s AND {tie} > %s))"
        params = [last_wm, last_wm, last_tie]
    sql = f"SELECT {cols_sql} FROM {obj}{where}{order} OFFSET 0 ROWS FETCH NEXT {int(take)} ROWS ONLY"
    return sql, params


def build_offset_page(obj: str, cols_sql: str, order: str, skip: int, take: int) -> str:
    """OFFSET 分页（仅全量字典小表 / 试跑预览使用）。"""
    return (
        f"SELECT {cols_sql} FROM {obj}{order} "
        f"OFFSET {int(skip)} ROWS FETCH NEXT {int(take)} ROWS ONLY"
    )


def build_relations_oracle(obj: str, rel: str, count: int) -> str:
    """按 relation 清单分批 IN 查询（Oracle :n 绑定）。"""
    binds = ", ".join(f":{n + 1}" for n in range(count))
    return f"SELECT * FROM {obj} WHERE {rel} IN ({binds})"


def build_relations_mssql(obj: str, rel: str, count: int) -> str:
    """按 relation 清单分批 IN 查询（MSSQL %s 绑定）。"""
    binds = ", ".join(["%s"] * count)
    return f"SELECT * FROM {obj} WHERE {rel} IN ({binds})"
