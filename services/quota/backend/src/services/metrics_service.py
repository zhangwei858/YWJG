"""指标监控中心服务：指标配置、数据、目标、看板。

P2-1④：内联 SQL 收敛至 src/sql/metrics.py（原文件为另一套从未引用的死 SQL）。
P2-2：update_metric 的 target_value/warning_low/warning_high 不再硬编码 None，
按 model_fields_set 精确更新（未传不动、显式传 null 才置空）；create_metric
的 description（落 definition 列）/data_source 落库；direction/is_national
因 t_quota_metric / t_quota_metric_tgt 无对应列暂不落库（见 sql/metrics.py 头注）。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.metrics import (
    DashboardQuery,
    MetricCreate,
    MetricDataCreate,
    MetricDataQuery,
    MetricTargetCreate,
    MetricTargetUpdate,
    MetricUpdate,
)
from ..sql import metrics as sql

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
    rows = await db.fetch(sql.METRICS_LIST, category)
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
    row = await db.fetchrow(sql.METRIC_BY_CODE, metric_code)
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
    """创建指标配置。

    P2-2：description 落 definition 列、data_source 落库；direction 因
    t_quota_metric 无对应列暂不落库（看板按编码推断导向）。
    """
    # 检查编码唯一性
    existing = await db.fetchrow(sql.METRIC_EXISTS_BY_CODE, req.metric_code)
    if existing:
        raise ValidationError(f"指标编码 {req.metric_code} 已存在")

    new_id = await db.insert(
        sql.METRIC_INSERT,
        req.metric_code, req.metric_name, req.category, req.unit,
        req.description, req.data_source, user_id,
    )
    logger.info("创建指标: code=%s name=%s", req.metric_code, req.metric_name)
    return {"id": new_id, "metric_code": req.metric_code}


# update_metric 可更新字段 → (数据库列, 是否允许显式置 NULL)
_METRIC_UPDATE_COLUMNS = {
    "metric_name": "metric_name",
    "category": "metric_group",
    "unit": "unit",
    "target_value": "target_value",
    "warning_low": "warning_low",
    "warning_high": "warning_high",
    "is_active": "is_active",
    "description": "definition",
}


async def update_metric(metric_code: str, req: MetricUpdate, user_id: int) -> dict:
    """更新指标配置（P2-2：按 model_fields_set 精确更新，未传不覆盖）。

    请求未携带的字段不进入 SET（原实现 COALESCE($n, col) 传 None 导致
    target_value/warning_low/warning_high 永远无法更新）；显式提交 null
    的可空数值字段置 NULL。
    """
    existing = await db.fetchrow(sql.METRIC_EXISTS_BY_CODE, metric_code)
    if not existing:
        raise NotFoundError(f"指标 {metric_code} 不存在")

    updates: list[str] = []
    args: list[Any] = []
    for field, column in _METRIC_UPDATE_COLUMNS.items():
        if field not in req.model_fields_set:
            continue
        value = getattr(req, field)
        args.append(value)
        updates.append(f"{column} = ${len(args)}")

    if updates:
        args.append(user_id)
        args.append(metric_code)
        await db.execute(
            sql.metric_update_sql(updates, len(args)),
            *args,
        )
    logger.info("更新指标: code=%s fields=%s", metric_code, sorted(req.model_fields_set))
    return {"metric_code": metric_code}


async def list_metric_data(req: MetricDataQuery) -> dict:
    """指标数据列表（分页）。"""
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.METRICS_DATA_LIST,
        req.metric_code, req.dept_id, req.category, offset, req.page_size,
    )
    total_row = await db.fetchrow(
        sql.METRICS_DATA_COUNT,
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

    metric = await db.fetchrow(sql.METRIC_EXISTS_BY_CODE, req.metric_code)
    if not metric:
        raise NotFoundError(f"指标 {req.metric_code} 不存在")

    # report_period 格式 YYYYMM
    period_str = req.period_start.strftime("%Y%m")

    new_id = await db.insert(
        sql.METRICS_DATA_INSERT,
        metric["id"], req.dept_id, period_str, req.value,
        req.source, req.remark, user_id,
    )
    logger.info("录入指标数据: id=%s code=%s value=%s period=%s", new_id, req.metric_code, req.value, period_str)
    return {"data_id": new_id, "metric_code": req.metric_code, "period": period_str}


async def delete_metric_data(data_id: int, user_id: int) -> dict:
    """删除指标数据（软删）。"""
    row = await db.fetchrow(sql.METRICS_DATA_EXISTS, data_id)
    if not row:
        raise NotFoundError(f"数据记录 {data_id} 不存在")
    await db.execute(sql.METRICS_DATA_DELETE, data_id, user_id)
    logger.info("删除指标数据: id=%s", data_id)
    return {"data_id": data_id}


async def list_targets(metric_code: Optional[str] = None, dept_id: Optional[int] = None) -> list[dict]:
    """指标目标列表（is_national 无落库列，暂不在列表返回）。"""
    rows = await db.fetch(sql.METRICS_TARGETS_LIST, metric_code, dept_id)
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
    """创建指标目标。

    is_national 因 t_quota_metric_tgt 无对应列暂不落库（P2-2 核查结论），
    国考标记由 t_drg_perf_ind.is_national 承载。
    """
    metric = await db.fetchrow(sql.METRIC_EXISTS_FOR_TARGET, req.metric_code)
    if not metric:
        raise NotFoundError(f"指标 {req.metric_code} 不存在")

    new_id = await db.insert(
        sql.METRICS_TARGET_INSERT,
        metric["id"], req.dept_id, req.year, req.target_value,
        req.warning_low, req.warning_high, user_id,
    )
    logger.info("创建指标目标: metric_code=%s year=%s value=%s", req.metric_code, req.year, req.target_value)
    return {"id": new_id, "metric_code": req.metric_code, "year": req.year}


async def update_target(target_id: int, req: MetricTargetUpdate, user_id: int) -> dict:
    """更新指标目标。"""
    existing = await db.fetchrow(sql.METRICS_TARGET_EXISTS, target_id)
    if not existing:
        raise NotFoundError(f"目标记录 {target_id} 不存在")

    await db.execute(
        sql.METRICS_TARGET_UPDATE,
        target_id, req.target_value, req.passing_threshold, req.excellent_threshold, user_id,
    )
    logger.info("更新指标目标: id=%s", target_id)
    return {"id": target_id}


async def delete_target(target_id: int, user_id: int) -> dict:
    """删除指标目标（软删）。"""
    existing = await db.fetchrow(sql.METRICS_TARGET_EXISTS, target_id)
    if not existing:
        raise NotFoundError(f"目标记录 {target_id} 不存在")
    await db.execute(sql.METRICS_TARGET_DELETE, target_id, user_id)
    logger.info("删除指标目标: id=%s", target_id)
    return {"id": target_id}


async def get_dashboard(query: DashboardQuery) -> dict:
    """指标看板：聚合所有指标的当前值+达标判定。"""
    rows = await db.fetch(sql.METRICS_DASHBOARD, query.dept_id)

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
    row = await db.fetchrow(sql.DEPT_NAME_BY_ID, dept_id)
    return row["dept_name"] if row else None
