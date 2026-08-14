-- sql/init/08-supervision-incident.sql
-- 质量安全模块：督导检查 + 不良事件 + 医德医风（第3轮新增）

-- =====================================================
-- 1. supervision_plan 督导计划表
-- =====================================================
CREATE TABLE IF NOT EXISTS supervision_plan (
    id              BIGSERIAL PRIMARY KEY,
    plan_name       VARCHAR(128) NOT NULL,
    check_type      VARCHAR(32)  NOT NULL,          -- handover/rounds_tier3/difficult_case/preop_discussion/death_discussion
    frequency       VARCHAR(16)  NOT NULL DEFAULT 'weekly',  -- daily/weekly/monthly/one_time
    start_date      DATE        NOT NULL,
    end_date        DATE,
    target_dept_ids JSONB,                           -- 目标科室ID列表，null=全院
    inspector_ids   JSONB,                           -- 检查人ID列表
    status          SMALLINT    NOT NULL DEFAULT 1,  -- 1启用 0停用
    created_by      BIGINT      REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT    DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_supervision_plan_type ON supervision_plan(check_type, status);
CREATE INDEX IF NOT EXISTS idx_supervision_plan_dept ON supervision_plan USING GIN(target_dept_ids);

COMMENT ON TABLE supervision_plan IS '督导计划表';
COMMENT ON COLUMN supervision_plan.check_type IS 'handover=交接班 rounds_tier3=三级查房 difficult_case=疑难病例 preop_discussion=术前讨论 death_discussion=死亡病例讨论';
COMMENT ON COLUMN supervision_plan.frequency IS 'daily=每日 weekly=每周 monthly=每月 one_time=一次性';

-- =====================================================
-- 2. supervision_record 督导检查记录表
-- =====================================================
CREATE TABLE IF NOT EXISTS supervision_record (
    id                      BIGSERIAL PRIMARY KEY,
    plan_id                 BIGINT       REFERENCES supervision_plan(id),
    physician_id            BIGINT       REFERENCES physician(id),
    dept_id                 BIGINT       REFERENCES department(id),
    check_type              VARCHAR(32)  NOT NULL,
    check_date              DATE        NOT NULL,
    status                  SMALLINT     NOT NULL DEFAULT 0,  -- 0待执行 1执行中 2待整改 3已整改 4已归档
    result                  SMALLINT,                           -- 1合格 2不合格 3部分合格
    issue_desc              TEXT,
    rectification_deadline  DATE,
    rectification_result    TEXT,
    rectification_file      VARCHAR(128),
    rectified_at            TIMESTAMPTZ,
    inspector_id            BIGINT       REFERENCES sys_user(id),
    created_by              BIGINT,
    updated_by              BIGINT,
    created_at              TIMESTAMPTZ DEFAULT NOW(),
    updated_at              TIMESTAMPTZ DEFAULT NOW(),
    is_deleted              SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_super_plan ON supervision_record(plan_id);
CREATE INDEX IF NOT EXISTS idx_super_dept_date ON supervision_record(dept_id, check_date);
CREATE INDEX IF NOT EXISTS idx_super_status ON supervision_record(status, rectification_deadline) WHERE is_deleted = 0;
CREATE INDEX IF NOT EXISTS idx_super_physician ON supervision_record(physician_id, check_date);

COMMENT ON TABLE supervision_record IS '督导检查记录表';
COMMENT ON COLUMN supervision_record.status IS '0=待执行 1=执行中 2=待整改 3=已整改 4=已归档';
COMMENT ON COLUMN supervision_record.result IS '1=合格 2=不合格 3=部分合格';

-- =====================================================
-- 3. incident_report 不良事件表
-- =====================================================
CREATE TABLE IF NOT EXISTS incident_report (
    id                  BIGSERIAL PRIMARY KEY,
    report_no           VARCHAR(32)  UNIQUE NOT NULL,
    reporter_id         BIGINT       NOT NULL,       -- 匿名时为 -1
    physician_id        BIGINT,
    dept_id             BIGINT       NOT NULL,
    incident_type       VARCHAR(32)  NOT NULL,       -- medication/surgery/transfusion/fall/infection/safety/equipment/environment/other
    incident_level      SMALLINT     NOT NULL,       -- 1I级 2II级 3III级 4IV级
    occur_time          TIMESTAMPTZ NOT NULL,
    description         TEXT        NOT NULL,
    patient_influence   TEXT,
    immediate_measure   TEXT,
    status              SMALLINT     NOT NULL DEFAULT 0,  -- 0已上报 1调查中 2待整改 3已整改 4已归档
    investigator_id     BIGINT,
    investigation_result TEXT,
    root_cause          TEXT,
    rectification_plan  TEXT,
    rectified_at        TIMESTAMPTZ,
    is_anonymous        SMALLINT   DEFAULT 0,
    created_by          BIGINT,
    updated_by          BIGINT,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    is_deleted          SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_incident_dept_type ON incident_report(dept_id, incident_type);
CREATE INDEX IF NOT EXISTS idx_incident_level_time ON incident_report(incident_level, occur_time);
CREATE INDEX IF NOT EXISTS idx_incident_status ON incident_report(status, created_at);

COMMENT ON TABLE incident_report IS '不良事件上报表';
COMMENT ON COLUMN incident_report.incident_level IS '1=I级(警告) 2=II级(不良) 3=III级(未遂) 4=IV级(隐患)';
COMMENT ON COLUMN incident_report.status IS '0=已上报 1=调查中 2=待整改 3=已整改 4=已归档';

-- =====================================================
-- 4. incident_investigation 不良事件调查表
-- =====================================================
CREATE TABLE IF NOT EXISTS incident_investigation (
    id              BIGSERIAL PRIMARY KEY,
    report_id       BIGINT       NOT NULL REFERENCES incident_report(id),
    investigator_id BIGINT       REFERENCES sys_user(id),
    investigation_date TIMESTAMPTZ,
    investigation_result TEXT,
    root_cause_analysis TEXT,
    rectification_plan  TEXT,
    rectification_deadline DATE,
    status          SMALLINT     NOT NULL DEFAULT 0,  -- 0进行中 1已完成
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_investigation_report ON incident_investigation(report_id);

COMMENT ON TABLE incident_investigation IS '不良事件调查记录表';

-- =====================================================
-- 5. virtue_log 医德医风登记表
-- =====================================================
CREATE TABLE IF NOT EXISTS virtue_log (
    id              BIGSERIAL PRIMARY KEY,
    physician_id    BIGINT       NOT NULL REFERENCES physician(id),
    dept_id         BIGINT       REFERENCES department(id),
    event_type      VARCHAR(32)  NOT NULL,  -- banner/thank_letter/refuse_red_envelope/complaint
    event_date      DATE        NOT NULL,
    description     TEXT,
    file_path       VARCHAR(128),
    reported_by     BIGINT       REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_virtue_physician ON virtue_log(physician_id, event_type);
CREATE INDEX IF NOT EXISTS idx_virtue_dept_date ON virtue_log(dept_id, event_date);

COMMENT ON TABLE virtue_log IS '医德医风登记表';
COMMENT ON COLUMN virtue_log.event_type IS 'banner=锦旗 thank_letter=感谢信 refuse_red_envelope=拒收红包 complaint=投诉';

-- =====================================================
-- 6. 序列：不良事件编号生成
-- =====================================================
CREATE SEQUENCE IF NOT EXISTS seq_incident_no START WITH 1 INCREMENT BY 1;

-- =====================================================
-- 7. 函数：fn_generate_incident_no
--    格式: INC-YYYYMMDD-NNNN
-- =====================================================
CREATE OR REPLACE FUNCTION fn_generate_incident_no()
RETURNS VARCHAR AS $$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
    v_no       VARCHAR(32);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_incident_no')::TEXT), 4, '0') INTO v_seq;
    v_no := 'INC-' || v_date_str || '-' || v_seq;
    RETURN v_no;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =====================================================
-- 8. 种子数据：督导计划
-- =====================================================
INSERT INTO supervision_plan (plan_name, check_type, frequency, start_date, status, created_by)
SELECT '2026年交接班制度督导检查', 'handover',     'daily',   '2026-01-01', 1, NULL
WHERE NOT EXISTS (SELECT 1 FROM supervision_plan WHERE plan_name = '2026年交接班制度督导检查');

INSERT INTO supervision_plan (plan_name, check_type, frequency, start_date, status, created_by)
SELECT '2026年三级查房督导检查',   'rounds_tier3', 'weekly',  '2026-01-01', 1, NULL
WHERE NOT EXISTS (SELECT 1 FROM supervision_plan WHERE plan_name = '2026年三级查房督导检查');

INSERT INTO supervision_plan (plan_name, check_type, frequency, start_date, status, created_by)
SELECT '2026年疑难病例讨论检查',   'difficult_case','monthly', '2026-01-01', 1, NULL
WHERE NOT EXISTS (SELECT 1 FROM supervision_plan WHERE plan_name = '2026年疑难病例讨论检查');

-- =====================================================
-- 9. 种子数据：新增权限（sys_permission）
-- =====================================================
INSERT INTO sys_permission (perm_code, perm_name, module, sort_order)
VALUES
    ('supervision:read',          '督导查询',     'supervision', 1),
    ('supervision:plan:create',   '督导计划创建', 'supervision', 2),
    ('supervision:execute',       '督导执行',     'supervision', 3),
    ('supervision:rectify',       '督导整改',     'supervision', 4),
    ('supervision:verify',        '督导复核',     'supervision', 5),
    ('incident:read',             '不良事件查询', 'incident',    1),
    ('incident:report',           '不良事件上报', 'incident',    2),
    ('incident:investigate',      '不良事件调查', 'incident',    3),
    ('incident:rectify',          '不良事件整改', 'incident',    4),
    ('virtue:read',               '医德医风查询', 'virtue',      1),
    ('virtue:write',              '医德医风登记', 'virtue',      2)
ON CONFLICT (perm_code) DO NOTHING;

-- 给管理员角色（id=1）分配全部质量安全权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 1, p.id FROM sys_permission p
WHERE p.perm_code IN (
    'supervision:read','supervision:plan:create','supervision:execute','supervision:rectify','supervision:verify',
    'incident:read','incident:report','incident:investigate','incident:rectify',
    'virtue:read','virtue:write'
) AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 给医务专员角色（id=3）分配督导执行+不良事件+医德医风权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 3, p.id FROM sys_permission p
WHERE p.perm_code IN (
    'supervision:read','supervision:execute','supervision:rectify',
    'incident:read','incident:report','incident:investigate','incident:rectify',
    'virtue:read','virtue:write'
) AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- =====================================================
-- 10. 触发器：updated_at 自动维护 + 审计日志（复用第1轮函数）
-- =====================================================
DROP TRIGGER IF EXISTS trg_supervision_plan_updated_at ON supervision_plan;
CREATE TRIGGER trg_supervision_plan_updated_at
    BEFORE UPDATE ON supervision_plan FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_supervision_record_updated_at ON supervision_record;
CREATE TRIGGER trg_supervision_record_updated_at
    BEFORE UPDATE ON supervision_record FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_incident_report_updated_at ON incident_report;
CREATE TRIGGER trg_incident_report_updated_at
    BEFORE UPDATE ON incident_report FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_incident_investigation_updated_at ON incident_investigation;
CREATE TRIGGER trg_incident_investigation_updated_at
    BEFORE UPDATE ON incident_investigation FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_audit_supervision_plan ON supervision_plan;
CREATE TRIGGER trg_audit_supervision_plan
    AFTER INSERT OR UPDATE OR DELETE ON supervision_plan
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_supervision_record ON supervision_record;
CREATE TRIGGER trg_audit_supervision_record
    AFTER INSERT OR UPDATE OR DELETE ON supervision_record
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_incident_report ON incident_report;
CREATE TRIGGER trg_audit_incident_report
    AFTER INSERT OR UPDATE OR DELETE ON incident_report
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_virtue_log ON virtue_log;
CREATE TRIGGER trg_audit_virtue_log
    AFTER INSERT OR UPDATE OR DELETE ON virtue_log
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- incident_investigation 审计触发器（补充，确保全链路审计）
DROP TRIGGER IF EXISTS trg_audit_incident_investigation ON incident_investigation;
CREATE TRIGGER trg_audit_incident_investigation
    AFTER INSERT OR UPDATE OR DELETE ON incident_investigation
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
