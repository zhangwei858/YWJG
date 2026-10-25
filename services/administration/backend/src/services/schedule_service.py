"""排班管理服务：CRUD + 我的排班。

设计稿第4轮 §三 排班管理 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import ConflictError, NotFoundError
from ..database import db
from ..schemas.medadmin import ScheduleCreate, ScheduleQuery

logger = logging.getLogger(__name__)

SHIFT_MAP = {"morning": "上午", "afternoon": "下午", "night": "夜班", "oncall": "值班"}
STATUS_MAP = {1: "正常", 2: "替班", 3: "请假"}


async def list_schedules(req: ScheduleQuery, org_id: int | None = None) -> dict:
    """分页查询排班。"""
    where = "WHERE s.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if org_id is not None:
        where += f" AND (s.org_id = ${idx} OR s.org_id IS NULL)"; args.append(org_id); idx += 1
    if req.dept_id:
        where += f" AND s.dept_id = ${idx}"; args.append(req.dept_id); idx += 1
    if req.physician_id:
        where += f" AND s.physician_id = ${idx}"; args.append(req.physician_id); idx += 1
    if req.start_date:
        where += f" AND s.schedule_date >= ${idx}"; args.append(req.start_date); idx += 1
    if req.end_date:
        where += f" AND s.schedule_date <= ${idx}"; args.append(req.end_date); idx += 1
    if req.shift_type:
        where += f" AND s.shift_type = ${idx}"; args.append(req.shift_type); idx += 1

    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM t_admin_schedule s
        LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
        {where}
        """,
        *args,
    )
    # 分页参数：args 已占用 $1..${idx-1}，LIMIT 绑定 ${idx}=page_size，OFFSET 绑定 ${idx+1}=offset
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT s.id, s.physician_id, s.dept_id, s.schedule_date, s.shift_type,
               s.status, s.substitute_id, s.remark, s.created_at,
               p.name AS physician_name, p.physician_code,
               d.dept_name, p2.name AS substitute_name
        FROM t_admin_schedule s
        LEFT JOIN t_admin_physician p ON s.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON s.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN t_admin_physician p2 ON s.substitute_id = p2.id AND p2.is_deleted = 0
        {where}
        ORDER BY s.schedule_date DESC, s.shift_type
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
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
        existing = await db.fetchrow(
            """
            SELECT id, is_deleted FROM t_admin_schedule
            WHERE physician_id = $1 AND schedule_date = $2 AND shift_type = $3
            """,
            req.physician_id, req.schedule_date, req.shift_type,
        )
        if existing and not existing["is_deleted"]:
            raise ConflictError("该医师当日此班次已有排班记录")
        if existing:  # 软删行占用唯一键：复活并覆写内容
            new_id = existing["id"]
            await conn.execute(
                """
                UPDATE t_admin_schedule SET is_deleted = 0, dept_id = $2, status = $3,
                    substitute_id = $4, remark = $5, updated_by = $6, updated_at = NOW()
                WHERE id = $1
                """,
                new_id, req.dept_id, req.status, req.substitute_id, req.remark, user_id,
            )
        else:
            new_id = await conn.insert(
                """
                INSERT INTO t_admin_schedule (physician_id, dept_id, schedule_date, shift_type, status,
                    substitute_id, remark, created_by, org_id)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                req.physician_id, req.dept_id, req.schedule_date, req.shift_type,
                req.status, req.substitute_id, req.remark, user_id, org_id,
            )
    logger.info("排班创建: id=%s date=%s shift=%s org=%s", new_id, req.schedule_date, req.shift_type, org_id)
    return {"schedule_id": new_id}


async def update_schedule(schedule_id: int, req: ScheduleCreate, user_id: int,
                          org_id: int | None = None) -> dict:
    """更新排班（同 key 冲突检测防 500；org_id 缺失行回填 ADMIN-017）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_schedule")
        conflict = await db.fetchrow(
            """
            SELECT id, is_deleted FROM t_admin_schedule
            WHERE physician_id = $1 AND schedule_date = $2 AND shift_type = $3 AND id <> $4
            """,
            req.physician_id, req.schedule_date, req.shift_type, schedule_id,
        )
        if conflict and not conflict["is_deleted"]:
            raise ConflictError("该医师当日此班次已有排班记录")
        if conflict:  # 软删行挡唯一键：先物理降级复活策略不可行，改为先清空目标行后更新
            await conn.execute("DELETE FROM t_admin_schedule WHERE id = $1", conflict["id"])
        result = await conn.execute(
            """
            UPDATE t_admin_schedule SET physician_id = $2, dept_id = $3, schedule_date = $4,
                shift_type = $5, status = $6, substitute_id = $7, remark = $8,
                updated_by = $9, updated_at = NOW(),
                org_id = COALESCE(org_id, $10)
            WHERE id = $1 AND is_deleted = 0
            """,
            schedule_id, req.physician_id, req.dept_id, req.schedule_date, req.shift_type,
            req.status, req.substitute_id, req.remark, user_id, org_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("排班不存在")
    return {"schedule_id": schedule_id}


async def delete_schedule(schedule_id: int, user_id: int) -> None:
    """删除排班（软删除）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_schedule")
        result = await conn.execute(
            "UPDATE t_admin_schedule SET is_deleted = 1 WHERE id = $1 AND is_deleted = 0",
            schedule_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("排班不存在")


async def my_schedule(user_id: int) -> list[dict]:
    """我的排班：通过 sys_user.physician_id 找到医师，再查排班。"""
    # 注：t_admin_physician 表无 user_id 字段，关联关系存储在 sys_user.physician_id
    physician_id = await db.fetchval(
        "SELECT physician_id FROM `public`.`sys_user` WHERE id = $1 AND is_deleted = 0", user_id,
    )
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
