"""医务监管指标报表与 DRG 运行统计服务（bern-drg 自有模块，读 `drg` 库）。

对外入口见 `api/v1/drg.py`：入组推理、筛选字典、诊断分组、指标报表（费用控制/医疗服务/
DRG 疾病结构）、运行统计与病案查询。
全部 SQL 原生参数化；金额/比例统一 round 到 2 位小数；数值脏数据在 `medical_record_fact`
视图中已置 NULL。
"""
from __future__ import annotations

import re
from typing import Any, Optional

from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, like_contains, like_prefix

from ..core.exceptions import ParamError
from ..database import db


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
    where = ""
    args: list[str] = []
    if month_start:
        where += f" AND month_key >= ${len(args) + 1}"
        args.append(month_start)
    if month_end:
        where += f" AND month_key <= ${len(args) + 1}"
        args.append(month_end)

    dept_rows = await db.fetch(
        f"""
        SELECT d.dept_code, d.dept_name, COUNT(*) AS discharges
        FROM medical_record_fact f
        JOIN t_drg_dept_dict d ON d.dept_code = f.dept_code AND d.is_deleted = 0
        WHERE 1 = 1 {where}
        GROUP BY d.dept_code, d.dept_name
        ORDER BY discharges DESC
        """,
        *args,
    )
    month_rows = await db.fetch(
        f"""
        SELECT DISTINCT month_key FROM medical_record_fact
        WHERE 1 = 1 {where}
        ORDER BY month_key
        """,
        *args,
    )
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

