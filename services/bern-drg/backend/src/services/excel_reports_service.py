"""病案分析报表服务：基于 v_drg_mr_wide（宽表拆分兼容视图）病案首页 + drg 目录/公式表实时计算。

对齐 Excel 报表样张（excel/ 目录 5 张表）：
- 医师医疗服务能力分析（按科室）
- 医疗安全指标（按科室，48 项 HQMS 安全指标例数/率）
- 医疗质量（按科室）
- 单病种质量（按 t_drg_single_disease 病种）
- 手术分析（按科室）

全部 SQL 收敛于 `sql/excel_reports.py`（原生 $n 参数化，S7 重收敛，服务层只做
行转换与业务编排）；计算口径：
- 费用/住院日等均值类公式与 t_drg_perf_ind 定义一致（次均=均次、占比=总额比）；
- 手术级别来自病案首页"主要手术操作级别"（1-4），微创判定 join t_drg_surgery_catalog；
- 死亡 = 离院方式 '5'（国家卫健委出院方式代码：5=死亡）；
- 下转 = 离院方式 '3'（医嘱转社区卫生服务机构/乡镇卫生院）；
- I类切口感染 = 主要手术切口愈合等级以"Ⅰ"开头且以"丙"结尾（Ⅰ/丙=切口感染）；
- 医疗安全并发症识别 = 其他诊断编码(1-40)按 ICD-10 前缀匹配（SAFETY_INDICATORS 配置）。
"""
from __future__ import annotations

from typing import Any, Optional

from ..sql import excel_reports as sql
from ..sql.excel_reports import SAFETY_INDICATORS, SURG_POP_CODES


def _pick(row: Any, key: str) -> Any:
    v = row[key] if key in row.keys() else None
    return v


def _f(row: Any, key: str) -> Optional[float]:
    v = _pick(row, key)
    return round(float(v), 2) if v is not None else None


def _pct(numerator: Any, denominator: Any) -> Optional[float]:
    """率计算：分母为 0/None 时返回 None（不造 0% 假象）。"""
    if numerator is None or denominator in (None, 0):
        return None
    return round(float(numerator) / float(denominator) * 100, 2)


# ---------------------------------------------------------------- 1. 医师医疗服务能力分析

async def get_report_months() -> list[dict]:
    """可用月份列表（供前端筛选器）。"""
    rows = await sql.fetch_report_months()
    return [{"month": r["month"], "cases": int(r["cases"])} for r in rows]


async def get_physician_capability(month_key: Optional[str] = None) -> dict:
    """按出院科室：病例数/手术占比/平均住院日/次均费用/药费/耗材费/药占比/耗材占比/
    手术介入例数/次均手术治疗费/次均手术材料费/DRGs组数。"""
    rows = await sql.fetch_physician_capability(month_key)

    # 全院行
    total = sum(int(r["total"]) for r in rows)
    surgeries = sum(int(r["surgeries"]) for r in rows)
    items = [{
        "dept": r["dept"],
        "total": int(r["total"]),
        "surgery_ratio": _pct(r["surgeries"], r["total"]),
        "avg_los": _f(r, "avg_los"),
        "avg_cost": _f(r, "avg_cost"),
        "avg_drug": _f(r, "avg_drug"),
        "avg_material": _f(r, "avg_material"),
        "drug_ratio": _f(r, "drug_ratio"),
        "material_ratio": _f(r, "material_ratio"),
        "surgeries": int(r["surgeries"]),
        "avg_surgery_fee": _f(r, "avg_surgery_fee"),
        "avg_surgery_material": _f(r, "avg_surgery_material"),
        "drg_groups": int(r["drg_groups"]) if r["drg_groups"] else 0,
    } for r in rows]

    return {"month_key": month_key, "total_cases": total, "total_surgeries": surgeries,
            "items": items}


# ---------------------------------------------------------------- 2. 医疗安全指标

async def get_medical_safety(month_key: Optional[str] = None) -> dict:
    """按出院科室：48 项安全指标（例数 + 发生率，并发症按其他诊断编码 ICD 前缀匹配）。

    率口径：手术相关指标分母=手术病例数；其余分母=出院病例数。
    取数性能口径（分母/分子两查）见 sql 模块 fetch_safety_detail / fetch_safety_counts。
    """
    detail = await sql.fetch_safety_detail(month_key)
    cnt_rows = await sql.fetch_safety_counts(month_key)
    count_map = {(r["dept"], r["ind_code"]): int(r["cnt"] or 0) for r in cnt_rows}

    items = []
    for r in detail:
        row: dict = {"dept": r["dept"], "total": int(r["total"]),
                     "surgeries": int(r["surgeries"])}
        for ind in SAFETY_INDICATORS:
            cnt = count_map.get((r["dept"], ind["code"]), 0)
            # 分母与分子同源同人群：手术组指标用 surgeries（分子已在 SQL 侧限定手术人群），
            # 其余（植入物/分娩/院内压力性损伤等按全体出院病例）用 total。
            denom = r["surgeries"] if ind["code"] in SURG_POP_CODES else r["total"]
            row[ind["code"] + "_count"] = cnt
            row[ind["code"] + "_rate"] = (round(cnt / denom * 100, 2)
                                          if denom and ind["icd"] else None)
        items.append(row)

    return {
        "month_key": month_key,
        "indicators": [{"code": i["code"], "name": i["name"],
                        "detectable": i["icd"] is not None} for i in SAFETY_INDICATORS],
        "items": items,
    }


# ---------------------------------------------------------------- 3. 医疗质量

