"""指标监控中心服务：指标配置、数据、目标、看板。"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.metrics import (
    MetricCreate,
    MetricDataCreate,
    MetricDataQuery,
    MetricTargetCreate,
    MetricTargetUpdate,
    DashboardQuery,
)

logger = logging.getLogger(__name__)

CATEGORY_LABELS = {
    "效率": "效率",
    "质量": "质量",
    "安全": "安全",
    "药事": "药事",
    "护理": "护理",
    "服务": "服务",
}


async def list_metrics(category: Optional[str] = None) -> list[dict]:
    """指标配置列表。"""
    rows = await db.fetch(
        """
        SELECT id, metric_code, metric_name, metric_group, unit, target_value,
               warning_low, warning_high, weight, refresh_cycle, is_active, sort_order
        FROM quality_metric_config
        WHERE is_deleted = 0
          AND ($1::text IS NULL OR metric_group = $1)
        ORDER BY sort_order, id
        """,
        category,
    )
    return [
        {
            "id": r["id"],
            "metric_code": r["metric_code"],
            "metric_name": r["metric_name"],
            "category": r["metric_group"],
            "category_name": CATEGORY_LABELS.get(r["metric_group"], r["metric_group"]),
            "unit": r["unit"],
            "target_value": float(r["target_value"]) if r["target_value"] is not None else None,
            "warning_low": float(r["warning_low"]) if r["warning_low"] is not None else None,
            "warning_high": float(r["warning_high"]) if r["warning_high"] is not None else None,
            "weight": float(r["weight"]) if r["weight"] is not None else 1.0,
            "refresh_cycle": r["refresh_cycle"],
            "is_active": r["is_active"],
            "sort_order": r["sort_order"],
        }
        for r in rows
    ]


async def get_metric(metric_code: str) -> dict:
    """获取单个指标详情。"""
    row = await db.fetchrow(
        """
        SELECT id, metric_code, metric_name, metric_group, unit, target_value,
               warning_low, warning_high, weight, refresh_cycle, is_active, sort_order,
               definition, calculation_formula, data_source, created_at, updated_at
        FROM quality_metric_config
        WHERE metric_code = $1 AND is_deleted = 0
        """,
        metric_code,
    )
    if not row:
        raise NotFoundError(f"指标 {metric_code} 不存在")
    return {
        "id": row["id"],
        "metric_code": row["metric_code"],
        "metric_name": row["metric_name"],
        "category": row["metric_group"],
        "category_name": CATEGORY_LABELS.get(row["metric_group"], row["metric_group"]),
        "unit": row["unit"],
        "target_value": float(row["target_value"]) if row["target_value"] is not None else None,
        "warning_low": float(row["warning_low"]) if row["warning_low"] is not None else None,
        "warning_high": float(row["warning_high"]) if row["warning_high"] is not None else None,
        "weight": float(row["weight"]) if row["weight"] is not None else 1.0,
        "refresh_cycle": row["refresh_cycle"],
        "is_active": row["is_active"],
        "sort_order": row["sort_order"],
        "definition": row["definition"] or "",
        "calculation_formula": row["calculation_formula"] or "",
        "data_source": row["data_source"] or "",
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }


async def create_metric(req: MetricCreate, user_id: int) -> dict:
    """创建指标配置。"""
    # 检查编码唯一性
    existing = await db.fetchrow(
        "SELECT id FROM quality_metric_config WHERE metric_code = $1 AND is_deleted = 0",
        req.metric_code,
    )
    if existing:
        raise ValidationError(f"指标编码 {req.metric_code} 已存在")

    row = await db.fetchrow(
        """
        INSERT INTO quality_metric_config
          (metric_code, metric_name, metric_group, unit, target_value,
           warning_low, warning_high, refresh_cycle, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7, 'monthly', $8)
        RETURNING id
        """,
        req.metric_code, req.metric_name, req.category, req.unit,
        None, None, None, user_id,
    )
    logger.info("创建指标: code=%s name=%s", req.metric_code, req.metric_name)
    return {"id": row["id"], "metric_code": req.metric_code}


async def update_metric(metric_code: str, req: MetricUpdate, user_id: int) -> dict:
    """更新指标配置。"""
    existing = await db.fetchrow(
        "SELECT id FROM quality_metric_config WHERE metric_code = $1 AND is_deleted = 0",
        metric_code,
    )
    if not existing:
        raise NotFoundError(f"指标 {metric_code} 不存在")

    await db.execute(
        """
        UPDATE quality_metric_config
        SET metric_name = COALESCE($2, metric_name),
            metric_group = COALESCE($3, metric_group),
            unit = COALESCE($4, unit),
            target_value = COALESCE($5, target_value),
            warning_low = COALESCE($6, warning_low),
            warning_high = COALESCE($7, warning_high),
            is_active = COALESCE($8, is_active),
            updated_by = $9,
            updated_at = NOW()
        WHERE metric_code = $1 AND is_deleted = 0
        """,
        metric_code, req.metric_name, req.category, req.unit,
        None, None, None, req.is_active, user_id,
    )
    logger.info("更新指标: code=%s", metric_code)
    return {"metric_code": metric_code}


async def list_metric_data(req: MetricDataQuery) -> dict:
    """指标数据列表（分页）。"""
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        """
        SELECT qmd.id, qmc.metric_code, qmc.metric_name, qmc.metric_group AS category,
               qmd.report_dept_id, d.dept_name,
               qmd.report_period, qmd.actual_value, qmd.baseline_value,
               qmd.compare_result, qmd.data_source, qmd.remark,
               qmd.created_at
        FROM quality_metric_data qmd
        JOIN quality_metric_config qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
        LEFT JOIN department d ON qmd.report_dept_id = d.id AND d.is_deleted = 0
        WHERE qmd.is_deleted = 0
          AND ($1::text IS NULL OR qmc.metric_code = $1)
          AND ($2::int IS NULL OR qmd.report_dept_id = $2)
          AND ($3::text IS NULL OR qmc.metric_group = $3)
        ORDER BY qmd.report_period DESC, qmc.metric_code
        OFFSET $4 LIMIT $5
        """,
        req.metric_code, req.dept_id, req.category, offset, req.page_size,
    )
    total_row = await db.fetchrow(
        """
        SELECT COUNT(*) AS total FROM quality_metric_data qmd
        JOIN quality_metric_config qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
        WHERE qmd.is_deleted = 0
          AND ($1::text IS NULL OR qmc.metric_code = $1)
          AND ($2::int IS NULL OR qmd.report_dept_id = $2)
          AND ($3::text IS NULL OR qmc.metric_group = $3)
        """,
        req.metric_code, req.dept_id, req.category,
    )
    total = int(total_row["total"]) if total_row else 0

    return {
        "items": [
            {
                "id": r["id"],
                "metric_code": r["metric_code"],
                "metric_name": r["metric_name"],
                "category": r["category"],
                "category_name": CATEGORY_LABELS.get(r["category"], r["category"]),
                "dept_id": r["report_dept_id"],
                "dept_name": r["dept_name"] or "全院",
                "report_period": r["report_period"],
                "actual_value": float(r["actual_value"]) if r["actual_value"] is not None else None,
                "baseline_value": float(r["baseline_value"]) if r["baseline_value"] is not None else None,
                "compare_result": r["compare_result"],
                "data_source": r["data_source"] or "",
                "remark": r["remark"] or "",
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in rows
        ],
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
    }


async def create_metric_data(req: MetricDataCreate, user_id: int) -> dict:
    """录入指标数据。"""
    if req.period_end < req.period_start:
        raise ValidationError("结束日期不能早于开始日期")

    metric = await db.fetchrow(
        "SELECT id, metric_code, unit FROM quality_metric_config WHERE metric_code = $1 AND is_deleted = 0",
        req.metric_code,
    )
    if not metric:
        raise NotFoundError(f"指标 {req.metric_code} 不存在")

    # report_period 格式 YYYYMM
    period_str = req.period_start.strftime("%Y%m")

    row = await db.fetchrow(
        """
        INSERT INTO quality_metric_data
          (metric_id, report_dept_id, report_period, actual_value,
           data_source, remark, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING id
        """,
        metric["id"], req.dept_id, period_str, req.value,
        req.source, req.remark, user_id,
    )
    logger.info("录入指标数据: id=%s code=%s value=%s period=%s", row["id"], req.metric_code, req.value, period_str)
    return {"data_id": row["id"], "metric_code": req.metric_code, "period": period_str}


async def delete_metric_data(data_id: int, user_id: int) -> dict:
    """删除指标数据（软删）。"""
    row = await db.fetchrow(
        "SELECT id, metric_id FROM quality_metric_data WHERE id = $1 AND is_deleted = 0",
        data_id,
    )
    if not row:
        raise NotFoundError(f"数据记录 {data_id} 不存在")
    await db.execute(
        "UPDATE quality_metric_data SET is_deleted = 1, updated_by = $2, updated_at = NOW() WHERE id = $1",
        data_id, user_id,
    )
    logger.info("删除指标数据: id=%s", data_id)
    return {"data_id": data_id}


async def list_targets(metric_code: Optional[str] = None, dept_id: Optional[int] = None) -> list[dict]:
    """指标目标列表。"""
    rows = await db.fetch(
        """
        SELECT qmt.id, qmc.metric_code, qmc.metric_name,
               qmt.report_dept_id, d.dept_name,
               qmt.target_year, qmt.target_value,
               qmt.passing_threshold, qmt.excellent_threshold,
               qmt.created_at
        FROM quality_metric_target qmt
        JOIN quality_metric_config qmc ON qmt.metric_id = qmc.id AND qmc.is_deleted = 0
        LEFT JOIN department d ON qmt.report_dept_id = d.id AND d.is_deleted = 0
        WHERE qmt.is_deleted = 0
          AND ($1::text IS NULL OR qmc.metric_code = $1)
          AND ($2::int IS NULL OR qmt.report_dept_id = $2)
        ORDER BY qmc.metric_code, qmt.target_year DESC
        """,
        metric_code, dept_id,
    )
    return [
        {
            "id": r["id"],
            "metric_code": r["metric_code"],
            "metric_name": r["metric_name"],
            "dept_id": r["report_dept_id"],
            "dept_name": r["dept_name"] or "全院",
            "target_year": int(r["target_year"]),
            "target_value": float(r["target_value"]),
            "passing_threshold": float(r["passing_threshold"]) if r["passing_threshold"] is not None else None,
            "excellent_threshold": float(r["excellent_threshold"]) if r["excellent_threshold"] is not None else None,
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


async def create_target(req: MetricTargetCreate, user_id: int) -> dict:
    """创建指标目标。"""
    metric = await db.fetchrow(
        "SELECT id FROM quality_metric_config WHERE metric_code = $1 AND is_deleted = 0",
        req.metric_code,
    )
    if not metric:
        raise NotFoundError(f"指标 {req.metric_code} 不存在")

    row = await db.fetchrow(
        """
        INSERT INTO quality_metric_target
          (metric_id, report_dept_id, target_year, target_value,
           passing_threshold, excellent_threshold, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (metric_id, report_dept_id, target_year)
        DO UPDATE SET target_value = EXCLUDED.target_value,
                      passing_threshold = EXCLUDED.passing_threshold,
                      excellent_threshold = EXCLUDED.excellent_threshold,
                      updated_by = EXCLUDED.created_by,
                      updated_at = NOW()
        RETURNING id
        """,
        metric["id"], req.dept_id, req.year, req.target_value,
        req.warning_low, req.warning_high, user_id,
    )
    logger.info("创建指标目标: metric_code=%s year=%s value=%s", req.metric_code, req.year, req.target_value)
    return {"id": row["id"], "metric_code": req.metric_code, "year": req.year}


async def update_target(target_id: int, req: MetricTargetUpdate, user_id: int) -> dict:
    """更新指标目标。"""
    existing = await db.fetchrow(
        "SELECT id FROM quality_metric_target WHERE id = $1 AND is_deleted = 0",
        target_id,
    )
    if not existing:
        raise NotFoundError(f"目标记录 {target_id} 不存在")

    await db.execute(
        """
        UPDATE quality_metric_target
        SET target_value = COALESCE($2, target_value),
            passing_threshold = COALESCE($3, passing_threshold),
            excellent_threshold = COALESCE($4, excellent_threshold),
            updated_by = $5,
            updated_at = NOW()
        WHERE id = $1 AND is_deleted = 0
        """,
        target_id, req.target_value, req.passing_threshold, req.excellent_threshold, user_id,
    )
    logger.info("更新指标目标: id=%s", target_id)
    return {"id": target_id}


async def delete_target(target_id: int, user_id: int) -> dict:
    """删除指标目标（软删）。"""
    existing = await db.fetchrow(
        "SELECT id FROM quality_metric_target WHERE id = $1 AND is_deleted = 0",
        target_id,
    )
    if not existing:
        raise NotFoundError(f"目标记录 {target_id} 不存在")
    await db.execute(
        "UPDATE quality_metric_target SET is_deleted = 1, updated_by = $2, updated_at = NOW() WHERE id = $1",
        target_id, user_id,
    )
    logger.info("删除指标目标: id=%s", target_id)
    return {"id": target_id}


async def get_dashboard(query: DashboardQuery) -> dict:
    """指标看板：聚合所有指标的当前值+达标判定。"""
    rows = await db.fetch(
        """
        SELECT qmc.id AS metric_id, qmc.metric_code, qmc.metric_name,
               qmc.metric_group AS category, qmc.unit,
               qmc.target_value, qmc.warning_low, qmc.warning_high,
               qmd.actual_value, qmd.report_period,
               qmt.target_year_value,
               qmt.passing_threshold, qmt.excellent_threshold,
               qmt.target_year
        FROM quality_metric_config qmc
        LEFT JOIN LATERAL (
            SELECT actual_value, report_period
            FROM quality_metric_data
            WHERE metric_id = qmc.id
              AND ($1::int IS NULL OR report_dept_id = $1)
            AND is_deleted = 0
            ORDER BY report_period DESC
            LIMIT 1
        ) qmd ON true
        LEFT JOIN LATERAL (
            SELECT target_value AS target_year_value, passing_threshold, excellent_threshold, target_year
            FROM quality_metric_target
            WHERE metric_id = qmc.id
              AND ($1::int IS NULL OR report_dept_id = $1)
              AND target_year = EXTRACT(YEAR FROM CURRENT_DATE)::int
              AND is_deleted = 0
            ORDER BY target_year DESC
            LIMIT 1
        ) qmt ON true
        WHERE qmc.is_deleted = 0 AND qmc.is_active = 1
        ORDER BY qmc.sort_order, qmc.metric_code
        """,
        query.dept_id,
    )

    items = []
    compliant_count = 0
    warning_count = 0
    noncompliant_count = 0

    for r in rows:
        actual = float(r["actual_value"]) if r["actual_value"] is not None else None
        target_val = float(r["target_year_value"]) if r["target_year_value"] is not None else None
        passing = float(r["passing_threshold"]) if r["passing_threshold"] is not None else None
        excellent = float(r["excellent_threshold"]) if r["excellent_threshold"] is not None else None
        direction = _get_direction(r["metric_code"])

        status, status_text = _eval_status(actual, target_val, passing, excellent, direction)

        if status == "compliant":
            compliant_count += 1
        elif status == "warning":
            warning_count += 1
        elif status == "noncompliant":
            noncompliant_count += 1

        items.append({
            "metric_id": r["metric_id"],
            "metric_code": r["metric_code"],
            "metric_name": r["metric_name"],
            "category": r["category"],
            "category_name": CATEGORY_LABELS.get(r["category"], r["category"]),
            "unit": r["unit"],
            "actual_value": actual,
            "target_value": target_val,
            "passing_threshold": passing,
            "excellent_threshold": excellent,
            "report_period": r["report_period"],
            "direction": direction,
            "status": status,
            "status_text": status_text,
        })

    return {
        "dept_id": query.dept_id,
        "dept_name": await _get_dept_name(query.dept_id),
        "total_metrics": len(items),
        "compliant_count": compliant_count,
        "warning_count": warning_count,
        "noncompliant_count": noncompliant_count,
        "items": items,
    }


def _get_direction(metric_code: str) -> str:
    """根据指标编码推断导向。"""
    code = metric_code or ""
    if any(k in code for k in ["rate", "Ratio", "Rate", "率"]):
        if any(k in code.lower() for k in ["mortality", "death", "感染", "并发症"]):
            return "越低越好"
    if "天数" in code or "时间" in code or "length" in code.lower():
        return "越低越好"
    if "占比" in code or "率" in code:
        return "越高越好"
    return "越高越好"


def _eval_status(
    actual, target, passing, excellent, direction: str
) -> tuple[str, str]:
    """评估达标状态。"""
    if actual is None:
        return "unknown", "未填报"
    v = float(actual)
    t = float(target) if target is not None else None

    # 有目标值时按目标判断
    if t is not None:
        if direction == "越高越好":
            if v >= t:
                return "compliant", "达标"
            elif passing is not None and v >= float(passing):
                return "warning", "预警"
            else:
                return "noncompliant", "不达标"
        elif direction == "越低越好":
            if v <= t:
                return "compliant", "达标"
            elif passing is not None and v <= float(passing):
                return "warning", "预警"
            else:
                return "noncompliant", "不达标"
        else:  # 适中
            if passing is not None and excellent is not None:
                p, e = float(passing), float(excellent)
                if p <= v <= e:
                    return "compliant", "达标"
                elif (p - (e - p)) <= v <= (e + (e - p)):
                    return "warning", "预警"
                else:
                    return "noncompliant", "不达标"
            return "unknown", "未填报"

    # 无目标值时使用警告带判断
    if direction == "越低越好":
        if passing is not None and v > float(passing):
            return "warning", "预警"
        return "unknown", "未达标"
    else:
        if passing is not None and v < float(passing):
            return "warning", "预警"
        return "unknown", "未达标"


async def _get_dept_name(dept_id: Optional[int]) -> Optional[str]:
    """获取科室名称。"""
    if not dept_id:
        return None
    row = await db.fetchrow(
        "SELECT dept_name FROM department WHERE id = $1 AND is_deleted = 0",
        dept_id,
    )
    return row["dept_name"] if row else None
