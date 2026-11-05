"""共享数据库客户端：aiomysql 连接池 + 审计上下文（MySQL 8.0）。

设计约定（见 docs/服务架构全景图.md、docs/数据库Schema所有权与变更约定.md）：
- 原生明文 SQL，禁用 ORM；参数一律走 `$n` 编号占位符，由 ywjg_common.sqlbind 绑定。
- PG 的 search_path 在 MySQL 无对应物：每个服务绑定一个默认库（default_db），
  跨域表在 SQL 里显式写成 `库名`.`表名`（由迁移工具批量补齐）。
- 审计上下文用连接级会话变量传递（清单见 ywjg_common.audit_context.AUDIT_CONTEXT_VARS，
  用户三项由 set_user_context 入参、请求五项由请求中间件采集），由表上的触发器读取；
  事务结束时统一复位，避免连接回池后串号。
- 行结果为 dict（DictCursor），与 asyncpg Record 的下标访问写法兼容。
"""
from __future__ import annotations

import asyncio
import contextvars
import json
import logging
from contextlib import asynccontextmanager
from typing import Any, Optional, Sequence

import aiomysql
from pymysql.constants import CLIENT

from .audit_context import (
    AUDIT_CONTEXT_VARS,
    MODULE_VAR,
    ROLE_VAR,
    USER_ID_VAR,
    USER_NAME_VAR,
    current_request_context,
)
from .config import get_settings
from .sqlbind import bind

logger = logging.getLogger(__name__)


class PoolTimeoutError(RuntimeError):
    """SHR-006：连接池在设定超时内未等到可用连接（泄漏/自锁时自愈，调用方可转 503）。"""


# SHR-006：记录当前任务的事务 Session（contextvars 随任务传播；事务内嵌套 db.* 复用该连接）
_tx_conn: contextvars.ContextVar[Optional["Session"]] = contextvars.ContextVar(
    "ywjg_tx_conn", default=None)

# MySQL 无事务级 GUC，会话变量必须显式复位；触发器里用 IFNULL(@app_user_id,'0') 兜底。
# 清单以 ywjg_common.audit_context.AUDIT_CONTEXT_VARS 为唯一权威（含 ip/ua/url/method/role）：
# 此前只复位前三项，连接回池后残留的请求上下文会污染下一个请求的审计行（串号）。
_CTX_VARS = AUDIT_CONTEXT_VARS

# 每条新连接的会话设置：
# - collation_connection 'utf8mb4_0900_ai_ci'：PyMySQL 对 charset=utf8mb4 默认给 general_ci，
#   而全部建表都是 0900_ai_ci，两者混用会在 UNION/LIKE 上报 "Illegal mix of collations"。
#   统一后会话排序规则与库表一致，字面量、CAST、JSON_TABLE 列不再需要逐处 COLLATE 兜底。
# - time_zone '+08:00'：DATETIME(3) 存本地时间，NOW()/CURRENT_TIMESTAMP 才会与写入值同区。
# - sql_mode 固定而非追加：跨环境（本机/CI/生产）行为一致。
#   PIPES_AS_CONCAT 让 `||` 保持 PG 的字符串拼接语义（服务端 SQL 里大量使用，逐处改 CONCAT 易漏）；
#   不启用 ONLY_FULL_GROUP_BY：MySQL 在外连接/表达式分组等场景识别不出函数依赖，
#   会误拒原本在 PG 下正常运行的 GROUP BY 查询。
#   视图会把创建时的 sql_mode 记进定义，所以建视图时也必须带上这条设置。
SESSION_INIT_SQL = (
    "SET @@SESSION.time_zone = '+08:00', "
    "@@SESSION.sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,"
    "ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,PIPES_AS_CONCAT', "
    "@@SESSION.collation_connection = 'utf8mb4_0900_ai_ci'"
)

# pymysql 不解析 JSON 列（返回字符串），此处按结果集字段类型还原为 dict/list，
# 与原 asyncpg 的 JSONB 行为一致
_JSON_FIELD_TYPE = 245


