"""运行监控 API：批次列表/统计/对账/重跑。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...checker import check_batch
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ConflictError, NotFoundError, ValidationError, success
from ...database import db
from ...scheduler import trigger_sync_now
from ...sql import batches as batch_sql
from ...sql import tasks as task_sql

router = APIRouter(prefix="/batches", tags=["运行监控"])


@router.get("")
async def list_batches(
    task_type: str | None = None,
    view_def_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    if task_type and task_type not in ("sync", "consume", "import"):
        raise ValidationError("task_type 仅支持 sync/consume/import")
    total = await batch_sql.count_batches(db, task_type=task_type, view_def_id=view_def_id)
    rows = await batch_sql.list_batches(
        db, task_type=task_type, view_def_id=view_def_id,
        offset=(page - 1) * page_size, limit=page_size,
    )
    # DF-025：改前只有 limit 且被 min(limit,500) 静默截断，limit=-1 直接 500；
    # 现与 preview 同款 {total, page, items} 契约，前端能判断"还有多少没看到"
    return success(data={
        "total": total, "page": page, "page_size": page_size,
        "items": [dict(r) for r in rows],
    })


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
    # DF-018：表里 passed 是 SMALLINT(0/1)，POST /check 返回的是 Python bool；
    # 同一个弹窗两种形状，历史行会被当成"通过"以外的任意值渲染。统一成布尔。
    return success(data=[
        {**dict(r), "passed": r["passed"] == 1} for r in rows
    ])


@router.post("/{batch_id}/check")
async def run_checks(
    batch_id: int, _: CurrentUser = Depends(require_permission("df:batch:operate"))
):
    if await batch_sql.get_batch(db, batch_id) is None:
        raise NotFoundError("批次不存在")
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
    new_batch_id = await trigger_sync_now(b["task_id"], trigger_type="manual")
    return success(data={"batch_id": new_batch_id},
                   message="已创建重跑批次，请到运行监控查看")
