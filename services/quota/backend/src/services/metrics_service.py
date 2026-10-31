"""指标监控中心服务：指标配置、数据、目标、看板。

S7 SQL 收敛：全部语句见 sql/metrics.py（服务层不再内联 SQL）。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.metrics import (
    MetricCreate,
    MetricDataCreate,
    MetricDataQuery,
    MetricTargetCreate,
    MetricTargetUpdate,
    MetricUpdate,
    DashboardQuery,
)
from ..sql import metrics as metrics_sql
from ..sql.metrics import METRIC_UPDATE_COLUMNS as _METRIC_COLUMNS

logger = logging.getLogger(__name__)

CATEGORY_LABELS = {
    "效率": "效率",
    "质量": "质量",
    "安全": "安全",
    "药事": "药事",
    "护理": "护理",
    "服务": "服务",
}

# 导向取值（与 schemas.metrics.Direction 一致）
DIRECTIONS = ("越高越好", "越低越好", "适中")

# 全院哨兵：0 表示"全院"，与 t_quota_qc_data.dept_id / t_quota_metric_tgt.report_dept_id 同口径。
# 唯一键里 NULL 不参与去重（MySQL 语义），所以"全院"必须是值而不是 NULL，
# 否则同一指标同一周期的全院数据可以无限重复录入（QUOTA-007 根因）。
ALL_DEPT_ID = 0


async def list_metrics(category: Optional[str] = None) -> list[dict]:
    """指标配置列表。"""
    rows = await db.fetch(
        metrics_sql.metrics_list_sql(),
        category,
    )
    return [_metric_dto(r) for r in rows]


def _metric_dto(r: dict) -> dict:
    return {
        "id": r["id"],
        "metric_code": r["metric_code"],
        "metric_name": r["metric_name"],
        "category": r["metric_group"],
        "category_name": CATEGORY_LABELS.get(r["metric_group"], r["metric_group"]),
        "unit": r["unit"],
        "direction": _direction(r["direction"], r["metric_code"]),
        "definition": r["definition"] or "",
        "calculation_formula": r["calculation_formula"] or "",
        "data_source": r["data_source"] or "",
        "target_value": float(r["target_value"]) if r["target_value"] is not None else None,
        "warning_low": float(r["warning_low"]) if r["warning_low"] is not None else None,
        "warning_high": float(r["warning_high"]) if r["warning_high"] is not None else None,
        "weight": float(r["weight"]) if r["weight"] is not None else 1.0,
        "refresh_cycle": r["refresh_cycle"],
        "is_active": r["is_active"],
        "sort_order": r["sort_order"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
    }


async def create_metric(req: MetricCreate, user_id: int) -> dict:
    """创建指标配置。"""
    # 检查编码唯一性
    existing = await db.fetchrow(
        metrics_sql.metric_id_by_code_sql(),
        req.metric_code,
    )
    if existing:
        raise ValidationError(f"指标编码 {req.metric_code} 已存在")

    new_id = await db.insert(
        metrics_sql.metric_insert_sql(),
        req.metric_code, req.metric_name, req.category, req.unit, req.direction,
        req.description, req.calculation_formula, req.data_source, user_id,
    )
    logger.info("创建指标: code=%s name=%s", req.metric_code, req.metric_name)
    return {"id": new_id, "metric_code": req.metric_code}


def build_metric_update(
    metric_code: str, fields: dict[str, Any], operator_id: int
) -> tuple[str, list[Any]]:
    """按显式提交的字段拼 UPDATE（$1=编码，$2..$n=SET 值，末位=updated_by）。

    不用 COALESCE 固定全列：那样既无法把字段改回 NULL，也会让未提交的列被 NULL 覆盖
    （QUOTA-004 同型缺陷）。exclude_unset 之后留下的才是用户真正提交过的字段。
    """
    cols = [(col, fields[name]) for name, col in _METRIC_COLUMNS.items() if name in fields]
    if not cols:
        raise ValidationError("未提供任何要更新的字段")
    return metrics_sql.metric_update_sql(metric_code, cols, operator_id)


async def update_metric(metric_code: str, req: MetricUpdate, user_id: int) -> dict:
    """更新指标配置（部分更新，只改显式提交的字段）。"""
    existing = await db.fetchrow(
        metrics_sql.metric_id_by_code_sql(),
        metric_code,
    )
    if not existing:
        raise NotFoundError(f"指标 {metric_code} 不存在")

    fields = req.model_dump(exclude_unset=True)
    sql, args = build_metric_update(metric_code, fields, user_id)
    await db.execute(sql, *args)
    logger.info("更新指标: code=%s fields=%s", metric_code, sorted(fields))
    return {"metric_code": metric_code}



async def list_metric_data(req: MetricDataQuery) -> dict:
    """指标数据列表（分页）。"""
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        metrics_sql.metric_data_list_sql(),
        req.metric_code, req.dept_id, req.category, offset, req.page_size,
    )
    total_row = await db.fetchrow(
        metrics_sql.metric_data_count_sql(),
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
                "dept_id": r["report_dept_id"] or None,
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
    """录入指标数据：同 (指标, 科室, 自然月) 重复录入按覆盖处理，不再插第二条。

    幂等靠 V5 唯一键 uk_metric_data_metric_dept_period + ON DUPLICATE KEY UPDATE
    （与 quality_service.create_quality_data 同法）。软删行仍占键位，重新录入即复活。
    """
    if req.period_end < req.period_start:
        raise ValidationError("结束日期不能早于开始日期")

    metric = await db.fetchrow(
        metrics_sql.metric_full_by_code_sql(),
        req.metric_code,
    )
    if not metric:
        raise NotFoundError(f"指标 {req.metric_code} 不存在")

    # report_period 格式 YYYYMM；表里只有月份字符串、没有起止列，
    # 所以跨月的区间必须拒绝，而不是悄悄按起始月截断成一个月（QUOTA-023）
    period_str = req.period_start.strftime("%Y%m")
    if req.period_end.strftime("%Y%m") != period_str:
        raise ValidationError(
            f"指标数据按自然月存储（report_period=YYYYMM），"
            f"period_start({req.period_start}) 与 period_end({req.period_end}) 需落在同一自然月，跨月请分月录入"
        )

    new_id = await db.insert(
        metrics_sql.metric_data_upsert_sql(),
        metric["id"], req.dept_id if req.dept_id is not None else ALL_DEPT_ID,
        period_str, req.value, req.source, req.remark, user_id,
    )
    logger.info("录入指标数据: id=%s code=%s value=%s period=%s", new_id, req.metric_code, req.value, period_str)
    return {"data_id": new_id, "metric_code": req.metric_code, "period": period_str}


async def delete_metric_data(data_id: int, user_id: int) -> dict:
    """删除指标数据（软删）。"""
    row = await db.fetchrow(
        metrics_sql.metric_data_by_id_sql(),
        data_id,
    )
    if not row:
        raise NotFoundError(f"数据记录 {data_id} 不存在")
    await db.execute(
        metrics_sql.metric_data_soft_delete_sql(),
        data_id, user_id,
    )
    logger.info("删除指标数据: id=%s", data_id)
    return {"data_id": data_id}


async def list_targets(metric_code: Optional[str] = None, dept_id: Optional[int] = None) -> list[dict]:
    """指标目标列表。"""
    rows = await db.fetch(
        metrics_sql.targets_list_sql(),
        metric_code, dept_id,
    )
    return [
        {
            "id": r["id"],
            "metric_code": r["metric_code"],
            "metric_name": r["metric_name"],
            "dept_id": r["report_dept_id"] or None,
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
    """创建/覆盖指标目标：同 (指标, 科室, 年份) 走唯一键覆盖。"""
    metric = await db.fetchrow(
        metrics_sql.metric_id_by_code_sql(),
        req.metric_code,
    )
    if not metric:
        raise NotFoundError(f"指标 {req.metric_code} 不存在")

    new_id = await db.insert(
        metrics_sql.target_upsert_sql(),
        metric["id"],
        # report_dept_id NOT NULL：不传科室=全院，落 0 哨兵（同 t_quota_qc_data），
        # 直接传 None 会撞 1048 变成 500（QUOTA-006）
        req.dept_id if req.dept_id is not None else ALL_DEPT_ID,
        req.year, req.target_value,
        req.warning_low, req.warning_high, user_id,
    )
    logger.info("创建指标目标: metric_code=%s year=%s value=%s", req.metric_code, req.year, req.target_value)
    return {"id": new_id, "metric_code": req.metric_code, "year": req.year}


async def update_target(target_id: int, req: MetricTargetUpdate, user_id: int) -> dict:
    """更新指标目标。"""
    existing = await db.fetchrow(
        metrics_sql.target_by_id_sql(),
        target_id,
    )
    if not existing:
        raise NotFoundError(f"目标记录 {target_id} 不存在")

    # 入参叫 warning_low/high，列名是 passing_threshold/excellent_threshold
    await db.execute(
        metrics_sql.target_update_sql(),
        target_id, req.target_value, req.warning_low, req.warning_high, user_id,
    )
    logger.info("更新指标目标: id=%s", target_id)
    return {"id": target_id}


async def delete_target(target_id: int, user_id: int) -> dict:
    """删除指标目标（软删）。"""
    existing = await db.fetchrow(
        metrics_sql.target_by_id_sql(),
        target_id,
    )
    if not existing:
        raise NotFoundError(f"目标记录 {target_id} 不存在")
    await db.execute(
        metrics_sql.target_soft_delete_sql(),
        target_id, user_id,
    )
    logger.info("删除指标目标: id=%s", target_id)
    return {"id": target_id}


async def get_dashboard(query: DashboardQuery) -> dict:
    """指标看板：聚合所有指标的当前值+达标判定。

    口径：
    - 未传 dept_id 看"全院"= 只看 report_dept_id=0 的数据/目标，不把各科室的值混进来；
    - 同键并列（同月多条、同年多条目标）按 id 倒序取最新一条，避免 ROW_NUMBER 无
      tie-break 时同一份数据两次打开看板显示不同值；
    - 目标优先取当年年度目标（t_quota_metric_tgt），缺省回落到指标配置里的
      target_value/warning_low/warning_high（此前配置级目标查出来却从不参与判定）。
    """
    rows = await db.fetch(
        metrics_sql.dashboard_sql(),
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
        if target_val is None:
            target_val = float(r["target_value"]) if r["target_value"] is not None else None
            passing = float(r["warning_low"]) if r["warning_low"] is not None else None
            excellent = float(r["warning_high"]) if r["warning_high"] is not None else None
        direction = _direction(r["direction"], r["metric_code"])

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


def _direction(stored: Optional[str], metric_code: str) -> str:
    """导向：库里配置的值优先，存量 NULL 才按编码兜底推断。

    没有 direction 列时（V5 之前），`适中` 永不可达，_eval_status 的区间判定分支是死代码；
    现在前端"导向"下拉的选择真正落库。
    """
    if stored in DIRECTIONS:
        return stored
    return _infer_direction(metric_code)


def _infer_direction(metric_code: str) -> str:
    """按指标编码推断导向（仅用于 direction 列为 NULL 的存量指标）。"""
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


async def _get_dept_name(dept_id: Optional[int]) -> str:
    """科室名；未指定科室时回"全院"（前端 DashboardResult.dept_name 是 string，不能给 null）。"""
    if not dept_id:
        return "全院"
    row = await db.fetchrow(
        metrics_sql.dept_name_sql(),
        dept_id,
    )
    return row["dept_name"] if row else "全院"
