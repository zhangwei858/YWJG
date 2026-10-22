"""共享数据库迁移 Runner（自研，Flyway 模式，MySQL 8.0）。

约定（见 docs/数据库Schema所有权与变更约定.md）：
- 每个服务一套脚本目录：services/<svc>/backend/db/migration/
- 脚本命名：V<版本号>__<描述>.sql（双下划线），版本号为正整数，按数值升序执行
- 每个服务一张历史表：public.schema_migrations_<service>，记录版本/校验和/耗时
- 已应用脚本内容被修改（校验和不匹配）→ 启动失败，防止环境间结构漂移
- 多服务并发启动通过 GET_LOCK 串行化（跨服务可能变更共享 public 库）

用法（FastAPI lifespan 中，db 连接池建立之前调用）：

    from ywjg_common import migration
    applied = await migration.run("quota", Path("db/migration"))

已有环境首次接入（结构已由旧初始化脚本建立）时，用 baseline 登记：

    await migration.run("quota", Path("db/migration"), baseline_version=1)
    # 登记 <=1 的版本为已应用，不实际执行；仅 >1 的版本正常执行

与 PostgreSQL 版的行为差异（MySQL 语义决定，不是缺陷）：
- **DDL 在 MySQL 中隐式提交**，脚本无法整体回滚；失败即中断启动，人工修复后重跑
  （脚本必须幂等：CREATE TABLE IF NOT EXISTS / CREATE OR REPLACE / DROP-then-CREATE）。
- 脚本内可写 `DELIMITER //` 指令来包裹存储过程/触发器体，Runner 自带切分器识别。
- 一域一库：脚本必须显式写 `库名`.`表名`（或 USE），Runner 会先确保域库存在。
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import time
from pathlib import Path

import aiomysql

from .config import get_settings
from .database import connect_kwargs
from .sqlbind import literal

logger = logging.getLogger(__name__)

# 全局迁移锁：跨服务串行（MySQL GET_LOCK 为会话级锁，连接断开自动释放）
_LOCK_NAME = "ywjg_migration"
_LOCK_TIMEOUT = 60

_FILE_PATTERN = re.compile(r"^V(\d+)__(.+)\.sql$", re.IGNORECASE)
# 客户端指令：DELIMITER 变更（Runner 自己切分，服务端不认这条）
_DELIM_RE = re.compile("[ \t]*DELIMITER[ \t]+(\S+)[ \t]*(?:\r?\n|$)", re.IGNORECASE)
_META_DB = "public"


class MigrationError(RuntimeError):
    """迁移失败：服务必须终止启动。"""


def baseline_from_env(var: str = "MIGRATION_BASELINE") -> int | None:
    """读取 baseline 环境变量（各服务 main.py 统一走本函数，禁止裸 int()）。

    - 未设置 / 空白 → None（正常启动，全部脚本按序执行）
    - 整数 → 返回该值（<= 该版本只登记不执行）
    - 其他值 → MigrationError（fail fast，给出可读报错而非 ValueError 堆栈）
    """
    raw = os.getenv(var)
    if raw is None or not raw.strip():
        return None
    if not raw.strip().isdigit():
        raise MigrationError(f"环境变量 {var} 必须是整数（如 1），当前值：{raw!r}")
    return int(raw)


def _history_table(service: str) -> str:
    # SHR-034：服务名直接拼进历史表名标识符，必须白名单校验防反引号逃逸
    safe = service.replace("-", "_")
    if not re.fullmatch(r"[A-Za-z0-9_]+", safe):
        raise MigrationError(f"非法服务名（仅允许字母/数字/下划线/连字符）：{service!r}")
    return f"`{_META_DB}`.`schema_migrations_{safe}`"


def discover(sql_dir: Path) -> list[tuple[int, str, Path]]:
    """扫描目录，返回 [(version, description, path)]，按版本升序。

    校验：目录必须存在；命名不合规 / 版本号重复 → 报错。
    以 `_` 开头的 .sql 是转换工具留下的备查文件（如 _deferred_routines.sql），不执行。
    """
    if not sql_dir.is_dir():
        raise MigrationError(f"迁移目录不存在：{sql_dir}（每个服务必须持有 db/migration/）")

    found: dict[int, tuple[str, Path]] = {}
    for f in sorted(sql_dir.iterdir()):
        if not f.is_file() or f.suffix != ".sql" or f.name.startswith("_"):
            continue
        m = _FILE_PATTERN.match(f.name)
        if not m:
            raise MigrationError(f"迁移文件命名不合规（应为 V<n>__<描述>.sql）：{f.name}")
        version = int(m.group(1))
        if version in found:
            raise MigrationError(f"迁移版本号重复：V{version}（{found[version][1].name} 与 {f.name}）")
        found[version] = (m.group(2), f)
    return [(v, d, p) for v, (d, p) in sorted(found.items())]


def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- 脚本切分
def split_mysql_script(text: str) -> list[str]:
    """按 DELIMITER 指令切分 SQL 脚本，识别字符串/反引号/注释，返回语句列表。

    MySQL 客户端的 DELIMITER 是客户端指令而非服务端语法，aiomysql 一次只发一条语句，
    因此必须由本切分器保证存储过程 / 触发器体内部分号不被误切。
    """
    stmts: list[str] = []
    buf: list[str] = []
    delim = ";"
    i, n = 0, len(text)
    while i < n:
        # 行首 DELIMITER 指令
        if not buf or not "".join(buf).strip():
            m = _DELIM_RE.match(text, i)
            if m:
                delim = m.group(1)
                i = m.end()
                continue
        c = text[i]
        if c == "-" and text[i:i + 2] == "--" and (i + 2 >= n or text[i + 2] in " \t\r\n"):
            nl = text.find("\n", i)
            i = nl if nl != -1 else n
            continue
        if c == "#" or (c == "/" and text[i:i + 2] == "/*"):
            if c == "#":
                nl = text.find("\n", i)
                i = nl if nl != -1 else n
            elif text[i:i + 3] == "/*!":
                # SHR-021：/*! ... */ 是 MySQL 可执行注释（mysqldump 导出触发器/存储
                # 过程时常用），不能整块丢弃——去掉 /*!版本号 标记后按普通 SQL 处理，
                # 内部分号由外层 delim 逻辑正常切分。
                end = text.find("*/", i + 2)
                end_plus = (end + 2) if end != -1 else n
                inner = re.sub(r"^\d+\s*", "", text[i + 3:end_plus - 2])
                buf.append(inner)
                i = end_plus
            else:
                end = text.find("*/", i + 2)
                i = (end + 2) if end != -1 else n
            continue
        if c in "'\"`":
            j = _skip_quoted(text, i)
            buf.append(text[i:j])
            i = j
            continue
        if text.startswith(delim, i):
            s = "".join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
            i += len(delim)
            continue
        buf.append(c)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _skip_quoted(s: str, i: int) -> int:
    """从引号起始位扫到配对的结束引号，返回其后一位下标。"""
    q = s[i]
    j, n = i + 1, len(s)
    while j < n:
        if q != "`" and s[j] == "\\":
            j += 2
            continue
        if s[j] == q:
            if q == "'" and j + 1 < n and s[j + 1] == "'":
                j += 2
                continue
            return j + 1
        j += 1
    return n


# --------------------------------------------------------------------------- 执行
async def run(service: str, sql_dir: Path | str,
              baseline_version: int | None = None) -> list[int]:
    """执行迁移，返回本次实际应用的版本号列表。

    baseline_version：已有环境首次接入时，<= 该版本只登记不执行。
    """
    sql_dir = Path(sql_dir)
    migrations = discover(sql_dir)
    settings = get_settings()

    conn = await aiomysql.connect(
        # 视图/触发器的 sql_mode 会被记进对象定义，迁移会话必须与服务会话同模式；
        # 账号口令同样复用 connect_kwargs：配了 DB_DEFAULTS_FILE 就不经环境变量
        **connect_kwargs(),
    )
    try:
        await _ensure_domains(conn, settings.db_domains)
        rows = await _execute(
            conn, f"SELECT GET_LOCK('{_LOCK_NAME}', {int(_LOCK_TIMEOUT)}) AS ok", fetch=True)
        # SHR-034：GET_LOCK 可能返回 NULL（连接被 kill/异常），直接 int(None) 会
        # 抛 TypeError 且绕过 MigrationError 的"启动失败"语义
        if not rows:
            raise MigrationError(
                f"未取得迁移锁 {_LOCK_NAME}（锁查询无结果，检查数据库连接）")
        locked = list(rows[0].values())[0]
        if locked is None:
            raise MigrationError(
                f"未取得迁移锁 {_LOCK_NAME}：GET_LOCK 返回 NULL（连接异常或被中断）")
        if int(locked) != 1:
            raise MigrationError(f"未取得迁移锁 {_LOCK_NAME}（超时 {_LOCK_TIMEOUT}s）")
        try:
            return await _run_locked(conn, service, migrations, baseline_version)
        finally:
            await _execute(conn, f"SELECT RELEASE_LOCK('{_LOCK_NAME}')")
    finally:
        conn.close()


async def _ensure_domains(conn, domains: list[str]) -> None:
    """一域一库：MySQL 没有 search_path，域库必须先存在才能建表。"""
    for db in domains:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", db):
            raise MigrationError(f"非法库名：{db}")
        await _execute(
            conn,
            f"CREATE DATABASE IF NOT EXISTS `{db}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci",
        )


async def _execute(conn, sql: str, fetch: bool = False):
    async with conn.cursor(aiomysql.DictCursor) as cur:
        await cur.execute(sql)
        return list(await cur.fetchall()) if fetch else None


async def _run_locked(
    conn: aiomysql.Connection,
    service: str,
    migrations: list[tuple[int, str, Path]],
    baseline_version: int | None,
) -> list[int]:
    table = _history_table(service)
    await _execute(conn, f"""
        CREATE TABLE IF NOT EXISTS {table} (
            version      INT PRIMARY KEY,
            description  VARCHAR(255) NOT NULL,
            checksum     CHAR(64) NOT NULL,
            applied_at   DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
            execution_ms INT NULL
        )
    """)
    rows = await _execute(conn, f"SELECT version, checksum FROM {table}", fetch=True)
    applied_map: dict[int, str] = {r["version"]: r["checksum"] for r in rows}

    # 完整性校验：历史表记录的版本必须仍有对应文件且内容未变（防篡改/防误删）
    file_map = {v: (d, p) for v, d, p in migrations}
    for version, old_sum in applied_map.items():
        if version not in file_map:
            raise MigrationError(
                f"[{service}] 版本 V{version} 已应用但脚本文件缺失，禁止启动（如确需回退请联系负责人）")
        text = file_map[version][1].read_text(encoding="utf-8")
        if _checksum(text) != old_sum:
            raise MigrationError(
                f"[{service}] 版本 V{version} 的脚本内容与已应用版本不一致（篡改检测），禁止启动")

    newly_applied: list[int] = []
    for version, desc, path in migrations:
        text = path.read_text(encoding="utf-8")
        checksum = _checksum(text)
        if version in applied_map:
            continue
        if baseline_version is not None and version <= baseline_version:
            await _execute(
                conn,
                f"INSERT INTO {table} (version, description, checksum, execution_ms) "
                f"VALUES ({int(version)}, {_quote(desc)}, {_quote(checksum)}, NULL)",
            )
            logger.info("[%s] baseline 登记 V%d__%s（不执行）", service, version, desc)
            continue

        started = time.monotonic()
        statements = split_mysql_script(text)
        for idx, stmt in enumerate(statements, start=1):
            try:
                await _execute(conn, stmt)
            except Exception as exc:
                raise MigrationError(
                    f"[{service}] V{version}__{desc} 第 {idx}/{len(statements)} 条语句失败："
                    f"{exc}\n  SQL: {stmt[:300]}") from exc
        elapsed = int((time.monotonic() - started) * 1000)
        await _execute(
            conn,
            f"INSERT INTO {table} (version, description, checksum, execution_ms) "
            f"VALUES ({int(version)}, {_quote(desc)}, {_quote(checksum)}, {int(elapsed)})",
        )
        newly_applied.append(version)
        logger.info("[%s] 已应用 V%d__%s（%d 条语句，%dms）",
                    service, version, desc, len(statements), elapsed)

    if not newly_applied:
        logger.info("[%s] 数据库结构已是最新（共 %d 个版本）", service, len(migrations))
    else:
        logger.info("[%s] 迁移完成：新应用 %d 个版本 -> %s",
                    service, len(newly_applied), newly_applied)
    return newly_applied


def _quote(s: str) -> str:
    return literal(s)
