"""data-front 同步任务调度器：APScheduler CronTrigger + Redis 分布式锁。

- 启动时从 df_sync_task(enabled=1) 注册 job
- overlap_policy=skip：上批未完成跳过（Redis SET NX 锁实现）
- 全局并发上限（信号量，默认 3）
- 配置变更后由 API 层调用 reload() 重建 job
- Redis 未启用（单实例开发态）：锁退化为进程内互斥，语义一致
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time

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

# Redis 未启用时的进程内锁降级：key -> (token, expire_at)
_mem_locks: dict[str, tuple[str, float]] = {}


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


async def release_lock(key: str, token: str) -> None:
    try:
        cur = await redis_client.client.get(key)
        if cur == token:  # 只释放自己的锁（防误删他人锁）
            await redis_client.client.delete(key)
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


async def _run_with_lock(task_id: int):
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(_MAX_CONCURRENT)
    lock_key = f"df:sync:lock:{task_id}"
    token = await try_lock(lock_key, ttl=3600)
    if token is None:
        logger.info("同步任务 %s 上批未完成，跳过（overlap=skip）", task_id)
        return
    try:
        async with _semaphore:
            task = await task_sql.get_sync_task(db, task_id)
            if task is None or not task["enabled"]:
                return
            if task["view_status"] != "live":
                logger.info("任务 %s 视图未上线（%s），跳过", task["task_code"], task["view_status"])
                await task_sql.touch_sync_task_status(
                    db, task_id=task_id, status="skipped", message="视图未上线")
                return
            await run_sync_task(dict(task), trigger_type="cron")
    finally:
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
    for t in tasks:
        try:
            trig = CronTrigger(**_parse_cron(t["cron_expr"]))
        except ValueError as e:
            logger.warning("任务 %s cron 非法: %s", t["task_code"], e)
            continue
        _scheduler.add_job(
            _run_with_lock, trig, id=f"df-sync-{t['id']}", args=[t["id"]],
            name=t["task_code"], replace_existing=True,
        )
    logger.info("已注册同步任务 %d 个", len(tasks))
    return len(tasks)


async def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("调度器已停止")


def scheduler_app_name() -> str:
    return get_settings().app_name
