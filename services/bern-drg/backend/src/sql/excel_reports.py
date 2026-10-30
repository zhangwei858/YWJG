"""病案分析报表 SQL（excel_reports_service 专用）：大写常量存静态 SQL，builder 拼装动态片段。

P1-2 读路径切换：数据源由 v_drg_mr_wide 兼容视图改为物化平表 t_drg_mr_flat
（列集为报表消费列并集，V8 迁移物化、drg_case_batch 跑批末尾 sp_refresh_mr_flat 刷新），
原 814 列视图内三个 GROUP BY mr_id 派生表不再随请求重算。口径对齐说明：
- 月份过滤用平表真实列 mr.month_key（刷新期按原 REPLACE+SUBSTRING_INDEX 归一口径计算），
  原 _month_where 的归一表达式取消；
- 原 DATE_GUARD（出院时间合法性守卫）取消——平表行集在刷新期已按同一守卫预过滤，
  查询行集与旧守卫后行集一致；
- 旧 _num 表达式（REGEXP 守卫 + CAST DECIMAL(20,6)）物化为平表同型数值列（num 直接引用），
  聚合数值逐位一致；
- 医疗安全指标/并发症的「其他诊断编码 1..40 逐列 LIKE 前缀 OR 展开」改用平表 all_dx_codes
  （t_drg_diag diag_type=2 seq 1..40 全部编码 GROUP_CONCAT，行集与视图 1..40 列同源）做
  元素级 ICD 前缀匹配，命中语义等价（元素=单条编码，前缀命中判定不变）。
P2-8 修复的 drg.t_drg_main JOIN 原样保留。模板填充用 _render 记号替换
（SQL 含 REGEXP 字面花括号，不能走 str.format）。
"""
from __future__ import annotations

import re
from typing import Any


def _render(template: str, **kwargs: str) -> str:
    """模板填充：按 {name} 记号做字面替换（SQL 内含 REGEXP 字面花括号，禁用 str.format）。"""
    for key, value in kwargs.items():
        template = template.replace("{" + key + "}", value)
    return template


# ---------------------------------------------------------------- 公共片段

def month_where(month_key: str | None) -> tuple[str, list[Any]]:
    """月份过滤条件：month_key 形如 2023-06；None 表示全部期间。

    P1-2：改用平表真实列 month_key（原 REPLACE+SUBSTRING_INDEX 归一表达式取消）。
    """
    if month_key:
        return (" AND mr.month_key = $1", [month_key])
    return "", []


# 平表数值列映射：旧 _num 表达式（REGEXP 守卫 + CAST DECIMAL(20,6)）在 V8 刷新时
# 以同一守卫物化为 DECIMAL(20,6) 列，直接引用聚合结果逐位一致
_NUM_COLS = {
    "实际住院（天）": "los_days",
    "住院总费用": "total_cost",
    "住院总费用其中自付金额": "self_pay",
    "其中：抗菌药物费": "antibiotic_fee",
    "10.手术治疗费": "surgery_treatment_fee",
    "13.西药费": "western_drug_fee",
    "14.中成药费": "chinese_patent_drug_fee",
    "15.中草药费": "chinese_herb_drug_fee",
    "21.检查用一次性医用材料费": "exam_material_fee",
    "22.治疗用一次性医用材料费": "treatment_material_fee",
    "23.手术用一次性医用材料费": "surgery_material_fee",
}


def num(col: str) -> str:
    """费用/天数列数值引用：平表数值列（脏数据在刷新期已置 NULL，聚合语义等价）。"""
    flat_col = _NUM_COLS.get(col)
    if flat_col is None:
        raise KeyError(f"t_drg_mr_flat 无 {col!r} 的数值列映射")
    return f"mr.{flat_col}"


# ---------------------------------------------------------------- 可用月份

# P1-2：平表 month_key 分组（原视图 DATE_FORMAT 归一表达式 + 出院时间守卫取消）
REPORT_MONTHS_SQL = """
        SELECT mr.month_key AS month,
               COUNT(*) AS cases
        FROM t_drg_mr_flat mr
        GROUP BY 1 ORDER BY 1 DESC
    """


