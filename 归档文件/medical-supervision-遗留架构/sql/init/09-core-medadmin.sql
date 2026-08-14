-- sql/init/09-core-medadmin.sql
-- 核心制度+医政管理模块：会诊/重大手术/排班/住院总/通知公告/制度文档（第4轮新增）

-- =====================================================
-- 1. consultation 会诊管理表
-- =====================================================
CREATE TABLE IF NOT EXISTS consultation (
    id                  BIGSERIAL PRIMARY KEY,
    consult_no          VARCHAR(32)  UNIQUE NOT NULL,
    type                VARCHAR(32)  NOT NULL,           -- internal/external/multidisciplinary
    apply_dept_id       BIGINT       NOT NULL REFERENCES department(id),
    applicant_id        BIGINT       NOT NULL REFERENCES sys_user(id),
    target_dept_id      BIGINT       REFERENCES department(id),
    target_physician_id BIGINT       REFERENCES physician(id),
    consult_reason      TEXT        NOT NULL,
    consult_type        VARCHAR(64),                     -- 急会诊/普通会诊
    required_time       TIMESTAMPTZ,
    status              SMALLINT     NOT NULL DEFAULT 0, -- 0待审批 1已同意 2已拒绝 3已完成 4已取消
    approve_comment     TEXT,
    consulted_at        TIMESTAMPTZ,
    consult_opinion     TEXT,                            -- 会诊意见
    sms_notified        SMALLINT     DEFAULT 0,          -- 短信通知状态
    created_by          BIGINT,
    updated_by          BIGINT,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    is_deleted          SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_consult_applicant ON consultation(applicant_id, status);
CREATE INDEX IF NOT EXISTS idx_consult_status ON consultation(status, created_at);
CREATE INDEX IF NOT EXISTS idx_consult_type ON consultation(type, status);

COMMENT ON TABLE consultation IS '会诊管理表';
COMMENT ON COLUMN consultation.type IS 'internal=院内 external=院外 multidisciplinary=多学科';
COMMENT ON COLUMN consultation.status IS '0=待审批 1=已同意 2=已拒绝 3=已完成 4=已取消';

-- =====================================================
-- 2. surgery_report 重大手术报告表
-- =====================================================
CREATE TABLE IF NOT EXISTS surgery_report (
    id              BIGSERIAL PRIMARY KEY,
    report_no       VARCHAR(32)  UNIQUE NOT NULL,
    physician_id    BIGINT       NOT NULL REFERENCES physician(id),
    dept_id         BIGINT       REFERENCES department(id),
    surgery_name    VARCHAR(128) NOT NULL,
    surgery_level   SMALLINT     NOT NULL,               -- 1-4级
    surgery_date    DATE        NOT NULL,
    anesthesiologist_id BIGINT  REFERENCES physician(id),
    assistant_ids   JSONB,
    report_reason   TEXT,
    status          SMALLINT     NOT NULL DEFAULT 0,     -- 0待审批 1已批准 2已拒绝 3已归档
    approve_comment TEXT,
    approved_by     BIGINT      REFERENCES sys_user(id),
    approved_at     TIMESTAMPTZ,
    created_by      BIGINT,
    updated_by      BIGINT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT    DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_surgery_physician ON surgery_report(physician_id, status);
CREATE INDEX IF NOT EXISTS idx_surgery_date ON surgery_report(surgery_date, status);

COMMENT ON TABLE surgery_report IS '重大手术报告表';
COMMENT ON COLUMN surgery_report.surgery_level IS '1=一级 2=二级 3=三级 4=四级';

-- =====================================================
-- 3. schedule 排班表
-- =====================================================
CREATE TABLE IF NOT EXISTS schedule (
    id              BIGSERIAL PRIMARY KEY,
    physician_id    BIGINT       NOT NULL REFERENCES physician(id),
    dept_id         BIGINT       REFERENCES department(id),
    schedule_date   DATE        NOT NULL,
    shift_type      VARCHAR(32)  NOT NULL,               -- morning/afternoon/night/oncall
    status          SMALLINT     NOT NULL DEFAULT 1,     -- 1正常 2替班 3请假
    substitute_id   BIGINT      REFERENCES physician(id),
    remark          VARCHAR(256),
    created_by      BIGINT,
    updated_by      BIGINT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT    DEFAULT 0,
    UNIQUE(physician_id, schedule_date, shift_type)
);

CREATE INDEX IF NOT EXISTS idx_schedule_date ON schedule(schedule_date, dept_id);
CREATE INDEX IF NOT EXISTS idx_schedule_physician ON schedule(physician_id, schedule_date);

COMMENT ON TABLE schedule IS '排班表';
COMMENT ON COLUMN schedule.shift_type IS 'morning=上午 afternoon=下午 night=夜班 oncall=值班';
COMMENT ON COLUMN schedule.status IS '1=正常 2=替班 3=请假';

-- =====================================================
-- 4. residency_total 住院总医师申请表
-- =====================================================
CREATE TABLE IF NOT EXISTS residency_total (
    id              BIGSERIAL PRIMARY KEY,
    physician_id    BIGINT       NOT NULL REFERENCES physician(id),
    dept_id         BIGINT       REFERENCES department(id),
    start_date      DATE        NOT NULL,
    end_date        DATE        NOT NULL,
    status          SMALLINT     NOT NULL DEFAULT 0,     -- 0待审批 1已批准 2已拒绝
    approve_comment TEXT,
    approved_by     BIGINT      REFERENCES sys_user(id),
    approved_at     TIMESTAMPTZ,
    created_by      BIGINT,
    updated_by      BIGINT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT    DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_residency_physician ON residency_total(physician_id, status);

COMMENT ON TABLE residency_total IS '住院总医师申请表';

-- =====================================================
-- 5. notice 通知公告表
-- =====================================================
CREATE TABLE IF NOT EXISTS notice (
    id              BIGSERIAL PRIMARY KEY,
    title           VARCHAR(256) NOT NULL,
    content         TEXT        NOT NULL,
    notice_type     VARCHAR(32)  NOT NULL DEFAULT 'general',  -- general/urgent/policy/red_header
    target_scope    VARCHAR(32)  NOT NULL DEFAULT 'all',    -- all/department/role
    target_dept_ids JSONB,
    target_role_codes JSONB,
    publisher_id    BIGINT       REFERENCES sys_user(id),
    published_at    TIMESTAMPTZ,
    status          SMALLINT     NOT NULL DEFAULT 1,        -- 1草稿 2已发布 3已撤回
    expire_date     DATE,
    read_count      INTEGER      NOT NULL DEFAULT 0,
    created_by      BIGINT,
    updated_by      BIGINT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT     DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_notice_status ON notice(status, published_at);
CREATE INDEX IF NOT EXISTS idx_notice_type ON notice(notice_type, status);

COMMENT ON TABLE notice IS '通知公告表';
COMMENT ON COLUMN notice.notice_type IS 'general=普通 urgent=紧急 policy=政策 red_header=红头文件';
COMMENT ON COLUMN notice.target_scope IS 'all=全员 department=指定科室 role=指定角色';

-- 已阅记录表
CREATE TABLE IF NOT EXISTS notice_read (
    id          BIGSERIAL PRIMARY KEY,
    notice_id   BIGINT       NOT NULL REFERENCES notice(id),
    user_id     BIGINT       NOT NULL REFERENCES sys_user(id),
    read_at     TIMESTAMPTZ  DEFAULT NOW(),
    is_deleted  SMALLINT     DEFAULT 0,
    UNIQUE(notice_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_notice_read_user ON notice_read(user_id, notice_id);

COMMENT ON TABLE notice_read IS '通知已阅记录表';

-- =====================================================
-- 6. policy_doc 制度文档表
-- =====================================================
CREATE TABLE IF NOT EXISTS policy_doc (
    id              BIGSERIAL PRIMARY KEY,
    doc_code        VARCHAR(32)  UNIQUE NOT NULL,
    category        VARCHAR(32)  NOT NULL,
    title           VARCHAR(256) NOT NULL,
    version         VARCHAR(16)  NOT NULL DEFAULT '1.0',
    content         TEXT,
    file_path       VARCHAR(256),
    publish_date    DATE,
    expire_date     DATE,
    is_active       SMALLINT     NOT NULL DEFAULT 1,
    publisher_id    BIGINT       REFERENCES sys_user(id),
    created_by      BIGINT,
    updated_by      BIGINT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_policy_category ON policy_doc(category, is_active);
CREATE INDEX IF NOT EXISTS idx_policy_title ON policy_doc(title);

COMMENT ON TABLE policy_doc IS '制度文档表';

-- =====================================================
-- 7. 序列：会诊编号 + 手术报告编号 + 制度文档编号
-- =====================================================
CREATE SEQUENCE IF NOT EXISTS seq_consultation_no START WITH 1 INCREMENT BY 1;
CREATE SEQUENCE IF NOT EXISTS seq_surgery_report_no START WITH 1 INCREMENT BY 1;

-- =====================================================
-- 8. 函数：fn_generate_consult_no / fn_generate_surgery_report_no
-- =====================================================
CREATE OR REPLACE FUNCTION fn_generate_consult_no()
RETURNS VARCHAR AS $$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_consultation_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'CON-' || v_date_str || '-' || v_seq;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION fn_generate_surgery_report_no()
RETURNS VARCHAR AS $$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_surgery_report_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'SRG-' || v_date_str || '-' || v_seq;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =====================================================
-- 9. 种子数据：新增权限（sys_permission）
-- =====================================================
INSERT INTO sys_permission (perm_code, perm_name, module, sort_order)
VALUES
    -- 会诊
    ('consultation:read',      '会诊查询',   'consultation', 1),
    ('consultation:apply',     '会诊申请',   'consultation', 2),
    ('consultation:approve',   '会诊审批',   'consultation', 3),
    ('consultation:complete',  '会诊完成',   'consultation', 4),
    -- 重大手术
    ('surgery:read',           '手术报告查询', 'surgery', 1),
    ('surgery:apply',          '手术报告提交', 'surgery', 2),
    ('surgery:approve',        '手术报告审批', 'surgery', 3),
    -- 排班
    ('schedule:read',          '排班查询',   'schedule', 1),
    ('schedule:write',         '排班管理',   'schedule', 2),
    -- 住院总
    ('residency:read',         '住院总查询', 'residency', 1),
    ('residency:apply',        '住院总申请', 'residency', 2),
    ('residency:approve',      '住院总审批', 'residency', 3),
    -- 通知公告
    ('notice:read',            '通知查询',   'notice', 1),
    ('notice:write',           '通知发布',   'notice', 2),
    -- 制度文档
    ('policy:read',            '制度查询',   'policy', 1),
    ('policy:write',           '制度管理',   'policy', 2)
ON CONFLICT (perm_code) DO NOTHING;

-- 给管理员角色（id=1）分配全部权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 1, p.id FROM sys_permission p
WHERE p.perm_code IN (
    'consultation:read','consultation:apply','consultation:approve','consultation:complete',
    'surgery:read','surgery:apply','surgery:approve',
    'schedule:read','schedule:write',
    'residency:read','residency:apply','residency:approve',
    'notice:read','notice:write',
    'policy:read','policy:write'
) AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 给医务专员角色（id=3）分配会诊审批+手术审批+通知发布+制度管理权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 3, p.id FROM sys_permission p
WHERE p.perm_code IN (
    'consultation:read','consultation:approve','consultation:complete',
    'surgery:read','surgery:approve',
    'schedule:read',
    'residency:read','residency:approve',
    'notice:read','notice:write',
    'policy:read','policy:write'
) AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 给医师角色（id=2）分配会诊申请+手术报告+排班查询+住院总申请+通知查询+制度查询
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 2, p.id FROM sys_permission p
WHERE p.perm_code IN (
    'consultation:read','consultation:apply',
    'surgery:read','surgery:apply',
    'schedule:read',
    'residency:read','residency:apply',
    'notice:read',
    'policy:read'
) AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- =====================================================
-- 10. 种子数据：示例通知 + 示例制度
-- =====================================================
INSERT INTO notice (title, content, notice_type, target_scope, status, publisher_id, published_at)
SELECT '关于开展2026年第三季度医疗质量安全检查的通知',
       '各科室：为加强医疗质量安全管理，定于2026年7月-9月开展全面医疗质量安全检查，请各科室提前做好自查工作。',
       'policy', 'all', 2, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM notice WHERE title = '关于开展2026年第三季度医疗质量安全检查的通知');

INSERT INTO notice (title, content, notice_type, target_scope, status, publisher_id, published_at)
SELECT '紧急：信息系统升级维护通知',
       '定于本周六22:00-次日02:00进行信息系统升级维护，期间电子病历系统暂停使用，请各科室提前做好准备。',
       'urgent', 'all', 2, 1, NOW()
WHERE NOT EXISTS (SELECT 1 FROM notice WHERE title = '紧急：信息系统升级维护通知');

INSERT INTO policy_doc (doc_code, category, title, version, content, publish_date, is_active, publisher_id)
SELECT 'POL-2026-001', 'medical_quality', '医疗质量管理办法（2026版）', '2.0',
       '第一章 总则\n第一条 为加强医疗质量管理，保障医疗安全，根据《医疗机构管理条例》制定本办法。\n第二条 本办法适用于本院全部科室及医务人员。',
       CURRENT_DATE, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM policy_doc WHERE doc_code = 'POL-2026-001');

INSERT INTO policy_doc (doc_code, category, title, version, content, publish_date, is_active, publisher_id)
SELECT 'POL-2026-002', 'safety_management', '医疗安全不良事件管理制度', '1.5',
       '为规范医疗安全不良事件的管理，建立非惩罚性上报机制，促进医疗质量持续改进，特制定本制度。',
       CURRENT_DATE, 1, 1
WHERE NOT EXISTS (SELECT 1 FROM policy_doc WHERE doc_code = 'POL-2026-002');

-- =====================================================
-- 11. 触发器：updated_at 自动维护 + 审计日志（复用第1轮函数）
-- =====================================================
-- updated_at 触发器
DROP TRIGGER IF EXISTS trg_consultation_updated_at ON consultation;
CREATE TRIGGER trg_consultation_updated_at
    BEFORE UPDATE ON consultation FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_surgery_report_updated_at ON surgery_report;
CREATE TRIGGER trg_surgery_report_updated_at
    BEFORE UPDATE ON surgery_report FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_schedule_updated_at ON schedule;
CREATE TRIGGER trg_schedule_updated_at
    BEFORE UPDATE ON schedule FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_residency_total_updated_at ON residency_total;
CREATE TRIGGER trg_residency_total_updated_at
    BEFORE UPDATE ON residency_total FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_notice_updated_at ON notice;
CREATE TRIGGER trg_notice_updated_at
    BEFORE UPDATE ON notice FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_policy_doc_updated_at ON policy_doc;
CREATE TRIGGER trg_policy_doc_updated_at
    BEFORE UPDATE ON policy_doc FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- 审计触发器（6张业务表全绑定）
DROP TRIGGER IF EXISTS trg_audit_consultation ON consultation;
CREATE TRIGGER trg_audit_consultation
    AFTER INSERT OR UPDATE OR DELETE ON consultation
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_surgery_report ON surgery_report;
CREATE TRIGGER trg_audit_surgery_report
    AFTER INSERT OR UPDATE OR DELETE ON surgery_report
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_schedule ON schedule;
CREATE TRIGGER trg_audit_schedule
    AFTER INSERT OR UPDATE OR DELETE ON schedule
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_residency_total ON residency_total;
CREATE TRIGGER trg_audit_residency_total
    AFTER INSERT OR UPDATE OR DELETE ON residency_total
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_notice ON notice;
CREATE TRIGGER trg_audit_notice
    AFTER INSERT OR UPDATE OR DELETE ON notice
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_policy_doc ON policy_doc;
CREATE TRIGGER trg_audit_policy_doc
    AFTER INSERT OR UPDATE OR DELETE ON policy_doc
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
