"""排班管理服务：CRUD + 我的排班。

设计稿第4轮 §三 排班管理 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import ConflictError, NotFoundError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..database import db
from ..schemas.medadmin import ScheduleCreate, ScheduleQuery
from ..sql import schedules as sql

logger = logging.getLogger(__name__)

SHIFT_MAP = {"morning": "上午", "afternoon": "下午", "night": "夜班", "oncall": "值班"}
STATUS_MAP = {1: "正常", 2: "替班", 3: "请假"}


async def list_schedules(req: ScheduleQuery, org_id: int | None = None) -> dict:
    """分页查询排班。"""
    where, args = sql.build_list_filter(org_id=org_id, dept_id=req.dept_id,
                                        physician_id=req.physician_id,
                                        start_date=req.start_date, end_date=req.end_date,
                                        shift_type=req.shift_type)

    total = await db.fetchval(sql.count_sql(where), *args)
    # 分页参数：args 已占用 $1..$n，LIMIT 绑定 $n+1=page_size，OFFSET 绑定 $n+2=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.list_sql(where, len(args) + 1, len(args) + 2),
        *args, req.page_size, offset,
    )
    items = [_format(r) for r in rows]
    return {"items": items, "total": total, "page": req.page, "page_size": req.page_size,
            "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0}


async def create_schedule(req: ScheduleCreate, user_id: int, org_id: int | None = None) -> dict:
    """创建排班。

    ADMIN-011：同医师同日同班次已存在时不再裸撞唯一键，改为冲突检测 + 复活软删行。
    ADMIN-017：写路径带上机构 org_id，机构隔离过滤才有效。
    """
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_schedule")
        # P3-⑨ 同口径：事务内一律用事务连接 conn，避免嵌套 db.* 告警
        existing = await conn.fetchrow(
            sql.SCHEDULE_CONFLICT_GET,
            req.physician_id, req.schedule_date, req.shift_type,
        )
        if existing and not existing["is_deleted"]:
            raise ConflictError("该医师当日此班次已有排班记录")
        if existing:  # 软删行占用唯一键：复活并覆写内容
            new_id = existing["id"]
            await conn.execute(
                sql.SCHEDULE_REVIVE_UPDATE,
                new_id, req.dept_id, req.status, req.substitute_id, req.remark, user_id,
            )
        else:
            new_id = await conn.insert(
                sql.SCHEDULE_INSERT,
                req.physician_id, req.dept_id, req.schedule_date, req.shift_type,
                req.status, req.substitute_id, req.remark, user_id, org_id,
            )
    logger.info("排班创建: id=%s date=%s shift=%s org=%s", new_id, req.schedule_date, req.shift_type, org_id)
    return {"schedule_id": new_id}


async def update_schedule(schedule_id: int, req: ScheduleCreate, user_id: int,
                          org_id: int | None = None) -> dict:
    """更新排班（同 key 冲突检测防 500；org_id 缺失行回填 ADMIN-017）。

    P2-7：不再物理 DELETE 软删行——软删行挡唯一键时按 ADMIN-011 既有复活语义，
    把新内容写进软删行并软删原目标行（数据与审计链保留）。
    """
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_schedule")
        # P1-1D：目标行归属校验（不存在 404 / 跨机构 403）
        target = await conn.fetchrow(sql.SCHEDULE_TARGET_GET, schedule_id)
        ensure_accessible(target, "排班", org_id)
        if target["is_deleted"]:
            raise NotFoundError("排班不存在")
        conflict = await conn.fetchrow(
            sql.SCHEDULE_CONFLICT_OTHER_GET,
            req.physician_id, req.schedule_date, req.shift_type, schedule_id,
        )
        result_id = schedule_id
        if conflict and not conflict["is_deleted"]:
            raise ConflictError("该医师当日此班次已有排班记录")
        if conflict:
            # P2-7：软删行占用唯一键——复活该行承载新内容（org 归属校验后覆写），
            # 原"物理 DELETE"改为软删原目标行，替代删除
            ensure_accessible(conflict, "排班", org_id)
            await conn.execute(
                sql.SCHEDULE_CONFLICT_REVIVE_UPDATE,
                conflict["id"], req.physician_id, req.dept_id, req.schedule_date,
                req.shift_type, req.status, req.substitute_id, req.remark, user_id, org_id,
            )
            await conn.execute(
                sql.SCHEDULE_SOFT_DELETE_PLAIN,
                schedule_id, user_id,
            )
            result_id = conflict["id"]
        else:
            result = await conn.execute(
                sql.SCHEDULE_UPDATE,
                schedule_id, req.physician_id, req.dept_id, req.schedule_date, req.shift_type,
                req.status, req.substitute_id, req.remark, user_id, org_id, org_id,
            )
            if result == "UPDATE 0":
                row = await conn.fetchrow(sql.SCHEDULE_ORG_GET, schedule_id)
                raise_on_zero_update(row, "排班", org_id)
    logger.info("排班更新: id=%s date=%s shift=%s operator=%s",
                result_id, req.schedule_date, req.shift_type, user_id)
    return {"schedule_id": result_id}


async def delete_schedule(schedule_id: int, user_id: int, org_id: int | None = None) -> None:
    """删除排班（软删除）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_schedule")
        # P1-1D：归属校验（BOLA）
        target = await conn.fetchrow(sql.SCHEDULE_EXIST_GET, schedule_id)
        ensure_accessible(target, "排班", org_id)
        result = await conn.execute(sql.SCHEDULE_SOFT_DELETE, schedule_id, org_id)
    if result == "UPDATE 0":
        row = await db.fetchrow(sql.SCHEDULE_ORG_GET, schedule_id)
        raise_on_zero_update(row, "排班", org_id)


