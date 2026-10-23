"""运行监控 API：批次列表/统计/对账/重跑。"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends

from ...checker import check_batch
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ConflictError, NotFoundError, ValidationError, success
from ...database import db
from ...scheduler import _run_with_lock
from ...sql import batches as batch_sql
from ...sql import tasks as task_sql

router = APIRouter(prefix="/batches", tags=["运行监控"])


@router.get("")
async def list_batches(
    task_type: str | None = None,
    view_def_id: int | None = None,
    limit: int = 100,
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    if task_type and task_type not in ("sync", "consume", "import"):
        raise ValidationError("task_type 仅支持 sync/consume/import")
    rows = await batch_sql.list_batches(
        db, task_type=task_type, view_def_id=view_def_id, limit=min(limit, 500)
    )
    return success(data=[dict(r) for r in rows])


@router.get("/stats")
async def batch_stats(_: CurrentUser = Depends(require_permission("df:monitor:read"))):
    stats = await batch_sql.batch_stats(db)
    sync_tasks = await task_sql.list_sync_tasks(db)
    consume_tasks = await task_sql.list_consume_tasks(db)
    return success(data={
        "batches": dict(stats),
        "sync_enabled": sum(1 for t in sync_tasks if t["enabled"]),
        "sync_total": len(sync_tasks),
        "sync_failed": sum(1 for t in sync_tasks if t["last_status"] == "failed"),
        "consume_total": len(consume_tasks),
        "consume_enabled": sum(1 for t in consume_tasks if t["enabled"]),
        "consume_failed": sum(1 for t in consume_tasks if t["last_status"] == "failed"),
    })


@router.get("/{batch_id}/checks")
async def batch_checks(
    batch_id: int, _: CurrentUser = Depends(require_permission("df:monitor:read"))
):
    rows = await db.fetch(
        "SELECT check_type, passed, expect_value, actual_value, diff_detail_json "
        "FROM datafront.df_check_result WHERE batch_id=$1 ORDER BY id",
        batch_id,
    )
    return success(data=[dict(r) for r in rows])


@router.post("/{batch_id}/check")
async def run_checks(
    batch_id: int, _: CurrentUser = Depends(require_permission("df:batch:operate"))
):
    results = await check_batch(batch_id)
    return success(data=results, message=f"完成 {len(results)} 项对账检查")


@router.post("/{batch_id}/rerun")
async def rerun_batch(
    batch_id: int, _: CurrentUser = Depends(require_permission("df:batch:operate"))
):
    """重跑：按原批次找到同步任务，再次执行（新批次记录，幂等 upsert 安全）。"""
    b = await db.fetchrow(
        "SELECT id, task_type, task_id FROM datafront.df_batch WHERE id=$1", batch_id
    )
    if b is None:
        raise NotFoundError("批次不存在")
    if b["task_type"] != "sync":
        # DF-022：导入批次改前记成 task_type='sync' + task_id=0，重跑按钮"已触发"
        # 但 _run_with_lock(0) 取不到任务静默 return，界面提示与事实相反。
        if b["task_type"] == "import":
            raise ConflictError("文件导入批次不支持重跑，请重新上传该文件（幂等复用同一条导入记录）")
        raise ConflictError("消费批次由对应服务执行，请在消费任务页触发")
    asyncio.get_running_loop().create_task(_run_with_lock(b["task_id"]))
    return success(message="已触发重跑，请刷新批次列表查看")