# 病组列表排序字段白名单（防注入）
DISEASE_GROUP_SORTS = {"case_count", "avg_los", "avg_cost", "death_count"}
# 科室对比排序字段白名单
COST_BREAKDOWN_COLS = [
    ("一般医疗服务费", "1.一般医疗服务费"),
    ("一般治疗操作费", "2.一般治疗操作费"),
    ("护理费", "3.护理费"),
    ("病理诊断费", "5.病理诊断费"),
    ("实验室诊断费", "6.实验室诊断费"),
    ("影像学诊断费", "7.影像学诊断费"),
    ("手术治疗费", "10.手术治疗费"),
    ("西药费", "13.西药费"),
    ("中成药费", "14.中成药费"),
    ("中草药费", "15.中草药费"),
    ("康复费", "11.康复费"),
    ("其他费", "24.其他费："),
]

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
    支持按月份/科室筛选；排序字段走白名单防注入。
    """
    where = ""
    args: list[str] = []
    if month_key:
        where += f" AND f.month_key = ${len(args) + 1}"
        args.append(month_key)
    if dept_code:
        where += f" AND f.dept_code = ${len(args) + 1}"
        args.append(dept_code)
    if keyword:
        # BERNDRG-029：LIKE 的 `%`/`_` 未转义（CM-023 同族），关键字里放一个 `%` 就把
        # "按名过滤"放大成无条件全量返回。改走共享 like_contains + ESCAPE 子句。
        where += f" AND f.dx_name LIKE ${len(args) + 1}{LIKE_ESCAPE_SQL}"
        args.append(like_contains(keyword))

    # 排序字段白名单校验；order == 'asc' -> ASC，否则 DESC
    sort_col = sort if sort in DISEASE_GROUP_SORTS else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"

    # 总数（子查询去重统计）
    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM (
            SELECT 1 FROM medical_record_fact f
            WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
            {where}
            GROUP BY f.dx_code, f.dx_name
        ) t
        """,
        *args,
    )
    total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        f"""
        SELECT
            f.dx_code,
            f.dx_name,
            COUNT(*) AS case_count,
            ROUND(SUM(COALESCE(f.los_days, 0)) / NULLIF(COUNT(*), 0), 1) AS avg_los,
            ROUND(SUM(COALESCE(f.total_cost, 0)) / NULLIF(COUNT(*), 0), 0) AS avg_cost,
            COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN f.has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
            COUNT(DISTINCT f.dept_code) AS dept_count
        FROM medical_record_fact f
        WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
        {where}
        GROUP BY f.dx_code, f.dx_name
        ORDER BY {sort_col} {order_dir}, f.dx_name
        LIMIT ${len(args) + 1} OFFSET ${len(args) + 2}
        """,
        *args,
        page_size,
        offset,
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
    base = await db.fetchrow(
        """
        SELECT dx_code, dx_name, case_count, avg_los, avg_cost,
               death_count, surgery_count, dept_count
        FROM (
    SELECT dx_code, dx_name,
           COUNT(*) AS case_count,
           ROUND(SUM(COALESCE(los_days, 0)) / NULLIF(COUNT(*), 0), 1) AS avg_los,
           ROUND(SUM(COALESCE(total_cost, 0)) / NULLIF(COUNT(*), 0), 0) AS avg_cost,
           COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
           COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
           COUNT(DISTINCT dept_code) AS dept_count
    FROM (
    SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS month_key,
           CASE WHEN mr.`实际住院（天）` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`实际住院（天）` ELSE NULL END AS los_days,
           CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END AS total_cost,
           CASE WHEN mr.`住院总费用其中自付金额` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用其中自付金额` ELSE NULL END AS self_pay,
           mr.`离院方式` AS discharge_way,
           (mr.`离院方式` = '5') AS is_death,
           (mr.`离院方式` = '4') AS is_noncompliant,
           NULLIF(mr.`出院主要诊断编码`, '') AS dx_code,
           NULLIF(mr.`出院主要诊断名称`, '') AS dx_name,
           NULLIF(mr.`主要手术操作名称`, '') AS surgery_name,
           NULLIF(mr.`主要手术操作编码`, '') AS surgery_code,
           NULLIF(mr.`主要手术操作级别`, '-') AS surgery_level,
           (COALESCE(mr.`主要手术操作级别`, '-') <> '-') AS has_surgery,
           NULLIF(mr.`医疗付费方式`, '') AS pay_way,
           NULLIF(mr.`入院途径`, '') AS admission_way,
           NULLIF(mr.`年龄（岁）`, '') AS age,
           NULLIF(mr.`性别`, '') AS gender,
           NULLIF(mr.`病案质量`, '') AS record_quality,
           NULLIF(mr.`是否为日间手术`, '') AS day_surgery
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
    WHERE dx_code IS NOT NULL
    GROUP BY dx_code, dx_name
) disease_stats
        WHERE dx_code = $1
        """,
        dx_code,
    )
    if base is None:
        raise ValueError(f"病组不存在: {dx_code}")

    # 月度趋势（该病组按月聚合，与列表页口径一致：排除 dx_name IS NOT NULL AND dx_name <> '-' 行）
    monthly_rows = await db.fetch(
        """
        SELECT month_key,
               COUNT(*) AS case_count,
               ROUND(SUM(COALESCE(los_days, 0)) / NULLIF(COUNT(*), 0), 1) AS avg_los,
               ROUND(SUM(COALESCE(total_cost, 0)) / NULLIF(COUNT(*), 0), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM medical_record_fact
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY month_key
        ORDER BY month_key
        """,
        dx_code,
    )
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
    dept_rows = await db.fetch(
        """
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM medical_record_fact
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY dept_code, dept_name
        ORDER BY case_count DESC
        """,
        dx_code,
    )
    dept_distribution = [
        {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "case_count": int(r["case_count"])}
        for r in dept_rows
    ]

    # 费用构成（medical_record 宽表，例均 = 分项金额 ÷ 该病组例数）
    # BERNDRG-006：改前 AVG(清洗后的列) 会把脏数据行从分母里一起丢掉，只录了部分分项的
    # 病例同样被剔除；这里与 `medical_record_fact` 视图同用 _mr_num 清洗，缺项按 0 进分子。
    select_parts = [
        f"{_avg_over_cases(_mr_num(col, alias=''), 2)} AS `c{i}`"
        for i, (_, col) in enumerate(COST_BREAKDOWN_COLS)
    ]
    cost_row = await db.fetchrow(
        f"""
        SELECT {", ".join(select_parts)}
        FROM v_drg_mr_wide
        WHERE `出院主要诊断编码` = $1
        """,
        dx_code,
    )
    cost_breakdown = [
        {
            "name": name,
            "value": _to_float(cost_row[f"c{i}"]),
        }
        for i, (name, _) in enumerate(COST_BREAKDOWN_COLS)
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
        row = await db.fetchrow(
            """
            SELECT dx_name FROM (
    SELECT dx_code, dx_name,
           COUNT(*) AS case_count,
           ROUND(SUM(COALESCE(los_days, 0)) / NULLIF(COUNT(*), 0), 1) AS avg_los,
           ROUND(SUM(COALESCE(total_cost, 0)) / NULLIF(COUNT(*), 0), 0) AS avg_cost,
           COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
           COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
           COUNT(DISTINCT dept_code) AS dept_count
    FROM (
    SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS month_key,
           CASE WHEN mr.`实际住院（天）` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`实际住院（天）` ELSE NULL END AS los_days,
           CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END AS total_cost,
           CASE WHEN mr.`住院总费用其中自付金额` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用其中自付金额` ELSE NULL END AS self_pay,
           mr.`离院方式` AS discharge_way,
           (mr.`离院方式` = '5') AS is_death,
           (mr.`离院方式` = '4') AS is_noncompliant,
           NULLIF(mr.`出院主要诊断编码`, '') AS dx_code,
           NULLIF(mr.`出院主要诊断名称`, '') AS dx_name,
           NULLIF(mr.`主要手术操作名称`, '') AS surgery_name,
           NULLIF(mr.`主要手术操作编码`, '') AS surgery_code,
           NULLIF(mr.`主要手术操作级别`, '-') AS surgery_level,
           (COALESCE(mr.`主要手术操作级别`, '-') <> '-') AS has_surgery,
           NULLIF(mr.`医疗付费方式`, '') AS pay_way,
           NULLIF(mr.`入院途径`, '') AS admission_way,
           NULLIF(mr.`年龄（岁）`, '') AS age,
           NULLIF(mr.`性别`, '') AS gender,
           NULLIF(mr.`病案质量`, '') AS record_quality,
           NULLIF(mr.`是否为日间手术`, '') AS day_surgery
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
    WHERE dx_code IS NOT NULL
    GROUP BY dx_code, dx_name
) disease_stats
            WHERE dx_code = $1 LIMIT 1
            """,
            diagnosis_code,
        )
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
            f"""
            SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name,
                   adrg_type AS specialty
            FROM drg.t_drg_cn_drg
            WHERE is_deleted = 0
              AND (drg_name LIKE $1{LIKE_ESCAPE_SQL}
                   OR adrg_name LIKE $1{LIKE_ESCAPE_SQL}
                   OR mdc_name LIKE $1{LIKE_ESCAPE_SQL})
            ORDER BY drg_code
            LIMIT $2
            """,
            like_contains(term),
            limit - len(matches),
        )
        _collect(rows, f"目录名称含诊断关键词「{term}」")

    # ② 语义映射兜底：诊断关键词 → MDC
    if len(matches) < limit:
        mdc_hits = [mdc for keywords, mdc in DIAGNOSIS_MDC_MAP if any(kw in name for kw in keywords)]
        if mdc_hits:
            rows = await db.fetch(
                """
                SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name,
                       adrg_type AS specialty
                FROM drg.t_drg_cn_drg
                WHERE is_deleted = 0 AND mdc_code = $1
                ORDER BY drg_code
                LIMIT $2
                """,
                mdc_hits[0],
                limit - len(matches),
            )
            _collect(rows, f"语义映射：诊断归入 {rows[0]['mdc_name'] if rows else mdc_hits[0]}")

    return {"matched": matches[:limit], "message": "" if matches else "未匹配到候选 DRG 组，请调整诊断名称"}


