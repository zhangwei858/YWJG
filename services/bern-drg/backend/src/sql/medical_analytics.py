"""医务监管指标报表与 DRG 运行统计 SQL 查询（原生参数化，读 `drg` 库）。

自 medical_analytics_service.py 收敛而来（S7 重收敛，基线 10d1dc7）：原内联 SQL
逐字节平移至此，服务层只保留行转换与业务编排。跨域表在 SQL 中显式写
`库名`.`表名`（MySQL 无 search_path）。

随 SQL 原样保留的修复：BERNDRG-003/004/005/006/012/014/019/023/025/029
（视图口径、LIKE %/_ 转义、analysis_period 期间谓词、LIMIT/OFFSET 参数化、
费用清洗口径等，见各段注释）。动态条件（月份/科室/关键词/排序白名单/分页）
由本模块 builder 以 $n 编号占位符参数化。
"""
from __future__ import annotations

from typing import Any, Optional

from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, like_contains, like_prefix

from ..database import db as _db

# =====================================================
# 病案宽表数值清洗片段（原 medical_analytics_service._mr_num / _avg_over_cases /
# _missing_count，随 SQL 一起收敛；口径与 `medical_record_fact` 视图同源）
# =====================================================


def _mr_num(col: str, alias: str = "mr") -> str:
    """病案 TEXT 金额/天列的数值清洗片段（`alias` 为表别名，空串表示不加前缀）。

    `t_drg_mr` 的费用与住院日是 TEXT（V1__mysql_baseline.sql:185），只有匹配
    `^[0-9]+(\\\\.[0-9]+)?$` 的原值才参与统计，其余按 NULL——与 `medical_record_fact`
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
    """
    return f"ROUND(SUM(COALESCE({num_expr}, 0)) / NULLIF(COUNT(*), 0), {digits})"


def _missing_count(num_expr: str) -> str:
    """该统计项在本期有多少例取不到数值（原值为空/非数字/未录入）。"""
    return f"SUM(CASE WHEN ({num_expr}) IS NULL THEN 1 ELSE 0 END)"


# =====================================================
# 筛选字典（get_filters）
# =====================================================


def _filters_where(
    month_start: Optional[str],
    month_end: Optional[str],
) -> tuple[str, list[str]]:
    """月份区间条件（科室列表与月份列表两段查询共用，口径一致）。"""
    where = ""
    args: list[str] = []
    if month_start:
        where += f" AND month_key >= ${len(args) + 1}"
        args.append(month_start)
    if month_end:
        where += f" AND month_key <= ${len(args) + 1}"
        args.append(month_end)
    return where, args


async def fetch_filter_depts(
    month_start: Optional[str] = None,
    month_end: Optional[str] = None,
) -> list[dict]:
    """筛选字典：科室列表（含出院量）。"""
    where, args = _filters_where(month_start, month_end)
    return await _db.fetch(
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


async def fetch_filter_months(
    month_start: Optional[str] = None,
    month_end: Optional[str] = None,
) -> list[dict]:
    """筛选字典：月份列表。"""
    where, args = _filters_where(month_start, month_end)
    return await _db.fetch(
        f"""
        SELECT DISTINCT month_key FROM medical_record_fact
        WHERE 1 = 1 {where}
        ORDER BY month_key
        """,
        *args,
    )


# =====================================================
# task-010：DRG 病组分析（get_disease_groups / get_disease_group_detail）
# =====================================================

# 病组列表排序字段白名单（防注入）
DISEASE_GROUP_SORTS = {"case_count", "avg_los", "avg_cost", "death_count"}

# 费用构成分项（列名 → 展示名；get_disease_group_detail 的取数与出参共用）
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


def _disease_groups_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
) -> tuple[str, list[str]]:
    """病组列表动态条件：月份/科室过滤 + 关键词 LIKE（计数与取数两段共用）。"""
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
    return where, args