async def get_medical_quality(month_key: Optional[str] = None) -> dict:
    """按出院科室：手术/微创/三四级手术占比、并发症率、I类切口感染率、
    低风险组死亡率、平均住院日、下转人次。"""
    rows = await sql.fetch_quality_main(month_key)

    comp_rows = await sql.fetch_quality_complications(month_key)
    comp_map = {r["dept"]: int(r["complications"] or 0) for r in comp_rows}

    items = [{
        "dept": r["dept"],
        "total": int(r["total"]),
        "surgery_ratio": _pct(r["surgeries"], r["total"]),
        "minimal_ratio": _pct(r["minimal"], r["total"]),
        "level3_ratio": _pct(r["level3"], r["total"]),
        "level4_ratio": _pct(r["level4"], r["total"]),
        "complication_ratio": _pct(comp_map.get(r["dept"], 0), r["surgeries"]),
        "inc1_infection_ratio": _pct(r["inc1_infected"], r["inc1_total"]),
        "low_risk_death_ratio": _pct(r["low_risk_deaths"], r["low_risk_total"]),
        "avg_los": _f(r, "avg_los"),
        "transferred_down": int(r["transferred_down"]),
    } for r in rows]

    # 全院低风险组死亡率（t_drg_group.risk_level=1 低风险组的死亡占比，组表口径）
    lr = await sql.fetch_quality_low_risk()
    return {
        "month_key": month_key,
        "low_risk_death_ratio_hospital": _pct(lr["lr_deaths"], lr["lr_cases"]) if lr else None,
        "items": items,
    }


# ---------------------------------------------------------------- 4. 单病种质量

async def get_single_disease_quality(month_key: Optional[str] = None) -> dict:
    """单病种(术中)质量：按临床路径单病种目录表（t_drg_clinical_path_single_disease）做 ICD 编码前缀精确匹配。

    匹配规则（icd_dx/icd_oper 优先级、排除与年龄区间口径）见 sql 模块
    fetch_single_disease_rows。

    注：HQMS 单病种（t_drg_hqms_single_disease）报表在 quota 服务「HQMS单病种质量」。
    """
    rules = await sql.fetch_single_disease_rules()
    if not rules:
        return {"month_key": month_key, "total_cases": 0, "items": []}

    rows = await sql.fetch_single_disease_rows(rules, month_key)

    items = [{
        "disease_code": r["disease_code"],
        "disease": r["disease_name"],
        "system": r["system_name"],
        "total": int(r["total"]),
        "deaths": int(r["deaths"]),
        "antibiotic_used": int(r["antibiotic_used"]),
        "mortality_ratio": _pct(r["deaths"], r["total"]),
        "avg_los": _f(r, "avg_los"),
        "avg_cost": _f(r, "avg_cost"),
        "avg_drug": _f(r, "avg_drug"),
        "avg_material": _f(r, "avg_material"),
        "drug_ratio": _f(r, "drug_ratio"),
        "material_ratio": _f(r, "material_ratio"),
        "antibiotic_ratio": _pct(r["antibiotic_used"], r["total"]),
    } for r in rows]

    return {"month_key": month_key,
            "total_cases": sum(i["total"] for i in items), "items": items}


# ---------------------------------------------------------------- 5. 手术分析

async def get_surgery_analysis(month_key: Optional[str] = None) -> dict:
    """按出院科室：病例数/手术例数/手术占比/平均住院日/次均费用/药费/耗材费/
    药占比/耗材占比/三、四级手术数（CMI、入组/未入组为全院口径，科室维度数据不含 DRG 明细）。"""
    rows = await sql.fetch_surgery_main(month_key)

    # 全院 DRG 口径（t_drg_group 148 组统计）
    grp = await sql.fetch_surgery_group()
    grouped = int(grp["grouped_cases"]) if grp else 0
    total_all = sum(int(r["total"]) for r in rows)
    cmi = (round(float(grp["weight_total"]) / grouped, 4)
           if grp and grouped else None)

    items = [{
        "dept": r["dept"],
        "total": int(r["total"]),
        "surgeries": int(r["surgeries"]),
        "surgery_ratio": _pct(r["surgeries"], r["total"]),
        "avg_los": _f(r, "avg_los"),
        "avg_cost": _f(r, "avg_cost"),
        "avg_drug": _f(r, "avg_drug"),
        "avg_material": _f(r, "avg_material"),
        "drug_ratio": _f(r, "drug_ratio"),
        "material_ratio": _f(r, "material_ratio"),
        "cmi": None,
        "ungrouped": None,
        "grouped": None,
        "level3": int(r["level3"]),
        "level4": int(r["level4"]),
        "level34": int(r["level3"]) + int(r["level4"]),
    } for r in rows]

    return {
        "month_key": month_key,
        "hospital": {
            "cmi": cmi,
            "grouped_cases": grouped,
            "ungrouped_cases": max(total_all - grouped, 0),
            "note": "CMI/入组口径为全院（t_drg_group 148 组），科室级 DRG 明细待分组结果落库后开放",
        },
        "items": items,
    }


# ---------------------------------------------------------------- 导出

async def export_excel_report(report_type: str, month_key: Optional[str] = None) -> dict:
    """导出全量行（复用各报表查询）。"""
    m = {
        "physician_capability": get_physician_capability,
        "medical_safety": get_medical_safety,
        "medical_quality": get_medical_quality,
        "single_disease": get_single_disease_quality,
        "surgery_analysis": get_surgery_analysis,
    }
    if report_type not in m:
        raise ValueError(f"未知报表类型: {report_type}")
    data = await m[report_type](month_key)
    return {"report_type": report_type, "month_key": month_key,
            "total": len(data["items"]), "items": data["items"]}
