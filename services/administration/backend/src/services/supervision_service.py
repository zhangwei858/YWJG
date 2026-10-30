"""督导检查服务：计划管理、记录执行、整改跟踪、复核验收。

设计稿第3轮 §三 督导检查 API。
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..core.ownership import raise_on_zero_update
from ..database import db
from ..schemas.quality import (
    SupervisionPlanCreate,
    SupervisionRecordExecute,
    SupervisionRecordQuery,
    SupervisionRectification,
    SupervisionVerify,
)
from ..sql import supervisions as sql

logger = logging.getLogger(__name__)

# 督导类型字典
CHECK_TYPE_MAP = {
    "handover": "交接班制度",
    "rounds_tier3": "三级查房",
    "difficult_case": "疑难病例讨论",
    "preop_discussion": "术前讨论",
    "death_discussion": "死亡病例讨论",
}

STATUS_MAP = {0: "待执行", 1: "执行中", 2: "待整改", 3: "已整改", 4: "已归档"}
RESULT_MAP = {1: "合格", 2: "不合格", 3: "部分合格"}


# =====================================================
# 督导计划
# =====================================================
async def list_plans(org_id: int | None = None) -> list[dict]:
    """查询所有督导计划。"""
    where, args = sql.build_plan_filter(org_id=org_id)

    rows = await db.fetch(
        sql.SUPERV_PLAN_LIST % {"where": where},
        *args,
    )
    import json
    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "plan_name": r["plan_name"],
            "check_type": r["check_type"],
            "check_type_name": CHECK_TYPE_MAP.get(r["check_type"], r["check_type"]),
            "frequency": r["frequency"],
            "start_date": r["start_date"].isoformat() if r["start_date"] else None,
            "end_date": r["end_date"].isoformat() if r["end_date"] else None,
            "target_dept_ids": r["target_dept_ids"] if r["target_dept_ids"] else [],
            "inspector_ids": r["inspector_ids"] if r["inspector_ids"] else [],
            "status": r["status"],
            "status_name": "启用" if r["status"] == 1 else "停用",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        })
    return items


async def create_plan(req: SupervisionPlanCreate, user_id: int) -> dict:
    """创建督导计划。"""
    import json
    # 查询操作者的 org_id
    org_id = await db.fetchval(sql.SUPERV_REPORTER_ORG_GET, user_id)
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "supervision")
        plan_id = await conn.insert(
            sql.SUPERV_PLAN_INSERT,
            req.plan_name, req.check_type, req.frequency, req.start_date, req.end_date,
            json.dumps(req.target_dept_ids) if req.target_dept_ids else None,
            json.dumps(req.inspector_ids) if req.inspector_ids else None,
            org_id, user_id,
        )
    logger.info("督导计划创建: id=%s name=%s", plan_id, req.plan_name)
    return {"plan_id": plan_id, "plan_name": req.plan_name}


async def toggle_plan(plan_id: int, status: int, user_id: int,
                      org_id: int | None = None) -> None:
    """启用/停用督导计划。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "supervision")
        # P1-5 同口径：前置状态守卫（启用要求当前停用，反之亦然）+ org 归属守卫
        result = await conn.execute(
            sql.SUPERV_PLAN_TOGGLE_UPDATE,
            plan_id, status, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_superv_plan WHERE id = $1", plan_id,
        )
        raise_on_zero_update(row, "督导计划", org_id)


