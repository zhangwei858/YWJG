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
"""
from __future__ import annotations

from typing import Any, Optional

from ..database import db

# ---------------------------------------------------------------- 公共 SQL 片段

_DATE_GUARD = "mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'"


def _month_where(month_key: Optional[str]) -> tuple[str, list[Any]]:
    """月份过滤条件：month_key 形如 2023-06；None 表示全部期间。"""
    if month_key:
        return (" AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`, '%Y/%m/%d'), '%Y-%m') = $1",
                [month_key])
    return "", []


def _num(col: str) -> str:
    """费用/天数列转数值守卫（仅纯数字通过，脏数据置 NULL）。"""
    return (f"CASE WHEN mr.`{col}` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' "
            f"THEN CAST(mr.`{col}` AS DECIMAL(20,6)) ELSE NULL END")


def _num_sum(*cols: str) -> str:
    """多分项金额相加：每个分项单独 COALESCE(→0) 再相加。

    BERNDRG-006：改前写 `SUM(_num(a) + _num(b) + _num(c))`，只要有一个分项没录（NULL），
    `NULL + 数` 就整项变 NULL，这一例连其他已录的分项一起被丢——药费/耗材费的分子被
    系统性低估，而分母用的还是另一个集合，比率跟着失真。
    """
    return "(" + " + ".join(f"COALESCE({_num(c)}, 0)" for c in cols) + ")"


def _case_avg(expr: str, digits: int = 2) -> str:
    """例均/次均 = SUM(数值项，缺项按 0) ÷ 病例数。

    BERNDRG-006：MySQL 的 `AVG()` 会跳过 NULL 行，分母塌成"该列恰好有值的病例数"，
    录入越不全的科室均值越被抬高；费用/住院日的"次均"本义是总额÷出院人数，
    所以分子按 0 补齐、分母固定用病例数。
    """
    return f"ROUND(SUM(COALESCE({expr}, 0)) / NULLIF(COUNT(*), 0), {digits})"


async def get_report_months() -> list[dict]:
    """可用月份列表（供前端筛选器）。"""
    rows = await db.fetch(f"""
        SELECT DATE_FORMAT(STR_TO_DATE(mr.`出院时间`, '%Y/%m/%d'), '%Y-%m') AS month,
               COUNT(*) AS cases
        FROM v_drg_mr_wide mr
        WHERE {_DATE_GUARD}
        GROUP BY 1 ORDER BY 1 DESC
    """)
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
    where, args = _month_where(month_key)
    rows = await db.fetch(f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
               {_case_avg(_num('实际住院（天）'))} AS avg_los,
               {_case_avg(_num('住院总费用'))} AS avg_cost,
               {_case_avg(_num_sum('13.西药费', '14.中成药费', '15.中草药费'))} AS avg_drug,
               {_case_avg(_num_sum('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费'))} AS avg_material,
               ROUND(SUM({_num_sum('13.西药费', '14.中成药费', '15.中草药费')})
                     / NULLIF(SUM({_num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({_num_sum('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费', '21.检查用一次性医用材料费')})
                     / NULLIF(SUM({_num('住院总费用')}), 0) * 100, 2) AS material_ratio,
               {_case_avg(_num('10.手术治疗费'))} AS avg_surgery_fee,
               {_case_avg(_num('23.手术用一次性医用材料费'))} AS avg_surgery_material,
               COUNT(DISTINCT g.drg_code) AS drg_groups
        FROM v_drg_mr_wide mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        LEFT JOIN (
            SELECT record_id, MIN(drg_code) AS drg_code FROM t_drg_anomaly
            WHERE is_deleted = 0 GROUP BY record_id
        ) g ON g.record_id = mr.id
        WHERE {_DATE_GUARD}{where}
        GROUP BY 1 ORDER BY total DESC
    """, *args)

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

# 病案是否落在"手术/操作人群"：与安全指标的分母 `surgeries` 用同一个判据。
_IS_SURGERY = "COALESCE(mr.`主要手术操作级别`, '-') <> '-'"

