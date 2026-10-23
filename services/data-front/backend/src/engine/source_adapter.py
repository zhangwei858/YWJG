"""源库适配层：Oracle(oracledb thin) + SQL Server(pymssql) 方言归一。

统一接口（同步驱动，调用方用 asyncio.to_thread 包裹）：
- open_session(cfg) -> SourceSession   一次跑批复用一个连接（DF-032：原每页新建连接）
- test_connection(cfg) -> (ok, msg)
- discover(cfg, object_name) -> [{"name": ..., "type": ...}]
- sample(cfg, object_name, take) -> list[dict]   试跑取样（DF-005：不再把 "*" 当列名过标识符白名单）
- page_sql(db_type, ...) -> (sql, params)  纯函数，keyset 分页语句可直接单测

安全底线：对象名/列名一律走 IDENT 白名单正则校验后拼接，值全部走绑定变量。

DF-001：白名单大小写。HIS 视图名/字段名在 Oracle 数据字典里就是大写，23 条种子配置
（CMS_V_BA_CHS / RELATION_FIELD / UPDATE_DATE …）全部大写，原实现 `^[a-z_]…` 会把
"读出来的种子"判成非法标识符 → PUT 回传必 422、三模式同步必败。本层是源端唯一权威：
标识符允许大小写，但**只允许单段标识符**（不含点、引号、空白、分号），拼接进 SQL 安全。
"""
from __future__ import annotations

import asyncio
import re

IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")

# DF-020：源库连接必须有超时。没有超时的驱动调用会一直占住 asyncio.to_thread 的
# 线程池（默认 min(32, cpu+4) 个线程），三个视图挂住就能让全服务的 to_thread 排队，
# 表现为"接口整体变慢/超时"而不是"这个任务失败"。
CONNECT_TIMEOUT_SECONDS = 10
LOGIN_TIMEOUT_SECONDS = 10
QUERY_TIMEOUT_SECONDS = 120
STATEMENT_TIMEOUT_MS = QUERY_TIMEOUT_SECONDS * 1000


class AdapterError(Exception):
    """源库侧失败（连不上、对象不存在、标识符非法、驱动缺失）。"""


def _assert_ident(name: str) -> str:
    if not name or not IDENT_RE.match(name):
        raise AdapterError(f"非法标识符: {name!r}")
    return name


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


def _bind(db_type: str, index: int) -> str:
    """第 index（1 起）个占位符的方言写法；oracle 用具名绑定，mssql 用位置绑定。"""
    return f":p{index}" if db_type == "oracle" else "%s"


def _rows_as_dicts(cur) -> list[dict]:
    col_names = [d[0].lower() for d in cur.description]
    return [dict(zip(col_names, row)) for row in cur.fetchall()]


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

# DF-005：试跑原来把 columns=["*"] 交给逐列 `_assert_ident`，`*` 必然不过白名单 →
# 每次点"试跑"都 500。取样走独立语句：对象名照旧校验，列用 SELECT *，不经过列白名单。
_SAMPLE_SQL = {
    "oracle": "SELECT * FROM {obj} FETCH FIRST {take} ROWS ONLY",
    "mssql": "SELECT TOP {take} * FROM {obj}",
}


def sample_sql(db_type: str, object_name: str, take: int) -> str:
    obj = _assert_ident(object_name)
    tpl = _SAMPLE_SQL.get(db_type)
    if tpl is None:
        raise AdapterError(f"不支持的数据库类型: {db_type}")
    n = max(1, min(int(take), 500))
    return tpl.format(obj=obj, take=n)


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
    obj = _assert_ident(object_name)
    if not columns:
        raise AdapterError("至少需要一列")
    cols = ", ".join(_assert_ident(c) for c in columns)
    wm = _assert_ident(wm_field) if wm_field else None
    key = _assert_ident(key_field) if key_field else None
    if not (wm or key):
        raise AdapterError("分页拉取必须有游标列（水位列或唯一键列）")

    conds: list[str] = []
    params: list = []
    if wm and wm_value is not None:
        if key and key_value is not None:
            conds.append(
                f"({wm} > {_bind(db_type, len(params) + 1)}"
                f" OR ({wm} = {_bind(db_type, len(params) + 2)}"
                f" AND {key} > {_bind(db_type, len(params) + 3)}))")
            params += [wm_value, wm_value, key_value]
        else:
            conds.append(f"{wm} > {_bind(db_type, len(params) + 1)}")
            params.append(wm_value)
    elif key and key_value is not None:
        conds.append(f"{key} > {_bind(db_type, len(params) + 1)}")
        params.append(key_value)

    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    order_cols = [c for c in (wm, key) if c]
    order = " ORDER BY " + ", ".join(order_cols)
    n = max(1, min(int(take), 100000))
    sql = (f"SELECT {cols} FROM {obj}{where}{order} "
           f"OFFSET 0 ROWS FETCH NEXT {n} ROWS ONLY")
    return sql, params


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
            binds = ", ".join(_bind(self.cfg["db_type"], i + 1) for i in range(len(piece)))
            out += self._execute(f"SELECT * FROM {obj} WHERE {rel} IN ({binds})", piece)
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
                cur.execute("SELECT banner FROM v$version FETCH FIRST 1 ROWS ONLY")
            else:
                cur.execute("SELECT @@VERSION")
            return True, str(cur.fetchone()[0])[:200]
    except AdapterError as exc:  # 驱动缺失/方言不支持：如实回给调用方
        return False, f"AdapterError: {exc}"[:500]
    except Exception as exc:  # noqa: BLE001 - 测试连接需返回任意错误信息
        return False, f"{type(exc).__name__}: {exc}"[:500]
