"""共享数据库迁移 Runner（自研，Flyway 模式）。

约定（见 docs/数据库Schema所有权与变更约定.md）：
- 每个服务一套脚本目录：services/<svc>/backend/db/migration/
- 脚本命名：V<版本号>__<描述>.sql（双下划线），版本号为正整数，按数值升序执行
- 每个服务一张历史表：schema_migrations_<service>，记录版本/校验和/耗时
- 已应用脚本内容被修改（校验和不匹配）→ 启动失败，防止环境间结构漂移
- 多服务并发启动通过全局 advisory lock 串行化（跨服务可能变更共享 public 表）

用法（FastAPI lifespan 中，db 连接池建立之前调用）：

    from ywjg_common import migration
    applied = await migration.run("quota", Path("db/migration"))

已有环境首次接入（结构已由旧初始化脚本建立）时，用 baseline 登记：

    await migration.run("quota", Path("db/migration"), baseline_version=1)
    # 登记 <=1 的版本为已应用，不实际执行；仅 >1 的版本正常执行
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path

import asyncpg

from .config import get_settings

logger = logging.getLogger(__name__)

# 全局迁移锁（跨服务串行）：bigint advisory lock key，取 "YWJG-MIG" 定值
_ADVISORY_LOCK_KEY = 0x59574A47_4D4947

_FILE_PATTERN = re.compile(r"^V(\d+)__(.+)\.sql$", re.IGNORECASE)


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
    return f"schema_migrations_{service.replace('-', '_')}"


def discover(sql_dir: Path) -> list[tuple[int, str, Path]]:
    """扫描目录，返回 [(version, description, path)]，按版本升序。

    校验：目录必须存在；命名不合规 / 版本号重复 → 报错。
    """
    if not sql_dir.is_dir():
        raise MigrationError(f"迁移目录不存在：{sql_dir}（每个服务必须持有 db/migration/）")

    found: dict[int, tuple[str, Path]] = {}
    for f in sorted(sql_dir.iterdir()):
        if not f.is_file():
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


async def run(
    service: str,
    sql_dir: Path | str,
    baseline_version: int | None = None,
) -> list[int]:
    """执行迁移，返回本次实际应用的版本号列表。

    baseline_version：已有环境首次接入时，<= 该版本只登记不执行。
    """
    sql_dir = Path(sql_dir)
    migrations = discover(sql_dir)
    settings = get_settings()

    conn = await asyncpg.connect(
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )
    try:
        # 全局锁：跨服务串行（pg_advisory_lock 为会话级锁，绑定本连接，
        # 异常断开自动释放；unlock 在 finally 中显式执行）
        await conn.execute("SELECT pg_advisory_lock($1)", _ADVISORY_LOCK_KEY)
        try:
            applied = await _run_locked(conn, service, migrations, baseline_version)
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", _ADVISORY_LOCK_KEY)
        return applied
    finally:
        await conn.close()


async def _run_locked(
    conn: asyncpg.Connection,
    service: str,
    migrations: list[tuple[int, str, Path]],
    baseline_version: int | None,
) -> list[int]:
    table = _history_table(service)
    await conn.execute(f"""
        CREATE TABLE IF NOT EXISTS "{table}" (
            version      INTEGER PRIMARY KEY,
            description  TEXT NOT NULL,
            checksum     CHAR(64) NOT NULL,
            applied_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            execution_ms INTEGER
        )
    """)
    rows = await conn.fetch(f'SELECT version, checksum FROM "{table}"')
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

        is_baseline = baseline_version is not None and version <= baseline_version
        if is_baseline:
            await conn.execute(
                f'INSERT INTO "{table}" (version, description, checksum, execution_ms) '
                f"VALUES ($1, $2, $3, NULL)",
                version, desc, checksum,
            )
            logger.info("[%s] baseline 登记 V%d__%s（不执行）", service, version, desc)
            continue

        import time
        started = time.monotonic()
        try:
            async with conn.transaction():
                # asyncpg 无参数 execute 走简单查询协议，支持多语句脚本
                await conn.execute(text)
                await conn.execute(
                    f'INSERT INTO "{table}" (version, description, checksum, execution_ms) '
                    f"VALUES ($1, $2, $3, $4)",
                    version, desc, checksum, 0,
                )
        except Exception as exc:
            raise MigrationError(
                f"[{service}] 迁移脚本执行失败：V{version}__{desc}（{path.name}）：{exc}") from exc
        elapsed = int((time.monotonic() - started) * 1000)
        # 事务内无法拿到真实耗时，事后补记（失败不影响正确性）
        await conn.execute(
            f'UPDATE "{table}" SET execution_ms=$1 WHERE version=$2', elapsed, version)
        newly_applied.append(version)
        logger.info("[%s] 已应用 V%d__%s（%dms）", service, version, desc, elapsed)

    if not newly_applied:
        logger.info("[%s] 数据库结构已是最新（共 %d 个版本）", service, len(migrations))
    else:
        logger.info("[%s] 迁移完成：新应用 %d 个版本 -> %s",
                    service, len(newly_applied), newly_applied)
    return newly_applied
