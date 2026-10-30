"""满意度调查相关 SQL 查询。

表：t_admin_survey, t_admin_survey_resp
"""
from __future__ import annotations

from typing import Any

QUERY_LIST = """
SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
       s.target_dept_id, s.target_physician_id,
       s.question_json, s.start_date, s.end_date,
       s.anonymity, s.status, s.response_count,
       u.real_name AS creator_name,
       d.dept_name AS target_dept_name,
       p.name AS target_physician_name
FROM t_admin_survey s
LEFT JOIN `public`.`sys_user` u ON s.created_by = u.id
LEFT JOIN `public`.`department` d ON s.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
WHERE s.is_deleted = 0
"""

QUERY_COUNT = "SELECT COUNT(*) FROM t_admin_survey WHERE is_deleted = 0"

QUERY_BY_ID = """
SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
       s.target_dept_id, s.target_physician_id,
       s.question_json, s.start_date, s.end_date,
       s.anonymity, s.status, s.response_count,
       u.real_name AS creator_name,
       d.dept_name AS target_dept_name,
       p.name AS target_physician_name
FROM t_admin_survey s
LEFT JOIN `public`.`sys_user` u ON s.created_by = u.id
LEFT JOIN `public`.`department` d ON s.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
WHERE s.id = $1 AND s.is_deleted = 0
"""

QUERY_STATISTICS = """
SELECT q.order_num,
       q.question_text,
       q.question_type,
       q.options,
       q.weight,
       -- t_admin_survey_resp 没有 answer_value 列：每份答卷把各题得分放在 answers JSON
       -- （键为题序），所以取分值要从 answers 里按 order_num 抽出来再转数值
       AVG(CAST(JSON_UNQUOTE(JSON_EXTRACT(r.answers, CONCAT('$.\"', q.order_num, '\"'))) AS DECIMAL(10, 2))) AS avg_score,
       COUNT(r.id) AS answer_count,
       -- PG 侧是 jsonb_object_agg(...) FILTER (WHERE question_type = 'radio')，
       -- 而 JOIN 已把行限定成 slider，聚合组恒空 → 结果一直是 NULL，这里照搬
       CAST(NULL AS JSON) AS distribution,
       JSON_OBJECT(
           'avg', ROUND(AVG(CAST(JSON_UNQUOTE(JSON_EXTRACT(r.answers, CONCAT('$.\"', q.order_num, '\"'))) AS DECIMAL(10, 2))), 2),
           'count', COUNT(r.id)
       ) AS summary
FROM t_admin_survey s
JOIN JSON_TABLE(s.question_json, '$[*]' COLUMNS (
        order_num FOR ORDINALITY,
        question_text VARCHAR(512) PATH '$.question_text',
        question_type VARCHAR(32) PATH '$.question_type',
        options JSON PATH '$.options',
        weight DECIMAL(10, 2) PATH '$.weight'
     )) AS q ON q.question_type = 'slider'
JOIN t_admin_survey_resp r ON r.survey_id = s.id AND r.is_deleted = 0
    AND JSON_UNQUOTE(JSON_EXTRACT(r.answers, CONCAT('$.\"', q.order_num, '\"'))) IS NOT NULL
WHERE s.id = $1 AND s.is_deleted = 0
GROUP BY q.order_num, q.question_text, q.question_type, q.options, q.weight
ORDER BY q.order_num
"""

# =====================================================
# 服务层（survey_service）集中语句
# =====================================================
SURVEY_COUNT = "SELECT COUNT(*) FROM t_admin_survey s WHERE %(where)s"

SURVEY_PAGE_LIST = """
SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
       s.target_dept_id, s.target_physician_id,
       s.start_date, s.end_date, s.anonymity, s.status, s.response_count,
       s.created_at,
       u.real_name AS creator_name,
       d.dept_name AS target_dept_name,
       p.name AS target_physician_name
FROM t_admin_survey s
LEFT JOIN `public`.`sys_user` u ON s.created_by = u.id
LEFT JOIN `public`.`department` d ON s.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
WHERE %(where)s
ORDER BY s.created_at DESC
LIMIT $%(limit_idx)s OFFSET $%(offset_idx)s
"""

SURVEY_CODE_GENERATE = "SELECT `public`.`fn_generate_survey_code`()"

# start/end_date 表层 NOT NULL：缺省当天起 30 天；datetime 统一截断为 date
SURVEY_INSERT = """
INSERT INTO t_admin_survey (
    survey_code, survey_name, survey_type, description,
    question_json, start_date, end_date,
    anonymity, status, created_by, updated_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 0, $9, $9)
"""

