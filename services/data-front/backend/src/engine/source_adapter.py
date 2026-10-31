"""源库适配层：Oracle(oracledb thin) + SQL Server(pymssql) 方言归一。

统一接口（同步驱动，调用方用 asyncio.to_thread 包裹）：
- open_session(cfg) -> SourceSession   一次跑批复用一个连接（DF-032：原每页新建连接）
- test_connection(cfg) -> (ok, msg)
- discover(cfg, object_name) -> [{"name": ..., "type": ...}]
- sample(cfg, object_name, take) -> list[dict]   试跑取样（DF-005：不再把 "*" 当列名过标识符白名单）
- page_sql(db_type, ...) -> (sql, params)  纯函数，keyset 分页语句可直接单测
  （语句模板与白名单见 ``sql/source_query``，此处 re-export 保持调用方/单测入口不变）

安全底线：对象名/列名一律走 IDENT 白名单正则校验后拼接，值全部走绑定变量。
"""
from __future__ import annotations

import asyncio

from ..sql.source_query import (
    DISCOVER_SQL,
    IDENT_RE,
    PROBE_MSSQL,
    PROBE_ORACLE,
    AdapterError,
    assert_ident as _assert_ident,
    page_sql,
    relations_in_sql,
    sample_sql,
)

# re-export 契约：单测（qa-tests/unit/test_datafront_sync_engine.py）与外部调用方
# 经本模块访问白名单/分页/取样构造入口，SQL 文本实体在 sql/source_query。
__all__ = [
    "AdapterError", "CONNECT_TIMEOUT_SECONDS", "DISCOVER_SQL", "IDENT_RE",
    "LOGIN_TIMEOUT_SECONDS", "PROBE_MSSQL", "PROBE_ORACLE", "QUERY_TIMEOUT_SECONDS",
    "STATEMENT_TIMEOUT_MS", "SourceSession", "open_session", "page_sql",
    "sample", "sample_sql", "test_connection",
]

# DF-020：源库连接必须有超时。没有超时的驱动调用会一直占住 asyncio.to_thread 的
# 线程池（默认 min(32, cpu+4) 个线程），三个视图挂住就能让全服务的 to_thread 排队，
# 表现为"接口整体变慢/超时"而不是"这个任务失败"。
CONNECT_TIMEOUT_SECONDS = 10
LOGIN_TIMEOUT_SECONDS = 10
QUERY_TIMEOUT_SECONDS = 120
STATEMENT_TIMEOUT_MS = QUERY_TIMEOUT_SECONDS * 1000


def _call(action, what: str):
    """驱动调用统一出口：驱动自己的异常 → AdapterError。

    本服务只把 AdapterError 映射成 502，而 oracledb/pymssql 连不上时抛的是自己的
    `OperationalError` / `gaierror`——不转译就仍然落到兜底 handler，用户看到的还是
    一句与源库无关的"服务器内部错误"（DF-011 的"源库连不上"这一半症状）。
    """
    try:
        return action()
    except AdapterError:
        raise
    except Exception as exc:  # noqa: BLE001 - 源库侧失败统一成一种异常
        raise AdapterError(f"{what}: {type(exc).__name__}: {exc}") from exc


def _connect(cfg: dict):
    db_type = cfg.get("db_type")
    if db_type == "oracle":
        try:
            import oracledb  # 延迟导入：未装驱动时不影响其他功能
        except ImportError as exc:  # DF-011：驱动缺失不能冒成裸 500
            raise AdapterError(f"oracle 驱动未安装: {exc}") from exc
        # DF-020：参数名必须逐驱动核对。oracledb 的 `connect()` 没有 `connect_timeout`
        # （thin 模式叫 `tcp_connect_timeout`，单位秒），传错就是 TypeError——live 试跑实测踩过，
        # 症状从"连不上"变成"接口 500 且异常信息与网络无关"。
        conn = _call(
            lambda: oracledb.connect(
                user=cfg["username"], password=cfg["password"],
                host=cfg["host"], port=cfg["port"], service_name=cfg["service_name"],
                tcp_connect_timeout=CONNECT_TIMEOUT_SECONDS),
            "oracle 连接失败")
        # call_timeout 覆盖 fetch/execute，单位毫秒：源库视图不带索引时会永久挂住
        conn.call_timeout = STATEMENT_TIMEOUT_MS
        return conn
    if db_type == "mssql":
        try:
            import pymssql
        except ImportError as exc:
            raise AdapterError(f"mssql 驱动未安装: {exc}") from exc
        return _call(
            lambda: pymssql.connect(
                server=cfg["host"], port=str(cfg["port"]), user=cfg["username"],
                password=cfg["password"], database=cfg["service_name"], charset="utf8",
                login_timeout=LOGIN_TIMEOUT_SECONDS, timeout=QUERY_TIMEOUT_SECONDS),
            "mssql 连接失败")
    raise AdapterError(f"不支持的数据库类型: {db_type}")