async def my_schedule(user_id: int) -> list[dict]:
    """我的排班：通过 sys_user.physician_id 找到医师，再查排班。"""
    # 注：t_admin_physician 表无 user_id 字段，关联关系存储在 sys_user.physician_id
    physician_id = await db.fetchval(sql.MY_PHYSICIAN_ID_GET, user_id)
    if not physician_id:
        return []
    rows = await db.fetch(
        """
        SELECT s.id, s.physician_id, s.dept_id, s.schedule_date, s.shift_type,
               s.status, s.substitute_id, s.remark,
               p.name AS physician_name, p.physician_code,
               d.dept_name, p2.name AS substitute_name
        FROM t_admin_schedule s
        LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON s.dept_id = d.id
        LEFT JOIN t_admin_physician p2 ON s.substitute_id = p2.id
        WHERE s.physician_id = $1 AND s.is_deleted = 0
            AND s.schedule_date >= CURRENT_DATE
        ORDER BY s.schedule_date ASC, s.shift_type
        """,
        physician_id,
    )
    return [_format(r) for r in rows]


def _format(r) -> dict:
    return {
        "id": r["id"],
        "physician_id": r["physician_id"],
        "physician_name": r["physician_name"] if "physician_name" in r.keys() else "",
        "physician_code": r["physician_code"] if "physician_code" in r.keys() else "",
        "dept_id": r["dept_id"], "dept_name": r["dept_name"] or "",
        "schedule_date": r["schedule_date"].isoformat() if r["schedule_date"] else None,
        "shift_type": r["shift_type"],
        "shift_type_name": SHIFT_MAP.get(r["shift_type"], r["shift_type"]),
        "status": r["status"], "status_name": STATUS_MAP.get(r["status"], ""),
        "substitute_id": r["substitute_id"],
        "substitute_name": r["substitute_name"] or "" if "substitute_name" in r.keys() else "",
        "remark": r["remark"] or "",
        "created_at": r["created_at"].isoformat() if "created_at" in r.keys() and r["created_at"] else None,
    }