def connect_kwargs(db: Optional[str] = None) -> dict[str, Any]:
    """公共连接参数（连接池与迁移 Runner 共用）。

    设了 DB_DEFAULTS_FILE 就走 mysql 客户端选项文件取账号密码：本机开发/CI 不必把口令
    写进环境变量或仓库，aiomysql（基于 PyMySQL）会自己解析该文件。
    """
    s = get_settings()
    kw: dict[str, Any] = {"host": s.db_host, "port": s.db_port, "charset": "utf8mb4",
                          "autocommit": True, "init_command": SESSION_INIT_SQL,
                          # SHR-009：FOUND_ROWS 让 UPDATE 返回 matched rows（与 asyncpg 语义一致），
                          # 原值相同不再误报 0 行；aiomysql 会自行 OR 进默认能力位
                          "client_flag": CLIENT.FOUND_ROWS}
    if s.db_defaults_file:
        kw["read_default_file"] = s.db_defaults_file
    else:
        kw.update(user=s.db_user, password=s.db_password)
    if db:
        kw["db"] = db
    return kw


def decode_json_fields(row: dict, description) -> dict:
    """JSON 列还原为 dict/list（pymysql 只给字符串），对齐 asyncpg 的 JSONB 行为。

    DBAPI description 是元组 (name, type_code, ...)，不是带属性的对象。
    """
    for d in description:
        name, type_code = d[0], d[1]
        if type_code != _JSON_FIELD_TYPE:
            continue
        raw = row.get(name)
        if raw is None:
            continue
        if isinstance(raw, (bytes, str)):
            try:
                row[name] = json.loads(raw)
            except ValueError:
                logger.warning("JSON 列 %s 解析失败，按原样返回", name)
    return row


class Session:
    """一条连接上的 asyncpg 风格执行入口（连接由池管理，事务由调用方控制）。"""

    def __init__(self, conn: aiomysql.Connection):
        self._conn = conn
        # SHR-013：标记本连接是否处于事务中（transaction() 置位；executemany 据此决定自包事务）
        self._in_tx = False

    @property
    def raw(self) -> aiomysql.Connection:
        return self._conn

    async def _run(self, query: str, args: Sequence[Any]) -> tuple[int, int, list[dict]]:
        """执行并返回 (rowcount, lastrowid, rows)。游标关闭会清空属性，故先取数。"""
        sql = bind(query, args)
        async with self._conn.cursor() as cur:
            await cur.execute(sql)
            if not cur.description:
                return int(cur.rowcount or 0), int(cur.lastrowid or 0), []
            rows = [decode_json_fields(dict(r), cur.description)
                    for r in await cur.fetchall()]
            return int(cur.rowcount or 0), int(cur.lastrowid or 0), rows

    async def fetch(self, query: str, *args: Any) -> list[dict]:
        _, _, rows = await self._run(query, args)
        return rows

    async def fetchrow(self, query: str, *args: Any) -> Optional[dict]:
        _, _, rows = await self._run(query, args)
        return rows[0] if rows else None

    async def fetchval(self, query: str, *args: Any, column: int | str = 0) -> Any:
        row = await self.fetchrow(query, *args)
        if row is None:
            return None
        if isinstance(column, str):
            return row.get(column)
        values = list(row.values())
        return values[column] if column < len(values) else None

    async def execute(self, query: str, *args: Any) -> str:
        """执行写入，返回 asyncpg 风格状态串（'UPDATE 3' / 'INSERT 0 1' / 'DELETE 0'）。"""
        verb = _statement_verb(query)
        rowcount, _, _ = await self._run(query, args)
        # SHR-009：INSERT 返回影响行数——原实现用 lastrowid，多值 INSERT 与
        # ON DUPLICATE KEY 的行数口径失真，调用方解析状态串会误判
        if verb == "INSERT":
            return f"INSERT 0 {rowcount}"
        if verb in ("UPDATE", "DELETE"):
            return f"{verb} {rowcount}"
        return f"{verb} {rowcount}" if rowcount > 0 else verb

    async def insert(self, query: str, *args: Any) -> int:
        """插入并返回自增主键（替代 PG 的 INSERT ... RETURNING id）。"""
        _, lastrowid, _ = await self._run(query, args)
        return lastrowid

    async def executemany(self, query: str, args_seq: Sequence[Sequence[Any]]) -> int:
        """批量执行：args_seq 每个元素是一条语句的实参元组，返回累计影响行数。

        SHR-013：对齐 asyncpg executemany 的原子语义——非事务连接自动包一层
        事务，任何一条语句失败即整体回滚，不留半量数据；
        事务内调用（_in_tx 连接）沿用外层事务原子性，不再嵌套 BEGIN。
        """
        if not args_seq:
            return 0
        if self._in_tx:
            return await self._run_many(query, args_seq)
        await self._conn.begin()
        try:
            total = await self._run_many(query, args_seq)
        except BaseException:
            try:
                await self._conn.rollback()
            except Exception as exc:
                logger.warning("executemany 回滚失败：%s", exc)
            raise
        await self._conn.commit()
        return total

    async def _run_many(self, query: str, args_seq: Sequence[Sequence[Any]]) -> int:
        total = 0
        for args in args_seq:
            rowcount, _, _ = await self._run(query, tuple(args))
            total += rowcount
        return total

    async def fetch_all_raw(self, sql: str) -> list[dict]:
        """内部用：直接执行已拼好的原生 SQL（迁移 Runner 自检）。"""
        async with self._conn.cursor() as cur:
            await cur.execute(sql)
            return list(await cur.fetchall() or [])


