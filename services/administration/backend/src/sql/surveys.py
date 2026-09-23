"""满意度调查相关 SQL 查询。

表：t_admin_survey, t_admin_survey_resp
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
