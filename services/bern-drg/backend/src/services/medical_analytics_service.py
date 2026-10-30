"""运营决策中心服务：筛选字典、病组分析、入组推理、病案查询、指标报表。

全部 SQL 原生参数化；金额/比例统一 round 到 2 位小数；数值脏数据在视图中已置 NULL。
事实数据统一引用数据库视图 medical_record_fact（drg 库，V1 基线创建），
不再维护 Python 侧同义 SQL 常量（P2-6：删除从未引用的 MEDICAL_RECORD_FACT /
DEPT_MONTHLY_STATS / DISEASE_GROUP_STATS 三常量，避免复制漂移）。
S7 收敛：内联 SQL 全部平移至 src/sql/medical_analytics.py（常量 + builder），
本模块只做编排（调 builder、传参、处理结果），最终执行 SQL 逐字节不变。
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional

from ..database import db
from ..sql import medical_analytics as ma_sql
from ..utils.mask import mask_name, mask_patient_no

logger = logging.getLogger(__name__)


def _pct(numerator: Any, denominator: Any) -> float:
    """比例计算：分母为 0 时返回 0，结果 round 2 位小数。"""
    try:
        n, d = float(numerator), float(denominator)
    except (TypeError, ValueError):
        return 0.0
    return round(n / d * 100, 2) if d else 0.0


async def get_filters(
    month_start: Optional[str] = None,
    month_end: Optional[str] = None,
) -> dict:
    """筛选字典：科室列表（含出院量）+ 月份列表。"""
    dept_sql, args = ma_sql.filters_departments_query(month_start, month_end)
    dept_rows = await db.fetch(dept_sql, *args)
    months_sql, args = ma_sql.filters_months_query(month_start, month_end)
    month_rows = await db.fetch(months_sql, *args)
    return {
        "departments": [
            {
                "dept_code": r["dept_code"],
                "dept_name": r["dept_name"],
                "discharges": int(r["discharges"]),
            }
            for r in dept_rows
        ],
        "months": [r["month_key"] for r in month_rows],
    }


# =====================================================
# task-010：DRG 病组分析 + 科室分析
# =====================================================

# S7：排序白名单 DISEASE_GROUP_SORTS、费用构成列映射 COST_BREAKDOWN_COLS
# 已随 SQL 平移至 src/sql/medical_analytics.py

# DRG 入组推理语义映射：诊断关键词 → MDC（启发式，非精确分组）
DIAGNOSIS_MDC_MAP: list[tuple[list[str], str]] = [
    (["脑梗死", "脑出血", "脑卒中", "卒中", "癫痫", "脑血管", "帕金森", "脑炎", "神经"], "MDCB"),
    (["心肌梗死", "心绞痛", "冠心病", "心衰", "心力衰竭", "心律失常", "高血压", "房颤"], "MDCF"),
    (["肺炎", "哮喘", "支气管", "肺", "呼吸"], "MDCE"),
    (["骨折", "关节", "腰椎", "脊柱", "椎", "骨"], "MDCI"),
    (["白内障", "青光眼", "视网膜", "眼"], "MDCC"),
    (["阑尾炎", "胆囊", "胰腺", "胃", "肠", "肝", "胆", "消化"], "MDCG"),
    (["糖尿病", "甲状腺", "内分泌"], "MDCK"),
    (["肾", "输尿管", "膀胱", "前列腺", "尿路"], "MDCL"),
    (["妊娠", "分娩", "剖宫产", "产科"], "MDCO"),
    (["新生儿", "早产儿"], "MDCP"),
]


def _to_float(value: Any) -> float | None:
    """安全转 float：None/非法值返回 None。"""
    try:
        return round(float(value), 2) if value is not None else None
    except (TypeError, ValueError):
        return None


async def get_disease_groups(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 15,
    sort: str = "case_count",
    order: str = "desc",
    keyword: Optional[str] = None,
) -> dict:
    """病组/病种列表（分页 + 排序 + 筛选 + 关键词）。

    数据源 drg.medical_record_fact 视图（与病组统计同口径聚合），
    支持按月份/科室筛选；排序字段走白名单防注入。
    """
    where, args = ma_sql.disease_groups_where(month_key, dept_code, keyword)

    # 总数（子查询去重统计；排序白名单与分页占位符在 SQL 模块内拼装）
    total_sql, _ = ma_sql.disease_groups_total_query(where, args)
    total = await db.fetchval(total_sql, *args)
    total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    list_sql, list_args = ma_sql.disease_groups_list_query(
        where, args, sort, order, page_size, offset,
    )
    rows = await db.fetch(list_sql, *list_args)
    items = []
    for r in rows:
        case_count = int(r["case_count"])
        items.append({
            "dx_code": r["dx_code"],
            "dx_name": r["dx_name"],
            "case_count": case_count,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": int(r["death_count"]),
            "death_rate": _pct(r["death_count"], case_count),
            "surgery_count": int(r["surgery_count"]),
            "dept_count": int(r["dept_count"]),
        })
    return {"total": total, "items": items}


async def get_disease_group_detail(dx_code: str) -> dict:
    """病组详情：基本信息 + 月度趋势 + 科室分布 + 费用构成。"""
    detail_sql, detail_args = ma_sql.disease_group_detail_query(dx_code)
    base = await db.fetchrow(detail_sql, *detail_args)
    if base is None:
        raise ValueError(f"病组不存在: {dx_code}")

    # 月度趋势（该病组按月聚合，与列表页口径一致：排除 dx_name IS NOT NULL AND dx_name <> '-' 行）
    monthly_rows = await db.fetch(ma_sql.DETAIL_MONTHLY_SQL, dx_code)
    monthly = [
        {
            "month": r["month_key"],
            "case_count": int(r["case_count"]),
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": int(r["death_count"]),
        }
        for r in monthly_rows
    ]

    # 科室分布（排除 dx_name='-' 行，与列表口径一致）
    dept_rows = await db.fetch(ma_sql.DETAIL_DEPT_DIST_SQL, dx_code)
    dept_distribution = [
        {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "case_count": int(r["case_count"])}
        for r in dept_rows
    ]

    # 费用构成（medical_record 宽表，均值，CASE 正则保护脏数据）
    # P1-2：等值查询走迁移 V6 的前缀索引 idx_t_drg_mr_dx_code（出院主要诊断编码(20)）；
    # 后续优化方向：宽视图仍为实时全量重算，可考虑按月物化聚合表
    cost_sql, _ = ma_sql.cost_breakdown_query(dx_code)
    cost_row = await db.fetchrow(cost_sql, dx_code)
    cost_breakdown = [
        {
            "name": name,
            "value": _to_float(cost_row[f"c{i}"]),
        }
        for i, (name, _) in enumerate(ma_sql.COST_BREAKDOWN_COLS)
    ]

    return {
        "dx_code": base["dx_code"],
        "dx_name": base["dx_name"],
        "case_count": int(base["case_count"]),
        "avg_los": _to_float(base["avg_los"]),
        "avg_cost": _to_float(base["avg_cost"]),
        "death_count": int(base["death_count"]),
        "death_rate": _pct(base["death_count"], base["case_count"]),
        "surgery_count": int(base["surgery_count"]),
        "dept_count": int(base["dept_count"]),
        "monthly": monthly,
        "dept_distribution": dept_distribution,
        "cost_breakdown": cost_breakdown,
    }




async def get_drg_inference(
    diagnosis_code: Optional[str] = None,
    diagnosis_name: Optional[str] = None,
    limit: int = 10,
) -> dict:
    """DRG 入组推理：按诊断名称关键词在 t_drg_cn_catalog 中模糊匹配候选组。

    匹配策略：① 诊断名子串命中 drg/adrg/mdc 名称；② 语义映射（诊断关键词 → MDC）兜底。
    属于"入组推理/建议"而非精确分组器，前端需加提示。
    """
    if not diagnosis_code and not diagnosis_name:
        return {
            "matched": [],
            "message": "请输入诊断编码或名称进行推理",
        }

    # 取诊断名称（优先入参名称，否则按编码查病案主要诊断）
    name = (diagnosis_name or "").strip()
    if not name and diagnosis_code:
        dx_name_sql, dx_name_args = ma_sql.inference_dx_name_query(diagnosis_code)
        row = await db.fetchrow(dx_name_sql, *dx_name_args)
        name = row["dx_name"] if row else ""

    if not name:
        return {"matched": [], "message": f"未找到诊断编码 {diagnosis_code} 对应的诊断名称"}

    matches: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def _collect(rows: list[Any], reason: str) -> None:
        for r in rows:
            key = (r["drg_code"], r["adrg_code"])
            if key in seen:
                continue
            seen.add(key)
            matches.append({
                "drg_code": r["drg_code"],
                "drg_name": r["drg_name"],
                "adrg_code": r["adrg_code"],
                "adrg_name": r["adrg_name"],
                "mdc_code": r["mdc_code"],
                "mdc_name": r["mdc_name"],
                "specialty": r["specialty"],
                "match_reason": reason,
            })
            if len(matches) >= limit:
                return

    # ① 诊断名子串命中目录名称（拆词提升命中率）
    terms = [t.strip() for t in re.split(r"[,，、\s]+", name) if t.strip()][:3] or [name[:8]]
    for term in terms:
        if len(matches) >= limit:
            break
        rows = await db.fetch(
            ma_sql.CATALOG_MATCH_BY_NAME_SQL,
            f"%{term}%",
            limit - len(matches),
        )
        _collect(rows, f"目录名称含诊断关键词「{term}」")

    # ② 语义映射兜底：诊断关键词 → MDC
    if len(matches) < limit:
        mdc_hits = [mdc for keywords, mdc in DIAGNOSIS_MDC_MAP if any(kw in name for kw in keywords)]
        if mdc_hits:
            rows = await db.fetch(
                ma_sql.CATALOG_MATCH_BY_MDC_SQL,
                mdc_hits[0],
                limit - len(matches),
            )
            _collect(rows, f"语义映射：诊断归入 {rows[0]['mdc_name'] if rows else mdc_hits[0]}")

    return {"matched": matches[:limit], "message": "" if matches else "未匹配到候选 DRG 组，请调整诊断名称"}


# =====================================================
# 医务监管指标报表（截图模式：指标类型 + 本期/上期/环比/标杆）
# =====================================================

# 费用控制指标定义
COST_CONTROL_INDICATORS = [
    {"name": "次均费用（元）", "type": "费用控制", "benchmark": 15008,
     "formula": "住院总费用 ÷ 出院人数"},
    {"name": "次均药费（元）", "type": "费用控制", "benchmark": 2239,
     "formula": "西药费 ÷ 出院人数"},
    {"name": "次均耗材费（元）", "type": "费用控制", "benchmark": 2588,
     "formula": "(治疗用一次性耗材 + 手术用一次性耗材) ÷ 出院人数"},
    {"name": "药占比（%）", "type": "费用控制", "benchmark": 0,
     "formula": "西药费 ÷ 住院总费用 × 100%", "is_ratio": True},
    {"name": "耗材占比（%）", "type": "费用控制", "benchmark": 0,
     "formula": "(治疗用+手术用一次性耗材) ÷ 住院总费用 × 100%", "is_ratio": True},
    {"name": "次均手术治疗费用（元）", "type": "费用控制", "benchmark": 0,
     "formula": "手术治疗费 ÷ 手术患者数", "surgery_denominator": True},
    {"name": "次均手术用一次性医用材料费用（元）", "type": "费用控制", "benchmark": 950,
     "formula": "手术用一次性医用材料费 ÷ 手术患者数", "surgery_denominator": True},
]

# 医疗服务/安全指标定义
MEDICAL_SERVICE_INDICATORS = [
    {"name": "病例数（例）", "type": "医疗服务", "benchmark": 1129,
     "formula": "出院患者总人数"},
    {"name": "出院患者微创手术占比（%）", "type": "医疗服务", "benchmark": 0,
     "formula": "微创手术例数 ÷ 手术例数 × 100%", "is_ratio": True},
    {"name": "出院患者四级手术占比（%）", "type": "医疗服务", "benchmark": 0,
     "formula": "四级手术例数 ÷ 手术例数 × 100%", "is_ratio": True},
    {"name": "I类切口手术部位感染率（%）", "type": "医疗安全", "benchmark": 0,
     "formula": "I类切口丙级愈合 ÷ I类切口手术台次 × 100%", "is_ratio": True},
]


async def _calc_period_stats(month_key: Optional[str]) -> dict:
    """计算指定月份的基础统计数据（查 v_drg_mr_wide 宽表兼容视图含费用字段）。"""
    # 基础统计 + 费用指标（从 v_drg_mr_wide 兼容视图查询）
    # P2-11：AVG(分量相加) 中任一分量为 NULL 会整行剔除，均值有偏——
    # 各分量 COALESCE(_num,0) 兜底。业务口径：费用缺项按 0 计入
    # （首页未填该费用项视为 0 元，而非整条病案退出均值样本）。
    base_sql, args = ma_sql.period_base_stats_query(month_key)
    base = await db.fetchrow(base_sql, *args)

    # 微创手术数（使用 EXISTS 避免行膨胀）
    mvi_sql, mvi_args = ma_sql.period_minimal_query(month_key)
    mvi_row = await db.fetchrow(mvi_sql, *mvi_args)
    minimal = int(mvi_row["cnt"]) if mvi_row else 0

    return {
        "total": int(base["total"]) if base["total"] else 0,
        "surgeries": int(base["surgeries"]) if base["surgeries"] else 0,
        "level4": int(base["level4"]) if base["level4"] else 0,
        "avg_cost": float(base["avg_cost"]) if base["avg_cost"] else None,
        "avg_drug_cost": float(base["avg_drug_cost"]) if base["avg_drug_cost"] else None,
        "avg_material_cost": float(base["avg_material_cost"]) if base["avg_material_cost"] else None,
        "avg_surgery_cost": float(base["avg_surgery_cost"]) if base["avg_surgery_cost"] else None,
        "avg_surgery_material_cost": float(base["avg_surgery_material_cost"]) if base["avg_surgery_material_cost"] else None,
        "minimal": minimal,
    }


async def get_cost_control_report(month_key: Optional[str] = None) -> dict:
    """费用控制指标报表：本期 vs 上期，含环比。"""
    # 计算本期和上期
    current_stats = await _calc_period_stats(month_key)
    # 上期 = 当前月的前一月
    prev_month = None
    if month_key:
        try:
            from datetime import datetime, timedelta
            dt = datetime.strptime(month_key, "%Y-%m")
            prev_dt = dt - timedelta(days=30)
            prev_month = prev_dt.strftime("%Y-%m")
        except ValueError:
            pass
    prev_stats = await _calc_period_stats(prev_month) if prev_month else {}

    indicators = []
    for ind in COST_CONTROL_INDICATORS:
        if ind.get("surgery_denominator"):
            # 手动映射（P3：删除 if False 死表达式与未用 denom/total 赋值）
            if "次均费用" in ind["name"]:
                value = current_stats["avg_cost"]
            elif "次均药费" in ind["name"]:
                value = current_stats["avg_drug_cost"]
            elif "次均耗材费" in ind["name"]:
                value = current_stats["avg_material_cost"]
            elif "次均手术治疗" in ind["name"]:
                value = current_stats["avg_surgery_cost"]
            elif "次均手术用一次性" in ind["name"]:
                value = current_stats["avg_surgery_material_cost"]
            prev_value = prev_stats.get("avg_cost") if "次均费用" in ind["name"] else None
            prev_value = prev_stats.get("avg_drug_cost") if "次均药费" in ind["name"] else prev_value
            prev_value = prev_stats.get("avg_material_cost") if "次均耗材费" in ind["name"] else prev_value
            prev_value = prev_stats.get("avg_surgery_cost") if "次均手术治疗" in ind["name"] else prev_value
            prev_value = prev_stats.get("avg_surgery_material_cost") if "次均手术用一次性" in ind["name"] else prev_value
        elif ind.get("is_ratio"):
            if "药占比" in ind["name"]:
                value = round((current_stats["avg_drug_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            elif "耗材占比" in ind["name"]:
                value = round((current_stats["avg_material_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            else:
                value = None
            prev_value = None
        else:
            if "次均费用" in ind["name"]:
                value = current_stats["avg_cost"]
            elif "次均药费" in ind["name"]:
                value = current_stats["avg_drug_cost"]
            elif "次均耗材费" in ind["name"]:
                value = current_stats["avg_material_cost"]
            elif "药占比" in ind["name"]:
                value = round((current_stats["avg_drug_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            elif "耗材占比" in ind["name"]:
                value = round((current_stats["avg_material_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            else:
                value = None
            prev_value = None

        # 环比计算
        mom_change = None
        if value is not None and prev_value is not None and prev_value != 0:
            mom_change = round((value - prev_value) / abs(prev_value) * 100, 2)

        indicators.append({
            "type": ind["type"],
            "name": ind["name"],
            "current_value": round(value, 2) if value is not None else None,
            "previous_value": round(prev_value, 2) if prev_value is not None else None,
            "same_period_value": None,
            "mom_change": mom_change,
            "benchmark": ind.get("benchmark"),
        })

    return {
        "period": {"current": month_key, "previous": prev_month},
        "total_cases": current_stats["total"],
        "indicators": indicators,
    }


async def get_medical_service_report(month_key: Optional[str] = None) -> dict:
    """医疗服务与安全指标报表。"""
    stats = await _calc_period_stats(month_key)

    indicators = []
    for ind in MEDICAL_SERVICE_INDICATORS:
        if "病例数" in ind["name"]:
            value = float(stats["total"])
        elif "微创手术占比" in ind["name"]:
            value = _pct(stats["minimal"], stats["surgeries"])
        elif "四级手术占比" in ind["name"]:
            value = _pct(stats["level4"], stats["surgeries"])
        elif "I类切口" in ind["name"]:
            # 简化：暂无I类切口数据源，暂返回0
            value = 0.0
        else:
            value = None

        indicators.append({
            "type": ind["type"],
            "name": ind["name"],
            "current_value": round(value, 2) if value is not None else None,
            "previous_value": None,
            "same_period_value": None,
            "mom_change": None,
            "benchmark": ind.get("benchmark"),
        })

    return {
        "period": {"current": month_key},
        "total_cases": stats["total"],
        "indicators": indicators,
    }


async def get_drg_structure_report(
    month_key: Optional[str] = None,
    status: str = "active",
    page: int = 1,
    page_size: int = 15,
) -> dict:
    """DRG疾病结构报表：已开展/未开展。

    P2-7：month_key 参与 SQL 过滤——active 分支按 t_drg_group.analysis_period
    （'YYYY-MM'，有索引 idx_drg_analysis_period）筛选当月病组；未传月份保持
    全周期口径。unactive 分支的 NOT EXISTS 同步限定周期，否则会把"当月无病例"
    的组误判为未开展。
    """
    offset = (page - 1) * page_size
    # analysis_period 与 month_key 同为 'YYYY-MM' 口径（过滤片段在 SQL 模块内拼装）

    if status == "active":
        # 本院有病例的DRG
        rows_sql, period_args = ma_sql.drg_structure_active_list_query(month_key, page_size, offset)
        rows = await db.fetch(rows_sql, *period_args)

        total_sql, period_args = ma_sql.drg_structure_active_count_query(month_key)
        total = await db.fetchval(total_sql, *period_args)
        total = int(total or 0)
    else:
        # 本院无病例的DRG
        rows_sql, period_args = ma_sql.drg_structure_inactive_list_query(month_key, page_size, offset)
        rows = await db.fetch(rows_sql, *period_args)

        total_sql, period_args = ma_sql.drg_structure_inactive_count_query(month_key)
        total = await db.fetchval(total_sql, *period_args)
        if total is None:
            total = 0
        total = int(total)

    items = []
    for r in rows:
        risk_map = {1: "低风险", 2: "中风险", 3: "高风险"}
        items.append({
            "drg_code": r["drg_code"],
            "drg_name": r["drg_name"],
            "weight": float(r["weight"]) if r["weight"] else None,
            "disease_type": r.get("cc_mcc_type") or "",
            "total_weight": float(r["weight"]) if r["weight"] else None,
            "case_count": int(r["case_count"]) if r["case_count"] else 0,
            "avg_los": round(float(r["avg_length_of_stay"]), 2) if r["avg_length_of_stay"] else None,
            "avg_cost": round(float(r["avg_cost"]), 2) if r["avg_cost"] else None,
            "risk_level": risk_map.get(int(r["risk_level"]), "未知") if r["risk_level"] else "未知",
        })

    return {
        "period": month_key,
        "status": status,
        "total": total,
        "items": items,
    }


async def export_indicators_report(report_type: str, month_key: Optional[str] = None) -> list[dict]:
    """通用导出：返回扁平化数据列表。"""
    if report_type == "cost_control":
        result = await get_cost_control_report(month_key)
        return [
            {
                "指标类型": ind["type"],
                "指标名称": ind["name"],
                "本期值": ind["current_value"],
                "上期值": ind["previous_value"],
                "环比(%)": ind["mom_change"],
                "标杆值": ind["benchmark"],
            }
            for ind in result["indicators"]
        ]
    elif report_type == "medical_service":
        result = await get_medical_service_report(month_key)
        return [
            {
                "指标类型": ind["type"],
                "指标名称": ind["name"],
                "本期值": ind["current_value"],
                "标杆值": ind["benchmark"],
            }
            for ind in result["indicators"]
        ]
    elif report_type in ("drg_active", "drg_inactive"):
        # 导出需全量：page_size 传大值绕过默认分页（默认 15 仅适合页面展示）
        result = await get_drg_structure_report(
            month_key, status=report_type.replace("drg_", ""), page_size=1_000_000
        )
        return [
            {
                "DRG编码": it["drg_code"],
                "DRG名称": it["drg_name"],
                "权重": it["weight"],
                "病例数": it["case_count"],
                "例均住院日": it["avg_los"],
                "例均费用": it["avg_cost"],
                "风险等级": it["risk_level"],
            }
            for it in result["items"]
        ]
    return []


# ---------- DRG 运行统计 / 病案查询（DRG-03 / DRG-04）----------
# 恢复自 HEAD 版本：新增指标报表功能时被误删，但 api/v1/drg.py 的
# /statistics 与 /query 端点仍在调用，缺失导致 500。
# 两函数仅依赖 medical_record_fact 视图与 t_drg_mr 主表列，
# 宽表拆分（V4）后依然有效：medical_record_fact 已重建为读 v_drg_mr_wide。


async def get_drg_statistics(
    year: Optional[int] = None,
    dept_code: Optional[str] = None,
) -> dict:
    """DRG 运行统计（DRG-03）：基于 drg.medical_record_fact 视图全量聚合。

    year 为出院年份；dept_code 为科室编码；均可选，缺省统计全院全量。
    """
    row = await db.fetchrow(ma_sql.DRG_STATISTICS_SQL, year, dept_code)
    case_count = row["case_count"] or 0
    return {
        "case_count": case_count,
        "avg_los": float(row["avg_los"] or 0),
        "total_cost": float(row["total_cost"] or 0),
        "avg_cost": float(row["avg_cost"] or 0),
        "death_count": row["death_count"] or 0,
        "mortality_rate": _pct(row["death_count"], case_count),
        "surgery_count": row["surgery_count"] or 0,
        "surgery_rate": _pct(row["surgery_count"], case_count),
        "day_surgery_count": row["day_surgery_count"] or 0,
    }


async def query_drg_records(
    patient_id: Optional[str] = None,
    drg_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """DRG 病案查询（DRG-04）：按病案号模糊 / 病组（诊断）编码前缀检索，分页返回。"""
    total_row = await db.fetchrow(ma_sql.RECORDS_COUNT_SQL, patient_id, drg_code)
    rows = await db.fetch(
        ma_sql.RECORDS_LIST_SQL,
        patient_id,
        drg_code,
        page_size,
        (page - 1) * page_size,
    )
    records = [
        {
            "record_id": r["record_id"],
            # P2-1：患者姓名/病案号出口脱敏
            "patient_no": mask_patient_no(r["patient_no"]),
            "patient_name": mask_name(r["patient_name"]),
            "dept_code": r["dept_code"],
            "dept_name": r["dept_name"],
            "discharge_date": r["discharge_date"].isoformat() if r["discharge_date"] else None,
            "los_days": r["los_days"],
            "total_cost": float(r["total_cost"]) if r["total_cost"] is not None else None,
            "dx_code": r["dx_code"],
            "dx_name": r["dx_name"],
            "surgery_name": r["surgery_name"],
            "is_death": bool(r["is_death"]) if r["is_death"] is not None else False,
        }
        for r in rows
    ]
    return {"records": records, "total": total_row["total"]}
