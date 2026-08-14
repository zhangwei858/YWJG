-- sql/init/03-views.sql
-- 视图定义

-- =====================================================
-- v_physician_profile 医师综合信息视图
-- =====================================================
CREATE OR REPLACE VIEW v_physician_profile AS
SELECT
    p.id, p.physician_code, p.name, p.gender, p.practitioner_no,
    p.title_name, p.title_code, p.practice_category, p.practice_scope,
    p.practice_location, p.photo_url,
    p.status AS physician_status, p.hire_date, p.leave_date,
    d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
    0 AS active_credential_count,
    (SELECT COUNT(*) FROM physician_title_log l
     WHERE l.physician_id = p.id
       AND EXTRACT(YEAR FROM l.created_at) = EXTRACT(YEAR FROM CURRENT_DATE)
       AND l.is_deleted = 0) AS title_change_count_this_year,
    p.created_at, p.updated_at
FROM physician p
LEFT JOIN department d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE p.is_deleted = 0;

-- =====================================================
-- v_dept_physician_summary 科室医师统计视图
-- =====================================================
CREATE OR REPLACE VIEW v_dept_physician_summary AS
SELECT
    d.id AS dept_id, d.dept_code, d.dept_name, d.category AS dept_category,
    d.parent_id AS parent_dept_id,
    (SELECT COUNT(*) FROM physician p
     WHERE p.dept_id = d.id AND p.status = 1 AND p.is_deleted = 0)
        AS active_physician_count,
    (SELECT COUNT(*) FROM physician p
     WHERE p.dept_id = d.id AND p.status = 1
       AND p.title_code IN ('071','072','073','081','082')
       AND p.is_deleted = 0) AS director_count,
    (SELECT COUNT(*) FROM physician p
     WHERE p.dept_id = d.id AND p.status = 1
       AND p.title_code IN ('061','062')
       AND p.is_deleted = 0) AS attending_count,
    (SELECT COUNT(*) FROM physician p
     WHERE p.dept_id = d.id AND p.status = 1
       AND p.title_code IN ('051','052','053')
       AND p.is_deleted = 0) AS resident_count
FROM department d WHERE d.is_deleted = 0;

-- =====================================================
-- v_credential_expiry_alert 资质到期预警视图（第2轮新增）
-- =====================================================
CREATE OR REPLACE VIEW v_credential_expiry_alert AS
SELECT
    c.id               AS credential_id,
    c.physician_id,
    p.name             AS physician_name,
    p.physician_code,
    d.dept_name,
    c.credential_type,
    c.credential_subtype,
    c.scope            AS credential_scope,
    c.expiry_date,
    c.effective_date,
    (c.expiry_date - CURRENT_DATE) AS days_remaining,
    CASE
        WHEN c.expiry_date < CURRENT_DATE THEN 0
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '7 days'  THEN 1
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '30 days' THEN 2
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '90 days' THEN 3
    END AS alert_level,
    CASE
        WHEN c.expiry_date < CURRENT_DATE THEN '已过期'
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '7 days'  THEN '紧急预警'
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '30 days' THEN '警告预警'
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '90 days' THEN '提醒预警'
    END AS alert_level_name
FROM credential c
JOIN physician p ON c.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN department d ON p.dept_id = d.id AND d.is_deleted = 0
WHERE c.status = 1
  AND c.is_deleted = 0
  AND c.expiry_date <= CURRENT_DATE + INTERVAL '90 days'
ORDER BY c.expiry_date ASC;
