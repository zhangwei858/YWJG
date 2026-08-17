"""培训考试中心原生 SQL。"""
from __future__ import annotations

# =====================================================
# 课程管理
# =====================================================
COURSE_INSERT = """
INSERT INTO t_admin_train_course (
    course_code, course_name, course_type, description, cover_image_url,
    duration_minutes, difficulty_level, max_enrollment, start_date, end_date,
    pass_score, status, created_by
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
RETURNING id, course_code, course_name, course_type, description, cover_image_url,
          duration_minutes, difficulty_level, max_enrollment, start_date, end_date,
          pass_score, status, created_at, updated_at
"""

COURSE_UPDATE = """
UPDATE t_admin_train_course
SET course_name=$2, course_type=$3, description=$4, cover_image_url=$5,
    duration_minutes=$6, difficulty_level=$7, max_enrollment=$8,
    start_date=$9, end_date=$10, pass_score=$11, status=$12,
    updated_by=$13, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
RETURNING id, course_code, course_name, course_type, description, cover_image_url,
          duration_minutes, difficulty_level, max_enrollment, start_date, end_date,
          pass_score, status, created_at, updated_at
"""

COURSE_DELETE = """
UPDATE t_admin_train_course SET is_deleted=1, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
"""

COURSE_GET = """
SELECT id, course_code, course_name, course_type, description, cover_image_url,
       duration_minutes, difficulty_level, max_enrollment, start_date, end_date,
       pass_score, status, created_by, created_at, updated_at
FROM t_admin_train_course
WHERE id=$1 AND is_deleted=0
"""

COURSE_LIST = """
SELECT c.id, c.course_code, c.course_name, c.course_type, c.description, c.cover_image_url,
       c.duration_minutes, c.difficulty_level, c.max_enrollment, c.start_date, c.end_date,
       c.pass_score, c.status, c.created_at, COUNT(q.id) AS question_count,
       COUNT(DISTINCT e.id) AS enrollment_count
FROM t_admin_train_course c
LEFT JOIN t_admin_train_q q ON q.course_id = c.id AND q.is_deleted = 0
LEFT JOIN t_admin_train_enroll e ON e.course_id = c.id AND e.is_deleted = 0
WHERE c.is_deleted = 0
  AND ($1::text IS NULL OR c.course_type = $1)
  AND ($2::integer IS NULL OR c.status = $2)
  AND ($3::text IS NULL OR c.course_name ILIKE '%' || $3 || '%')
GROUP BY c.id
ORDER BY c.created_at DESC
LIMIT $4 OFFSET $5
"""

COURSE_COUNT = """
SELECT COUNT(*) FROM t_admin_train_course
WHERE is_deleted = 0
  AND ($1::text IS NULL OR course_type = $1)
  AND ($2::integer IS NULL OR status = $2)
  AND ($3::text IS NULL OR course_name ILIKE '%' || $3 || '%')
"""

# =====================================================
# 题库管理
# =====================================================
QUESTION_INSERT = """
INSERT INTO t_admin_train_q (
    course_id, question_text, question_type, option_a, option_b, option_c, option_d,
    correct_answer, explanation, difficulty, sort_order
) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
RETURNING id, course_id, question_text, question_type, option_a, option_b, option_c, option_d,
          correct_answer, explanation, difficulty, sort_order, created_at
"""

QUESTION_UPDATE = """
UPDATE t_admin_train_q
SET question_text=$2, question_type=$3, option_a=$4, option_b=$5,
    option_c=$6, option_d=$7, correct_answer=$8, explanation=$9,
    difficulty=$10, sort_order=$11, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
RETURNING id, course_id, question_text, question_type, option_a, option_b, option_c, option_d,
          correct_answer, explanation, difficulty, sort_order, created_at
"""

QUESTION_DELETE = """
UPDATE t_admin_train_q SET is_deleted=1, updated_at=NOW()
WHERE id=$1 AND is_deleted=0
"""