# =====================================================
# task-011: 国考指标监测
# =====================================================

# 国考指标维度映射（按指标编码范围）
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


def _mr_num(col: str, alias: str = "mr") -> str:
    """病案 TEXT 金额/天列的数值清洗片段（`alias` 为表别名，空串表示不加前缀）。

    `t_drg_mr` 的费用与住院日是 TEXT（V1__mysql_baseline.sql:185），只有匹配
    `^[0-9]+(\\.[0-9]+)?$` 的原值才参与统计，其余按 NULL——与 `medical_record_fact`
    视图的口径同源（BERNDRG-014）。
    """
    prefix = f"{alias}." if alias else ""
    return (
        f"CASE WHEN {prefix}`{col}` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' "
        f"THEN {prefix}`{col}` ELSE NULL END"
    )


def _avg_over_cases(num_expr: str, digits: int = 2) -> str:
    """次均/例均 = SUM(数值项，缺失按 0) / 病例数。

    BERNDRG-006：改前用 `AVG(CASE WHEN … THEN col ELSE NULL END)`，MySQL 的 AVG
    会跳过 NULL 行，分母变成"该列恰好有值的病例数" → 费用录全的病例越好，均值越
    偏离"次均"本义（次均费用＝总费用/总出院人数）。缺项按 0 计入分子、病例数固定
    作分母，同时把缺失例数单独披露（见 `*_missing`），不再静默抬高高。

    多分项列（如耗材费 22+23）必须先 `COALESCE(...,0)` 相加再求和，
    不能写 `AVG(a + b)`——`NULL + 数 = NULL` 会把只录了一个分项的病例整例剔除。

    报表侧同口径的直写 SQL 见 `get_disease_groups` / `get_disease_group_detail` /
    `get_drg_inference` / `get_drg_statistics`（那几段的列已是视图清洗后的数值列）。
    """
    return f"ROUND(SUM(COALESCE({num_expr}, 0)) / NULLIF(COUNT(*), 0), {digits})"


