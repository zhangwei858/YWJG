"""病案分析报表服务：基于 v_drg_mr_wide（宽表拆分兼容视图）病案首页 + drg 目录/公式表实时计算。

对齐 Excel 报表样张（excel/ 目录 5 张表）：
- 医师医疗服务能力分析（按科室）
- 医疗安全指标（按科室，46 项 HQMS 安全指标例数/率）
- 医疗质量（按科室）
- 单病种质量（按 t_drg_single_disease 病种）
- 手术分析（按科室）

计算口径：
- 费用/住院日等均值类公式与 t_drg_perf_ind 定义一致（次均=均次、占比=总额比）；
- 手术级别来自病案首页"主要手术操作级别"（1-4），微创判定 join t_drg_surgery_catalog；
- 死亡 = 离院方式 '5'（国家卫健委出院方式代码：5=死亡）；
- 下转 = 离院方式 '3'（医嘱转社区卫生服务机构/乡镇卫生院）；
- I类切口感染 = 主要手术切口愈合等级以"Ⅰ"开头且以"丙"结尾（Ⅰ/丙=切口感染）；
- 医疗安全并发症识别 = 其他诊断编码(1-40)按 ICD-10 前缀匹配（SAFETY_INDICATORS 配置）。

S7 收敛：内联 SQL（含 _DATE_GUARD/_month_where/_num 片段构造器）全部平移至
src/sql/excel_reports.py（常量 + builder），本模块只做编排，最终执行 SQL 逐字节不变。
"""
from __future__ import annotations

from typing import Any, Optional

from ..database import db
from ..sql import excel_reports as xr_sql


async def get_report_months() -> list[dict]:
    """可用月份列表（供前端筛选器）。"""
    sql, args = xr_sql.report_months_query()
    rows = await db.fetch(sql, *args)
    return [{"month": r["month"], "cases": int(r["cases"])} for r in rows]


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

async def get_physician_capability(month_key: Optional[str] = None) -> dict:
    """按出院科室：病例数/手术占比/平均住院日/次均费用/药费/耗材费/药占比/耗材占比/
    手术介入例数/次均手术治疗费/次均手术材料费/DRGs组数。"""
    # P2-8：DRG 归组数据源改用 drg.t_drg_main（DRG分组主表，record_id=t_drg_mr.id）。
    # 此前从 t_drg_anomaly（入组异常表）反查，仅异常病案参与 → drg_groups 系统性偏小；
    # 正常病案（无归组记录）LEFT JOIN 不命中，按"未入组"计数（不进 drg_groups 分母外口径）。
    sql, args = xr_sql.physician_capability_query(month_key)
    rows = await db.fetch(sql, *args)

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

