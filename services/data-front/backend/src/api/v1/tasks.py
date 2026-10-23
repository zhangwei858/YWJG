"""跑批调度中心 API：同步任务（HIS→datafront）+ 消费任务（datafront→各服务）。

两类任务对应 datafront.df_sync_task / df_consume_task 两张任务状态表：
- 同步任务由本服务调度器执行（APScheduler + Redis 锁）；
- 消费任务由各功能服务内置调度器执行，本服务只管配置/触发标志/监控回写。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ConflictError, NotFoundError, ValidationError, success
from ...database import db
from ...scheduler import reload_jobs, trigger_sync_now, validate_cron
from ...sql import tasks as task_sql

router = APIRouter(prefix="/tasks", tags=["跑批调度中心"])

_CONSUMERS = ("bern-drg", "quota", "administration")


def _validate_cron(expr: str) -> None:
    """落库前用 CronTrigger 实解析（DF-007：改前只数 5 段，`99 * * * *` 能存不能跑）。"""
    try:
        validate_cron(expr)
    except ValueError as exc:
        raise ValidationError(f"cron 表达式非法：{exc}") from exc


# ---------- 同步任务（拉取：HIS→datafront） ----------

class SyncTaskIn(BaseModel):
    cron_expr: str = Field(min_length=1, max_length=64)
    enabled: int = Field(ge=0, le=1)
    batch_size: int = Field(default=5000, ge=100, le=100000)
    max_rows_per_run: int = Field(default=0, ge=0)
    overlap_policy: str = "skip"
    priority: int = Field(default=5, ge=1, le=9)


@router.get("/sync")
async def list_sync(
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    rows = [dict(r) for r in await task_sql.list_sync_tasks(db)]
    # 任务配置表规模有界（每个视图一条），不翻页；仍统一成 {total, items} 契约（DF-025）
    return success(data={"total": len(rows), "items": rows})


@router.put("/sync/{task_id}")
async def update_sync(
    task_id: int,
    body: SyncTaskIn,
    _: CurrentUser = Depends(require_permission("df:task:write")),
):
    _validate_cron(body.cron_expr)
    if body.overlap_policy not in ("skip", "queue"):
        raise ValidationError("overlap_policy 仅支持 skip/queue")
    if await task_sql.get_sync_task(db, task_id) is None:
        raise NotFoundError("同步任务不存在")
    await task_sql.update_sync_task(
        db, task_id=task_id, cron_expr=body.cron_expr, enabled=body.enabled,
        batch_size=body.batch_size, max_rows_per_run=body.max_rows_per_run,
        overlap_policy=body.overlap_policy, priority=body.priority,
    )
    registered, failures = await reload_jobs()
    if failures:
        bad = "；".join(f"{f['task_code']}: {f['error']}" for f in failures[:3])
        return success(
            data={"registered": registered, "failed": failures},
            message=f"同步任务已更新，调度器注册 {registered} 个；{len(failures)} 个 cron 非法未注册（{bad}）",
        )
    return success(
        data={"registered": registered, "failed": []},
        message=f"同步任务已更新，调度器已重载（{registered} 个启用任务）",
    )


@router.post("/sync/{task_id}/run")
async def run_sync_now(
    task_id: int, _: CurrentUser = Depends(require_permission("df:batch:operate"))
):
    """手动触发一次同步（与调度共用租约锁，防重叠）。"""
    t = await task_sql.get_sync_task(db, task_id)
    if t is None:
        raise NotFoundError("同步任务不存在")
    if not t["enabled"]:
        raise ConflictError(f"任务 {t['task_code']} 已禁用，请先启用后再触发")
    if t["view_status"] != "live":
        raise ValidationError(f"视图未上线（{t['view_status']}），请先完成配置并上线")
    batch_id = await trigger_sync_now(task_id)
    return success(data={"batch_id": batch_id},
                   message=f"已创建执行批次 #{batch_id}，请到运行监控查看")


@router.post("/scheduler/reload")
async def scheduler_reload(
    _: CurrentUser = Depends(require_permission("df:task:write")),
):
    registered, failures = await reload_jobs()
    # data 与 PUT /sync/{id} 同形（{registered, failed}）：前端一处渲染两个入口
    return success(data={"registered": registered, "failed": failures},
                   message=(f"调度器已重载：注册 {registered} 个，"
                            f"{len(failures)} 个 cron 非法未注册") if failures
                           else f"调度器已重载：注册 {registered} 个")


# ---------- 消费任务（计算：datafront→各功能服务） ----------

class ConsumeTaskIn(BaseModel):
    cron_expr: str = Field(min_length=1, max_length=64)
    enabled: int = Field(ge=0, le=1)
    depends_on_task_code: str | None = Field(default=None, max_length=64)


@router.get("/consume")
async def list_consume(
    consumer_service: str | None = None,
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    rows = [dict(r) for r in await task_sql.list_consume_tasks(db, consumer_service)]
    return success(data={"total": len(rows), "items": rows})


@router.put("/consume/{task_id}")
async def update_consume(
    task_id: int,
    body: ConsumeTaskIn,
    _: CurrentUser = Depends(require_permission("df:task:write")),
):
    _validate_cron(body.cron_expr)
    rows = await task_sql.list_consume_tasks(db)
    if not any(r["id"] == task_id for r in rows):
        raise NotFoundError("消费任务不存在")
    await task_sql.update_consume_task(
        db, task_id=task_id, cron_expr=body.cron_expr, enabled=body.enabled,
        depends_on_task_code=body.depends_on_task_code or "",
    )
    return success(message="消费任务已更新（各服务 30s 内热加载）")


@router.post("/consume/{task_id}/trigger")
async def trigger_consume(
    task_id: int, _: CurrentUser = Depends(require_permission("df:batch:operate"))
):
    """手动触发消费任务：置 trigger_requested=1，对应服务轮询认领后执行。"""
    rows = await task_sql.list_consume_tasks(db)
    if not any(r["id"] == task_id for r in rows):
        raise NotFoundError("消费任务不存在")
    await task_sql.request_consume_trigger(db, task_id)
    return success(message="已请求触发，等待对应服务认领执行")