def report_months_query() -> tuple[str, list[Any]]:
    """可用月份列表（病例数倒序，供前端筛选器）。"""
    return _render(REPORT_MONTHS_SQL), []


# ---------------------------------------------------------------- 1. 医师医疗服务能力分析

# P2-8：DRG 归组数据源为 drg.t_drg_main（record_id=t_drg_mr.id），MIN(drg_code) 去多归组
PHYSICIAN_CAPABILITY_SQL = f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
               ROUND(AVG({num('实际住院（天）')}), 2) AS avg_los,
               ROUND(AVG({num('住院总费用')}), 2) AS avg_cost,
               ROUND(AVG(COALESCE({num('13.西药费')}, 0) + COALESCE({num('14.中成药费')}, 0) + COALESCE({num('15.中草药费')}, 0)), 2) AS avg_drug,
               ROUND(AVG(COALESCE({num('22.治疗用一次性医用材料费')}, 0) + COALESCE({num('23.手术用一次性医用材料费')}, 0)), 2) AS avg_material,
               ROUND(SUM({num('13.西药费')} + {num('14.中成药费')} + {num('15.中草药费')})
                     / NULLIF(SUM({num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({num('22.治疗用一次性医用材料费')} + {num('23.手术用一次性医用材料费')} + {num('21.检查用一次性医用材料费')})
                     / NULLIF(SUM({num('住院总费用')}), 0) * 100, 2) AS material_ratio,
               ROUND(AVG({num('10.手术治疗费')}), 2) AS avg_surgery_fee,
               ROUND(AVG({num('23.手术用一次性医用材料费')}), 2) AS avg_surgery_material,
               COUNT(DISTINCT g.drg_code) AS drg_groups
        FROM t_drg_mr_flat mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        LEFT JOIN (
            SELECT record_id, MIN(drg_code) AS drg_code FROM drg.t_drg_main
            WHERE record_id IS NOT NULL
            GROUP BY record_id
        ) g ON g.record_id = mr.id
        WHERE 1 = 1{{where}}
        GROUP BY 1 ORDER BY total DESC
    """


def physician_capability_query(month_key: str | None) -> tuple[str, list[Any]]:
    """按出院科室的医师医疗服务能力统计查询。"""
    where, args = month_where(month_key)
    return _render(PHYSICIAN_CAPABILITY_SQL, where=where), args


# ---------------------------------------------------------------- 2. 医疗安全指标

MEDICAL_SAFETY_SQL = """
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(DISTINCT mr.id) AS total,
               COUNT(DISTINCT CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-'
                                   THEN mr.id END) AS surgeries,
               {flag_sql}
        FROM t_drg_mr_flat mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        WHERE 1 = 1{where}
        GROUP BY 1 ORDER BY total DESC
    """


def _dx_prefix_pattern(prefixes) -> str:
    """ICD 前缀清单 → ICU 正则交替分支（re.escape 防元字符，反斜杠双写转 SQL 字面量）。"""
    return "|".join(re.escape(p) for p in prefixes).replace("\\", "\\\\")


def _dx_hit_expr(prefixes) -> str:
    """all_dx_codes 元素级 ICD 前缀命中表达式。

    all_dx_codes 以换行分隔元素（每条编码一个元素），首元素前亦有分隔符
    （CONCAT(CHAR(10), codes) 补齐），故「\\n + 前缀」命中 ⇔ 存在元素以该前缀开头，
    与旧「出院其他诊断编码1..40 逐列 LIKE '前缀%' OR 展开」等价。
    大小写：旧 LIKE 走 utf8mb4_0900_ai_ci（大小写不敏感），REGEXP 的敏感性随
    表达式排序规则强制（与 CHAR(10) 拼接后可能漂移为敏感），因此用 REGEXP_LIKE
    显式 match_type='i' 对齐旧口径。
    """
    return (f"REGEXP_LIKE(CONCAT(CHAR(10), mr.all_dx_codes), "
            f"CONCAT(CHAR(10), '({_dx_prefix_pattern(prefixes)})'), 'i')")


def safety_flag_sql(indicators: list[dict]) -> str:
    """46 项安全指标病案级命中标志 SELECT 片段（all_dx_codes 元素级 ICD 前缀匹配，
    MAX 聚合即布尔聚合语义；icd=None 的指标固定 0）。"""
    flag_parts = []
    for ind in indicators:
        if ind["icd"]:
            flag_parts.append(
                f"COALESCE(MAX({_dx_hit_expr(ind['icd'])}), 0) AS c_{ind['code'].lower()}")
        else:
            flag_parts.append(f"0 AS c_{ind['code'].lower()}")
    return ", ".join(flag_parts)


def medical_safety_query(
    indicators: list[dict], month_key: str | None,
) -> tuple[str, list[Any]]:
    """按出院科室的 46 项医疗安全指标统计查询。

    indicators 为 HQMS 指标配置（code/name/icd），业务侧持有并用于出口率计算。
    """
    where, args = month_where(month_key)
    sql = _render(
        MEDICAL_SAFETY_SQL,
        flag_sql=safety_flag_sql(indicators),
        where=where,
    )
    return sql, args


# ---------------------------------------------------------------- 3. 医疗质量

# 主统计：微创判定用相关 EXISTS（目录一名多码，LEFT JOIN 会行膨胀）；
# P2-8：低风险组归组源为 drg.t_drg_main → t_drg_group（MIN(risk_level)）
MEDICAL_QUALITY_SQL = f"""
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
               ROUND(AVG({num('实际住院（天）')}), 2) AS avg_los,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '3' THEN 1 ELSE 0 END), 0) AS transferred_down
        FROM t_drg_mr_flat mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        LEFT JOIN (
            SELECT record_id, MIN(drg_code) AS drg_code FROM drg.t_drg_main
            WHERE record_id IS NOT NULL
            GROUP BY record_id
        ) g ON g.record_id = mr.id
        LEFT JOIN (
            SELECT drg_code, MIN(risk_level) AS risk_level FROM t_drg_group
            WHERE is_deleted = 0 GROUP BY drg_code
        ) w ON w.drg_code = g.drg_code
        WHERE 1 = 1{{where}}
        GROUP BY 1 ORDER BY total DESC
    """

COMPLICATIONS_SQL = """
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(DISTINCT CASE WHEN ({comp_likes}) THEN mr.id END) AS complications
        FROM t_drg_mr_flat mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        WHERE 1 = 1{where}
        GROUP BY 1
    """

# 全院低风险组死亡率（t_drg_group.risk_level=1 低风险组的死亡占比，组表口径）
LOW_RISK_HOSPITAL_SQL = """
        SELECT COALESCE(SUM(g.mortality_count), 0) AS lr_deaths,
               COALESCE(SUM(g.case_count), 0) AS lr_cases
        FROM t_drg_group g
        WHERE g.risk_level = 1 AND g.is_deleted = 0
    """


# 术后并发症 ICD-10 前缀（与旧实现逐字一致）
_COMPLICATION_PREFIXES = (
    "T80", "T81", "T82", "T83", "T84", "T85", "T86", "T87", "T88",
    "K91", "I97", "G97", "N99", "M96")


def complication_likes() -> str:
    """并发症计数命中片段：all_dx_codes 元素级 ICD-10 前缀匹配
   （原其他诊断编码 1..40 逐列前缀 OR 展开，语义等价）。"""
    return _dx_hit_expr(_COMPLICATION_PREFIXES)


def medical_quality_query(month_key: str | None) -> tuple[str, list[Any]]:
    """按出院科室的医疗质量主统计查询（不含并发症，避免行展开拖慢）。"""
    where, args = month_where(month_key)
    return _render(MEDICAL_QUALITY_SQL, where=where), args


def complications_query(month_key: str | None) -> tuple[str, list[Any]]:
    """按科室的并发症计数查询（all_dx_codes 元素级前缀匹配）。"""
    where, args = month_where(month_key)
    return _render(
        COMPLICATIONS_SQL,
        comp_likes=complication_likes(),
        where=where,
    ), args


# ---------------------------------------------------------------- 4. 单病种质量(术中)

# 规则子查询：临床路径单病种目录（术中）
_RULES_CTE = """
        SELECT disease_code, disease_name, '临床路径' AS system_name,
               icd_dx, icd_oper, exclude_dx, age_from, age_to
        FROM drg.t_drg_clinical_path_single_disease WHERE is_deleted = 0
          AND (icd_dx IS NOT NULL OR icd_oper IS NOT NULL)
    """

_JSON_TABLE_COLS = "COLUMNS(p VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')"

_AGE_GUARD = (
    " AND (p.age_from IS NULL OR (mr.`年龄（岁）` REGEXP '^[0-9]+$'"
    "       AND CAST(mr.`年龄（岁）` AS SIGNED) >= p.age_from))"
    " AND (p.age_to IS NULL OR (mr.`年龄（岁）` REGEXP '^[0-9]+$'"
    "       AND CAST(mr.`年龄（岁）` AS SIGNED) <= p.age_to))"
)

_EXCLUDE_GUARD = (
    " AND (p.exclude_dx IS NULL"
    "      OR NOT EXISTS ("
    "          SELECT 1 FROM JSON_TABLE("
    f"              CONCAT('[\"', REPLACE(p.exclude_dx, ',', '\",\"'), '\"]'),"
    f"              '$[*]' {_JSON_TABLE_COLS}) jt"
    "          WHERE mr.`出院主要诊断编码` LIKE jt.p || '%'"
    "      ))"
)


def single_disease_quality_query(month_key: str | None) -> tuple[str, list[Any]]:
    """单病种(术中)质量主查询：规则 ICD 前缀拆行后与病案 LIKE 连接（P1-2 平表版）。

    口径（与原实现逐条对齐）：icd_dx 非空规则按主要诊断前缀命中；icd_dx 为空且
    icd_oper 非空规则按主要手术编码前缀命中；排除诊断/年龄区间在 matched 阶段过滤。
    注：JSON_TABLE 拆的是规则侧前缀清单，病案侧命中列为 出院主要诊断编码 /
    主要手术操作编码（主诊断/主手术），与 all_dx_codes（其他诊断全集）语义不同，
    故保持原列匹配不动（平表已含同名直通列）；出院时间守卫由平表预过滤承担。
    """
    where, args = month_where(month_key)
    sql = f"""
        WITH rules AS ({_RULES_CTE}),
        rule_dx AS (
            SELECT r.disease_code, r.disease_name, r.system_name,
                   jt.p AS dx_prefix, r.exclude_dx, r.age_from, r.age_to
            FROM rules r
            JOIN JSON_TABLE(
                CONCAT('["', REPLACE(r.icd_dx, ',', '","'), '"]'),
                '$[*]' {_JSON_TABLE_COLS}
            ) jt
            WHERE r.icd_dx IS NOT NULL
        ),
        rule_oper AS (
            SELECT r.disease_code, r.disease_name, r.system_name,
                   jt.p AS oper_prefix, r.exclude_dx, r.age_from, r.age_to
            FROM rules r
            JOIN JSON_TABLE(
                CONCAT('["', REPLACE(r.icd_oper, ',', '","'), '"]'),
                '$[*]' {_JSON_TABLE_COLS}
            ) jt
            WHERE r.icd_dx IS NULL AND r.icd_oper IS NOT NULL
        ),
        matched AS (
            -- 分支一：主要诊断 ICD 前缀命中（同规则多前缀命中去重）
            SELECT DISTINCT mr.id AS mr_id, p.disease_code, p.disease_name, p.system_name
            FROM t_drg_mr_flat mr
            JOIN rule_dx p ON mr.`出院主要诊断编码` LIKE p.dx_prefix || '%'
            WHERE 1 = 1{where}{_EXCLUDE_GUARD}{_AGE_GUARD}
            UNION ALL
            -- 分支二：仅手术规则（icd_dx 为空）按主要手术编码前缀命中。
            -- `主要手术操作编码` IS NOT NULL 与 LIKE 语义等价（NULL LIKE → 行必被过滤），
            -- 前置单表谓词可在编码全空（手术明细接口未接入）时短路哈希 join，
            -- 避免无谓的 62k×规则前缀组合展开。
            SELECT DISTINCT mr.id AS mr_id, p.disease_code, p.disease_name, p.system_name
            FROM t_drg_mr_flat mr
            JOIN rule_oper p ON mr.`主要手术操作编码` IS NOT NULL
                 AND mr.`主要手术操作编码` LIKE p.oper_prefix || '%'
            WHERE 1 = 1{where}{_EXCLUDE_GUARD}{_AGE_GUARD}
        )
        -- P2-11：AVG(药费三分量相加) 任一分量 NULL 会整行剔除，均值有偏——
        -- 各分量 COALESCE(_num,0)。业务口径：费用缺项按 0 计入（未填视为 0 元）。
        SELECT r.disease_code, r.disease_name, r.system_name,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '5' THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN {num('其中：抗菌药物费')} > 0 THEN 1 ELSE 0 END), 0) AS antibiotic_used,
               ROUND(AVG({num('实际住院（天）')}), 2) AS avg_los,
               ROUND(AVG({num('住院总费用')}), 2) AS avg_cost,
               ROUND(AVG(COALESCE({num('13.西药费')}, 0) + COALESCE({num('14.中成药费')}, 0) + COALESCE({num('15.中草药费')}, 0)), 2) AS avg_drug,
               ROUND(AVG(COALESCE({num('22.治疗用一次性医用材料费')}, 0) + COALESCE({num('23.手术用一次性医用材料费')}, 0)), 2) AS avg_material,
               ROUND(SUM({num('13.西药费')} + {num('14.中成药费')} + {num('15.中草药费')})
                     / NULLIF(SUM({num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({num('22.治疗用一次性医用材料费')} + {num('23.手术用一次性医用材料费')})
                     / NULLIF(SUM({num('住院总费用')}), 0) * 100, 2) AS material_ratio
        FROM matched m
        JOIN t_drg_mr_flat mr ON mr.id = m.mr_id
        JOIN rules r ON r.disease_code = m.disease_code
        GROUP BY r.disease_code, r.disease_name, r.system_name
        HAVING COUNT(*) > 0
        ORDER BY total DESC
    """
    return sql, args


# ---------------------------------------------------------------- 5. 手术分析

SURGERY_ANALYSIS_SQL = f"""
        SELECT COALESCE(d.dept_name, '未知科室(' || mr.`出院科别` || ')') AS dept,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
               ROUND(AVG({num('实际住院（天）')}), 2) AS avg_los,
               ROUND(AVG({num('住院总费用')}), 2) AS avg_cost,
               ROUND(AVG({num('13.西药费')} + {num('14.中成药费')} + {num('15.中草药费')}), 2) AS avg_drug,
               ROUND(AVG({num('22.治疗用一次性医用材料费')} + {num('23.手术用一次性医用材料费')}), 2) AS avg_material,
               ROUND(SUM({num('13.西药费')} + {num('14.中成药费')} + {num('15.中草药费')})
                     / NULLIF(SUM({num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({num('22.治疗用一次性医用材料费')} + {num('23.手术用一次性医用材料费')})
                     / NULLIF(SUM({num('住院总费用')}), 0) * 100, 2) AS material_ratio,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作级别` = '3' THEN 1 ELSE 0 END), 0) AS level3,
               COALESCE(SUM(CASE WHEN mr.`主要手术操作级别` = '4' THEN 1 ELSE 0 END), 0) AS level4
        FROM t_drg_mr_flat mr
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
        WHERE 1 = 1{{where}}
        GROUP BY 1 ORDER BY total DESC
    """

# 全院 DRG 口径（t_drg_group 组统计）
HOSPITAL_DRG_GROUP_SQL = """
        SELECT COALESCE(SUM(case_count), 0) AS grouped_cases,
               COALESCE(SUM(weight_total), 0) AS weight_total
        FROM t_drg_group WHERE is_deleted = 0
    """


def surgery_analysis_query(month_key: str | None) -> tuple[str, list[Any]]:
    """按出院科室的手术分析统计查询。"""
    where, args = month_where(month_key)
    return _render(SURGERY_ANALYSIS_SQL, where=where), args