# HQMS 46 项安全指标：ICD-10 前缀（其他诊断编码匹配；None=病案首页无法判定）
SAFETY_INDICATORS: list[dict] = [
    {"code": "S01", "name": "手术患者手术后肺栓塞发生", "icd": ("I26",)},
    {"code": "S02", "name": "手术患者手术后深静脉血栓发生", "icd": ("I80",)},
    {"code": "S03", "name": "手术患者手术后脓毒症发生", "icd": ("A40", "A41")},
    {"code": "S04", "name": "手术患者手术后出血或血肿发生", "icd": ("T810", "R58")},
    {"code": "S05", "name": "手术患者手术伤口裂开发生", "icd": ("T813",)},
    {"code": "S06", "name": "手术患者手术后猝死发生", "icd": ("R96",)},
    {"code": "S07", "name": "手术患者手术后呼吸衰竭发生", "icd": ("J96",)},
    {"code": "S08", "name": "手术患者手术后生理/代谢紊乱发生", "icd": ("E86", "E87")},
    {"code": "S09", "name": "与手术/操作相关感染发生", "icd": ("T814",)},
    {"code": "S10", "name": "手术过程中异物遗留发生", "icd": ("T815",)},
    {"code": "S11", "name": "手术患者麻醉并发症发生", "icd": ("T88",)},
    {"code": "S12", "name": "手术患者肺部感染与肺机能不全发生", "icd": ("J18",)},
    {"code": "S13", "name": "手术意外穿刺伤或撕裂伤发生", "icd": ("T812",)},
    {"code": "S14", "name": "手术后急性肾衰竭发生", "icd": ("N17",)},
    {"code": "S15", "name": "消化系统术后并发症发生", "icd": ("K91",)},
    {"code": "S16", "name": "循环系统术后并发症发生", "icd": ("I97",)},
    {"code": "S17", "name": "神经系统术后并发症发生", "icd": ("G97",)},
    {"code": "S18", "name": "眼和附器术后并发症发生", "icd": ("H59",)},
    {"code": "S19", "name": "耳和乳突术后并发症发生", "icd": ("H95",)},
    {"code": "S20", "name": "肌肉骨骼术后并发症发生", "icd": ("M96",)},
    {"code": "S21", "name": "泌尿生殖术后并发症发生", "icd": ("N99",)},
    {"code": "S22", "name": "口腔术后并发症发生", "icd": None},
    {"code": "S23", "name": "心脏和血管植入物的并发症（不包括脓毒症）发生", "icd": ("T82",)},
    {"code": "S24", "name": "泌尿生殖道植入物的并发症（不包括脓毒症）发生", "icd": ("T83",)},
    {"code": "S25", "name": "骨科植入物的并发症（不包括脓毒症）发生", "icd": ("T84",)},
    {"code": "S26", "name": "其他植入物的并发症（不包括脓毒症）发生", "icd": ("T85",)},
    {"code": "S27", "name": "移植的并发症发生", "icd": ("T86",)},
    {"code": "S28", "name": "再植和截肢的并发症发生", "icd": ("T87",)},
    {"code": "S29", "name": "介入操作与手术后患者其他并发症发生", "icd": ("T818", "T819")},
    {"code": "S30", "name": "新生儿产伤发生", "icd": ("P10", "P11", "P12", "P13", "P14", "P15")},
    {"code": "S31", "name": "阴道分娩产妇分娩或产褥期并发症发生", "icd": ("O70", "O71", "O72")},
    {"code": "S32", "name": "剖宫产分娩产妇分娩或产褥期并发症发生", "icd": ("O86", "O87")},
    {"code": "S33", "name": "2期及以上院内压力性损伤发生", "icd": ("L89",)},
    {"code": "S34", "name": "输注反应发生", "icd": ("T808",)},
    {"code": "S35", "name": "输血反应发生", "icd": ("T800",)},
    {"code": "S36", "name": "医源性气胸发生", "icd": ("J93",)},
    {"code": "S37", "name": "住院患者医院内跌倒/坠床所致髋部骨折发生", "icd": None},
    {"code": "S38", "name": "住院ICU患者呼吸机相关性肺炎发生", "icd": ("J954",)},
    {"code": "S39", "name": "住院ICU患者血管导管相关性感染发生", "icd": ("T802",)},
    {"code": "S40", "name": "住院ICU患者导尿管相关性尿路感染发生", "icd": None},
    {"code": "S41", "name": "全身性抗菌药物的有害效应发生", "icd": ("Y40",)},
    {"code": "S42", "name": "降血糖药物的有害效应发生", "icd": ("Y42",)},
    {"code": "S43", "name": "抗肿瘤药物的有害效应发生", "icd": ("Y43",)},
    {"code": "S44", "name": "抗凝剂的有害效应发生", "icd": ("Y44",)},
    {"code": "S45", "name": "镇痛药和解热药的有害效应发生", "icd": ("Y45", "Y46")},
    {"code": "S46", "name": "心血管系统用药的有害效应发生", "icd": ("Y52",)},
    {"code": "S47", "name": "X线造影剂及其他诊断性制剂的有害效应发生", "icd": ("T882",)},
    {"code": "S48", "name": "血液透析所致并发症发生", "icd": ("T804",)},
]