SURVEY_PUBLISH_GET = """
SELECT id, status, survey_name, question_json, start_date, end_date
FROM t_admin_survey WHERE id = $1 AND is_deleted = 0
"""

# P1-5：并发发布乐观锁——仅草稿(0)可发布
SURVEY_PUBLISH_UPDATE = """
UPDATE t_admin_survey
SET status = 1, updated_by = $2, updated_at = NOW()
WHERE id = $1 AND status = 0 AND is_deleted = 0
"""

SURVEY_DETAIL_GET = """
SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
       s.description, s.target_dept_id, s.target_physician_id,
       s.question_json, s.start_date, s.end_date,
       s.anonymity, s.status, s.response_count,
       s.created_at, s.updated_at,
       u.real_name AS creator_name,
       d.dept_name AS target_dept_name,
       p.name AS target_physician_name
FROM t_admin_survey s
LEFT JOIN `public`.`sys_user` u ON s.created_by = u.id
LEFT JOIN `public`.`department` d ON s.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN t_admin_physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
WHERE s.id = $1 AND s.is_deleted = 0
"""

SURVEY_STATUS_GET = "SELECT id, status FROM t_admin_survey WHERE id = $1 AND is_deleted = 0"

SURVEY_SOFT_DELETE = """
UPDATE t_admin_survey
SET is_deleted = 1, updated_by = $2, updated_at = NOW()
WHERE id = $1
"""

SURVEY_SUBMIT_GET = """
SELECT id, status, start_date, end_date
FROM t_admin_survey
WHERE id = $1 AND is_deleted = 0
"""

SURVEY_RESP_INSERT = """
INSERT INTO t_admin_survey_resp (
    survey_id, respondent_name, respondent_dept_id,
    respondent_physician_id, answers, overall_rating, comment, submitted_at
) VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
"""

SURVEY_RESP_COUNT_INC = "UPDATE t_admin_survey SET response_count = response_count + 1 WHERE id = $1"

SURVEY_STAT_HEAD_GET = """
SELECT s.id, s.survey_name, s.question_json, s.survey_type
FROM t_admin_survey s
WHERE s.id = $1 AND s.is_deleted = 0
"""

# P3-④：一次性取回全部答卷，替代逐题 JSON_EXTRACT 查询（原实现每题 1 查，N+1）
SURVEY_RESP_ANSWERS_LIST = """
SELECT answers FROM t_admin_survey_resp
WHERE survey_id = $1 AND is_deleted = 0 AND answers IS NOT NULL
"""

SURVEY_RESP_TOTAL = "SELECT COUNT(*) FROM t_admin_survey_resp WHERE survey_id = $1 AND is_deleted = 0"


def build_page_filter(survey_type: str | None = None,
                      status: int | None = None) -> tuple[str, list[Any]]:
    """构造问卷分页查询 WHERE 条件与有序参数。

    Args:
        survey_type: 问卷类型，真值时过滤。
        status: 问卷状态，非 None 时过滤。

    Returns:
        (where 条件串（不含 WHERE 关键字，以 s.is_deleted = 0 开头）, 有序参数列表)；
        占位符编号从 $1 起自增。
    """
    where_clauses: list[str] = ["s.is_deleted = 0"]
    params: list[Any] = []

    if survey_type:
        params.append(survey_type)
        where_clauses.append(f"s.survey_type = ${len(params)}")
    if status is not None:
        params.append(status)
        where_clauses.append(f"s.status = ${len(params)}")

    return " AND ".join(where_clauses), params


def count_sql(where: str) -> str:
    """渲染问卷计数 SQL。

    Args:
        where: build_page_filter 返回的条件串。

    Returns:
        完整计数控参数化 SQL。
    """
    return SURVEY_COUNT % {"where": where}


def list_sql(where: str, limit_idx: int, offset_idx: int) -> str:
    """渲染问卷分页列表 SQL。

    Args:
        where: build_page_filter 返回的条件串。
        limit_idx: LIMIT 占位符编号（= 过滤参数个数 + 1）。
        offset_idx: OFFSET 占位符编号（= 过滤参数个数 + 2）。

    Returns:
        完整分页参数化 SQL。
    """
    return SURVEY_PAGE_LIST % {"where": where, "limit_idx": limit_idx, "offset_idx": offset_idx}
