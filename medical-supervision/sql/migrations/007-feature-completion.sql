-- =====================================================
-- 迁移脚本 007：功能补全 — Administration / Quota / Bern-DRG 服务
-- 新增 22 张业务表、5 个视图、18 条核心制度种子数据
-- =====================================================

-- =====================================================
-- 第一部分：Administration 服务表
-- =====================================================

-- ------------------------------------------------------------
-- 1. complaint 医疗纠纷投诉主表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS complaint (
    id               BIGSERIAL PRIMARY KEY,
    complaint_no     VARCHAR(32)  NOT NULL UNIQUE,
    title            VARCHAR(256) NOT NULL,
    complainant_name VARCHAR(64),
    complainant_phone_encrypted VARCHAR(256),
    patient_name     VARCHAR(64),
    patient_id_card_encrypted VARCHAR(256),
    dept_id          BIGINT       REFERENCES department(id),
    involved_physician_id BIGINT  REFERENCES physician(id),
    complaint_type   VARCHAR(32)  NOT NULL,       -- attitude/quality/fee/other
    severity_level   SMALLINT     NOT NULL DEFAULT 2, -- 1=高 2=中 3=低
    description      TEXT,
    status           SMALLINT     NOT NULL DEFAULT 0, -- 0=待受理 1=处理中 2=已结案 3=已转办
    handler_id       BIGINT       REFERENCES sys_user(id),
    assigned_at      TIMESTAMPTZ,
    resolved_at      TIMESTAMPTZ,
    result_summary   TEXT,
    created_by       BIGINT       NOT NULL REFERENCES sys_user(id),
    updated_by       BIGINT       REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ  DEFAULT NOW(),
    updated_at       TIMESTAMPTZ  DEFAULT NOW(),
    is_deleted       SMALLINT     DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_complaint_dept     ON complaint(dept_id, status);
CREATE INDEX IF NOT EXISTS idx_complaint_status   ON complaint(status, created_at);
CREATE INDEX IF NOT EXISTS idx_complaint_no       ON complaint(complaint_no);
CREATE INDEX IF NOT EXISTS idx_complaint_physician ON complaint(involved_physician_id, status);

-- ------------------------------------------------------------
-- 2. complaint_transfer 投诉转办记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS complaint_transfer (
    id               BIGSERIAL PRIMARY KEY,
    complaint_id     BIGINT       NOT NULL REFERENCES complaint(id) ON DELETE CASCADE,
    from_dept_id     BIGINT       REFERENCES department(id),
    to_dept_id       BIGINT       NOT NULL REFERENCES department(id),
    to_handler_id    BIGINT       REFERENCES sys_user(id),
    reason           TEXT,
    transferred_by   BIGINT       NOT NULL REFERENCES sys_user(id),
    transferred_at   TIMESTAMPTZ  DEFAULT NOW(),
    created_by       BIGINT       NOT NULL REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ  DEFAULT NOW(),
    is_deleted       SMALLINT     DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_transfer_complaint ON complaint_transfer(complaint_id);

-- ------------------------------------------------------------
-- 3. core_system_config 核心制度配置（18项）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS core_system_config (
    id              BIGSERIAL PRIMARY KEY,
    system_code     VARCHAR(16)    NOT NULL UNIQUE,
    system_name     VARCHAR(128)   NOT NULL,
    category        VARCHAR(64)    NOT NULL DEFAULT '医疗核心制度',
    description     TEXT,
    check_items     JSONB          DEFAULT '[]'::jsonb,
    required_fields VARCHAR(512)   DEFAULT '[]'::varchar,
    sort_order      INTEGER        NOT NULL DEFAULT 0,
    is_active       SMALLINT       NOT NULL DEFAULT 1,
    created_by      BIGINT         REFERENCES sys_user(id),
    updated_by      BIGINT         REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_core_system_code ON core_system_config(system_code, is_deleted);

-- ------------------------------------------------------------
-- 4. core_system_execution 核心制度执行记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS core_system_execution (
    id               BIGSERIAL PRIMARY KEY,
    system_config_id BIGINT       NOT NULL REFERENCES core_system_config(id),
    exec_dept_id     BIGINT       NOT NULL REFERENCES department(id),
    exec_physician_id BIGINT      REFERENCES physician(id),
    exec_date        DATE         NOT NULL,
    exec_content     TEXT         NOT NULL,
    related_case_no  VARCHAR(64),
    check_result     SMALLINT     NOT NULL DEFAULT 1, -- 1=通过 2=不通过 3=待核查
    checker_id       BIGINT       REFERENCES sys_user(id),
    check_comment    TEXT,
    check_date       DATE,
    created_by       BIGINT       NOT NULL REFERENCES sys_user(id),
    updated_by       BIGINT       REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ  DEFAULT NOW(),
    updated_at       TIMESTAMPTZ  DEFAULT NOW(),
    is_deleted       SMALLINT     DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_core_exec_dept_date  ON core_system_execution(exec_dept_id, exec_date DESC);
CREATE INDEX IF NOT EXISTS idx_core_exec_physician  ON core_system_execution(exec_physician_id, exec_date DESC);
CREATE INDEX IF NOT EXISTS idx_core_exec_config     ON core_system_execution(system_config_id, is_deleted);

-- ------------------------------------------------------------
-- 5. mdt_consultation MDT会诊主表
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mdt_consultation (
    id               BIGSERIAL PRIMARY KEY,
    mdt_no           VARCHAR(32)    NOT NULL UNIQUE,
    title            VARCHAR(256)   NOT NULL,
    apply_dept_id    BIGINT         NOT NULL REFERENCES department(id),
    applicant_id     BIGINT         NOT NULL REFERENCES sys_user(id),
    disease_diag     VARCHAR(512),
    chief_complaint  TEXT,
    consult_purpose  TEXT,
    required_departments JSONB,
    scheduled_time   TIMESTAMPTZ,
    actual_time      TIMESTAMPTZ,
    location         VARCHAR(128),
    status           SMALLINT       NOT NULL DEFAULT 0, -- 0=待安排 1=已确认 2=进行中 3=已完成 4=已取消
    conclusion       TEXT,
    follow_up_plan   TEXT,
    created_by       BIGINT         NOT NULL REFERENCES sys_user(id),
    updated_by       BIGINT         REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ    DEFAULT NOW(),
    updated_at       TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted       SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_mdt_apply_dept  ON mdt_consultation(apply_dept_id, status);
CREATE INDEX IF NOT EXISTS idx_mdt_applicant   ON mdt_consultation(applicant_id, status);
CREATE INDEX IF NOT EXISTS idx_mdt_no          ON mdt_consultation(mdt_no);
CREATE INDEX IF NOT EXISTS idx_mdt_status_time ON mdt_consultation(status, scheduled_time);

-- ------------------------------------------------------------
-- 6. mdt_consultation_member MDT参与人员
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mdt_consultation_member (
    id                BIGSERIAL PRIMARY KEY,
    mdt_consultation_id BIGINT       NOT NULL REFERENCES mdt_consultation(id) ON DELETE CASCADE,
    physician_id      BIGINT         NOT NULL REFERENCES physician(id),
    dept_id           BIGINT         NOT NULL REFERENCES department(id),
    role              VARCHAR(32)    NOT NULL DEFAULT 'participant', -- leader/speaker/participant
    opinions          TEXT,
    confirmed_at      TIMESTAMPTZ,
    created_at        TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted        SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_mdt_member_consultation ON mdt_consultation_member(mdt_consultation_id);
CREATE INDEX IF NOT EXISTS idx_mdt_member_physician   ON mdt_consultation_member(physician_id);

-- ------------------------------------------------------------
-- 7. training_course 培训课程
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS training_course (
    id               BIGSERIAL PRIMARY KEY,
    course_code      VARCHAR(32)    NOT NULL UNIQUE,
    course_name      VARCHAR(256)   NOT NULL,
    course_type      VARCHAR(32)    NOT NULL DEFAULT '在线', -- 在线/线下/混合
    description      TEXT,
    cover_image_url  VARCHAR(512),
    duration_minutes INTEGER        NOT NULL DEFAULT 60,
    difficulty_level SMALLINT       NOT NULL DEFAULT 1, -- 1=初 2=中 3=高
    max_enrollment   INTEGER        NOT NULL DEFAULT 200,
    start_date       DATE,
    end_date         DATE,
    pass_score       SMALLINT       NOT NULL DEFAULT 60,
    status           SMALLINT       NOT NULL DEFAULT 0, -- 0=草稿 1=已发布 2=进行中 3=已结束 4=已下架
    created_by       BIGINT         REFERENCES sys_user(id),
    updated_by       BIGINT         REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ    DEFAULT NOW(),
    updated_at       TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted       SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_training_course_type    ON training_course(course_type, status);
CREATE INDEX IF NOT EXISTS idx_training_course_code   ON training_course(course_code);
CREATE INDEX IF NOT EXISTS idx_training_course_dates  ON training_course(start_date, end_date);

-- ------------------------------------------------------------
-- 8. training_question 题库
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS training_question (
    id            BIGSERIAL PRIMARY KEY,
    course_id     BIGINT         NOT NULL REFERENCES training_course(id) ON DELETE CASCADE,
    question_text TEXT           NOT NULL,
    question_type SMALLINT       NOT NULL DEFAULT 1, -- 1=单选 2=多选 3=判断
    option_a      VARCHAR(512),
    option_b      VARCHAR(512),
    option_c      VARCHAR(512),
    option_d      VARCHAR(512),
    correct_answer VARCHAR(256) NOT NULL,         -- 'A'/'AB'/'正确' 等
    explanation   TEXT,
    difficulty    SMALLINT       NOT NULL DEFAULT 1, -- 1=易 2=中 3=难
    sort_order    INTEGER        NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ    DEFAULT NOW(),
    updated_at    TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted    SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_question_course    ON training_question(course_id, is_deleted);
CREATE INDEX IF NOT EXISTS idx_question_type      ON training_question(question_type, difficulty);

-- ------------------------------------------------------------
-- 9. training_exam 考试记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS training_exam (
    id             BIGSERIAL PRIMARY KEY,
    enrollment_id  BIGINT         NOT NULL REFERENCES training_enrollment(id) ON DELETE CASCADE,
    exam_score     SMALLINT,
    passed         SMALLINT       DEFAULT 0, -- 0=未通过 1=通过
    submit_time    TIMESTAMPTZ,
    duration_seconds INTEGER,
    created_at     TIMESTAMPTZ    DEFAULT NOW(),
    updated_at     TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted     SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_exam_enrollment ON training_exam(enrollment_id);
CREATE INDEX IF NOT EXISTS idx_exam_passed     ON training_exam(passed, created_at);

-- ------------------------------------------------------------
-- 10. training_enrollment 学员报名
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS training_enrollment (
    id            BIGSERIAL PRIMARY KEY,
    course_id     BIGINT         NOT NULL REFERENCES training_course(id),
    physician_id  BIGINT         NOT NULL REFERENCES physician(id),
    enrolled_at   TIMESTAMPTZ    DEFAULT NOW(),
    learn_progress SMALLINT      NOT NULL DEFAULT 0, -- 0-100
    status        SMALLINT       NOT NULL DEFAULT 0, -- 0=已报名 1=学习中 2=已完成 3=已退学
    created_at    TIMESTAMPTZ    DEFAULT NOW(),
    updated_at    TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted    SMALLINT       DEFAULT 0,
    UNIQUE(course_id, physician_id)
);

CREATE INDEX IF NOT EXISTS idx_enrollment_course ON training_enrollment(course_id);
CREATE INDEX IF NOT EXISTS idx_enrollment_physician ON training_enrollment(physician_id);
CREATE INDEX IF NOT EXISTS idx_enrollment_status ON training_enrollment(status);

-- ------------------------------------------------------------
-- 11. risk_alert_rule 风险预警规则
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS risk_alert_rule (
    id              BIGSERIAL PRIMARY KEY,
    rule_code       VARCHAR(32)    NOT NULL UNIQUE,
    rule_name       VARCHAR(128)   NOT NULL,
    rule_category   VARCHAR(32)    NOT NULL DEFAULT 'quality', -- quality/safety/drug/other
    trigger_condition JSONB       NOT NULL,
    alert_level     SMALLINT       NOT NULL DEFAULT 1, -- 1=红 2=橙 3=黄 4=蓝
    notify_roles    VARCHAR(256)   NOT NULL DEFAULT '["admin"]',
    is_active       SMALLINT       NOT NULL DEFAULT 1,
    created_by      BIGINT         REFERENCES sys_user(id),
    updated_by      BIGINT         REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_risk_rule_code   ON risk_alert_rule(rule_code);
CREATE INDEX IF NOT EXISTS idx_risk_rule_active ON risk_alert_rule(is_active, rule_category);

-- ------------------------------------------------------------
-- 12. risk_alert_record 风险预警记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS risk_alert_record (
    id              BIGSERIAL PRIMARY KEY,
    rule_id         BIGINT         NOT NULL REFERENCES risk_alert_rule(id),
    triggered_by    BIGINT         REFERENCES sys_user(id),
    entity_type     VARCHAR(32)    NOT NULL,  -- department/physician/incident
    entity_id       BIGINT         NOT NULL,
    alert_level     SMALLINT       NOT NULL,
    alert_message   TEXT           NOT NULL,
    status          SMALLINT       NOT NULL DEFAULT 0, -- 0=待处理 1=已处理 2=已忽略
    handled_by      BIGINT         REFERENCES sys_user(id),
    handled_at      TIMESTAMPTZ,
    handle_note     TEXT,
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_risk_record_rule     ON risk_alert_record(rule_id);
CREATE INDEX IF NOT EXISTS idx_risk_record_entity   ON risk_alert_record(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_risk_record_status   ON risk_alert_record(status, created_at);
CREATE INDEX IF NOT EXISTS idx_risk_record_level    ON risk_alert_record(alert_level);

-- ------------------------------------------------------------
-- 13. physician_assessment 医师考核记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS physician_assessment (
    id                BIGSERIAL PRIMARY KEY,
    physician_id      BIGINT         NOT NULL REFERENCES physician(id) ON DELETE CASCADE,
    assessment_period VARCHAR(16)    NOT NULL, -- e.g. '2025H1'
    assessment_type   VARCHAR(32)    NOT NULL DEFAULT 'annual',
    clinical_skills   SMALLINT,
    medical_quality   SMALLINT,
    teaching_score    SMALLINT,
    research_score    SMALLINT,
    ethics_score      SMALLINT,
    overall_score     SMALLINT,
    assessment_result VARCHAR(16)    NOT NULL DEFAULT '合格', -- 优秀/合格/基本合格/不合格
    comment           TEXT,
    assessor_id       BIGINT         REFERENCES sys_user(id),
    assessed_at       TIMESTAMPTZ,
    created_by        BIGINT         NOT NULL REFERENCES sys_user(id),
    updated_by        BIGINT         REFERENCES sys_user(id),
    created_at        TIMESTAMPTZ    DEFAULT NOW(),
    updated_at        TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted        SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_assess_physician     ON physician_assessment(physician_id, assessment_period);
CREATE INDEX IF NOT EXISTS idx_assess_period        ON physician_assessment(assessment_period, assessment_result);
CREATE INDEX IF NOT EXISTS idx_assess_type          ON physician_assessment(assessment_type);

-- ------------------------------------------------------------
-- 14. new_technology_apply 新技术准入申请
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS new_technology_apply (
    id               BIGSERIAL PRIMARY KEY,
    apply_no         VARCHAR(32)    NOT NULL UNIQUE,
    title            VARCHAR(256)   NOT NULL,
    apply_physician_id BIGINT       NOT NULL REFERENCES physician(id),
    dept_id          BIGINT         NOT NULL REFERENCES department(id),
    tech_category    VARCHAR(64)    NOT NULL,
    tech_description TEXT           NOT NULL,
    literature_ref   TEXT,
    risk_assessment  TEXT,
    expected_benefit TEXT,
    committee_opinion TEXT,
    status           SMALLINT       NOT NULL DEFAULT 0, -- 0=待提交 1=待审核 2=委员会评审中 3=已通过 4=已驳回
    reject_reason    TEXT,
    approved_by      BIGINT         REFERENCES sys_user(id),
    approved_at      TIMESTAMPTZ,
    created_by       BIGINT         NOT NULL REFERENCES sys_user(id),
    updated_by       BIGINT         REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ    DEFAULT NOW(),
    updated_at       TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted       SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_tech_apply_physician ON new_technology_apply(apply_physician_id, status);
CREATE INDEX IF NOT EXISTS idx_tech_apply_dept      ON new_technology_apply(dept_id, status);
CREATE INDEX IF NOT EXISTS idx_tech_apply_no        ON new_technology_apply(apply_no);

-- ------------------------------------------------------------
-- 15. committee 委员会信息
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS committee (
    id              BIGSERIAL PRIMARY KEY,
    committee_code  VARCHAR(32)    NOT NULL UNIQUE,
    committee_name  VARCHAR(128)   NOT NULL,
    committee_type  VARCHAR(64)    NOT NULL DEFAULT '学术', -- 学术/伦理/药事/医疗质量/其他
    description     TEXT,
    chair_id        BIGINT         REFERENCES physician(id),
    members         JSONB          DEFAULT '[]'::jsonb,
    meeting_cycle   VARCHAR(32)    NOT NULL DEFAULT 'quarterly',
    quorum_count    INTEGER        NOT NULL DEFAULT 3,
    status           SMALLINT       NOT NULL DEFAULT 1, -- 0=停用 1=启用
    created_by      BIGINT         REFERENCES sys_user(id),
    updated_by      BIGINT         REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_committee_code  ON committee(committee_code);
CREATE INDEX IF NOT EXISTS idx_committee_type  ON committee(committee_type, status);

-- ------------------------------------------------------------
-- 16. committee_meeting 委员会会议记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS committee_meeting (
    id               BIGSERIAL PRIMARY KEY,
    committee_id     BIGINT         NOT NULL REFERENCES committee(id),
    meeting_no       VARCHAR(32)    NOT NULL,
    meeting_date     DATE         NOT NULL,
    meeting_type     VARCHAR(32)  NOT NULL DEFAULT 'regular', -- regular/special
    agenda           TEXT,
    attendees        JSONB        DEFAULT '[]'::jsonb,
    decisions        TEXT,
    vote_result      JSONB,
    minutes_url      VARCHAR(512),
    status           SMALLINT     NOT NULL DEFAULT 0, -- 0=草稿 1=已发布 2=已归档
    created_by       BIGINT       NOT NULL REFERENCES sys_user(id),
    updated_by       BIGINT       REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ  DEFAULT NOW(),
    updated_at       TIMESTAMPTZ  DEFAULT NOW(),
    is_deleted       SMALLINT     DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_committee_meeting_committee ON committee_meeting(committee_id, meeting_date DESC);
CREATE INDEX IF NOT EXISTS idx_committee_meeting_date      ON committee_meeting(meeting_date DESC);

-- ------------------------------------------------------------
-- 17. satisfaction_survey 满意度问卷
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS satisfaction_survey (
    id               BIGSERIAL PRIMARY KEY,
    survey_code      VARCHAR(32)    NOT NULL UNIQUE,
    survey_name      VARCHAR(128)   NOT NULL,
    survey_type      VARCHAR(32)    NOT NULL DEFAULT 'department', -- department/physician/service
    target_dept_id   BIGINT         REFERENCES department(id),
    target_physician_id BIGINT      REFERENCES physician(id),
    question_json    JSONB          NOT NULL,
    start_date       DATE         NOT NULL,
    end_date         DATE         NOT NULL,
    anonymity        SMALLINT       NOT NULL DEFAULT 1, -- 0=实名 1=匿名
    status           SMALLINT       NOT NULL DEFAULT 0, -- 0=未开始 1=进行中 2=已结束
    response_count   INTEGER        NOT NULL DEFAULT 0,
    created_by       BIGINT         REFERENCES sys_user(id),
    updated_by       BIGINT         REFERENCES sys_user(id),
    created_at       TIMESTAMPTZ    DEFAULT NOW(),
    updated_at       TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted       SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_survey_code      ON satisfaction_survey(survey_code);
CREATE INDEX IF NOT EXISTS idx_survey_type_date ON satisfaction_survey(survey_type, start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_survey_status    ON satisfaction_survey(status);

-- ------------------------------------------------------------
-- 18. satisfaction_response 满意度答卷
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS satisfaction_response (
    id              BIGSERIAL PRIMARY KEY,
    survey_id       BIGINT         NOT NULL REFERENCES satisfaction_survey(id) ON DELETE CASCADE,
    respondent_name VARCHAR(64),
    respondent_dept_id BIGINT      REFERENCES department(id),
    respondent_physician_id BIGINT REFERENCES physician(id),
    answers         JSONB          NOT NULL,
    overall_rating  SMALLINT,
    comment         TEXT,
    submitted_at    TIMESTAMPTZ    DEFAULT NOW(),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_response_survey    ON satisfaction_response(survey_id);
CREATE INDEX IF NOT EXISTS idx_response_dept      ON satisfaction_response(respondent_dept_id);
CREATE INDEX IF NOT EXISTS idx_response_physician ON satisfaction_response(respondent_physician_id);
CREATE INDEX IF NOT EXISTS idx_response_time      ON satisfaction_response(submitted_at DESC);


-- =====================================================
-- 第二部分：Quota 服务表
-- =====================================================

-- ------------------------------------------------------------
-- 19. quality_metric_config 质量指标定义（16项）
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS quality_metric_config (
    id              BIGSERIAL PRIMARY KEY,
    metric_code     VARCHAR(32)    NOT NULL UNIQUE,
    metric_name     VARCHAR(128)   NOT NULL,
    metric_group    VARCHAR(64)    NOT NULL DEFAULT '住院质量',
    definition      TEXT,
    calculation_formula TEXT,
    data_source     VARCHAR(128)   DEFAULT 'hqms',
    unit            VARCHAR(16)    NOT NULL DEFAULT '%',
    target_value    NUMERIC(10,2),
    warning_low     NUMERIC(10,2),
    warning_high    NUMERIC(10,2),
    weight          NUMERIC(5,2)   NOT NULL DEFAULT 1.00,
    refresh_cycle   VARCHAR(16)    NOT NULL DEFAULT 'monthly',
    is_active       SMALLINT       NOT NULL DEFAULT 1,
    sort_order      INTEGER        NOT NULL DEFAULT 0,
    created_by      BIGINT         REFERENCES sys_user(id),
    updated_by      BIGINT         REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_metric_config_code   ON quality_metric_config(metric_code);
CREATE INDEX IF NOT EXISTS idx_metric_config_group  ON quality_metric_config(metric_group, is_active);
CREATE INDEX IF NOT EXISTS idx_metric_config_sort   ON quality_metric_config(sort_order);

-- ------------------------------------------------------------
-- 20. quality_metric_data 指标实际值
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS quality_metric_data (
    id              BIGSERIAL PRIMARY KEY,
    metric_id       BIGINT         NOT NULL REFERENCES quality_metric_config(id),
    report_dept_id  BIGINT         REFERENCES department(id),
    report_period   VARCHAR(8)     NOT NULL, -- YYYYMM
    actual_value    NUMERIC(12,4),
    baseline_value  NUMERIC(12,4),
    compare_result  SMALLINT       DEFAULT 0, -- -1=低于 0=持平 1=高于
    data_source     VARCHAR(64),
    remark          TEXT,
    created_by      BIGINT         REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_metric_data_metric     ON quality_metric_data(metric_id);
CREATE INDEX IF NOT EXISTS idx_metric_data_dept_period ON quality_metric_data(report_dept_id, report_period DESC);
CREATE INDEX IF NOT EXISTS idx_metric_data_period     ON quality_metric_data(report_period DESC);

-- ------------------------------------------------------------
-- 21. quality_metric_target 指标目标值与达标阈值
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS quality_metric_target (
    id              BIGSERIAL PRIMARY KEY,
    metric_id       BIGINT         NOT NULL REFERENCES quality_metric_config(id),
    report_dept_id  BIGINT         NOT NULL REFERENCES department(id),
    target_year     SMALLINT       NOT NULL,
    target_value    NUMERIC(10,2)  NOT NULL,
    passing_threshold NUMERIC(10,2),
    excellent_threshold NUMERIC(10,2),
    created_by      BIGINT         REFERENCES sys_user(id),
    updated_by      BIGINT         REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ    DEFAULT NOW(),
    updated_at      TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted      SMALLINT       DEFAULT 0,
    UNIQUE(metric_id, report_dept_id, target_year)
);

CREATE INDEX IF NOT EXISTS idx_metric_target_dept ON quality_metric_target(report_dept_id, target_year DESC);
CREATE INDEX IF NOT EXISTS idx_metric_target_metric ON quality_metric_target(metric_id, target_year);


-- =====================================================
-- 第三部分：Bern-DRG 服务表
-- =====================================================

-- ------------------------------------------------------------
-- 22. drg_anomaly_record DRG入组异常记录
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS drg_anomaly_record (
    id                BIGSERIAL PRIMARY KEY,
    record_id         BIGINT         NOT NULL REFERENCES medical_record(id),
    drg_code          VARCHAR(16)    NOT NULL,
    drg_name          VARCHAR(256),
    anomaly_type      VARCHAR(32)    NOT NULL, -- out_of_group/mismatch/duplication/invalid
    anomaly_detail    TEXT,
    severity          SMALLINT       NOT NULL DEFAULT 1, -- 1=严重 2=一般 3=提示
    status            SMALLINT       NOT NULL DEFAULT 0, -- 0=待确认 1=已确认 2=已修正 3=已忽略
    reviewer_id       BIGINT         REFERENCES sys_user(id),
    reviewed_at       TIMESTAMPTZ,
    review_comment    TEXT,
    created_at        TIMESTAMPTZ    DEFAULT NOW(),
    updated_at        TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted        SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_drg_anomaly_record  ON drg_anomaly_record(record_id);
CREATE INDEX IF NOT EXISTS idx_drg_anomaly_type    ON drg_anomaly_record(anomaly_type, status);
CREATE INDEX IF NOT EXISTS idx_drg_anomaly_severity ON drg_anomaly_record(severity, status);

-- ------------------------------------------------------------
-- 23. drg_group_analysis 病组深度分析数据
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS drg_group_analysis (
    id                BIGSERIAL PRIMARY KEY,
    drg_code          VARCHAR(16)    NOT NULL,
    drg_name          VARCHAR(256),
    mdc_code          VARCHAR(8),
    analysis_period   VARCHAR(8)     NOT NULL, -- YYYYMM
    case_count        INTEGER        NOT NULL DEFAULT 0,
    avg_length_of_stay NUMERIC(6,2),
    avg_cost          NUMERIC(12,2),
    cost_range_low    NUMERIC(12,2),
    cost_range_high   NUMERIC(12,2),
    mortality_count   INTEGER        NOT NULL DEFAULT 0,
    readmission_count INTEGER        NOT NULL DEFAULT 0,
    complication_count INTEGER       NOT NULL DEFAULT 0,
    weight_total      NUMERIC(10,2),
    points_total      NUMERIC(10,2),
    risk_level        SMALLINT       DEFAULT 1,
    created_at        TIMESTAMPTZ    DEFAULT NOW(),
    updated_at        TIMESTAMPTZ    DEFAULT NOW(),
    is_deleted        SMALLINT       DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_drg_analysis_drg     ON drg_group_analysis(drg_code, analysis_period DESC);
CREATE INDEX IF NOT EXISTS idx_drg_analysis_mdc     ON drg_group_analysis(mdc_code, analysis_period DESC);
CREATE INDEX IF NOT EXISTS idx_drg_analysis_period  ON drg_group_analysis(analysis_period DESC);


-- =====================================================
-- 第四部分：共用视图
-- =====================================================

-- ------------------------------------------------------------
-- v_complaint_summary 投诉汇总视图
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_complaint_summary AS
SELECT
    c.id,
    c.complaint_no,
    c.title,
    c.complaint_type,
    c.severity_level,
    c.status,
    d.dept_name AS dept_name,
    p.name AS physician_name,
    u.real_name AS handler_name,
    c.created_at,
    c.resolved_at,
    (c.resolved_at - c.created_at) AS resolve_duration,
    COUNT(ct.id) OVER (PARTITION BY c.dept_id) AS dept_complaint_count,
    COUNT(ct.id) OVER (PARTITION BY c.status)  AS status_count
FROM complaint c
LEFT JOIN department d      ON c.dept_id = d.id AND d.is_deleted = 0
LEFT JOIN physician p       ON c.involved_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN sys_user u        ON c.handler_id = u.id AND u.is_deleted = 0
LEFT JOIN complaint_transfer ct ON ct.complaint_id = c.id AND ct.is_deleted = 0
WHERE c.is_deleted = 0;

-- ------------------------------------------------------------
-- v_mdt_consultation_detail MDT会诊详情视图
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_mdt_consultation_detail AS
SELECT
    m.id,
    m.mdt_no,
    m.title,
    m.disease_diag,
    m.consult_purpose,
    m.status,
    m.scheduled_time,
    m.actual_time,
    m.conclusion,
    ad.dept_name  AS apply_dept_name,
    u.real_name   AS applicant_name,
    COUNT(mm.id)  AS member_count,
    STRING_AGG(DISTINCT md.dept_name, ', ' ORDER BY md.dept_name) AS member_dept_names
FROM mdt_consultation m
LEFT JOIN department ad ON m.apply_dept_id = ad.id AND ad.is_deleted = 0
LEFT JOIN sys_user u   ON m.applicant_id = u.id AND u.is_deleted = 0
LEFT JOIN mdt_consultation_member mm ON mm.mdt_consultation_id = m.id AND mm.is_deleted = 0
LEFT JOIN department md ON mm.dept_id = md.id AND md.is_deleted = 0
WHERE m.is_deleted = 0
GROUP BY m.id, m.mdt_no, m.title, m.disease_diag, m.consult_purpose,
         m.status, m.scheduled_time, m.actual_time, m.conclusion,
         ad.dept_name, u.real_name;

-- ------------------------------------------------------------
-- v_training_result 培训结果视图
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_training_result AS
SELECT
    tc.id            AS course_id,
    tc.course_code,
    tc.course_name,
    tc.status        AS course_status,
    te.physician_id,
    p.name           AS physician_name,
    p.physician_code,
    d.dept_name      AS physician_dept,
    te.enrolled_at,
    te.learn_progress,
    te.status        AS enrollment_status,
    tx.exam_score,
    tx.passed,
    tx.submit_time   AS exam_submit_time
FROM training_enrollment te
JOIN training_course tc  ON tc.id = te.course_id AND tc.is_deleted = 0
LEFT JOIN training_exam tx ON tx.enrollment_id = te.id AND tx.is_deleted = 0
JOIN physician p          ON p.id = te.physician_id AND p.is_deleted = 0
LEFT JOIN department d    ON p.dept_id = d.id AND d.is_deleted = 0
WHERE te.is_deleted = 0;

-- ------------------------------------------------------------
-- v_quality_metric_dashboard 质量指标看板视图
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_quality_metric_dashboard AS
SELECT
    qc.id              AS config_id,
    qc.metric_code,
    qc.metric_name,
    qc.metric_group,
    qc.unit,
    qc.target_value,
    qc.warning_low,
    qc.warning_high,
    qc.sort_order,
    qmd.report_period,
    qmd.actual_value,
    qmd.compare_result,
    qmt.target_value   AS dept_target_value,
    qmt.passing_threshold,
    qmt.excellent_threshold,
    CASE
        WHEN qmd.actual_value IS NULL THEN NULL
        WHEN qmt.excellent_threshold IS NOT NULL AND qmd.actual_value >= qmt.excellent_threshold THEN 3
        WHEN qmt.passing_threshold IS NOT NULL AND qmd.actual_value >= qmt.passing_threshold THEN 2
        WHEN qmd.compare_result = 1 THEN 2
        WHEN qmd.compare_result = -1 THEN 0
        ELSE 1
    END AS达标等级,
    d.dept_name
FROM quality_metric_config qc
LEFT JOIN quality_metric_data qmd ON qmd.metric_id = qc.id AND qmd.is_deleted = 0
LEFT JOIN quality_metric_target qmt ON qmt.metric_id = qc.id AND qmt.is_deleted = 0
LEFT JOIN department d ON qmt.report_dept_id = d.id AND d.is_deleted = 0
WHERE qc.is_deleted = 0
ORDER BY qc.sort_order, d.dept_name, qmd.report_period DESC;

-- ------------------------------------------------------------
-- v_drg_group_detail DRG病组详情视图
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_drg_group_detail AS
SELECT
    da.id,
    da.drg_code,
    da.drg_name,
    da.mdc_code,
    dc.adrg_code,
    dc.adrg_name,
    da.analysis_period,
    da.case_count,
    da.avg_length_of_stay,
    da.avg_cost,
    da.cost_range_low,
    da.cost_range_high,
    da.mortality_count,
    da.readmission_count,
    da.complication_count,
    da.weight_total,
    da.points_total,
    da.risk_level
FROM drg_group_analysis da
LEFT JOIN cn_drg_catalog dc ON dc.drg_code = da.drg_code
    AND dc.is_active = 1 AND dc.is_deleted = 0
WHERE da.is_deleted = 0;


-- =====================================================
-- 第五部分：种子数据
-- =====================================================

-- ------------------------------------------------------------
-- 核心制度18项配置种子数据
-- ------------------------------------------------------------
INSERT INTO core_system_config (system_code, system_name, category, description, sort_order) VALUES
    ('core_01', '首诊负责制',        '医疗核心制度', '首位医师对患者的全面诊疗负责，不得推诿',                        1),
    ('core_02', '三级查房制',        '医疗核心制度', '主治医师每日查房、副主任医师每周查房、主任医师定期查房',            2),
    ('core_03', '会诊制度',        '医疗核心制度', '疑难病例多学科会诊，急会诊10分钟内到位',                      3),
    ('core_04', '分级护理制',        '医疗核心制度', '根据患者病情确定护理级别（特护/一级/二级/三级）',               4),
    ('core_05', '值班与交接班制',   '医疗核心制度', '24小时值班，下班前完成危重患者交接',                           5),
    ('core_06', '疑难病例讨论制',   '医疗核心制度', '诊断不明确或治疗效果不佳的病例需组织讨论',                     6),
    ('core_07', '术前讨论制',        '医疗核心制度', 'Ⅲ、Ⅳ级手术及新技术手术术前必须讨论',                         7),
    ('core_08', '手术分级管理制',   '医疗核心制度', '按手术难度分为Ⅰ-Ⅳ级，医师按职称匹配可施行手术级别',          8),
    ('core_09', '死亡病例讨论制',   '医疗核心制度', '死亡病例须在死后一周内完成科室讨论',                          9),
    ('core_10', '查对制度',        '医疗核心制度', '医嘱、给药、输血、手术四查对，防止医疗差错',                   10),
    ('core_11', '病历书写与管理制度', '医疗核心制度', '病历需及时、准确、完整书写，住院病历24小时内完成',             11),
    ('core_12', '危急值报告制度',   '医疗核心制度', '检验/检查发现危急值须立即报告医师并记录',                     12),
    ('core_13', '抗菌药物分级管理制度', '医疗核心制度', '非限制/限制/特殊使用三级管理，药师审核处方',                 13),
    ('core_14', '知情同意制度',    '医疗核心制度', '手术/麻醉/特殊检查/特殊治疗前签署知情同意书',                 14),
    ('core_15', '医嘱制度',        '医疗核心制度', '医师开具医嘱须规范，护士执行前核对',                          15),
    ('core_16', '信息安全管理制度', '医疗核心制度', '患者隐私保护，信息系统权限分级管理',                          16),
    ('core_17', '廉洁从业九项准则', '医德医风',   '严禁收受红包回扣，规范医疗服务行为',                          17),
    ('core_18', '医疗质量安全核心制度', '综合', '落实18项核心制度，定期督查与反馈',                           18)
ON CONFLICT (system_code) DO NOTHING;