QUESTION_GET = """
SELECT id, course_id, question_text, question_type, option_a, option_b, option_c, option_d,
       correct_answer, explanation, difficulty, sort_order, created_at
FROM t_admin_train_q
WHERE id=$1 AND is_deleted=0
"""

QUESTION_LIST_BY_COURSE = """
SELECT id, course_id, question_text, question_type, option_a, option_b, option_c, option_d,
       correct_answer, explanation, difficulty, sort_order, created_at
FROM t_admin_train_q
WHERE course_id=$1 AND is_deleted=0
ORDER BY sort_order, id
LIMIT $2 OFFSET $3
"""

QUESTION_COUNT_BY_COURSE = """
SELECT COUNT(*) FROM t_admin_train_q
WHERE course_id=$1 AND is_deleted=0
"""

# =====================================================
# 考试报名
# =====================================================
ENROLLMENT_INSERT = """
INSERT INTO t_admin_train_enroll (course_id, physician_id, status)
VALUES ($1, $2, 0)
ON CONFLICT (course_id, physician_id) DO NOTHING
RETURNING id, course_id, physician_id, enrolled_at, learn_progress, status
"""

ENROLLMENT_GET = """
SELECT id, course_id, physician_id, enrolled_at, learn_progress, status
FROM t_admin_train_enroll
WHERE course_id=$1 AND physician_id=$2 AND is_deleted=0
"""

# =====================================================
# 考试成绩
# =====================================================
EXAM_INSERT = """
INSERT INTO t_admin_train_exam (enrollment_id, exam_score, passed, submit_time, duration_seconds)
VALUES ($1, $2, $3, $4, $5)
RETURNING id, enrollment_id, exam_score, passed, submit_time, duration_seconds, created_at
"""

EXAM_GET = """
SELECT e.id, e.enrollment_id, e.exam_score, e.passed, e.submit_time,
       e.duration_seconds, c.course_name, p.name AS physician_name,
       p.physician_code
FROM t_admin_train_exam e
JOIN t_admin_train_enroll en ON e.enrollment_id = en.id
JOIN t_admin_train_course c ON en.course_id = c.id
JOIN t_admin_physician p ON en.physician_id = p.id
WHERE e.id=$1 AND e.is_deleted=0
"""

EXAM_LIST_BY_COURSE = """
SELECT e.id, e.enrollment_id, e.exam_score, e.passed, e.submit_time,
       e.duration_seconds, c.course_name, p.name AS physician_name,
       p.physician_code
FROM t_admin_train_exam e
JOIN t_admin_train_enroll en ON e.enrollment_id = en.id
JOIN t_admin_train_course c ON en.course_id = c.id
JOIN t_admin_physician p ON en.physician_id = p.id
WHERE e.is_deleted=0
  AND ($1::integer IS NULL OR en.course_id = $1)
  AND ($2::integer IS NULL OR en.physician_id = $2)
  AND ($3::integer IS NULL OR e.passed = $3)
ORDER BY e.created_at DESC
LIMIT $4 OFFSET $5
"""

EXAM_COUNT = """
SELECT COUNT(*) FROM t_admin_train_exam e
JOIN t_admin_train_enroll en ON e.enrollment_id = en.id
WHERE e.is_deleted=0
  AND ($1::integer IS NULL OR en.course_id = $1)
  AND ($2::integer IS NULL OR en.physician_id = $2)
  AND ($3::integer IS NULL OR e.passed = $3)
"""

EXAM_STATISTICS = """
SELECT
    COUNT(*) AS total,
    SUM(CASE WHEN passed = 1 THEN 1 ELSE 0 END) AS passed_count,
    SUM(CASE WHEN passed = 0 THEN 1 ELSE 0 END) AS failed_count,
    AVG(exam_score) AS avg_score
FROM t_admin_train_exam
WHERE is_deleted = 0
  AND ($1::integer IS NULL OR enrollment_id IN (
      SELECT id FROM t_admin_train_enroll WHERE course_id = $1
  ))
"""