# BERNDRG-007：分母是"手术患者数"的安全指标码表。分子必须同样只在手术人群里计数，
# 否则内科病人带着 I26/J18 之类的其他诊断也会进分子，出现"并发症率 > 100%"。
SURG_POP_CODES = frozenset({f"S{i:02d}" for i in range(1, 23)} | {"S29"})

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
    where, args = _month_where(month_key)

    # 病案级命中标志：其他诊断编码 1-40 逐列前缀匹配（MySQL 下按列 OR 展开，
    # 与原先行展开+布尔聚合口径一致），MAX 聚合即原布尔聚合语义
    dx_exprs = [
        f"NULLIF(mr.`出院其他诊断编码{i}`, '')" for i in range(1, 41)
    ]
    flag_parts = []
    for ind in SAFETY_INDICATORS:
        if ind["icd"]:
            likes = " OR ".join(f"{e} LIKE '{p}%'" for e in dx_exprs for p in ind["icd"])
            # BERNDRG-007 + 新登记 BERNDRG-028：改前是 `COALESCE(MAX(<命中条件>), 0)`——
            # MAX 按科室聚合出来的只有"这科本月有没有发生"（0/1），不是发生例数，
            # 比率被系统性低估；而且命中条件不限手术人群，与分母 surgeries 不是同一群人。
            # 改成 COUNT(DISTINCT CASE WHEN … THEN mr.id END)：例数 + 手术人群双约束。
            cond = f"({likes})"
            if ind["code"] in SURG_POP_CODES:
                cond = f"{_IS_SURGERY} AND {cond}"
            flag_parts.append(
                f"COUNT(DISTINCT CASE WHEN {cond} THEN mr.id END) AS c_{ind['code'].lower()}"
            )
        else:
            flag_parts.append(f"0 AS c_{ind['code'].lower()}")

    detail = await db.fetch(f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(DISTINCT mr.id) AS total,
               COUNT(DISTINCT CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-'
                                   THEN mr.id END) AS surgeries,
               {', '.join(flag_parts)}
        FROM v_drg_mr_wide mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        WHERE {_DATE_GUARD}{where}
        GROUP BY 1 ORDER BY total DESC
    """, *args)

    items = []
    for r in detail:
        row: dict = {"dept": r["dept"], "total": int(r["total"]),
                     "surgeries": int(r["surgeries"])}
        for ind in SAFETY_INDICATORS:
            # SQL 别名直接生成小写（PG 时代靠未加引号别名折叠小写，MySQL 保留原样）
            cnt = int(r[f"c_{ind['code'].lower()}"] or 0)
            # 分母与分子现在同源同人群：手术组指标用 surgeries（分子已在 SQL 侧限定手术人群），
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
    where, args = _month_where(month_key)

    # 主统计（不含并发症，避免行展开拖慢）：微创判定用相关 EXISTS，
    # 不做目录 LEFT JOIN——目录一名多码会让病案行膨胀，COUNT/SUM 全部按倍数虚高
    rows = await db.fetch(f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
               COALESCE(SUM(CASE WHEN EXISTS (
                    SELECT 1 FROM t_drg_surgery_catalog mv
                    WHERE mv.is_minimally_invasive = 1 AND mv.is_deleted = 0
                      AND (mv.procedure_name = mr.`主要手术操作名称`
                           OR mv.procedure_code = mr.`主要手术操作编码`)
               ) THEN 1 ELSE 0 END), 0) AS minimal,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作级别` = '3' THEN 1 ELSE 0 END), 0) AS level3,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作级别` = '4' THEN 1 ELSE 0 END), 0) AS level4,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作切口愈合等级` LIKE 'Ⅰ%丙' THEN 1 ELSE 0 END), 0) AS inc1_infected,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作切口愈合等级` LIKE 'Ⅰ%' THEN 1 ELSE 0 END), 0) AS inc1_total,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '5' THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '5' AND w.risk_level = 1 THEN 1 ELSE 0 END), 0) AS low_risk_deaths,
               COALESCE(SUM(CASE WHEN w.risk_level = 1 THEN 1 ELSE 0 END), 0) AS low_risk_total,
               {_case_avg(_num('实际住院（天）'))} AS avg_los,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '3' THEN 1 ELSE 0 END), 0) AS transferred_down
        FROM v_drg_mr_wide mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        LEFT JOIN (
            SELECT record_id, MIN(drg_code) AS drg_code FROM t_drg_anomaly
            WHERE is_deleted = 0 GROUP BY record_id
        ) g ON g.record_id = mr.id
        LEFT JOIN (
            SELECT drg_code, MIN(risk_level) AS risk_level FROM t_drg_group
            WHERE is_deleted = 0 GROUP BY drg_code
        ) w ON w.drg_code = g.drg_code
        WHERE {_DATE_GUARD}{where}
        GROUP BY 1 ORDER BY total DESC
    """, *args)

    # 并发症计数：其他诊断编码逐列前缀匹配（原行展开扫 40 列，MySQL 下按列 OR 展开，口径一致）
    # BERNDRG-007：分母取 surgeries（手术患者数），所以分子也必须只数手术患者的并发症；
    # 改前不限人群，内科病例的 T8x/K91 其他诊断也进分子 → 比率可以 >100%。
    dx_exprs = [f"NULLIF(mr.`出院其他诊断编码{i}`, '')" for i in range(1, 41)]
    comp_likes = " OR ".join(
        f"{e} LIKE '{p}%'" for e in dx_exprs for p in
        ("T80", "T81", "T82", "T83", "T84", "T85", "T86", "T87", "T88",
         "K91", "I97", "G97", "N99", "M96"))
    comp_rows = await db.fetch(f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(DISTINCT CASE WHEN {_IS_SURGERY} AND ({comp_likes}) THEN mr.id END) AS complications
        FROM v_drg_mr_wide mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        WHERE {_DATE_GUARD}{where}
        GROUP BY 1
    """, *args)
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
    lr = await db.fetchrow(f"""
        SELECT COALESCE(SUM(g.mortality_count), 0) AS lr_deaths,
               COALESCE(SUM(g.case_count), 0) AS lr_cases
        FROM t_drg_group g
        WHERE g.risk_level = 1 AND g.is_deleted = 0
    """)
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
    where, args = _month_where(month_key)

    # 规则子查询：临床路径单病种目录（术中）
    rules_cte = """
        SELECT disease_code, disease_name, '临床路径' AS system_name,
               icd_dx, icd_oper, exclude_dx, age_from, age_to
        FROM drg.t_drg_clinical_path_single_disease WHERE is_deleted = 0
          AND (icd_dx IS NOT NULL OR icd_oper IS NOT NULL)
    """

    rows = await db.fetch(f"""
        WITH rules AS ({rules_cte}),
        matched AS (
            SELECT mr.id AS mr_id, r.disease_code, r.disease_name, r.system_name
            FROM v_drg_mr_wide mr
            JOIN rules r ON TRUE
            WHERE {_DATE_GUARD}{where}
              AND (
                  (r.icd_dx IS NOT NULL
                   AND EXISTS (
                       SELECT 1 FROM JSON_TABLE(
                           CONCAT('["', REPLACE(r.icd_dx, ',', '","'), '"]'),
                           '$[*]' COLUMNS(p VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')) jt
                       WHERE mr.`出院主要诊断编码` LIKE jt.p || '%'
                   ))
                  OR (r.icd_oper IS NOT NULL AND r.icd_dx IS NULL
                      AND EXISTS (
                          SELECT 1 FROM JSON_TABLE(
                              CONCAT('["', REPLACE(r.icd_oper, ',', '","'), '"]'),
                              '$[*]' COLUMNS(p VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')) jt
                          WHERE mr.`主要手术操作编码` LIKE jt.p || '%'
                      ))
                  OR (r.icd_dx IS NOT NULL AND r.icd_oper IS NOT NULL
                      AND EXISTS (
                          SELECT 1 FROM JSON_TABLE(
                              CONCAT('["', REPLACE(r.icd_dx, ',', '","'), '"]'),
                              '$[*]' COLUMNS(p VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')) jt
                          WHERE mr.`出院主要诊断编码` LIKE jt.p || '%'
                      )
                      AND EXISTS (
                          SELECT 1 FROM JSON_TABLE(
                              CONCAT('["', REPLACE(r.icd_oper, ',', '","'), '"]'),
                              '$[*]' COLUMNS(p VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')) jt
                          WHERE mr.`主要手术操作编码` LIKE jt.p || '%'
                      ))
              )
              AND (r.exclude_dx IS NULL
                   OR NOT EXISTS (
                       SELECT 1 FROM JSON_TABLE(
                           CONCAT('["', REPLACE(r.exclude_dx, ',', '","'), '"]'),
                           '$[*]' COLUMNS(p VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')) jt
                       WHERE mr.`出院主要诊断编码` LIKE jt.p || '%'
                   ))
              AND (r.age_from IS NULL
                   OR (mr.`年龄（岁）` REGEXP '^[0-9]+$'
                       AND CAST(mr.`年龄（岁）` AS SIGNED) >= r.age_from))
              AND (r.age_to IS NULL
                   OR (mr.`年龄（岁）` REGEXP '^[0-9]+$'
                       AND CAST(mr.`年龄（岁）` AS SIGNED) <= r.age_to))
        )
        SELECT r.disease_code, r.disease_name, r.system_name,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '5' THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN {_num('其中：抗菌药物费')} > 0 THEN 1 ELSE 0 END), 0) AS antibiotic_used,
               {_case_avg(_num('实际住院（天）'))} AS avg_los,
               {_case_avg(_num('住院总费用'))} AS avg_cost,
               {_case_avg(_num_sum('13.西药费', '14.中成药费', '15.中草药费'))} AS avg_drug,
               {_case_avg(_num_sum('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费'))} AS avg_material,
               ROUND(SUM({_num_sum('13.西药费', '14.中成药费', '15.中草药费')})
                     / NULLIF(SUM({_num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({_num_sum('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费')})
                     / NULLIF(SUM({_num('住院总费用')}), 0) * 100, 2) AS material_ratio
        FROM matched m
        JOIN v_drg_mr_wide mr ON mr.id = m.mr_id
        JOIN rules r ON r.disease_code = m.disease_code
        GROUP BY r.disease_code, r.disease_name, r.system_name
        HAVING COUNT(*) > 0
        ORDER BY total DESC
    """, *args)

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
    where, args = _month_where(month_key)
    rows = await db.fetch(f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
               {_case_avg(_num('实际住院（天）'))} AS avg_los,
               {_case_avg(_num('住院总费用'))} AS avg_cost,
               {_case_avg(_num_sum('13.西药费', '14.中成药费', '15.中草药费'))} AS avg_drug,
               {_case_avg(_num_sum('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费'))} AS avg_material,
               ROUND(SUM({_num_sum('13.西药费', '14.中成药费', '15.中草药费')})
                     / NULLIF(SUM({_num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({_num_sum('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费')})
                     / NULLIF(SUM({_num('住院总费用')}), 0) * 100, 2) AS material_ratio,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作级别` = '3' THEN 1 ELSE 0 END), 0) AS level3,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作级别` = '4' THEN 1 ELSE 0 END), 0) AS level4
        FROM v_drg_mr_wide mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        WHERE {_DATE_GUARD}{where}
        GROUP BY 1 ORDER BY total DESC
    """, *args)

    # 全院 DRG 口径（t_drg_group 148 组统计）
    grp = await db.fetchrow("""
        SELECT COALESCE(SUM(case_count), 0) AS grouped_cases,
               COALESCE(SUM(weight_total), 0) AS weight_total
        FROM t_drg_group WHERE is_deleted = 0
    """)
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