# =====================================================
# 督导记录
# =====================================================
async def list_records(req: SupervisionRecordQuery, org_id: int | None = None) -> dict:
    """分页查询督导记录。"""
    where, args = sql.build_record_filter(org_id=org_id, plan_id=req.plan_id,
                                          dept_id=req.dept_id, check_type=req.check_type,
                                          status=req.status, start_date=req.start_date,
                                          end_date=req.end_date)

    total = await db.fetchval(sql.record_count_sql(where), *args)
    # 分页参数：args 已占用 $1..$n，LIMIT 绑定 $n+1=page_size，OFFSET 绑定 $n+2=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.record_list_sql(where, len(args) + 1, len(args) + 2),
        *args, req.page_size, offset,
    )
    items = [
        {
            "id": r["id"],
            "plan_id": r["plan_id"],
            "plan_name": r["plan_name"] or "",
            "physician_id": r["physician_id"],
            "physician_name": r["physician_name"] or "",
            "physician_code": r["physician_code"] or "",
            "dept_id": r["dept_id"],
            "dept_name": r["dept_name"] or "",
            "check_type": r["check_type"],
            "check_type_name": CHECK_TYPE_MAP.get(r["check_type"], r["check_type"]),
            "check_date": r["check_date"].isoformat() if r["check_date"] else None,
            "status": r["status"],
            "status_name": STATUS_MAP.get(r["status"], "未知"),
            "result": r["result"],
            "result_name": RESULT_MAP.get(r["result"], "") if r["result"] else "",
            "issue_desc": r["issue_desc"] or "",
            "rectification_deadline": r["rectification_deadline"].isoformat() if r["rectification_deadline"] else None,
            "rectification_result": r["rectification_result"] or "",
            "rectified_at": r["rectified_at"].isoformat() if r["rectified_at"] else None,
            "inspector_id": r["inspector_id"],
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def execute_record(record_id: int, req: SupervisionRecordExecute, user_id: int) -> dict:
    """执行督导检查。"""
    record = await db.fetchrow(sql.SUPERV_REC_STATUS_GET, record_id)
    if not record:
        raise NotFoundError("督导记录不存在")
    if record["status"] not in (0, 1):
        raise ValidationError("该记录状态不允许执行")

    new_status = 2 if req.result in (2, 3) else 4  # 不合格/部分合格→待整改；合格→已归档
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "supervision")
        # P1-5：并发乐观锁——仅"待执行(0)/执行中(1)"可执行
        result = await conn.execute(
            sql.SUPERV_REC_EXECUTE_UPDATE,
            record_id, new_status, req.result, req.issue_desc,
            req.rectification_deadline, user_id, user_id,
        )
    if result == "UPDATE 0":
        raise ConflictError("督导记录状态已变更，请刷新后重试")
    logger.info("督导执行: id=%s result=%s operator=%s", record_id, req.result, user_id)
    return {"record_id": record_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


async def submit_rectification(record_id: int, req: SupervisionRectification, user_id: int,
                               org_id: int | None = None) -> dict:
    """提交整改报告。"""
    record = await db.fetchrow(sql.SUPERV_REC_STATUS_GET, record_id)
    if not record:
        raise NotFoundError("督导记录不存在")
    if record["status"] != 2:
        raise ValidationError("该记录状态不允许提交整改")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "supervision")
        # P1-5 同口径：并发乐观锁——仅"待整改(2)"可提交整改 + org 归属守卫
        result = await conn.execute(
            sql.SUPERV_REC_RECTIFY_UPDATE,
            record_id, req.rectification_result, req.rectification_file, user_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_superv_rec WHERE id = $1", record_id,
        )
        raise_on_zero_update(row, "督导记录", org_id)
    logger.info("督导整改提交: id=%s operator=%s", record_id, user_id)
    return {"record_id": record_id, "status": 3, "status_name": "已整改"}


async def verify_rectification(record_id: int, req: SupervisionVerify, user_id: int) -> dict:
    """整改复核。"""
    record = await db.fetchrow(sql.SUPERV_REC_STATUS_GET, record_id)
    if not record:
        raise NotFoundError("督导记录不存在")
    if record["status"] != 3:
        raise ValidationError("该记录状态不允许复核")

    new_status = 4 if req.passed else 2  # 通过→已归档；不通过→退回待整改
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "supervision")
        # P1-5：并发乐观锁——仅"已整改(3)"可复核
        result = await conn.execute(
            sql.SUPERV_REC_VERIFY_UPDATE,
            record_id, new_status, user_id,
        )
    if result == "UPDATE 0":
        raise ConflictError("督导记录状态已变更，请刷新后重试")
    logger.info("督导复核: id=%s passed=%s operator=%s", record_id, req.passed, user_id)
    return {"record_id": record_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


# =====================================================
# 我的任务 / 待整改 / 统计
# =====================================================
async def my_tasks(user_id: int) -> list[dict]:
    """我的督导任务（作为检查人）。"""
    rows = await db.fetch(sql.MY_TASKS_LIST, user_id)
    return [
        {
            "id": r["id"],
            "plan_name": r["plan_name"] or "",
            "physician_name": r["physician_name"] or "",
            "dept_name": r["dept_name"] or "",
            "check_type": r["check_type"],
            "check_type_name": CHECK_TYPE_MAP.get(r["check_type"], r["check_type"]),
            "check_date": r["check_date"].isoformat() if r["check_date"] else None,
            "status": r["status"],
            "status_name": STATUS_MAP.get(r["status"], ""),
        }
        for r in rows
    ]


async def pending_rectifications() -> list[dict]:
    """待整改列表（含已逾期）。"""
    rows = await db.fetch(sql.PENDING_RECTIFY_LIST)
    return [
        {
            "id": r["id"],
            "plan_name": r["plan_name"] or "",
            "physician_name": r["physician_name"] or "",
            "dept_name": r["dept_name"] or "",
            "check_type": r["check_type"],
            "check_type_name": CHECK_TYPE_MAP.get(r["check_type"], r["check_type"]),
            "result": r["result"],
            "result_name": RESULT_MAP.get(r["result"], "") if r["result"] else "",
            "issue_desc": r["issue_desc"] or "",
            "rectification_deadline": r["rectification_deadline"].isoformat() if r["rectification_deadline"] else None,
            "is_overdue": bool(r["is_overdue"]),
        }
        for r in rows
    ]


async def get_statistics() -> dict:
    """督导统计。"""
    # 按状态统计
    status_rows = await db.fetch(sql.STAT_BY_STATUS)
    status_dist = {r["status"]: r["cnt"] for r in status_rows}

    # 按检查类型统计
    type_rows = await db.fetch(sql.STAT_BY_TYPE)
    type_dist = [
        {"check_type": r["check_type"], "check_type_name": CHECK_TYPE_MAP.get(r["check_type"], r["check_type"]), "count": r["cnt"]}
        for r in type_rows
    ]

    # 合格率
    total_checked = await db.fetchval(sql.STAT_TOTAL_CHECKED)
    pass_count = await db.fetchval(sql.STAT_PASS_COUNT)
    pass_rate = round(pass_count / total_checked * 100, 2) if total_checked else 0

    return {
        "status_distribution": status_dist,
        "type_distribution": type_dist,
        "pass_rate": pass_rate,
        "total_checked": total_checked,
        "pending_rectification": status_dist.get(2, 0),
    }
