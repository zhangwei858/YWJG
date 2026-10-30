"""源库适配层：Oracle(oracledb thin) + SQL Server(pymssql) 方言归一。

统一接口（同步驱动，调用方用 asyncio.to_thread 包裹）：
- test_connection(cfg) -> (ok, msg)
- discover(cfg, object_name) -> [{"name": ..., "type": ...}]
- fetch_page(cfg, object_name, columns, watermark_field, tie_field, last_wm, last_tie, take) -> list[dict]
  增量链路专用 keyset 分页（P0-G 修复：原 OFFSET 分页在拉取期间遇源库并发写入
  会把窗口后推，未读行被永久跳过）
- fetch_page_offset(cfg, object_name, columns, skip, take, order_by) -> list[dict]
  仅全量字典小表 / 试跑预览使用
- count_incremental(cfg, object_name, watermark_field, watermark_value) -> int

安全底线：对象名/列名一律走 IDENT 白名单正则校验后拼接，值全部走绑定变量。
"""
from __future__ import annotations

import re

from ..sql import source_query as source_sql

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")


class AdapterError(Exception):
    pass


def _assert_ident(name: str) -> str:
    if not name or not IDENT_RE.match(name):
        raise AdapterError(f"非法标识符: {name!r}")
    return name


def _src_ident(name: str, db_type: str) -> str:
    """源库标识符：白名单校验后按方言归一（SQL 中一律不加引号，大小写不敏感）。

    Oracle 未加引号的标识符内部统一归一为大写，此处显式 upper() 统一口径；
    SQL Server 对象/列名默认按库排序规则（CI，大小写不敏感）解析，原样传递。
    大小写不敏感依据：Oracle SQL 语言参考（非引用标识符不区分大小写）、
    SQL Server 常规默认排序规则 SQL_Latin1_General_CP1_CI_AS。
    """
    ident = _assert_ident(name)
    return ident.upper() if db_type == "oracle" else ident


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

def discover(cfg: dict, object_name: str) -> list[dict]:
    obj = _assert_ident(object_name)
    sql = source_sql.DISCOVER_ORACLE if cfg["db_type"] == "oracle" else source_sql.DISCOVER_MSSQL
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
               watermark_field: str, tie_field: str | None,
               last_wm, last_tie, take: int) -> list[dict]:
    """增量 keyset 分页（P0-G 修复：替代原 OFFSET 分页）。

    游标语义（last_wm/last_tie 由调用方按"上一页最后一行"传入）：
    - last_wm 为 None：首次拉取，无水位过滤（ORDER BY 保证页序稳定）
    - last_tie 为 None：断点续跑（持久化的只有水位值）→ ``wm >= :last``，
      整组重拉同水位行，配合目标表 upsert 幂等无副作用，上一轮页边界截断行不丢
    - last_tie 给定且 tie 列有效：页内元组游标 → ``(wm > :last) OR (wm = :last AND tie > :last_tie)``
    - last_tie 给定但 tie 退化（=水位列自身）：页内 ``wm > :last``——同水位组跨页
      边界存在截断风险，由下轮断点重拉兜底（见 sync_runner._pick_tie_field 注释）

    水位/游标值全部走绑定变量（datetime/Decimal 由驱动按原生类型发送）。
    """
    db_type = cfg["db_type"]
    obj = _src_ident(object_name, db_type)
    cols_sql = "*" if columns == ["*"] else ", ".join(_src_ident(c, db_type) for c in columns)
    wm = _src_ident(watermark_field, db_type)
    tie = _src_ident(tie_field, db_type) if tie_field and tie_field != watermark_field else None

    if db_type == "oracle":
        sql, params = source_sql.build_keyset_page_oracle(
            obj, cols_sql, wm, tie, last_wm, last_tie, take,
        )
        with _get_conn(cfg) as conn:
            cur = conn.cursor()
            cur.execute(sql, dict(enumerate(params, start=1)) if params else None)
            col_names = [d[0].lower() for d in cur.description]
            return [dict(zip(col_names, row)) for row in cur.fetchall()]

    if db_type == "mssql":
        sql, params = source_sql.build_keyset_page_mssql(
            obj, cols_sql, wm, tie, last_wm, last_tie, take,
        )
        with _get_conn(cfg) as conn:
            cur = conn.cursor()
            cur.execute(sql, params if params else None)
            col_names = [d[0].lower() for d in cur.description]
            return [dict(zip(col_names, row)) for row in cur.fetchall()]

    raise AdapterError(f"不支持的数据库类型: {db_type}")


def fetch_page_offset(cfg: dict, object_name: str, columns: list[str],
                      skip: int, take: int, order_by: str | None = None) -> list[dict]:
    """OFFSET 分页：仅全量字典小表与试跑预览使用（增量链路必须用 fetch_page keyset）。

    全量模式面向字典小表，拉取期间源库 churn 低且目标 upsert 幂等，OFFSET 风窗
    偏移风险可接受；columns=["*"] 时直接 SELECT *（试跑用，`*` 不走标识符校验）。
    """
    db_type = cfg["db_type"]
    obj = _src_ident(object_name, db_type)
    cols_sql = "*" if columns == ["*"] else ", ".join(_src_ident(c, db_type) for c in columns)
    if order_by:
        order = f" ORDER BY {_src_ident(order_by, db_type)}"
    elif db_type == "mssql":
        order = source_sql.ORDER_BY_NULL_MSSQL  # MSSQL 的 OFFSET/FETCH 必须带 ORDER BY
    else:
        order = ""
    sql = source_sql.build_offset_page(obj, cols_sql, order, skip, take)
    with _get_conn(cfg) as conn:
        cur = conn.cursor()
        cur.execute(sql)
        col_names = [d[0].lower() for d in cur.description]
        return [dict(zip(col_names, row)) for row in cur.fetchall()]


def fetch_relations(cfg: dict, object_name: str, relation_field: str,
                    relations: list[str], take: int = 1000) -> list[dict]:
    """整组刷新：按 relation 清单拉取全部明细（分批 IN 查询）。"""
    db_type = cfg["db_type"]
    obj = _src_ident(object_name, db_type)
    rel = _src_ident(relation_field, db_type)
    out: list[dict] = []
    with _get_conn(cfg) as conn:
        cur = conn.cursor()
        for i in range(0, len(relations), take):
            chunk = relations[i:i + take]
            if db_type == "oracle":
                cur.execute(
                    source_sql.build_relations_oracle(obj, rel, len(chunk)),
                    dict(enumerate(chunk, start=1)),
                )
            else:
                cur.execute(source_sql.build_relations_mssql(obj, rel, len(chunk)), chunk)
            col_names = [d[0].lower() for d in cur.description]
            out.extend(dict(zip(col_names, row)) for row in cur.fetchall())
    return out


def test_connection(cfg: dict) -> tuple[bool, str]:
    try:
        with _get_conn(cfg) as conn:
            cur = conn.cursor()
            if cfg["db_type"] == "oracle":
                cur.execute(source_sql.PROBE_ORACLE)
            else:
                cur.execute(source_sql.PROBE_MSSQL)
            return True, str(cur.fetchone()[0])[:200]
    except Exception as e:  # noqa: BLE001 - 测试连接需返回任意错误信息
        return False, f"{type(e).__name__}: {e}"[:500]
