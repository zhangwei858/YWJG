-- sql/init/10-quality-dashboard.sql
-- 第5轮：质量分析看板 + Dashboard（指标定义/指标数据/物化视图）

-- =====================================================
-- 1. quality_indicator 质量指标定义表
-- =====================================================
CREATE TABLE IF NOT EXISTS quality_indicator (
    id              BIGSERIAL PRIMARY KEY,
    indicator_code  VARCHAR(32)  UNIQUE NOT NULL,
    indicator_name  VARCHAR(128) NOT NULL,
    category        VARCHAR(32)  NOT NULL,                  -- supervision/incident/credential/surgery/consultation
    formula         TEXT        NOT NULL,                    -- 指标计算公式描述
    data_source     VARCHAR(64),                             -- 数据来源表
    target_value    NUMERIC(10,2),                           -- 目标值
    threshold_low   NUMERIC(10,2),                           -- 预警下限
    threshold_high  NUMERIC(10,2),                           -- 预警上限
    unit            VARCHAR(16),                             -- 单位：% / 次 / 例
    refresh_cycle   VARCHAR(16) NOT NULL DEFAULT 'monthly',  -- daily/weekly/monthly
    is_active       SMALLINT    NOT NULL DEFAULT 1,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT    DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_quality_indicator_category ON quality_indicator(category, is_active);

COMMENT ON TABLE quality_indicator IS '质量指标定义表';
COMMENT ON COLUMN quality_indicator.category IS 'supervision=督导 incident=不良事件 credential=资质 surgery=手术 consultation=会诊';
COMMENT ON COLUMN quality_indicator.refresh_cycle IS 'daily/weekly/monthly';

-- =====================================================
-- 2. quality_data 质量指标数据表
-- =====================================================
CREATE TABLE IF NOT EXISTS quality_data (
    id              BIGSERIAL PRIMARY KEY,
    indicator_code  VARCHAR(32)  NOT NULL REFERENCES quality_indicator(indicator_code),
    dept_id         BIGINT       REFERENCES department(id),
    period_start    DATE        NOT NULL,
    period_end      DATE        NOT NULL,
    value           NUMERIC(10,2) NOT NULL,
    unit            VARCHAR(16),
    source_note     TEXT,
    created_by      BIGINT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT    DEFAULT 0,
    UNIQUE(indicator_code, dept_id, period_start)
);

CREATE INDEX IF NOT EXISTS idx_quality_data_indicator ON quality_data(indicator_code, period_start DESC);
CREATE INDEX IF NOT EXISTS idx_quality_data_dept ON quality_data(dept_id, indicator_code, period_start);

COMMENT ON TABLE quality_data IS '质量指标数据表';

-- =====================================================
-- 3. 物化视图：月度趋势
-- =====================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_quality_trend_monthly AS
SELECT
    qd.indicator_code,
    qd.dept_id,
    DATE_TRUNC('month', qd.period_start) AS month,
    AVG(qd.value) AS avg_value,
    MAX(qd.value) AS max_value,
    MIN(qd.value) AS min_value
FROM quality_data qd
WHERE qd.is_deleted = 0
GROUP BY qd.indicator_code, qd.dept_id, DATE_TRUNC('month', qd.period_start)
WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_quality_trend_unique
    ON mv_quality_trend_monthly (indicator_code, dept_id, month);

COMMENT ON MATERIALIZED VIEW mv_quality_trend_monthly IS '质量指标月度趋势物化视图';

-- =====================================================
-- 4. 触发器：updated_at 自动维护 + 审计日志
-- =====================================================
DROP TRIGGER IF EXISTS trg_quality_indicator_updated_at ON quality_indicator;
CREATE TRIGGER trg_quality_indicator_updated_at
    BEFORE UPDATE ON quality_indicator FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_quality_data_updated_at ON quality_data;
CREATE TRIGGER trg_quality_data_updated_at
    BEFORE UPDATE ON quality_data FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_audit_quality_indicator ON quality_indicator;
CREATE TRIGGER trg_audit_quality_indicator
    AFTER INSERT OR UPDATE OR DELETE ON quality_indicator
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_quality_data ON quality_data;
CREATE TRIGGER trg_audit_quality_data
    AFTER INSERT OR UPDATE OR DELETE ON quality_data
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- =====================================================
-- 5. 种子数据：5条质量指标定义
-- =====================================================
INSERT INTO quality_indicator (indicator_code, indicator_name, category, formula, target_value, threshold_low, threshold_high, unit, refresh_cycle)
VALUES
    ('SUP_PASS_RATE',    '督导检查合格率',   'supervision',  '合格记录数/总记录数*100',   90.00, 80.00, NULL,  '%', 'monthly'),
    ('INC_REPORT_RATE',  '不良事件上报率',   'incident',     '上报事件数/医师数*100',     80.00, 60.00, NULL,  '%', 'monthly'),
    ('CRE_EXPIRY_RATE',  '资质过期率',       'credential',   '过期资质数/总有效资质数*100', 5.00,  NULL,  10.00, '%', 'monthly'),
    ('SURG_LEVEL4_RATIO','四级手术占比',     'surgery',      '四级手术数/总手术数*100',   NULL,  NULL,  20.00, '%', 'monthly'),
    ('CONSL_RATE',       '会诊响应率',       'consultation', '按时完成会诊数/总申请数*100', 95.00, 85.00, NULL,  '%', 'monthly')
ON CONFLICT (indicator_code) DO NOTHING;

-- =====================================================
-- 6. 种子数据：示例指标数据（最近3个月，覆盖5个指标）
-- =====================================================
INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
SELECT 'SUP_PASS_RATE', NULL, DATE_TRUNC('month', CURRENT_DATE - INTERVAL '2 months')::date,
       (DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month') - INTERVAL '1 day')::date,
       88.50, '%', '2026年6月督导检查合格率', 1
WHERE NOT EXISTS (SELECT 1 FROM quality_data WHERE indicator_code='SUP_PASS_RATE' AND period_start=DATE_TRUNC('month', CURRENT_DATE - INTERVAL '2 months')::date AND dept_id IS NULL);

INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
SELECT 'SUP_PASS_RATE', NULL, DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date,
       (DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 day')::date,
       91.20, '%', '2026年7月督导检查合格率', 1
WHERE NOT EXISTS (SELECT 1 FROM quality_data WHERE indicator_code='SUP_PASS_RATE' AND period_start=DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date AND dept_id IS NULL);

INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
SELECT 'INC_REPORT_RATE', NULL, DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date,
       (DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 day')::date,
       75.30, '%', '2026年7月不良事件上报率', 1
WHERE NOT EXISTS (SELECT 1 FROM quality_data WHERE indicator_code='INC_REPORT_RATE' AND period_start=DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date AND dept_id IS NULL);

INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
SELECT 'CRE_EXPIRY_RATE', NULL, DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date,
       (DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 day')::date,
       4.20, '%', '2026年7月资质过期率', 1
WHERE NOT EXISTS (SELECT 1 FROM quality_data WHERE indicator_code='CRE_EXPIRY_RATE' AND period_start=DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date AND dept_id IS NULL);

INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
SELECT 'CONSL_RATE', NULL, DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date,
       (DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 day')::date,
       96.80, '%', '2026年7月会诊响应率', 1
WHERE NOT EXISTS (SELECT 1 FROM quality_data WHERE indicator_code='CONSL_RATE' AND period_start=DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')::date AND dept_id IS NULL);

-- =====================================================
-- 7. 新增权限种子
-- =====================================================
INSERT INTO sys_permission (perm_code, perm_name, module, sort_order)
VALUES
    ('quality:read',  '质量指标查询', 'quality', 1),
    ('quality:write', '质量指标录入', 'quality', 2),
    ('dashboard:read', '工作台访问',  'dashboard', 1)
ON CONFLICT (perm_code) DO NOTHING;

-- 给管理员角色（id=1）分配质量+驾驶舱权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 1, p.id FROM sys_permission p
WHERE p.perm_code IN ('quality:read','quality:write','dashboard:read') AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 给医务专员角色（id=3）分配质量+驾驶舱权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 3, p.id FROM sys_permission p
WHERE p.perm_code IN ('quality:read','quality:write','dashboard:read') AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 给院领导角色（id=4 如存在）分配 quality:read + dashboard:read
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 4, p.id FROM sys_permission p
WHERE p.perm_code IN ('quality:read','dashboard:read') AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;
