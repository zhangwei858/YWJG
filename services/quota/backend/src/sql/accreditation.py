"""等级评审原生 SQL（S7 收敛：自 services/accreditation_service.py 搬入）。

说明：t_quota_acc_score 每指标仅保留一行最新评分（V5 迁移起
UNIQUE KEY (indicator_id)，全部读写不按 department_id 区分评分行）。
"""
from __future__ import annotations

# 总览聚合（等级判定数据源）
ACCREDITATION_OVERVIEW = """
        SELECT
            COUNT(DISTINCT ai.id) as total_indicators,
            SUM(CASE WHEN ai.is_key = 1 THEN 1 ELSE 0 END) as key_indicators,
            COUNT(DISTINCT acs.id) as total_scores,
            ROUND(AVG(acs.compliance_rate), 1) as avg_rate,
            SUM(CASE WHEN acs.status = '符合' THEN 1 ELSE 0 END) as compliant,
            SUM(CASE WHEN acs.status = '基本符合' THEN 1 ELSE 0 END) as partial,
            SUM(CASE WHEN acs.status = '不符合' THEN 1 ELSE 0 END) as noncompliant,
            SUM(CASE WHEN acs.status = '不适用' THEN 1 ELSE 0 END) as not_applicable,
            SUM(CASE WHEN ai.is_key = 1 AND acs.status = '符合' THEN 1 ELSE 0 END) as key_compliant,
            SUM(CASE WHEN acs.compliance_rate >= 90 THEN 1 ELSE 0 END) as excellent_count
        FROM t_quota_acc_ind ai
        JOIN t_quota_acc_sec ase ON ase.id = ai.section_id
        JOIN t_quota_acc_chap ac ON ac.id = ase.chapter_id
        LEFT JOIN t_quota_acc_score acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        """

# 章节统计
ACCREDITATION_CHAPTER_STATS = """
        SELECT
            ac.id, ac.chapter_number, ac.chapter_name, ac.part,
            COUNT(DISTINCT ai.id) as total_indicators,
            SUM(CASE WHEN ai.is_key = 1 THEN 1 ELSE 0 END) as key_indicators,
            ROUND(AVG(acs.compliance_rate), 1) as avg_rate,
            SUM(CASE WHEN acs.status = '符合' THEN 1 ELSE 0 END) as compliant,
            SUM(CASE WHEN acs.status = '基本符合' THEN 1 ELSE 0 END) as partial,
            SUM(CASE WHEN acs.status = '不符合' THEN 1 ELSE 0 END) as noncompliant
        FROM t_quota_acc_chap ac
        LEFT JOIN t_quota_acc_sec ase ON ase.chapter_id = ac.id
        LEFT JOIN t_quota_acc_ind ai ON ai.section_id = ase.id
        LEFT JOIN t_quota_acc_score acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        GROUP BY ac.id, ac.chapter_number, ac.chapter_name, ac.part
        ORDER BY ac.sort_order
        """

# 专业类别统计（Top 8）
ACCREDITATION_CATEGORY_TOP = """
        SELECT
            ai.category,
            COUNT(DISTINCT ai.id) as total,
            ROUND(AVG(acs.compliance_rate), 1) as avg_rate,
            SUM(CASE WHEN acs.status = '符合' THEN 1 ELSE 0 END) as compliant
        FROM t_quota_acc_ind ai
        LEFT JOIN t_quota_acc_score acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        WHERE ai.category IS NOT NULL
        GROUP BY ai.category
        ORDER BY avg_rate DESC
        LIMIT 8
        """

# 评审结果分布
ACCREDITATION_SCORE_STATUS_DIST = """
        SELECT acs.status, COUNT(*) as count
        FROM t_quota_acc_score acs
        WHERE acs.is_deleted = 0
        GROUP BY acs.status
        ORDER BY count DESC
        """

# 章节-小节-指标树（平铺行，service 组树）
ACCREDITATION_CHAPTER_TREE = """
        SELECT ac.id, ac.part, ac.chapter_number, ac.chapter_name, ac.description,
               ase.id as section_id, ase.section_number, ase.section_name,
               ase.description as section_desc,
               ai.id as indicator_id, ai.indicator_code, ai.indicator_name,
               ai.category, ai.requirement, ai.target_value, ai.unit, ai.is_key
        FROM t_quota_acc_chap ac
        LEFT JOIN t_quota_acc_sec ase ON ase.chapter_id = ac.id
        LEFT JOIN t_quota_acc_ind ai ON ai.section_id = ase.id
        ORDER BY ac.sort_order, ase.sort_order, ai.sort_order
        """

# 小节指标详情（含评分）
ACCREDITATION_SECTION_INDICATORS = """
        SELECT
            ai.id, ai.indicator_code, ai.indicator_name, ai.category,
            ai.requirement, ai.target_value, ai.unit, ai.is_key,
            COALESCE(acs.compliance_rate, 0) as compliance_rate,
            COALESCE(acs.status, '未评审') as status,
            COALESCE(acs.evaluator, '') as evaluator,
            COALESCE(acs.eval_date, '') as eval_date,
            COALESCE(acs.evidence, '') as evidence,
            COALESCE(acs.issues, '') as issues
        FROM t_quota_acc_ind ai
        LEFT JOIN t_quota_acc_score acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        WHERE ai.section_id = $1
        ORDER BY ai.sort_order
        """

# 指标存在性校验（P0-E：写入评分前校验，杜绝孤儿评分行）
ACCREDITATION_INDICATOR_EXISTS = "SELECT id FROM t_quota_acc_ind WHERE id = $1 AND is_deleted = 0"

# 评分 upsert（P0-E：ON DUP 分支附带 is_deleted = 0，命中软删行时复活；
# id = LAST_INSERT_ID(id) 让 insert() 返回最新行 id）
ACCREDITATION_SCORE_UPSERT = """
        INSERT INTO t_quota_acc_score (
            indicator_id, compliance_rate, status, evaluator, evidence, issues, updated_by
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON DUPLICATE KEY UPDATE
            compliance_rate = VALUES(compliance_rate),
            status = VALUES(status),
            evaluator = VALUES(evaluator),
            evidence = VALUES(evidence),
            issues = VALUES(issues),
            updated_by = VALUES(updated_by),
            is_deleted = 0,
            updated_at = NOW(), id = LAST_INSERT_ID(id)
        """