def _missing_count(num_expr: str) -> str:
    """该统计项在本期有多少例取不到数值（原值为空/非数字/未录入）。"""
    return f"SUM(CASE WHEN ({num_expr}) IS NULL THEN 1 ELSE 0 END)"


async def _calc_period_stats(month_key: Optional[str]) -> dict:
    """计算指定月份的基础统计数据（查 v_drg_mr_wide 宽表兼容视图含费用字段）。"""
    where = ""
    args: list = []
    if month_key:
        where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        args.append(month_key)

    # 基础统计 + 费用指标（从 v_drg_mr_wide 兼容视图查询）
    cost = _mr_num("住院总费用")
    drug = _mr_num("13.西药费")
    mat_treat = _mr_num("22.治疗用一次性医用材料费")
    mat_surg = _mr_num("23.手术用一次性医用材料费")
    surg_fee = _mr_num("10.手术治疗费")
    material = f"COALESCE({mat_treat}, 0) + COALESCE({mat_surg}, 0)"
    base = await db.fetchrow(f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN NULLIF(mr.`主要手术操作级别`, '-') = '4' THEN 1 ELSE 0 END), 0) AS level4,
            {_avg_over_cases(cost)} AS avg_cost,
            {_avg_over_cases(drug)} AS avg_drug_cost,
            {_avg_over_cases(material)} AS avg_material_cost,
            {_avg_over_cases(surg_fee)} AS avg_surgery_cost,
            {_avg_over_cases(mat_surg)} AS avg_surgery_material_cost,
            COALESCE({_missing_count(cost)}, 0) AS cost_missing,
            COALESCE({_missing_count(drug)}, 0) AS drug_missing,
            COALESCE(SUM(CASE WHEN ({mat_treat}) IS NULL
                            AND ({mat_surg}) IS NULL THEN 1 ELSE 0 END), 0) AS material_missing
        FROM v_drg_mr_wide mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{where}
    """, *args)

    # 微创手术数（使用 EXISTS 避免行膨胀）
    mvi_where = ""
    mvi_args: list = []
    if month_key:
        mvi_where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        mvi_args.append(month_key)
    mvi_row = await db.fetchrow(f"""
        SELECT COUNT(*) AS cnt
        FROM v_drg_mr_wide mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{mvi_where}
          AND (EXISTS (
            SELECT 1 FROM t_drg_surgery_catalog s
            WHERE s.procedure_name = mr.`主要手术操作名称`
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
          ) OR EXISTS (
            SELECT 1 FROM t_drg_surgery_catalog s
            WHERE s.procedure_code = mr.`主要手术操作编码`
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
          ))
    """, *mvi_args)
    minimal = int(mvi_row["cnt"]) if mvi_row else 0

    def _f(row_key: str) -> float | None:
        val = base[row_key] if base else None
        return float(val) if val is not None else None

    return {
        "total": int(base["total"]) if base and base["total"] else 0,
        "surgeries": int(base["surgeries"]) if base and base["surgeries"] else 0,
        "level4": int(base["level4"]) if base and base["level4"] else 0,
        "avg_cost": _f("avg_cost"),
        "avg_drug_cost": _f("avg_drug_cost"),
        "avg_material_cost": _f("avg_material_cost"),
        "avg_surgery_cost": _f("avg_surgery_cost"),
        "avg_surgery_material_cost": _f("avg_surgery_material_cost"),
        # BERNDRG-014：脏/缺失的费用原值在视图层已经变 NULL，过去只是"看不出为什么低"，
        # 现在把缺了几例如实带出来，报表读到的数不再需要读者猜分母。
        "cost_missing": int(base["cost_missing"]) if base and base["cost_missing"] else 0,
        "drug_missing": int(base["drug_missing"]) if base and base["drug_missing"] else 0,
        "material_missing": int(base["material_missing"]) if base and base["material_missing"] else 0,
        "minimal": minimal,
    }


def _cost_indicator_value(ind: dict, stats: dict) -> Optional[float]:
    """费用控制指标取值（本期与上期共用一条取数表达式）。

    BERNDRG-023 + BERNDRG-025：改前 7 项里只有 2 项（surgery_denominator 分支）能给
    `prev_value` 赋到真实上期，比值分支与 else 分支写死 `prev_value = None`，
    次均费用/药费/耗材费/药占比/耗材占比的"上期值 + 环比"恒空——表头写着
    "本期 vs 上期含环比"，实际 5 项交空。本期与上期各写一遍表达式也是同一处病灶。
    与 quota 服务的同名模块保持同一实现（QUOTA-008/023 同族）。
    """
    if not stats:
        return None
    name = ind["name"]
    if ind.get("is_ratio"):
        avg_cost = stats.get("avg_cost")
        if not avg_cost:
            return None
        if "药占比" in name:
            return round((stats.get("avg_drug_cost") or 0) / avg_cost * 100, 2)
        if "耗材占比" in name:
            return round((stats.get("avg_material_cost") or 0) / avg_cost * 100, 2)
        return None
    # 次均类：更具体的名称先匹配（"次均手术治疗/次均手术用一次性" 与 "次均费用" 不能互吃）
    for key, col in (
        ("次均手术治疗", "avg_surgery_cost"),
        ("次均手术用一次性", "avg_surgery_material_cost"),
        ("次均耗材费", "avg_material_cost"),
        ("次均药费", "avg_drug_cost"),
        ("次均费用", "avg_cost"),
    ):
        if key in name:
            return stats.get(col)
    return None


async def get_cost_control_report(month_key: Optional[str] = None) -> dict:
    """费用控制指标报表：本期 vs 上期，含环比。"""
    current_stats = await _calc_period_stats(month_key)
    prev_month = None
    if month_key:
        try:
            from datetime import datetime, timedelta
            cur_dt = datetime.strptime(month_key, "%Y-%m")
            # BERNDRG-025：改前是 `dt - timedelta(days=30)`，2025-03-01 回退 30 天落到
            # 2025-01-30 → 上期被报成 1 月，2 月整月跳过且环比失真。
            # 取当月 1 号再回退 1 天 = 上月最后一天，格式化后恒等于上一自然月。
            prev_month = (cur_dt.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        except ValueError:
            pass
    prev_stats = await _calc_period_stats(prev_month) if prev_month else {}

    # 口径未定项（登记 BERNDRG-026，延后-产品，与 BERNDRG-020 同族）：
    # "次均手术治疗费用 / 次均手术用一次性医用材料费用"两项的 formula 写的是"÷ 手术患者数"，
    # 实现取的是 _calc_period_stats 的统一次均值（÷ 出院人数）。
    # 改分母属口径决策，不在本轮缺陷修复范围内，先如实标注。
    indicators = []
    for ind in COST_CONTROL_INDICATORS:
        value = _cost_indicator_value(ind, current_stats)
        prev_value = _cost_indicator_value(ind, prev_stats)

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
    """DRG疾病结构报表：已开展/未开展。"""
    offset = (page - 1) * page_size

    # BERNDRG-004：`t_drg_group` 按 analysis_period 逐期存快照，改前两分支都不带期间条件，
    # ?month_key= 只是把入参回显在 period 字段上，实际返回全部期间（同一 DRG 多行）。
    # 期间谓词与 LIMIT/OFFSET 共用一个 args，占位符编号按实参个数现算。
    # 与 quota 服务同病灶（QUOTA-034），本服务是 `indicator-reports` 报表的在线入口。
    args: list[Any] = []
    period_pred = ""
    if month_key:
        args.append(month_key)
        period_pred = " AND g.analysis_period = $1"
    ps_idx = len(args) + 1
    off_idx = len(args) + 2

    if status == "active":
        # 本院有病例的DRG。
        # BERNDRG-003：改前 items 带 `JOIN t_drg_cn_catalog`（该表唯一键含 manual_version，
        # 同一 drg_code 跨版本成倍复制行；目录缺项时 INNER JOIN 又让在组 DRG 整行消失），
        # 而 total 是不带 JOIN 的 `COUNT(*) FROM t_drg_group` → 两个口径永远对不上。
        # BERNDRG-019：`disease_type` 读 r.get("cc_mcc_type")，但两个分支的 SELECT 里都没有
        # 这一列，恒为空串。两处一起解决：换 `t_drg_cn_drg`（uk_drg_code 一对一），
        # 它同时提供 mdc_name 与 cc_mcc_type，total 与明细回到同一 COUNT 口径。
        rows = await db.fetch(f"""
            SELECT g.drg_code, g.drg_name, g.weight_total AS weight,
                   g.case_count, g.avg_length_of_stay, g.avg_cost,
                   g.risk_level,
                   g.mdc_code,
                   d.mdc_name,
                   d.cc_mcc_type
            FROM drg.t_drg_group g
            LEFT JOIN drg.t_drg_cn_drg d ON d.drg_code = g.drg_code AND d.is_deleted = 0
            WHERE g.is_deleted = 0{period_pred}
            ORDER BY g.weight_total DESC
            LIMIT ${ps_idx} OFFSET ${off_idx}
        """, *args, page_size, offset)

        total = await db.fetchval(
            f"SELECT COUNT(*) FROM drg.t_drg_group g WHERE g.is_deleted = 0{period_pred}",
            *args,
        )
        total = int(total or 0)
    else:
        # 本院无病例的DRG（按同一期间口径：该期无在组记录即视为未开展）
        d_period_pred = ""
        if month_key:
            d_period_pred = " AND g.analysis_period = $1"
        rows = await db.fetch(f"""
            SELECT d.drg_code, d.drg_name, w.weight_rw AS weight,
                   NULL AS case_count, NULL AS avg_length_of_stay,
                   NULL AS avg_cost, NULL AS risk_level,
                   d.mdc_code, m.mdc_name, d.cc_mcc_type
            FROM drg.t_drg_cn_drg d
            LEFT JOIN drg.t_drg_cn_drg_weight w ON w.drg_code = d.drg_code
            LEFT JOIN drg.t_drg_cn_mdc m ON m.mdc_code = d.mdc_code
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{d_period_pred}
              )
            ORDER BY d.drg_code
            LIMIT ${ps_idx} OFFSET ${off_idx}
        """, *args, page_size, offset)

        total = await db.fetchval(f"""
            SELECT COUNT(*) FROM drg.t_drg_cn_drg d
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{d_period_pred}
              )
        """, *args)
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
    row = await db.fetchrow(
        """
        SELECT COUNT(*) AS case_count,
               ROUND(SUM(COALESCE(los_days, 0)) / NULLIF(COUNT(*), 0), 2) AS avg_los,
               ROUND(SUM(COALESCE(total_cost, 0)), 2) AS total_cost,
               ROUND(SUM(COALESCE(total_cost, 0)) / NULLIF(COUNT(*), 0), 2) AS avg_cost,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
               COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
               COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery_count,
               COALESCE(SUM(CASE WHEN los_days IS NULL THEN 1 ELSE 0 END), 0) AS los_missing,
               COALESCE(SUM(CASE WHEN total_cost IS NULL THEN 1 ELSE 0 END), 0) AS cost_missing
        FROM medical_record_fact
        WHERE ($1 IS NULL OR YEAR(discharge_date) = $1)
          AND ($2 IS NULL OR dept_code = $2)
        """,
        year,
        dept_code,
    )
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
    # BERNDRG-029：改前直接拼 `LIKE '%' || $1 || '%'`，用户输入的 `%`/`_` 当通配符生效。
    # 空值判断改挂在"已转义的模式"上（None 仍映射为 None），$3/$4 的 LIMIT/OFFSET 编号不动。
    like_no = like_contains(patient_id) if patient_id is not None else None
    like_drg = like_prefix(drg_code) if drg_code is not None else None
    where = f"""
        WHERE ($1 IS NULL OR m.`病案号` LIKE $1{LIKE_ESCAPE_SQL})
          AND ($2 IS NULL OR f.dx_code LIKE $2{LIKE_ESCAPE_SQL})
    """
    total_row = await db.fetchrow(
        f"""
        SELECT COUNT(*) AS total
        FROM medical_record_fact f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {where}
        """,
        like_no,
        like_drg,
    )
    rows = await db.fetch(
        f"""
        SELECT f.id AS record_id,
               m.`病案号` AS patient_no,
               m.`姓名` AS patient_name,
               f.dept_code,
               f.dept_name,
               f.discharge_date,
               f.los_days,
               f.total_cost,
               f.dx_code,
               f.dx_name,
               f.surgery_name,
               f.is_death
        FROM medical_record_fact f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {where}
        ORDER BY (f.discharge_date IS NULL), f.discharge_date DESC, f.id DESC
        LIMIT $3 OFFSET $4
        """,
        like_no,
        like_drg,
        page_size,
        (page - 1) * page_size,
    )
    records = [
        {
            "record_id": r["record_id"],
            "patient_no": r["patient_no"],
            "patient_name": r["patient_name"],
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
