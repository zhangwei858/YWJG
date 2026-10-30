"""data-front 同步任务调度器：APScheduler CronTrigger + Redis 分布式锁。

- 启动时从 df_sync_task(enabled=1) 注册 job
- overlap_policy=skip：上批未完成跳过（Redis SET NX 锁实现）
- 全局并发上限（信号量，默认 3）
- 配置变更后由 API 层调用 reload() 重建 job
- Redis 未启用（单实例开发态）：锁退化为进程内互斥，语义一致
- 锁 TTL 与续期（P1-5）：TTL 取 4h 常量（df_sync_task 暂无任务级 TTL 列，
  先常量兜底，如需按任务配置再加列）；持锁期间由心跳协程按 TTL/3 续期，
  释放/续期均走 Lua compare-and-*，原子且只操作自己的 token
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from ..config import get_settings
from ..database import db
from ..redis_client import redis_client
from ..sql import tasks as task_sql
from ..engine.sync_runner import run_sync_task

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None
_semaphore: asyncio.Semaphore | None = None
_MAX_CONCURRENT = 3

_TZ = "Asia/Shanghai"

# P1-5：锁 TTL 常量 4h（任务级覆盖需 df_sync_task 加列，暂不做）；心跳按 TTL/3 续期
_LOCK_TTL_SECONDS = 4 * 3600

# Redis 未启用时的进程内锁降级：key -> (token, expire_at)
_mem_locks: dict[str, tuple[str, float]] = {}

# 原子释放：值等于本 token 才删（P1-5：原 GET+DEL 两步存在误删他人锁竞态）
_RELEASE_LUA = (
    "if redis.call('GET', KEYS[1]) == ARGV[1] then "
    "return redis.call('DEL', KEYS[1]) else return 0 end"
)
# 原子续期：值等于本 token 才 EXPIRE（他人持锁时拒绝续期）
_RENEW_LUA = (
    "if redis.call('GET', KEYS[1]) == ARGV[1] then "
    "return redis.call('EXPIRE', KEYS[1], ARGV[2]) else return 0 end"
)


async def try_lock(key: str, ttl: int) -> str | None:
    """拿锁成功返回 token（释放时校验），失败返回 None。"""
    token = secrets.token_hex(8)
    try:
        ok = await redis_client.client.set(key, token, nx=True, ex=ttl)
    except RuntimeError:  # Redis 未启用 → 进程内互斥（asyncio 单线程，同步段原子）
        now = time.monotonic()
        cur = _mem_locks.get(key)
        if cur and cur[1] > now:
            return None
        _mem_locks[key] = (token, now + ttl)
        return token
    return token if ok else None


async def renew_lock(key: str, token: str, ttl: int) -> bool:
    """续期：仅当锁值仍为本 token 时刷新 TTL（Lua compare-and-expire，P1-5）。"""
    try:
        return bool(await redis_client.client.eval(_RENEW_LUA, 1, key, token, ttl))
    except RuntimeError:
        cur = _mem_locks.get(key)
        if cur and cur[0] == token:
            _mem_locks[key] = (cur[0], time.monotonic() + ttl)
            return True
        return False


async def release_lock(key: str, token: str) -> None:
    """原子释放：Lua compare-and-delete（P1-5）。"""
    try:
        await redis_client.client.eval(_RELEASE_LUA, 1, key, token)
    except RuntimeError:
        cur = _mem_locks.get(key)
        if cur and cur[0] == token:
            _mem_locks.pop(key, None)


def _parse_cron(expr: str) -> dict:
    """5 段 cron → APScheduler CronTrigger 参数（分 时 日 月 周）。"""
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"cron 表达式必须 5 段: {expr}")
    return dict(minute=parts[0], hour=parts[1], day=parts[2],
                month=parts[3], day_of_week=parts[4])


def _next_fire_at(cron_expr: str) -> datetime | None:
    """按任务 cron 计算下次触发时间（转 naive 北京时间落库 next_run_at，P2-2）。"""
    trig = CronTrigger(timezone=_TZ, **_parse_cron(cron_expr))
    nxt = trig.get_next_fire_time(None, datetime.now(ZoneInfo(_TZ)))
    return nxt.replace(tzinfo=None) if nxt else None


async def _write_next_run_at(task_id: int, cron_expr: str) -> None:
    try:
        await task_sql.set_next_run_at(db, task_id=task_id, next_run_at=_next_fire_at(cron_expr))
    except ValueError as e:
        logger.warning("任务 %s cron 非法，无法计算下次触发时间: %s", task_id, e)


async def _lock_heartbeat(key: str, token: str, stop: asyncio.Event) -> None:
    """持锁心跳：每 TTL/3 续期一次（P1-5：长任务超锁 TTL 会失去互斥）。

    续期以 token 校验为前提；续期失败（锁被接管/过期）只告警不中断任务，
    互斥语义降级由 overlap=skip 的 Redis 锁粒度兜底并留日志可查。
    """
    interval = max(_LOCK_TTL_SECONDS // 3, 60)
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            # 续期带 token 校验（Redis Lua compare-and-expire；降级路径内存比对）
            ok = await renew_lock(key, token, _LOCK_TTL_SECONDS)
            if not ok:
                logger.warning("锁 %s 续期失败（可能已被接管），任务继续执行但互斥失效", key)


async def _run_with_lock(task_id: int):
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(_MAX_CONCURRENT)
    lock_key = f"df:sync:lock:{task_id}"
    token = await try_lock(lock_key, ttl=_LOCK_TTL_SECONDS)
    if token is None:
        logger.info("同步任务 %s 上批未完成，跳过（overlap=skip）", task_id)
        return
    stop = asyncio.Event()
    heartbeat = asyncio.get_running_loop().create_task(_lock_heartbeat(lock_key, token, stop))
    try:
        async with _semaphore:
            task = await task_sql.get_sync_task(db, task_id)
            if task is None or not task["enabled"]:
                return
            # P2-2：每轮认领后计算并回填下次触发时间（next_run_at 供监控/界面可见）
            await _write_next_run_at(task_id, task["cron_expr"])
            if task["view_status"] != "live":
                logger.info("任务 %s 视图未上线（%s），跳过", task["task_code"], task["view_status"])
                await task_sql.touch_sync_task_status(
                    db, task_id=task_id, status="skipped", message="视图未上线")
                return
            await run_sync_task(dict(task), trigger_type="cron")
    finally:
        stop.set()
        await heartbeat
        await release_lock(lock_key, token)


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    _scheduler.start()
    logger.info("调度器已启动")
    asyncio.get_running_loop().create_task(reload_jobs())


async def reload_jobs() -> int:
    """（重新）注册全部 enabled 同步任务。"""
    global _scheduler
    if _scheduler is None:
        return 0
    for job in list(_scheduler.get_jobs()):
        if job.id.startswith("df-sync-"):
            job.remove()
    tasks = await task_sql.enabled_sync_tasks(db)
    registered = 0
    for t in tasks:
        try:
            trig = CronTrigger(timezone=_TZ, **_parse_cron(t["cron_expr"]))
        except ValueError as e:
            # P2-2：非法 cron 不再静默跳过——上报任务状态（last_status=failed），
            # 界面/批次监控可见，且 reload 返回的注册数不含该任务
            logger.warning("任务 %s cron 非法: %s", t["task_code"], e)
            await task_sql.touch_sync_task_status(
                db, task_id=t["id"], status="failed",
                message=f"cron 表达式非法，未调度: {e}")
            continue
        _scheduler.add_job(
            _run_with_lock, trig, id=f"df-sync-{t['id']}", args=[t["id"]],
            name=t["task_code"], replace_existing=True,
        )
        try:
            await task_sql.set_next_run_at(db, task_id=t["id"], next_run_at=_next_fire_at(t["cron_expr"]))
        except ValueError as e:
            logger.warning("任务 %s next_run_at 计算失败: %s", t["task_code"], e)
        registered += 1
    logger.info("已注册同步任务 %d 个", registered)
    return registered


async def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("调度器已停止")


def scheduler_app_name() -> str:
    return get_settings().app_name


def spawn_bg(coro, what: str) -> None:
    """fire-and-forget 后台任务：挂 done_callback 记录未捕获异常（P2-8 防静默丢失）。"""
    t = asyncio.get_running_loop().create_task(coro)

    def _done(task: asyncio.Task) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("后台任务异常（%s）: %s: %s", what, type(exc).__name__, exc,
                         exc_info=exc)

    t.add_done_callback(_done)
