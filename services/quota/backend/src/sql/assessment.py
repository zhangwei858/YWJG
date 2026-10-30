"""三级公立医院绩效考核原生 SQL。"""
from __future__ import annotations

# ========== 指标表 ==========
ASSESSMENT_INDICATOR_LIST = """
SELECT id, dimension, indicator_code, indicator_name, unit,
       target_value, direction, is_national_monitor, weight, sort_order
FROM t_quota_ph_ind
ORDER BY dimension, sort_order
"""

ASSESSMENT_INDICATOR_BY_DIMENSION = """
SELECT id, dimension, indicator_code, indicator_name, unit,
       target_value, direction, is_national_monitor, weight, sort_order
FROM t_quota_ph_ind
WHERE dimension = $1
ORDER BY sort_order
"""

ASSESSMENT_INDICATOR_BY_ID = """
SELECT id, dimension, indicator_code, indicator_name, unit,
       target_value, direction, is_national_monitor, weight, sort_order
FROM t_quota_ph_ind
WHERE id = $1
"""

# ========== 成绩表（无 hospital_id，单院） ==========
ASSESSMENT_SCORE_BY_INDICATOR = """
SELECT current_value, score, max_score, national_avg, province_avg,
       rank_national, rank_province, trend, status, eval_period,
       data_source, remark
FROM t_quota_ph_score
WHERE indicator_id = $1
LIMIT 1
"""

# ========== 总览聚合 ==========
ASSESSMENT_OVERVIEW = """
SELECT
    COUNT(i.id) AS total_indicators,
    SUM(CASE WHEN i.is_national_monitor = 1 THEN 1 ELSE 0 END) AS monitor_count,
    ROUND(AVG(s.score), 1) AS avg_score,
    SUM(CASE WHEN s.status = '优秀' THEN 1 ELSE 0 END) AS excellent,
    SUM(CASE WHEN s.status = '达标' THEN 1 ELSE 0 END) AS compliant,
    SUM(CASE WHEN s.status = '待改进' THEN 1 ELSE 0 END) AS need_improve,
    SUM(CASE WHEN s.status = '不达标' THEN 1 ELSE 0 END) AS noncompliant,
    ROUND(AVG(CASE WHEN s.rank_national > 0 THEN s.rank_national END), 0) AS avg_rank_national,
    ROUND(AVG(CASE WHEN s.rank_province > 0 THEN s.rank_province END), 0) AS avg_rank_province,
    SUM(CASE WHEN s.trend = '上升' THEN 1 ELSE 0 END) AS rising,
    SUM(CASE WHEN s.trend = '下降' THEN 1 ELSE 0 END) AS declining
FROM t_quota_ph_ind i
LEFT JOIN t_quota_ph_score s ON s.indicator_id = i.id
"""

# 各维度统计
ASSESSMENT_DIMENSIONS = """
SELECT
    i.dimension,
    COUNT(i.id) AS total,
    SUM(CASE WHEN i.is_national_monitor = 1 THEN 1 ELSE 0 END) AS monitor_count,
    ROUND(AVG(s.score), 1) AS avg_score,
    SUM(CASE WHEN s.status = '优秀' THEN 1 ELSE 0 END) AS excellent,
    SUM(CASE WHEN s.status = '达标' THEN 1 ELSE 0 END) AS compliant,
    SUM(CASE WHEN s.status = '待改进' THEN 1 ELSE 0 END) AS need_improve,
    SUM(CASE WHEN s.status = '不达标' THEN 1 ELSE 0 END) AS noncompliant,
    ROUND(AVG(CASE WHEN s.rank_national > 0 THEN s.rank_national END), 0) AS avg_rank
FROM t_quota_ph_ind i
LEFT JOIN t_quota_ph_score s ON s.indicator_id = i.id
GROUP BY i.dimension
ORDER BY i.dimension
"""

# 考核等级判定
ASSESSMENT_GRADE = """
SELECT
    COUNT(i.id) AS total,
    ROUND(AVG(s.score), 1) AS avg_score,
    SUM(CASE WHEN s.status = '优秀' THEN 1 ELSE 0 END) AS excellent,
    SUM(CASE WHEN s.status = '达标' THEN 1 ELSE 0 END) AS compliant
FROM t_quota_ph_ind i
LEFT JOIN t_quota_ph_score s ON s.indicator_id = i.id
"""

# 排名汇总（全国/省均排名 + 头部名次占比）
ASSESSMENT_RANK_SUMMARY = """
        SELECT
            ROUND(AVG(rank_national), 0) AS avg_national_rank,
            ROUND(AVG(rank_province), 0) AS avg_province_rank,
            COUNT(CASE WHEN rank_national > 0 AND rank_national <= 500 THEN 1 END) AS top500,
            COUNT(CASE WHEN rank_province > 0 AND rank_province <= 20 THEN 1 END) AS top20_province
        FROM t_quota_ph_score
    """


# =====================================================
# 种子数据（S7 补齐收敛：原 services/seed_assessment.py 内联残段）
# =====================================================

PH_IND_COUNT = "SELECT COUNT(*) FROM t_quota_ph_ind"

PH_IND_INSERT = """
        INSERT INTO t_quota_ph_ind
            (dimension, indicator_code, indicator_name, unit, target_value, direction, is_national_monitor, weight, sort_order)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
    """

PH_SCORE_INSERT = """
        INSERT INTO t_quota_ph_score
            (indicator_id, current_value, score, max_score, national_avg, province_avg,
             rank_national, rank_province, trend, status, eval_period, data_source, remark)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
    """
