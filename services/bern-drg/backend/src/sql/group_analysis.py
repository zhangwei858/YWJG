"""病组分析 SQL 查询（原生参数化）。"""
from __future__ import annotations

import logging

from ..database import db as _db

logger = logging.getLogger(__name__)

# 风险等级映射
RISK_LEVEL_NAMES = {
    1: "低风险",
    2: "中风险",
    3: "高风险",
}


async def list_analyses(
    dept_id: int | None,
    period: str | None,
    page: int,
    page_size: int,
) -> dict:
    """分页查询病组分析记录，可按科室和周期筛选。"""
    conditions = ["g.is_deleted = 0"]
    args: list = []
    idx = 1

    if period:
        conditions.append(f"g.analysis_period = ${idx}")
        args.append(period)
        idx += 1
    if dept_id:
        # 通过 t_drg_mr 关联查询有病例的 DRG 编码
        dept_subq = f"(SELECT DISTINCT drg_code FROM t_drg_group g2 JOIN t_drg_mr m ON m.`出院科别` IS NOT NULL WHERE g2.drg_code = g.drg_code AND m.id IN (SELECT id FROM t_drg_mr WHERE `出院科别` = (SELECT dept_code FROM `public`.`department` WHERE id = ${idx} LIMIT 1) AND is_deleted = 0))"
        # 简化：直接按分析周期内病例最多的 DRG 匹配
        # 使用 subquery 方式获取该科室参与的 DRG
        dept_sub = await _db.fetchval(
            "SELECT dept_code FROM `public`.`department` WHERE id = $1 AND is_deleted = 0",
            dept_id,
        )
        if dept_sub:
            drg_codes = await _db.fetch(
                """
                SELECT DISTINCT g.drg_code FROM t_drg_main g
                JOIN t_drg_mr m ON g.record_id = m.id
                WHERE m.`出院科别` = $1 AND m.is_deleted = 0 AND g.drg_code IS NOT NULL
                """,
                dept_sub,
            )
            if drg_codes:
                placeholders = ",".join(f"${idx + i}" for i in range(len(drg_codes)))
                conditions.append(f"g.drg_code IN ({placeholders})")
                args.extend([dc["drg_code"] for dc in drg_codes])
                idx += len(drg_codes)
            else:
                conditions.append("1 = 0")  # 无匹配则返回空
    else:
        dept_sub = None

    where = " AND ".join(conditions)

    # 总数
    total = await _db.fetchval(
        f"SELECT COUNT(*) FROM t_drg_group g WHERE {where}",
        *args,
    )
    total = int(total or 0)

    # 列表
    offset = max(0, (page - 1) * page_size)
    rows = await _db.fetch(
        f"""
        SELECT
            g.id,
            g.drg_code,
            g.drg_name,
            g.mdc_code,
            g.analysis_period,
            g.case_count,
            g.avg_length_of_stay,
            g.avg_cost,
            g.cost_range_low,
            g.cost_range_high,
            g.mortality_count,
            g.readmission_count,
            g.complication_count,
            g.weight_total,
            g.points_total,
            g.risk_level
        FROM t_drg_group g
        WHERE {where}
        ORDER BY g.case_count DESC, g.drg_code
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )

    items = []
    for r in rows:
        case_count = int(r["case_count"]) if r["case_count"] else 0
        avg_cost = float(r["avg_cost"]) if r["avg_cost"] else None
        cost_low = float(r["cost_range_low"]) if r["cost_range_low"] else None
        cost_high = float(r["cost_range_high"]) if r["cost_range_high"] else None
        deviation_rate = None
        if avg_cost and cost_low and cost_high and cost_high != cost_low:
            deviation_rate = round((avg_cost - cost_low) / (cost_high - cost_low) * 100, 2)

        items.append({
            "id": int(r["id"]),
            "drg_code": r["drg_code"],
            "drg_name": r["drg_name"] or "",
            "mdc_code": r["mdc_code"] or "",
            "analysis_period": r["analysis_period"],
            "case_count": case_count,
            "avg_los": float(r["avg_length_of_stay"]) if r["avg_length_of_stay"] else None,
            "avg_cost": avg_cost,
            "cost_range_low": cost_low,
            "cost_range_high": cost_high,
            "mortality_count": int(r["mortality_count"]) if r["mortality_count"] else 0,
            "readmission_count": int(r["readmission_count"]) if r["readmission_count"] else 0,
            "complication_count": int(r["complication_count"]) if r["complication_count"] else 0,
            "weight_total": float(r["weight_total"]) if r["weight_total"] else None,
            "points_total": float(r["points_total"]) if r["points_total"] else None,
            "risk_level": int(r["risk_level"]) if r["risk_level"] else 1,
            "risk_level_name": RISK_LEVEL_NAMES.get(int(r["risk_level"] or 1), "低风险"),
            "deviation_rate": deviation_rate,
        })
    return {"total": total, "items": items}


async def get_detail(drg_code: str) -> dict:
    """获取指定 DRG 编码的分析详情（含月度趋势）。"""
    row = await _db.fetchrow(
        """
        SELECT
            g.id, g.drg_code, g.drg_name, g.mdc_code,
            g.analysis_period, g.case_count,
            g.avg_length_of_stay, g.avg_cost,
            g.cost_range_low, g.cost_range_high,
            g.mortality_count, g.readmission_count, g.complication_count,
            g.weight_total, g.points_total, g.risk_level,
            g.created_at, g.updated_at
        FROM t_drg_group g
        WHERE g.drg_code = $1 AND g.is_deleted = 0
        ORDER BY g.analysis_period DESC
        LIMIT 1
        """,
        drg_code,
    )
    if row is None:
        raise ValueError(f"病组分析不存在: {drg_code}")

    # 历史周期数据
    hist_rows = await _db.fetch(
        """
        SELECT analysis_period, case_count, avg_length_of_stay, avg_cost,
               mortality_count, weight_total
        FROM t_drg_group
        WHERE drg_code = $1 AND is_deleted = 0
        ORDER BY analysis_period DESC
        LIMIT 12
        """,
        drg_code,
    )
    history = [
        {
            "period": r["analysis_period"],
            "case_count": int(r["case_count"]) if r["case_count"] else 0,
            "avg_los": float(r["avg_length_of_stay"]) if r["avg_length_of_stay"] else None,
            "avg_cost": float(r["avg_cost"]) if r["avg_cost"] else None,
            "mortality_count": int(r["mortality_count"]) if r["mortality_count"] else 0,
            "weight_total": float(r["weight_total"]) if r["weight_total"] else None,
        }
        for r in hist_rows
    ]

    return {
        "id": int(row["id"]),
        "drg_code": row["drg_code"],
        "drg_name": row["drg_name"] or "",
        "mdc_code": row["mdc_code"] or "",
        "analysis_period": row["analysis_period"],
        "case_count": int(row["case_count"]) if row["case_count"] else 0,
        "avg_los": float(row["avg_length_of_stay"]) if row["avg_length_of_stay"] else None,
        "avg_cost": float(row["avg_cost"]) if row["avg_cost"] else None,
        "cost_range_low": float(row["cost_range_low"]) if row["cost_range_low"] else None,
        "cost_range_high": float(row["cost_range_high"]) if row["cost_range_high"] else None,
        "mortality_count": int(row["mortality_count"]) if row["mortality_count"] else 0,
        "readmission_count": int(row["readmission_count"]) if row["readmission_count"] else 0,
        "complication_count": int(row["complication_count"]) if row["complication_count"] else 0,
        "weight_total": float(row["weight_total"]) if row["weight_total"] else None,
        "points_total": float(row["points_total"]) if row["points_total"] else None,
        "risk_level": int(row["risk_level"]) if row["risk_level"] else 1,
        "risk_level_name": RISK_LEVEL_NAMES.get(int(row["risk_level"] or 1), "低风险"),
        "created_at": str(row["created_at"])[:19] if row["created_at"] else "",
        "updated_at": str(row["updated_at"])[:19] if row["updated_at"] else "",
        "history": history,
    }
