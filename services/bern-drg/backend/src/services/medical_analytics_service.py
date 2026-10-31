"""医务监管指标报表与 DRG 运行统计服务（bern-drg 自有模块，读 `drg` 库）。

对外入口见 `api/v1/drg.py`：入组推理、筛选字典、诊断分组、指标报表（费用控制/医疗服务/
DRG 疾病结构）、运行统计与病案查询。
全部 SQL 收敛于 `sql/medical_analytics.py`（原生 $n 参数化，S7 重收敛，服务层只做
行转换与业务编排）；金额/比例统一 round 到 2 位小数；数值脏数据在 `medical_record_fact`
视图中已置 NULL。
"""
from __future__ import annotations

import re
from typing import Any, Optional

from ..core.exceptions import ParamError
from ..sql import medical_analytics as sql
from ..utils.mask import mask_name, mask_patient_no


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
    dept_rows = await sql.fetch_filter_depts(month_start, month_end)
    month_rows = await sql.fetch_filter_months(month_start, month_end)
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

    数据源 `medical_record_fact` 视图（按出院主要诊断聚合），
    支持按月份/科室筛选；排序字段走白名单防注入（见 sql 模块）。
    """
    total = await sql.count_disease_groups(month_key, dept_code, keyword)

    offset = max(0, (page - 1) * page_size)
    rows = await sql.fetch_disease_groups(
        month_key, dept_code, page_size, offset, sort, order, keyword,
    )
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
    base = await sql.fetch_disease_group_base(dx_code)
    if base is None:
        raise ValueError(f"病组不存在: {dx_code}")

    # 月度趋势（该病组按月聚合，与列表页口径一致：排除 dx_name IS NOT NULL AND dx_name <> '-' 行）
    monthly_rows = await sql.fetch_disease_group_monthly(dx_code)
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
    dept_rows = await sql.fetch_disease_group_dept_dist(dx_code)
    dept_distribution = [
        {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "case_count": int(r["case_count"])}
        for r in dept_rows
    ]

    # 费用构成（medical_record 宽表，例均 = 分项金额 ÷ 该病组例数；BERNDRG-006 口径见 sql 模块）
    cost_row = await sql.fetch_disease_group_cost(dx_code)
    cost_breakdown = [
        {
            "name": name,
            "value": _to_float(cost_row[f"c{i}"]),
        }
        for i, (name, _) in enumerate(sql.COST_BREAKDOWN_COLS)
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
    """DRG 入组推理：按诊断名称关键词在 CN-DRG 分组目录中模糊匹配候选组。

    匹配策略：① 诊断名子串命中 drg/adrg/mdc 名称；② 语义映射（诊断关键词 → MDC）兜底。
    属于"入组推理/建议"而非精确分组器，前端需加提示。

    BERNDRG-005：改前两段都读 `t_drg_cn_catalog`——那是 V1 基线里的旧目录表，
    `tools/seed_drg_catalogs.py` 早已不再灌它（现只剩 0 行的空表），所以无论语义映射
    写得对不对，推理结果恒空。改读 seed 落地的现行表 `drg.t_drg_cn_drg`（唯一键 drg_code，
    其 mdc_code 就是 'MDCA'…'MDCP' 全称，与 DIAGNOSIS_MDC_MAP 同格式）；该表没有
    is_active/specialty 列，软删用 is_deleted，专业列取 adrg_type（外科组/内科组/非手术室操作组）。
    """
    if not diagnosis_code and not diagnosis_name:
        return {
            "matched": [],
            "message": "请输入诊断编码或名称进行推理",
        }

    # 取诊断名称（优先入参名称，否则按编码查病案主要诊断）
    name = (diagnosis_name or "").strip()
    if not name and diagnosis_code:
        row = await sql.fetch_dx_name_by_code(diagnosis_code)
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
        rows = await sql.fetch_catalog_by_term(term, limit - len(matches))
        _collect(rows, f"目录名称含诊断关键词「{term}」")

    # ② 语义映射兜底：诊断关键词 → MDC
    if len(matches) < limit:
        mdc_hits = [mdc for keywords, mdc in DIAGNOSIS_MDC_MAP if any(kw in name for kw in keywords)]
        if mdc_hits:
            rows = await sql.fetch_catalog_by_mdc(mdc_hits[0], limit - len(matches))
            _collect(rows, f"语义映射：诊断归入 {rows[0]['mdc_name'] if rows else mdc_hits[0]}")

    return {"matched": matches[:limit], "message": "" if matches else "未匹配到候选 DRG 组，请调整诊断名称"}


async def get_drg_structure_report(
    month_key: Optional[str] = None,
    status: str = "active",
    page: int = 1,
    page_size: int = 15,
) -> dict:
    """DRG疾病结构报表：已开展/未开展。"""
    offset = (page - 1) * page_size

    # BERNDRG-003/004/019 期间谓词与口径说明见 sql 模块
    if status == "active":
        rows, total = await sql.fetch_drg_structure_active(month_key, page_size, offset)
    else:
        # 本院无病例的DRG（按同一期间口径：该期无在组记录即视为未开展）
        rows, total = await sql.fetch_drg_structure_inactive(month_key, page_size, offset)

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
    if report_type in ("drg_active", "drg_inactive"):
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
    # BERNDRG-012：改前未知 report_type 静默 `return []`，live `?report_type=BD%20nonsense`
    # 返回 200 + 空 items，调用方无法区分"这期真没数据"和"类型写错了"。
    # 与同服务 excel_reports_service.export_excel_report 的白名单行为对齐（那条走 422）。
    raise ParamError(f"未知报表类型: {report_type}")


# ---------- DRG 运行统计 / 病案查询（DRG-03 / DRG-04）----------
# 恢复自 HEAD 版本：新增指标报表功能时被误删，但 api/v1/drg.py 的
# /statistics 与 /query 端点仍在调用，缺失导致 500。
# 两函数仅依赖 medical_record_fact 视图与 t_drg_mr 主表列，
# 宽表拆分（V4）后依然有效：medical_record_fact 已重建为读 v_drg_mr_wide。


async def get_drg_statistics(
    year: Optional[int] = None,
    dept_code: Optional[str] = None,
) -> dict:
    """DRG 运行统计（DRG-03）：基于 `medical_record_fact` 视图全量聚合。

    year 为出院年份；dept_code 为科室编码；均可选，缺省统计全院全量。
    """
    row = await sql.fetch_drg_statistics(year, dept_code)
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
        # BERNDRG-014：视图把非数字的费用/住院日置 NULL，改前这些行既不进分子也不进
        # 分母，读者只能看到"全院平均"被抬高。现在按整例计入分母，并把缺了几例如实带出。
        # 视图侧的 CAST 口径与入库校验仍归迁移层，见 fix-log 的 014 遗留说明。
        "los_missing": int(row["los_missing"] or 0),
        "cost_missing": int(row["cost_missing"] or 0),
    }


async def query_drg_records(
    patient_id: Optional[str] = None,
    drg_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """DRG 病案查询（DRG-04）：按病案号模糊 / 病组（诊断）编码前缀检索，分页返回。"""
    total_row = await sql.count_drg_records(patient_id, drg_code)
    rows = await sql.fetch_drg_records(
        patient_id, drg_code, page_size, (page - 1) * page_size,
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
