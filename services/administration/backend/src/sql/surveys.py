"""满意度调查相关 SQL 查询。

表：satisfaction_survey, satisfaction_response
"""
from __future__ import annotations

QUERY_LIST = """
SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
       s.target_dept_id, s.target_physician_id,
       s.question_json, s.start_date, s.end_date,
       s.anonymity, s.status, s.response_count,
       u.real_name AS creator_name,
       d.dept_name AS target_dept_name,
       p.name AS target_physician_name
FROM satisfaction_survey s
LEFT JOIN sys_user u ON s.created_by = u.id
LEFT JOIN department d ON s.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
WHERE s.is_deleted = 0
"""

QUERY_COUNT = "SELECT COUNT(*) FROM satisfaction_survey WHERE is_deleted = 0"

QUERY_BY_ID = """
SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
       s.target_dept_id, s.target_physician_id,
       s.question_json, s.start_date, s.end_date,
       s.anonymity, s.status, s.response_count,
       u.real_name AS creator_name,
       d.dept_name AS target_dept_name,
       p.name AS target_physician_name
FROM satisfaction_survey s
LEFT JOIN sys_user u ON s.created_by = u.id
LEFT JOIN department d ON s.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
WHERE s.id = $1 AND s.is_deleted = 0
"""

QUERY_STATISTICS = """
SELECT q.order_num,
       q.question_text,
       q.question_type,
       q.options,
       q.weight,
       AVG(r.answer_value::numeric) AS avg_score,
       COUNT(r.id) AS answer_count,
       jsonb_object_agg(
           CASE WHEN q.question_type = 'radio' THEN r.answer_value::text ELSE 'avg' END,
           COUNT(*)::text
       ) FILTER (WHERE q.question_type = 'radio') AS distribution,
       jsonb_build_object(
           'avg', ROUND(AVG(r.answer_value)::numeric, 2),
           'count', COUNT(r.id)
       ) AS summary
FROM satisfaction_survey s
JOIN jsonb_array_elements(s.question_json) WITH ORDINALITY AS q(item, order_num)
    ON q.item->>'question_type' = 'slider'
JOIN satisfaction_response r ON r.survey_id = s.id AND r.is_deleted = 0
    AND r.answers->>q.order_num::text IS NOT NULL
WHERE s.id = $1 AND s.is_deleted = 0
GROUP BY q.order_num, q.question_text, q.question_type, q.options, q.weight
ORDER BY q.order_num
"""
