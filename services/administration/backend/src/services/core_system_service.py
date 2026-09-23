"""核心制度执行管理业务服务。

职责：制度列表、统计、执行记录 CRUD。
数据库操作只使用原生明文 SQL，禁止 ORM。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.core_system import CoreSystemExecCreate, CoreSystemExecQuery
from ..sql import core_systems as sql

logger = logging.getLogger(__name__)


async def list_core_systems() -> list[dict]:
    """获取核心制度列表（含执行统计汇总）。

    返回字段：
        id, system_code, system_name, category, check_frequency,
        requirement, sort_order, is_active, description,
        exec_count, avg_completion
    """
    rows = await db.fetch(sql.CORE_SYSTEM_LIST)
    return [
        {
            "id": r["id"],
            "system_code": r["system_code"],
            "system_name": r["system_name"],
            "category": r["category"],
            "check_frequency": r["check_frequency"] or "定期",
            "requirement": r["requirement"] or "",
            "sort_order": r["sort_order"],
            "is_active": bool(r["is_active"]),
            "description": r["description"] or "",
            "exec_count": int(r["exec_count"] or 0),
            "avg_completion": float(r["avg_completion"] or 0),
        }
        for r in rows
    ]


async def get_core_system_stats() -> list[dict]:
    """按类别汇总核心制度执行统计。

    返回字段：
        category, system_count, avg_completion
    """
    rows = await db.fetch(sql.CORE_SYSTEM_STATS_BY_CATEGORY)
    return [
        {
            "category": r["category"],
            "system_count": int(r["system_count"] or 0),
            "avg_completion": float(r["avg_completion"] or 0),
        }
        for r in rows
    ]


async def list_executions(req: CoreSystemExecQuery) -> dict:
    """分页查询执行记录列表。"""
    where_parts: list[str] = []
    args: list[Any] = []
    idx = 1

    if req.config_id is not None:
        where_parts.append(sql.CORE_SYSTEM_EXEC_FILTER_CONFIG % idx)
        args.append(req.config_id)
        idx += 1

    if req.dept_id is not None:
        where_parts.append(sql.CORE_SYSTEM_EXEC_FILTER_DEPT % idx)
        args.append(req.dept_id)
        idx += 1

    if req.start_date is not None:
        where_parts.append(sql.CORE_SYSTEM_EXEC_FILTER_START_DATE % idx)
        args.append(req.start_date)
        idx += 1

    if req.end_date is not None:
        where_parts.append(sql.CORE_SYSTEM_EXEC_FILTER_END_DATE % idx)
        args.append(req.end_date)
        idx += 1

    # 基础 SQL 已含 WHERE e.is_deleted = 0，追加条件用 AND 拼接
    where_clause = (" AND " + " AND ".join(where_parts)) if where_parts else ""

    total = await db.fetchval(
        sql.CORE_SYSTEM_EXEC_COUNT + where_clause, *args
    )

    offset = (req.page - 1) * req.page_size
    query = (
        sql.CORE_SYSTEM_EXEC_LIST
        + where_clause
        + sql.CORE_SYSTEM_EXEC_ORDER
        + sql.CORE_SYSTEM_EXEC_LIMIT % (idx, idx + 1)
    )
    rows = await db.fetch(query, *args, req.page_size, offset)

    items = [
        {
            "id": r["id"],
            "config_id": r["system_config_id"],
            "system_name": r["system_name"],
            "system_code": r["system_code"],
            "dept_id": r["exec_dept_id"],
            "dept_name": r["dept_name"] or "",
            "executor_id": r["exec_physician_id"],
            "executor_name": r["executor_name"] or "",
            "exec_date": r["exec_date"].isoformat() if r["exec_date"] else None,
            "exec_content": r["exec_content"] or "",
            "related_case_no": r["related_case_no"] or "",
            "completion_rate": float(r["completion_rate"] or 0),
            "check_result": r["check_result"],
            "check_comment": r["check_comment"] or "",
            "check_date": r["check_date"].isoformat() if r["check_date"] else None,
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


async def create_execution(req: CoreSystemExecCreate, user_id: int) -> dict:
    """创建核心制度执行记录。

    校验：
        - 制度配置必须存在且未删除
        - 同一制度同一天同一科室不得重复创建
    """
    # 校验制度配置是否存在
    config = await db.fetchrow(
        sql.CORE_SYSTEM_CONFIG_DETAIL, req.config_id
    )
    if not config:
        raise NotFoundError("核心制度配置不存在")

    # 校验是否重复（同一制度+同一天+同一科室）
    existing = await db.fetchrow(
        sql.CORE_SYSTEM_EXEC_DUPLICATE_CHECK,
        req.config_id,
        req.dept_id,
        req.exec_date,
    )
    if existing:
        raise ValidationError("该制度在同一天同一科室已有执行记录，请勿重复提交")

    async with db.transaction() as conn:
        new_id = await conn.insert(
            sql.CORE_SYSTEM_EXEC_INSERT,
            req.config_id,
            req.dept_id,
            req.executor_id,
            req.exec_date,
            req.issues or "",
            None,  # related_case_no
            1 if req.completion_rate >= 60 else 2,  # check_result：1=通过 2=不通过
            user_id,
        )
        row = await conn.fetchrow(
            "SELECT id, system_config_id, exec_date, check_result, created_at "
            "FROM t_admin_core_exec WHERE id = $1", new_id,
        )

    logger.info(
        "核心制度执行记录创建: id=%s config_id=%s dept_id=%s date=%s operator=%s",
        row["id"], req.config_id, req.dept_id, req.exec_date, user_id,
    )
    return {
        "exec_id": row["id"],
        "config_id": row["system_config_id"],
        "exec_date": row["exec_date"].isoformat() if row["exec_date"] else None,
        "check_result": row["check_result"],
        "completion_rate": 100.0 if row["check_result"] == 1 else 0.0,
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


async def update_config(config_id: int, req: dict, user_id: int) -> dict:
    """更新核心制度配置（名称、分类、检查频次等）。

    check_frequency / requirement 无独立列，合并写入 check_items JSON
    （对齐设计稿表结构：t_admin_core_cfg.check_items）。
    """
    set_clauses: list[str] = []
    args: list[Any] = [config_id]
    idx = 2

    field_map = {
        "system_name": "system_name",
        "category": "category",
        "sort_order": "sort_order",
        "is_active": "is_active",
    }

    for key, col in field_map.items():
        if key in req and req[key] is not None:
            set_clauses.append(f"{col} = ${idx}")
            args.append(req[key])
            idx += 1

    # 检查频次/要求：合并进 check_items（列默认 '[]'，先归一为对象再合并）
    json_merge = {k: req[k] for k in ("check_frequency", "requirement")
                  if req.get(k) is not None}
    if json_merge:
        # 会话开启 PIPES_AS_CONCAT，|| 是字符串拼接而非 PG 的 jsonb 合并，改用 JSON_MERGE_PATCH
        set_clauses.append(
            f"check_items = JSON_MERGE_PATCH("
            f"CASE WHEN JSON_TYPE(check_items) = 'OBJECT' THEN check_items "
            f"ELSE CAST('{{}}' AS JSON) END, ${idx})"
        )
        args.append(json.dumps(json_merge, ensure_ascii=False))
        idx += 1

    if not set_clauses:
        raise ValidationError("无有效更新字段")

    set_clauses.append(f"updated_by = ${idx}")
    set_clauses.append("updated_at = NOW()")
    args.append(user_id)

    set_clause_str = ", ".join(set_clauses)

    async with db.transaction() as conn:
        await conn.execute(
            f"UPDATE t_admin_core_cfg SET {set_clause_str} "
            f"WHERE id = $1 AND is_deleted = 0",
            *args,
        )
        row = await conn.fetchrow(
            "SELECT id, system_code, system_name, category, sort_order, is_active, "
            "created_at, updated_at FROM t_admin_core_cfg WHERE id = $1 AND is_deleted = 0",
            config_id,
        )
    if not row:
        raise NotFoundError("核心制度配置不存在或已删除")

    logger.info("核心制度配置更新: id=%s operator=%s", config_id, user_id)
    return {
        "id": row["id"],
        "system_code": row["system_code"],
        "system_name": row["system_name"],
        "category": row["category"],
        "sort_order": row["sort_order"],
        "is_active": bool(row["is_active"]),
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }
