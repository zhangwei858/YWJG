"""消费任务调度器（契约见 docs/data-front服务设计方案.md 3.5）：

- 启动注册本服务 enabled 消费任务（APScheduler cron）
- 每 30s 轮询：热加载配置变化 + 认领 trigger_requested 手动触发
- 执行前检查 depends_on_task_code（对应同步任务当日成功）
- 执行结果回写 df_consume_task + df_batch（task_type='consume'）
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from ..database import db
from ..redis_client import redis_client
from ..sql import consume as sql
from .runners import RUNNERS

logger = logging.getLogger(__name__)

SERVICE = "bern-drg"

_scheduler: AsyncIOScheduler | None = None
_mem_locks: dict[str, tuple[str, float]] = {}
_running: set[str] = set()  # 进程内执行中任务（防同任务并发）


def _parse_cron(expr: str) -> dict:
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"cron 表达式必须 5 段: {expr}")
    return dict(minute=parts[0], hour=parts[1], day=parts[2],
                month=parts[3], day_of_week=parts[4])


async def _try_lock(key: str, ttl: int = 3600) -> str | None:
    token = secrets.token_hex(8)
    try:
        ok = await redis_client.client.set(key, token, nx=True, ex=ttl)
        return token if ok else None
    except RuntimeError:
        now = time.monotonic()
        cur = _mem_locks.get(key)
        if cur and cur[1] > now:
            return None
        _mem_locks[key] = (token, now + ttl)
        return token


async def _release(key: str, token: str) -> None:
    try:
        cur = await redis_client.client.get(key)
        if cur == token:
            await redis_client.client.delete(key)
    except RuntimeError:
        cur = _mem_locks.get(key)
        if cur and cur[0] == token:
            _mem_locks.pop(key, None)


async def execute(task_code: str, trigger_type: str = "cron") -> None:
    """执行一个消费任务（完整契约：依赖检查→批次登记→跑批→状态回写）。"""
    if task_code in _running:
        logger.info("消费任务 %s 上批未完成，跳过", task_code)
        return
    _running.add(task_code)
    lock_key = f"df:consume:lock:{SERVICE}:{task_code}"
    token = await _try_lock(lock_key)
    started = time.monotonic()
    try:
        if token is None:
            await sql.report_status(
                db, task_code=task_code, status="skipped",
                message="上批未完成，本批跳过", rows=0, duration_ms=0,
            )
            return
        tasks = {t["task_code"]: t for t in await sql.my_tasks(db, SERVICE)}
        task = tasks.get(task_code)
        if task is None or not task["enabled"]:
            return
        # 依赖检查：同步任务当日成功才跑
        if task["depends_on_task_code"] and not await sql.depends_ok(
            db, task["depends_on_task_code"]
        ):
            await sql.report_status(
                db, task_code=task_code, status="skipped",
                message=f"依赖任务 {task['depends_on_task_code']} 当日未成功，推迟",
                rows=0, duration_ms=0,
            )
            return
        batch = await sql.create_batch(
            db, task_id=task["id"], trigger_type=trigger_type
        )
        runner = RUNNERS.get(task_code)
        try:
            if runner is None:
                raise RuntimeError(f"未实现消费任务: {task_code}")
            rows, msg = await runner(db)
            duration = int((time.monotonic() - started) * 1000)
            await sql.finish_batch(
                db, batch_id=batch["id"], status="success", rows=rows,
                duration_ms=duration, error=None,
            )
            await sql.report_status(
                db, task_code=task_code, status="success", message=msg,
                rows=rows, duration_ms=duration,
            )
        except Exception as e:  # noqa: BLE001
            duration = int((time.monotonic() - started) * 1000)
            err = f"{type(e).__name__}: {e}"
            logger.exception("消费任务 %s 失败", task_code)
            await sql.finish_batch(
                db, batch_id=batch["id"], status="failed", rows=0,
                duration_ms=duration, error=err,
            )
            await sql.report_status(
                db, task_code=task_code, status="failed", message=err,
                rows=0, duration_ms=duration,
            )
    finally:
        if token is not None:
            await _release(lock_key, token)
        _running.discard(task_code)


async def _poll_cycle() -> None:
    """30s 轮询：热加载配置 + 认领手动触发。"""
    try:
        await _reload_jobs()
        for t in await sql.claim_triggered(db, SERVICE):
            asyncio.get_running_loop().create_task(
                execute(t["task_code"], trigger_type="trigger_requested")
            )
    except Exception:  # noqa: BLE001 - 轮询失败不能杀死调度器
        logger.exception("消费调度轮询异常")


def _jobs_signature(tasks) -> str:
    return ";".join(f"{t['id']}:{t['cron_expr']}:{t['enabled']}" for t in tasks)


async def _reload_jobs() -> None:
    assert _scheduler is not None
    tasks = await sql.my_tasks(db, SERVICE)
    sig_now = _jobs_signature(tasks)
    sig_old = getattr(_reload_jobs, "_sig", None)
    if sig_now == sig_old:
        return
    for job in list(_scheduler.get_jobs()):
        if job.id.startswith("df-consume-"):
            job.remove()
    for t in tasks:
        if not t["enabled"]:
            continue
        try:
            trig = CronTrigger(**_parse_cron(t["cron_expr"]))
        except ValueError as e:
            logger.warning("消费任务 %s cron 非法: %s", t["task_code"], e)
            continue
        _scheduler.add_job(
            execute, trig, id=f"df-consume-{t['id']}", args=[t["task_code"]],
            name=t["task_code"], replace_existing=True,
        )
    _reload_jobs._sig = sig_now
    logger.info("消费任务已注册（%s）: %s", SERVICE,
                [t["task_code"] for t in tasks if t["enabled"]])


async def start_consume_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    _scheduler.add_job(
        _poll_cycle, IntervalTrigger(seconds=30), id="df-consume-poll",
        replace_existing=True,
    )
    _scheduler.start()
    await _reload_jobs()
    logger.info("%s 消费调度器已启动", SERVICE)


async def stop_consume_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("%s 消费调度器已停止", SERVICE)