async def count_disease_groups(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    keyword: Optional[str] = None,
) -> int:
    """病组/病种总数（子查询去重统计，与列表页同一 where 口径）。"""
    where, args = _disease_groups_where(month_key, dept_code, keyword)
    total = await _db.fetchval(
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
    return int(total or 0)


async def fetch_disease_groups(
    month_key: Optional[str],
    dept_code: Optional[str],
    page_size: int,
    offset: int,
    sort: str,
    order: str,
    keyword: Optional[str],
) -> list[dict]:
    """病组/病种列表（分页 + 排序 + 筛选 + 关键词）。

    数据源 `medical_record_fact` 视图（按出院主要诊断聚合），
    支持按月份/科室筛选；排序字段走白名单防注入。
    """
    where, args = _disease_groups_where(month_key, dept_code, keyword)
    # 排序字段白名单校验；order == 'asc' -> ASC，否则 DESC
    sort_col = sort if sort in DISEASE_GROUP_SORTS else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"
    return await _db.fetch(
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


async def fetch_disease_group_base(dx_code: str) -> Optional[dict]:
    """病组详情：基本信息（聚合列）。"""
    return await _db.fetchrow(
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


async def fetch_disease_group_monthly(dx_code: str) -> list[dict]:
    """病组详情：月度趋势（该病组按月聚合，与列表页口径一致：排除 dx_name IS NOT NULL AND dx_name <> '-' 行）。"""
    return await _db.fetch(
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


async def fetch_disease_group_dept_dist(dx_code: str) -> list[dict]:
    """病组详情：科室分布（排除 dx_name='-' 行，与列表口径一致）。"""
    return await _db.fetch(
        """
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM medical_record_fact
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY dept_code, dept_name
        ORDER BY case_count DESC
        """,
        dx_code,
    )


async def fetch_disease_group_cost(dx_code: str) -> Optional[dict]:
    """病组详情：费用构成（medical_record 宽表，例均 = 分项金额 ÷ 该病组例数）。

    BERNDRG-006：改前 AVG(清洗后的列) 会把脏数据行从分母里一起丢掉，只录了部分分项的
    病例同样被剔除；这里与 `medical_record_fact` 视图同用 _mr_num 清洗，缺项按 0 进分子。
    """
    select_parts = [
        f"{_avg_over_cases(_mr_num(col, alias=''), 2)} AS `c{i}`"
        for i, (_, col) in enumerate(COST_BREAKDOWN_COLS)
    ]
    return await _db.fetchrow(
        f"""
        SELECT {", ".join(select_parts)}
        FROM v_drg_mr_wide
        WHERE `出院主要诊断编码` = $1
        """,
        dx_code,
    )


# =====================================================
# DRG 入组推理（get_drg_inference）
# =====================================================


async def fetch_dx_name_by_code(diagnosis_code: str) -> Optional[dict]:
    """按诊断编码查病案主要诊断名称（取病组聚合首行）。"""
    return await _db.fetchrow(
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


async def fetch_catalog_by_term(term: str, limit: int) -> list[dict]:
    """诊断名子串命中目录名称（拆词提升命中率）。

    BERNDRG-005：读 seed 落地的现行表 `drg.t_drg_cn_drg`（唯一键 drg_code，
    其 mdc_code 就是 'MDCA'…'MDCP' 全称）；该表没有 is_active/specialty 列，
    软删用 is_deleted，专业列取 adrg_type（外科组/内科组/非手术室操作组）。
    """
    return await _db.fetch(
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
        limit,
    )


async def fetch_catalog_by_mdc(mdc_code: str, limit: int) -> list[dict]:
    """语义映射兜底：按 MDC 取候选 DRG 组（同读 drg.t_drg_cn_drg 现行表）。"""
    return await _db.fetch(
        """
                SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name,
                       adrg_type AS specialty
                FROM drg.t_drg_cn_drg
                WHERE is_deleted = 0 AND mdc_code = $1
                ORDER BY drg_code
                LIMIT $2
                """,
        mdc_code,
        limit,
    )


# =====================================================
# DRG 疾病结构报表（get_drg_structure_report / export_indicators_report）
# =====================================================


async def fetch_drg_structure_active(
    month_key: Optional[str],
    page_size: int,
    offset: int,
) -> tuple[list[dict], int]:
    """本院有病例的DRG（rows, total）。

    BERNDRG-004：`t_drg_group` 按 analysis_period 逐期存快照，改前两分支都不带期间条件，
    ?month_key= 只是把入参回显在 period 字段上，实际返回全部期间（同一 DRG 多行）。
    期间谓词与 LIMIT/OFFSET 共用一个 args，占位符编号按实参个数现算。
    与 quota 服务同病灶（QUOTA-034），本服务是 `indicator-reports` 报表的在线入口。

    BERNDRG-003：改前 items 带 `JOIN t_drg_cn_catalog`（该表唯一键含 manual_version，
    同一 drg_code 跨版本成倍复制行；目录缺项时 INNER JOIN 又让在组 DRG 整行消失），
    而 total 是不带 JOIN 的 `COUNT(*) FROM t_drg_group` → 两个口径永远对不上。
    BERNDRG-019：`disease_type` 读 r.get("cc_mcc_type")，但两个分支的 SELECT 里都没有
    这一列，恒为空串。两处一起解决：换 `t_drg_cn_drg`（uk_drg_code 一对一），
    它同时提供 mdc_name 与 cc_mcc_type，total 与明细回到同一 COUNT 口径。
    """
    args: list[Any] = []
    period_pred = ""
    if month_key:
        args.append(month_key)
        period_pred = " AND g.analysis_period = $1"
    ps_idx = len(args) + 1
    off_idx = len(args) + 2

    rows = await _db.fetch(f"""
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

    total = await _db.fetchval(
        f"SELECT COUNT(*) FROM drg.t_drg_group g WHERE g.is_deleted = 0{period_pred}",
        *args,
    )
    return rows, int(total or 0)


async def fetch_drg_structure_inactive(
    month_key: Optional[str],
    page_size: int,
    offset: int,
) -> tuple[list[dict], int]:
    """本院无病例的DRG（按同一期间口径：该期无在组记录即视为未开展）。"""
    args: list[Any] = []
    if month_key:
        args.append(month_key)
    ps_idx = len(args) + 1
    off_idx = len(args) + 2
    d_period_pred = ""
    if month_key:
        d_period_pred = " AND g.analysis_period = $1"

    rows = await _db.fetch(f"""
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

    total = await _db.fetchval(f"""
            SELECT COUNT(*) FROM drg.t_drg_cn_drg d
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{d_period_pred}
              )
        """, *args)
    if total is None:
        total = 0
    return rows, int(total)


# =====================================================
# DRG 运行统计 / 病案查询（DRG-03 / DRG-04）
# =====================================================


async def fetch_drg_statistics(
    year: Optional[int] = None,
    dept_code: Optional[str] = None,
) -> Optional[dict]:
    """DRG 运行统计（DRG-03）：基于 `medical_record_fact` 视图全量聚合。

    year 为出院年份；dept_code 为科室编码；均可选，缺省统计全院全量。
    BERNDRG-014：视图把非数字的费用/住院日置 NULL，缺了几例如实带出（los_missing/
    cost_missing），读者不再需要猜分母。
    """
    return await _db.fetchrow(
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


def _record_like_args(
    patient_id: Optional[str],
    drg_code: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    """病案查询的 LIKE 模式参数（病案号模糊 / 病组编码前缀）。

    BERNDRG-029：改前直接拼 `LIKE '%' || $1 || '%'`，用户输入的 `%`/`_` 当通配符生效。
    空值判断改挂在"已转义的模式"上（None 仍映射为 None）。
    """
    like_no = like_contains(patient_id) if patient_id is not None else None
    like_drg = like_prefix(drg_code) if drg_code is not None else None
    return like_no, like_drg


async def count_drg_records(
    patient_id: Optional[str] = None,
    drg_code: Optional[str] = None,
) -> Optional[dict]:
    """DRG 病案查询（DRG-04）：总数。"""
    like_no, like_drg = _record_like_args(patient_id, drg_code)
    where = f"""
        WHERE ($1 IS NULL OR m.`病案号` LIKE $1{LIKE_ESCAPE_SQL})
          AND ($2 IS NULL OR f.dx_code LIKE $2{LIKE_ESCAPE_SQL})
    """
    return await _db.fetchrow(
        f"""
        SELECT COUNT(*) AS total
        FROM medical_record_fact f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {where}
        """,
        like_no,
        like_drg,
    )


async def fetch_drg_records(
    patient_id: Optional[str] = None,
    drg_code: Optional[str] = None,
    page_size: int = 20,
    offset: int = 0,
) -> list[dict]:
    """DRG 病案查询（DRG-04）：分页明细。"""
    like_no, like_drg = _record_like_args(patient_id, drg_code)
    where = f"""
        WHERE ($1 IS NULL OR m.`病案号` LIKE $1{LIKE_ESCAPE_SQL})
          AND ($2 IS NULL OR f.dx_code LIKE $2{LIKE_ESCAPE_SQL})
    """
    return await _db.fetch(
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
        offset,
    )