def _statement_verb(query: str) -> str:
    head = query.lstrip()
    while head[:2] == "--":
        nl = head.find("\n")
        head = head[nl + 1:].lstrip() if nl != -1 else ""
    if head.startswith("(") or head.upper().startswith("WITH"):
        # (DELETE ...) / WITH ... INSERT：往后找一个动词兜底
        for w in ("INSERT", "UPDATE", "DELETE", "SELECT"):
            if w in head[:400].upper():
                return w
        return "QUERY"
    return head.split(None, 1)[0].upper() if head else "QUERY"


class Database:
    """服务级连接池。`default_db` 即该服务的 MySQL 默认库（替代 search_path 首项）。"""

    def __init__(self, default_db: Optional[str] = None):
        self._pool: Optional[aiomysql.Pool] = None
        self._default_db = default_db
        # 查询执行接缝：测试可替换为假 Session 工厂，业务 SQL 无需真实连接池
        self._session_factory = self._session

    @property
    def default_db(self) -> str:
        return self._default_db or get_settings().db_name

    async def connect(self):
        if self._pool is not None:
            return
        settings = get_settings()
        self._pool = await aiomysql.create_pool(
            **connect_kwargs(self.default_db),
            minsize=2,
            maxsize=20,
            cursorclass=aiomysql.DictCursor,
            pool_recycle=settings.db_pool_recycle,
        )
        logger.info("MySQL 连接池已创建（默认库=%s）", self.default_db)

    async def disconnect(self):
        if self._pool:
            self._pool.close()
            await self._pool.wait_closed()
            self._pool = None
            logger.info("MySQL 连接池已关闭")

    @property
    def pool(self) -> aiomysql.Pool:
        if self._pool is None:
            raise RuntimeError("数据库未连接")
        return self._pool

    async def _acquire_conn(self) -> aiomysql.Connection:
        """从池取一条连接：带超时（SHR-006）防泄漏/自锁时永久挂起。"""
        timeout = get_settings().db_acquire_timeout
        try:
            conn = await asyncio.wait_for(self.pool.acquire(), timeout=timeout)
        except asyncio.TimeoutError:
            raise PoolTimeoutError(
                f"数据库连接池获取连接超时（>{timeout}s）：并发连接耗尽或存在连接泄漏") from None
        return conn

    @asynccontextmanager
    async def _session(self):
        # SHR-006：事务内嵌套 db.* 时复用事务连接（原实现另取第二条池连接，
        # 并发下必然耗尽已下发的连接而永久挂起）。复用同连接执行，
        # 语义与调用方期望的"在当前事务里执行"一致。
        s = _tx_conn.get()
        if s is not None:
            logger.warning("事务内嵌套 db.* 调用：自动复用事务连接（建议改用 conn 执行避免歧义）")
            yield s
            return
        conn = await self._acquire_conn()
        try:
            yield Session(conn)
        finally:
            await self.pool.release(conn)

    async def fetch(self, query: str, *args: Any) -> list[dict]:
        async with self._session_factory() as s:
            return await s.fetch(query, *args)

    async def fetchrow(self, query: str, *args: Any) -> Optional[dict]:
        async with self._session_factory() as s:
            return await s.fetchrow(query, *args)

    async def fetchval(self, query: str, *args: Any, column: int | str = 0) -> Any:
        async with self._session_factory() as s:
            return await s.fetchval(query, *args, column=column)

    async def execute(self, query: str, *args: Any) -> str:
        async with self._session_factory() as s:
            return await s.execute(query, *args)

    async def insert(self, query: str, *args: Any) -> int:
        async with self._session_factory() as s:
            return await s.insert(query, *args)

    async def executemany(self, query: str, args_seq: Sequence[Sequence[Any]]) -> int:
        async with self._session_factory() as s:
            return await s.executemany(query, args_seq)

    @asynccontextmanager
    async def transaction(self):
        """事务上下文：BEGIN/COMMIT/ROLLBACK + 退出时复位审计会话变量。

        SHR-006：事务独占一条池连接；事务期间经 _tx_conn 上下文向嵌套的
        db.* 调用暴露当前事务 Session（复用同连接，防并发池自锁）；
        池 acquire 一律带超时，连接泄漏时以 PoolTimeoutError 报错而非挂死。
        """
        conn = await self._acquire_conn()
        s = Session(conn)
        s._in_tx = True
        token = _tx_conn.set(s)
        try:
            await conn.begin()
            yield s
            await conn.commit()
        except BaseException:
            await conn.rollback()
            raise
        finally:
            _tx_conn.reset(token)
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "SET " + ", ".join(f"{v} = NULL" for v in _CTX_VARS))
            except Exception as exc:  # 复位失败不能掩盖业务异常
                logger.warning("审计上下文复位失败：%s", exc)
            await self.pool.release(conn)

    async def set_user_context(self, conn: Session, user_id: Optional[int],
                               user_name: Optional[str] = None,
                               module: Optional[str] = None,
                               *, role: Optional[str] = None) -> None:
        """在事务连接上一条 SET 写满 8 个审计会话变量（触发器读取）。

        - user_name 未显式传入时按 user_id 从 sys_user 自动补全，
          保证审计日志可追溯真实操作人（ISS-1 修复）。
        - 请求侧五项（role/ip/ua/url/method）取自请求中间件写入的 contextvars，
          调用方无需感知；未处于请求上下文（后台任务、迁移）时落 NULL。
        - 八项全部显式赋值（含 NULL），不复用连接上的残留值。
        - `role` 仅在请求上下文取不到角色时用于覆盖（如登录接口：此刻还没有 token）。
        """
        if not user_name and user_id is not None:
            user_name = await conn.fetchval(
                "SELECT username FROM public.sys_user WHERE id = $1", user_id
            )
        request_ctx = current_request_context()
        # 八项一次写满：缺项也要显式置 NULL，否则连接回池后的残留值会串到下一次写
        values: dict[str, Optional[str]] = {v: None for v in AUDIT_CONTEXT_VARS}
        values[USER_ID_VAR] = str(user_id) if user_id is not None else None
        values[USER_NAME_VAR] = user_name or None
        values[MODULE_VAR] = module or None
        values.update(request_ctx)
        if role:
            values[ROLE_VAR] = role
        await conn.execute(
            "SET " + ", ".join(f"{v} = ${i + 1}" for i, v in enumerate(AUDIT_CONTEXT_VARS)),
            *(values[v] for v in AUDIT_CONTEXT_VARS),
        )


def create_database(default_db: Optional[str] = None) -> Database:
    """工厂：创建绑定默认库的 Database 实例。

    各服务 shim 调用，例如：
        db = create_database("quota")
    """
    return Database(default_db=default_db)