def _rows_as_dicts(cur) -> list[dict]:
    col_names = [d[0].lower() for d in cur.description]
    return [dict(zip(col_names, row)) for row in cur.fetchall()]


# ---------------- 元数据发现 ----------------

def discover(cfg: dict, object_name: str) -> list[dict]:
    obj = _assert_ident(object_name)
    sql = DISCOVER_SQL[cfg["db_type"]]

    def _fetch(conn) -> list:
        cur = conn.cursor()
        if cfg["db_type"] == "oracle":
            cur.execute(sql, (obj.upper(),))
        else:
            cur.execute(sql, (obj,))
        return cur.fetchall()

    with _connect(cfg) as conn:
        rows = _call(lambda: _fetch(conn), "元数据发现失败")
    if not rows:
        raise AdapterError(f"源对象不存在或无字段: {obj}")
    return [{"name": r[0].lower(), "type": str(r[1] or "").lower()} for r in rows]


# ---------------- 分页拉取 ----------------


class SourceSession:
    """一次同步运行共用一个源库连接（DF-032：每页 _get_conn 会把建连开销 ×页数 摊在跑批里，
    且 Oracle 侧 listener 连接数会被单任务打满）。

    建连/关闭都是阻塞调用，跑批侧用 `async with`（`__aenter__` 放进 to_thread），
    试跑取样等纯同步调用方用 `with`。
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._conn = None

    def __enter__(self) -> "SourceSession":
        self._conn = _connect(self.cfg)
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    async def __aenter__(self) -> "SourceSession":
        return await asyncio.to_thread(self.__enter__)

    async def __aexit__(self, *_exc) -> None:
        await asyncio.to_thread(self.close)

    def close(self) -> None:
        conn, self._conn = self._conn, None
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001 - 关闭失败不掩盖主异常
                pass

    def _execute(self, sql: str, params: list) -> list[dict]:
        if self._conn is None:
            raise AdapterError("源会话未打开")

        def _run() -> list[dict]:
            cur = self._conn.cursor()
            if self.cfg["db_type"] == "oracle":
                cur.execute(sql, {f"p{i + 1}": v for i, v in enumerate(params)} if params else None)
            else:
                cur.execute(sql, params if params else None)
            return _rows_as_dicts(cur)

        # 源对象不存在/无权限/超时都在这一步炸，同样得是 502 而不是裸 500
        return _call(_run, "源库查询失败")

    def fetch_page(self, object_name: str, columns: list[str], *,
                   wm_field: str | None = None, wm_value=None,
                   key_field: str | None = None, key_value=None,
                   take: int = 1000) -> list[dict]:
        sql, params = page_sql(self.cfg["db_type"], object_name, columns,
                               wm_field=wm_field, wm_value=wm_value,
                               key_field=key_field, key_value=key_value, take=take)
        return self._execute(sql, params)

    _IN_CHUNK = 500

    def fetch_relations(self, object_name: str, relation_field: str,
                        relations: list, take: int | None = None) -> list[dict]:
        """整组刷新：按 relation 清单拉取该组全部明细。

        改前是 `list(relations)[:take]` 单条 IN 查询：清单超过 take 时后面的组本轮静默丢失，
        批次照样报 success。现在清单全量遍历，按 `_IN_CHUNK` 分批 IN（同时避开
        SQL Server 2100 个绑定变量的上限），累计返回。
        """
        obj = _assert_ident(object_name)
        rel = _assert_ident(relation_field)
        size = self._IN_CHUNK if take is None else max(1, min(int(take), self._IN_CHUNK))
        out: list[dict] = []
        for start in range(0, len(relations), size):
            piece = list(relations[start:start + size])
            if not piece:
                continue
            out += self._execute(
                relations_in_sql(self.cfg["db_type"], obj, rel, len(piece)), piece)
        return out

    def fetch_sample(self, object_name: str, take: int = 100) -> list[dict]:
        return self._execute(sample_sql(self.cfg["db_type"], object_name, take), [])


def open_session(cfg: dict) -> SourceSession:
    return SourceSession(cfg)


def sample(cfg: dict, object_name: str, take: int = 100) -> list[dict]:
    with open_session(cfg) as session:
        return session.fetch_sample(object_name, take)


def test_connection(cfg: dict) -> tuple[bool, str]:
    try:
        with _connect(cfg) as conn:
            cur = conn.cursor()
            if cfg["db_type"] == "oracle":
                cur.execute(PROBE_ORACLE)
            else:
                cur.execute(PROBE_MSSQL)
            return True, str(cur.fetchone()[0])[:200]
    except AdapterError as exc:  # 驱动缺失/方言不支持：如实回给调用方
        return False, f"AdapterError: {exc}"[:500]
    except Exception as exc:  # noqa: BLE001 - 测试连接需返回任意错误信息
        return False, f"{type(exc).__name__}: {exc}"[:500]