async def get_medical_safety(month_key: Optional[str] = None) -> dict:
    """按出院科室：46 项安全指标（例数 + 发生率，并发症按其他诊断编码 ICD 前缀匹配）。

    率口径：手术相关指标分母=手术病例数；其余分母=出院病例数。
    """
    # 病案级命中标志：其他诊断编码 1-40 逐列前缀匹配（MySQL 下按列 OR 展开，
    # 与原先行展开+布尔聚合口径一致），MAX 聚合即原布尔聚合语义
    sql, args = xr_sql.medical_safety_query(SAFETY_INDICATORS, month_key)
    detail = await db.fetch(sql, *args)

    items = []
    for r in detail:
        row: dict = {"dept": r["dept"], "total": int(r["total"]),
                     "surgeries": int(r["surgeries"])}
        for ind in SAFETY_INDICATORS:
            # SQL 别名直接生成小写（PG 时代靠未加引号别名折叠小写，MySQL 保留原样）
            cnt = int(r[f"c_{ind['code'].lower()}"] or 0)
            denom = r["surgeries"] if ind["code"] in {
                "S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08",
                "S09", "S10", "S11", "S12", "S13", "S14", "S15", "S16",
                "S17", "S18", "S19", "S20", "S21", "S22", "S29",
            } else r["total"]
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
    # 主统计（不含并发症，避免行展开拖慢）：微创判定用相关 EXISTS，
    # 不做目录 LEFT JOIN——目录一名多码会让病案行膨胀，COUNT/SUM 全部按倍数虚高
    # P2-8：低风险组归组源同医师能力报表，改 drg.t_drg_main（record_id=病案 id），
    # 无归组记录的病案按"未入组"处理（不参与 risk_level 低风险统计）
    sql, args = xr_sql.medical_quality_query(month_key)
    rows = await db.fetch(sql, *args)

    # 并发症计数：其他诊断编码逐列前缀匹配（原行展开扫 40 列，MySQL 下按列 OR 展开，口径一致）
    comp_sql, comp_args = xr_sql.complications_query(month_key)
    comp_rows = await db.fetch(comp_sql, *comp_args)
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
    lr = await db.fetchrow(xr_sql.LOW_RISK_HOSPITAL_SQL)
    return {
        "month_key": month_key,
        "low_risk_death_ratio_hospital": _pct(lr["lr_deaths"], lr["lr_cases"]) if lr else None,
        "items": items,
    }


# ---------------------------------------------------------------- 4. 单病种质量

async def get_single_disease_quality(month_key: Optional[str] = None) -> dict:
    """单病种(术中)质量：按临床路径单病种目录表（t_drg_clinical_path_single_disease）做 ICD 编码前缀精确匹配。

    匹配规则：
    - icd_dx 非空：出院主要诊断编码 LIKE '前缀%'
    - icd_oper 非空：主要手术操作编码 LIKE '前缀%'
    - exclude_dx 非空：出院主要诊断编码 NOT LIKE '排除前缀%'
    - age_from/age_to：年龄（岁）区间约束

    注：HQMS 单病种（t_drg_hqms_single_disease）报表在 quota 服务「HQMS单病种质量」。
    """
    # 规则匹配 CTE（rules/rule_dx/rule_oper/matched）与费用聚合在 SQL 模块内拼装：
    # P1-2 将规则 ICD 前缀一次性拆行、病案侧仅做 LIKE 前缀连接，JSON_TABLE 只解析一次；
    # 排除诊断/年龄区间过滤与三分支口径见 xr_sql.single_disease_quality_query 文档
    sql, args = xr_sql.single_disease_quality_query(month_key)
    rows = await db.fetch(sql, *args)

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
    sql, args = xr_sql.surgery_analysis_query(month_key)
    rows = await db.fetch(sql, *args)

    # 全院 DRG 口径（t_drg_group 148 组统计）
    grp = await db.fetchrow(xr_sql.HOSPITAL_DRG_GROUP_SQL)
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
