"""data-front 同步任务调度器：APScheduler CronTrigger + Redis 租约锁。

- 启动时从 df_sync_task(enabled=1) 注册 job，并把下次触发时间回写 next_run_at
- 同一任务互斥由 Redis 租约锁保证：SET NX + 心跳续租 + CAS 释放（DF-008）
- overlap_policy：skip=拿不到锁立即记 skipped 批次；queue=有界等待上一批放锁，超时同样记 skipped
- 全局并发上限（信号量，DF_SYNC_MAX_CONCURRENT）
- 配置变更后由 API 层调用 reload_jobs() 重建 job
- Redis 未启用（单实例开发态）：锁落在共享降级存储（SHR-005 文件键仓），
  不再用进程内 dict——多 worker 各自一把锁等于没有锁
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from typing import Any, Awaitable, Coroutine, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from ..config import get_settings
from ..database import db
from ..engine.sync_runner import run_sync_task
from ..redis_client import redis_client
from ..sql import batches as batch_sql
from ..sql import tasks as task_sql

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None
_semaphore: asyncio.Semaphore | None = None

# 后台任务强引用（DF-023：改前 create_task 返回值即丢，异常无人消费、任务可被 GC）
_background_tasks: set[asyncio.Task] = set()

# queue 策略轮询间隔（秒）
_QUEUE_POLL_SECONDS = 5.0


def _lock_key(task_id: int) -> str:
    return f"df:sync:lock:{task_id}"


def spawn(coro: Coroutine[Any, Any, Any], *, name: str = "") -> asyncio.Task:
    """后台执行并持有引用，完成后记日志再释放（异常不再静默蒸发）。"""
    task = asyncio.create_task(coro, name=name or None)
    _background_tasks.add(task)
    task.add_done_callback(_task_done)
    return task


def _task_done(task: asyncio.Task) -> None:
    _background_tasks.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("后台任务 %s 执行失败：%s: %s", task.get_name(), type(exc).__name__, exc)


async def try_lock(key: str, ttl: int) -> Optional[str]:
    """拿锁成功返回 token（释放时校验），失败返回 None。"""
    token = secrets.token_hex(8)
    return token if await redis_client.set_if_absent(key, token, ttl) else None


async def release_lock(key: str, token: str) -> None:
    """CAS 释放：只有持有者能删（改前 GET 后 DEL 两步之间有窗口，会误删他人新锁）。"""
    if not await redis_client.compare_delete(key, token):
        logger.warning("锁 %s 已非本次持有（过期或被抢占），跳过释放", key)


async def _renew_loop(key: str, token: str, ttl: int) -> None:
    """心跳续租：长批次不应被 TTL 截断，崩溃批次则靠 TTL 自然释放。"""
    interval = max(30, ttl // 3)
    while True:
        await asyncio.sleep(interval)
        try:
            ok = await redis_client.renew(key, token, ttl)
        except Exception as exc:  # noqa: BLE001 - 续租失败不得打断业务执行
            logger.warning("锁 %s 续租异常：%s", key, exc)
            return
        if not ok:
            logger.error("锁 %s 续租失败（锁已丢失），本批仍继续执行但可能与下一批重叠", key)
            return


async def _acquire_lock(task_id: int, *, overlap_policy: str, ttl: int) -> Optional[str]:
    """按 overlap_policy 取锁；queue 为有界等待，超时返回 None。"""
    key = _lock_key(task_id)
    token = await try_lock(key, ttl)
    if token is not None or overlap_policy != "queue":
        return token
    wait = max(0, get_settings().df_sync_queue_wait)
    if wait == 0:
        return None
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        await asyncio.sleep(min(_QUEUE_POLL_SECONDS, max(0.5, deadline - time.monotonic())))
        token = await try_lock(key, ttl)
        if token is not None:
            return token
    return None


async def _record_skip(task: dict, trigger_type: str, reason: str) -> None:
    """跳过也要留痕：改前只 log 一行，监控页看不到"这个时间点本该跑但没跑"。"""
    batch = await batch_sql.create_batch(
        db, task_type="sync", task_id=task["id"],
        view_def_id=task["view_def_id"], trigger_type=trigger_type,
    )
    await batch_sql.finish_batch(
        db, batch_id=batch["id"], status="skipped", rows_scanned=0, rows_upserted=0,
        rows_revoked=0, duration_ms=0, error_summary=reason,
    )
    await task_sql.touch_sync_task_status(
        db, task_id=task["id"], status="skipped", message=reason)
    logger.info("同步任务 %s 跳过：%s", task.get("task_code"), reason)


async def _run_with_lock(task_id: int, trigger_type: str = "cron",
                         batch_id: Optional[int] = None) -> dict:
    global _semaphore
    settings = get_settings()
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(max(1, settings.df_sync_max_concurrent))

    task = await task_sql.get_sync_task(db, task_id)
    if task is None:
        return {"status": "failed", "error": f"同步任务 {task_id} 不存在"}
    if not task["enabled"]:
        await _record_skip(task, trigger_type, "任务已禁用，手动/定时执行被拒绝")
        return {"status": "skipped", "reason": "disabled"}
    if task["view_status"] != "live":
        await _record_skip(task, trigger_type, f"视图未上线（{task['view_status']}）")
        return {"status": "skipped", "reason": "view_not_live"}

    ttl = max(60, settings.df_sync_lock_ttl)
    policy = (task["overlap_policy"] or "skip").lower()
    token = await _acquire_lock(task_id, overlap_policy=policy, ttl=ttl)
    if token is None:
        waited = f"等待 {settings.df_sync_queue_wait}s" if policy == "queue" else "未等待"
        await _record_skip(task, trigger_type, f"上一批仍在执行（{waited}），本轮跳过")
        return {"status": "skipped", "reason": "overlap"}

    key = _lock_key(task_id)
    heartbeat = spawn(_renew_loop(key, token, ttl), name=f"df-lock-hb-{task_id}")
    try:
        async with _semaphore:
            return await run_sync_task(dict(task), trigger_type=trigger_type,
                                        batch_id=batch_id)
    finally:
        heartbeat.cancel()
        await release_lock(key, token)


async def trigger_sync_now(task_id: int, *, trigger_type: str = "manual") -> int:
    """手动触发：先落一条 queued 批次再后台执行，返回 batch_id 供界面直接跳转。

    改前回"已触发同步执行"但批次表里什么都没有（run_sync_task 才建批次，
    而排队/失败期间无行可看），且 create_task 引用丢弃。
    """
    task = await task_sql.get_sync_task(db, task_id)
    if task is None:
        raise LookupError(f"同步任务 {task_id} 不存在")
    created = await batch_sql.create_batch(
        db, task_type="sync", task_id=task_id,
        view_def_id=task["view_def_id"], trigger_type=trigger_type, status="queued",
    )
    batch_id = created["id"]
    spawn(_run_with_lock(task_id, trigger_type=trigger_type, batch_id=batch_id),
          name=f"df-sync-{task_id}")
    return batch_id


def _next_run_of(job) -> Optional[str]:
    """把 APScheduler 的下次触发时间转成本地墙钟字符串（回写 next_run_at）。"""
    nxt = getattr(job, "next_run_time", None)
    if nxt is None:
        return None
    return nxt.strftime("%Y-%m-%d %H:%M:%S")


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
    _scheduler.start()
    logger.info("调度器已启动")
    spawn(reload_jobs(), name="df-reload-jobs-startup")


async def reload_jobs() -> tuple[int, list[dict[str, str]]]:
    """（重新）注册全部 enabled 同步任务。

    返回 (注册数, 失败清单)；改前返回 len(tasks)——cron 非法被 warning 跳过的任务
    也算"已重载成功"，界面显示 N 个任务在跑而实际少几个（DF-007）。
    """
    global _scheduler
    if _scheduler is None:
        return 0, []
    for job in list(_scheduler.get_jobs()):
        if job.id.startswith("df-sync-"):
            job.remove()
    tasks = await task_sql.enabled_sync_tasks(db)
    registered = 0
    failures: list[dict[str, str]] = []
    for t in tasks:
        try:
            trig = CronTrigger(**_parse_cron(t["cron_expr"]))
        except ValueError as e:
            logger.warning("任务 %s cron 非法: %s", t["task_code"], e)
            failures.append({"task_code": t["task_code"], "error": str(e)})
            continue
        job = _scheduler.add_job(
            _run_with_lock, trig, id=f"df-sync-{t['id']}", args=[t["id"]],
            name=t["task_code"], replace_existing=True,
        )
        registered += 1
        # DF-031：next_run_at 改前只有 SELECT，界面永远显示 null
        await task_sql.set_next_run_at(db, task_id=t["id"], next_run_at=_next_run_of(job))
    logger.info("已注册同步任务 %d 个（跳过 %d 个非法 cron）", registered, len(failures))
    return registered, failures


def _parse_cron(expr: str) -> dict:
    """5 段 cron → APScheduler CronTrigger 参数（分 时 日 月 周）。"""
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"cron 表达式必须 5 段: {expr}")
    return dict(minute=parts[0], hour=parts[1], day=parts[2],
                month=parts[3], day_of_week=parts[4])


def validate_cron(expr: str) -> None:
    """写入口的 cron 校验：5 段之外还必须是 CronTrigger 可解析的表达式。

    改前只做 len(parts)==5，`99 * * * *` 这类能落库、调度器注册时才
    warning 跳过——PUT 仍返回"已更新"（DF-007）。
    """
    try:
        CronTrigger(**_parse_cron(expr))
    except (ValueError, KeyError) as exc:
        raise ValueError(f"cron 表达式非法：{exc}") from exc


async def reclaim_zombie_batches() -> int:
    """启动回收：进程崩溃/被 kill 时批次停在 running，永不收尾（DF-031）。

    标 failed 而不是删除：批次是审计口径的一部分，删除等于抹掉现场。
    """
    status = await batch_sql.mark_zombie_batches(db)
    tail = status.rsplit(" ", 1)[-1]
    return int(tail) if tail.isdigit() else 0


async def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("调度器已停止")


def scheduler_app_name() -> str:
    return get_settings().app_name
