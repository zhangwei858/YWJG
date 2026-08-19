"""源库适配层：Oracle(oracledb thin) + SQL Server(pymssql) 方言归一。

统一接口（同步驱动，调用方用 asyncio.to_thread 包裹）：
- test_connection(cfg) -> (ok, msg)
- discover(cfg, object_name) -> [{"name": ..., "type": ...}]
- fetch_page(cfg, object_name, columns, watermark_field, watermark_value, skip, take) -> list[dict]
- count_incremental(cfg, object_name, watermark_field, watermark_value) -> int

安全底线：对象名/列名一律走 IDENT 白名单正则校验后拼接，值全部走绑定变量。
"""
from __future__ import annotations

import re

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")


class AdapterError(Exception):
    pass


def _assert_ident(name: str) -> str:
    if not name or not IDENT_RE.match(name):
        raise AdapterError(f"非法标识符: {name!r}")
    return name


def _connect_oracle(cfg: dict):
    import oracledb  # 延迟导入：未装驱动时不影响其他功能

    return oracledb.connect(
        user=cfg["username"], password=cfg["password"],
        host=cfg["host"], port=cfg["port"], service_name=cfg["service_name"],
    )


def _connect_mssql(cfg: dict):
    import pymssql

    return pymssql.connect(
        server=cfg["host"], port=str(cfg["port"]), user=cfg["username"],
        password=cfg["password"], database=cfg["service_name"], charset="utf8",
    )


def _get_conn(cfg: dict):
    if cfg["db_type"] == "oracle":
        return _connect_oracle(cfg)
    if cfg["db_type"] == "mssql":
        return _connect_mssql(cfg)
    raise AdapterError(f"不支持的数据库类型: {cfg['db_type']}")


# ---------------- 元数据发现 ----------------

_DISCOVER_SQL = {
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


def discover(cfg: dict, object_name: str) -> list[dict]:
    obj = _assert_ident(object_name)
    sql = _DISCOVER_SQL[cfg["db_type"]]
    with _get_conn(cfg) as conn:
        cur = conn.cursor()
        if cfg["db_type"] == "oracle":
            cur.execute(sql, (obj.upper(),))
        else:
            cur.execute(sql, (obj,))
        rows = cur.fetchall()
    if not rows:
        raise AdapterError(f"源对象不存在或无字段: {obj}")
    return [{"name": r[0].lower(), "type": str(r[1] or "").lower()} for r in rows]


# ---------------- 数据拉取 ----------------

def fetch_page(cfg: dict, object_name: str, columns: list[str],
               watermark_field: str | None, watermark_value,
               skip: int, take: int) -> list[dict]:
    """分页拉取；watermark_field 有值时按 > :w 增量过滤（绑定变量防注入）。"""
    obj = _assert_ident(object_name)
    cols = ", ".join(_assert_ident(c) for c in columns)
    wm = _assert_ident(watermark_field) if watermark_field else None

    where = ""
    params: list = []

    def ph(i: int) -> str:
        return f":{i}" if cfg["db_type"] == "oracle" else "%s"

    conds = []
    if wm and watermark_value is not None:
        conds.append(f"{wm} > {ph(len(params) + 1)}")
        params.append(watermark_value)
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    sql = (
        f"SELECT {cols} FROM {obj}{where} "
        f"ORDER BY {wm or cols.split(',')[0]} "
        f"OFFSET {int(skip)} ROWS FETCH NEXT {int(take)} ROWS ONLY"
    )

    with _get_conn(cfg) as conn:
        cur = conn.cursor()
        if cfg["db_type"] == "oracle":
            # oracle 绑定变量 :1/:2...
            cur.execute(sql, dict(enumerate(params, start=1)) if params else None)
        else:
            cur.execute(sql, params if params else None)
        col_names = [d[0].lower() for d in cur.description]
        return [dict(zip(col_names, row)) for row in cur.fetchall()]


def fetch_relations(cfg: dict, object_name: str, relation_field: str,
                    relations: list[str], take: int = 1000) -> list[dict]:
    """整组刷新：按 relation 清单拉取全部明细（分批 IN 查询）。"""
    obj = _assert_ident(object_name)
    rel = _assert_ident(relation_field)
    out: list[dict] = []
    with _get_conn(cfg) as conn:
        cur = conn.cursor()
        for i in range(0, len(relations), take):
            chunk = relations[i:i + take]
            if cfg["db_type"] == "oracle":
                binds = ", ".join(f":{n + 1}" for n in range(len(chunk)))
                cur.execute(
                    f"SELECT * FROM {obj} WHERE {rel} IN ({binds})",
                    dict(enumerate(chunk, start=1)),
                )
            else:
                binds = ", ".join(["%s"] * len(chunk))
                cur.execute(f"SELECT * FROM {obj} WHERE {rel} IN ({binds})", chunk)
            col_names = [d[0].lower() for d in cur.description]
            out.extend(dict(zip(col_names, row)) for row in cur.fetchall())
    return out


def test_connection(cfg: dict) -> tuple[bool, str]:
    try:
        with _get_conn(cfg) as conn:
            cur = conn.cursor()
            if cfg["db_type"] == "oracle":
                cur.execute("SELECT banner FROM v$version FETCH FIRST 1 ROWS ONLY")
            else:
                cur.execute("SELECT @@VERSION")
            return True, str(cur.fetchone()[0])[:200]
    except Exception as e:  # noqa: BLE001 - 测试连接需返回任意错误信息
        return False, f"{type(e).__name__}: {e}"[:500]
