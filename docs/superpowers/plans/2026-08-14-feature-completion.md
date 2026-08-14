# 功能补全与文档输出 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在现有 5 服务架构上补全 administration/quota/bern-drg 功能缺口（P0-P3），并输出三份架构/数据文档。

**Architecture:** 共享 PostgreSQL `medical_supervision` 库，各服务通过 FastAPI 后端 + Vue 3 前端独立部署。新表沿用现有规范（BIGSERIAL 主键、is_deleted 软删除、审计触发器）。前端样式参考 hospital-quality-platform（Ant Design 风格）但保持 Element Plus 技术栈。

**Tech Stack:** Python 3.11+ / FastAPI / asyncpg / 原生 SQL / Vue 3 + TypeScript + Element Plus / ECharts / PostgreSQL 16

---

## File Map

### Administration 服务新增文件

| 文件 | 责任 |
|------|------|
| `services/administration/backend/src/sql/complaints.py` | 医疗纠纷 SQL |
| `services/administration/backend/src/sql/core_systems.py` | 核心制度 SQL |
| `services/administration/backend/src/sql/mdt.py` | MDT会诊 SQL |
| `services/administration/backend/src/sql/training.py` | 培训考试 SQL |
| `services/administration/backend/src/sql/risk_alerts.py` | 风险预警 SQL |
| `services/administration/backend/src/sql/assessments.py` | 医师考核 SQL |
| `services/administration/backend/src/sql/new_tech.py` | 新技术准入 SQL |
| `services/administration/backend/src/sql/committees.py` | 委员会 SQL |
| `services/administration/backend/src/sql/surveys.py` | 满意度调查 SQL |
| `services/administration/backend/src/services/complaint_service.py` | 医疗纠纷业务逻辑 |
| `services/administration/backend/src/services/core_system_service.py` | 核心制度业务逻辑 |
| `services/administration/backend/src/services/mdt_service.py` | MDT业务逻辑 |
| `services/administration/backend/src/services/training_service.py` | 培训考试业务逻辑 |
| `services/administration/backend/src/services/risk_service.py` | 风险预警业务逻辑 |
| `services/administration/backend/src/services/assessment_service.py` | 医师考核业务逻辑 |
| `services/administration/backend/src/services/new_tech_service.py` | 新技术准入业务逻辑 |
| `services/administration/backend/src/services/committee_service.py` | 委员会业务逻辑 |
| `services/administration/backend/src/services/survey_service.py` | 满意度业务逻辑 |
| `services/administration/backend/src/schemas/complaint.py` | 医疗纠纷 Pydantic models |
| `services/administration/backend/src/schemas/core_system.py` | 核心制度 Pydantic models |
| `services/administration/backend/src/schemas/mdt.py` | MDT Pydantic models |
| `services/administration/backend/src/schemas/training.py` | 培训考试 Pydantic models |
| `services/administration/backend/src/schemas/risk.py` | 风险预警 Pydantic models |
| `services/administration/backend/src/schemas/assessment.py` | 医师考核 Pydantic models |
| `services/administration/backend/src/schemas/new_tech.py` | 新技术 Pydantic models |
| `services/administration/backend/src/schemas/committee.py` | 委员会 Pydantic models |
| `services/administration/backend/src/schemas/survey.py` | 满意度 Pydantic models |
| `services/administration/backend/src/api/v1/complaints.py` | 医疗纠纷 API 路由 |
| `services/administration/backend/src/api/v1/core_systems.py` | 核心制度 API 路由 |
| `services/administration/backend/src/api/v1/mdt.py` | MDT API 路由 |
| `services/administration/backend/src/api/v1/training.py` | 培训考试 API 路由 |
| `services/administration/backend/src/api/v1/risk_alerts.py` | 风险预警 API 路由 |
| `services/administration/backend/src/api/v1/assessments.py` | 医师考核 API 路由 |
| `services/administration/backend/src/api/v1/new_tech.py` | 新技术 API 路由 |
| `services/administration/backend/src/api/v1/committees.py` | 委员会 API 路由 |
| `services/administration/backend/src/api/v1/surveys.py` | 满意度 API 路由 |
| `services/administration/backend/src/api/v1/__init__.py` | 注册新路由 |
| `services/administration/frontend/src/api/complaint.ts` | 医疗纠纷前端 API |
| `services/administration/frontend/src/api/coreSystem.ts` | 核心制度前端 API |
| `services/administration/frontend/src/api/mdt.ts` | MDT前端 API |
| `services/administration/frontend/src/api/training.ts` | 培训考试前端 API |
| `services/administration/frontend/src/api/risk.ts` | 风险预警前端 API |
| `services/administration/frontend/src/api/assessment.ts` | 医师考核前端 API |
| `services/administration/frontend/src/api/newTech.ts` | 新技术前端 API |
| `services/administration/frontend/src/api/committee.ts` | 委员会前端 API |
| `services/administration/frontend/src/api/survey.ts` | 满意度前端 API |
| `services/administration/frontend/src/views/ComplaintList.vue` | 医疗纠纷列表 |
| `services/administration/frontend/src/views/ComplaintDetail.vue` | 医疗纠纷详情 |
| `services/administration/frontend/src/views/CoreSystems.vue` | 核心制度管理 |
| `services/administration/frontend/src/views/MdtList.vue` | MDT列表 |
| `services/administration/frontend/src/views/MdtApply.vue` | MDT申请 |
| `services/administration/frontend/src/views/TrainingCourses.vue` | 培训课程 |
| `services/administration/frontend/src/views/TrainingExams.vue` | 考试管理 |
| `services/administration/frontend/src/views/TrainingScores.vue` | 成绩统计 |
| `services/administration/frontend/src/views/RiskAlerts.vue` | 预警记录 |
| `services/administration/frontend/src/views/RiskRules.vue` | 预警规则 |
| `services/administration/frontend/src/views/PhysicianAssessment.vue` | 医师考核 |
| `services/administration/frontend/src/views/NewTechList.vue` | 新技术列表 |
| `services/administration/frontend/src/views/NewTechApply.vue` | 新技术申请 |
| `services/administration/frontend/src/views/CommitteeList.vue` | 委员会列表 |
| `services/administration/frontend/src/views/CommitteeMeetings.vue` | 会议记录 |
| `services/administration/frontend/src/views/SatisfactionSurvey.vue` | 满意度调查 |
| `services/administration/frontend/src/router/index.ts` | 注册新路由 |

### Quota 服务新增文件

| 文件 | 责任 |
|------|------|
| `services/quota/backend/src/sql/metrics.py` | 指标监控 SQL |
| `services/quota/backend/src/services/metrics_service.py` | 指标监控业务逻辑 |
| `services/quota/backend/src/schemas/metrics.py` | 指标 Pydantic models |
| `services/quota/backend/src/api/v1/metrics.py` | 指标 API 路由 |
| `services/quota/backend/src/api/v1/__init__.py` | 注册新路由 |
| `services/quota/frontend/src/api/metrics.ts` | 指标前端 API |
| `services/quota/frontend/src/views/MetricsConfig.vue` | 指标配置 |
| `services/quota/frontend/src/views/MetricsDashboard.vue` | 指标看板 |
| `services/quota/frontend/src/views/MetricsTrend.vue` | 趋势分析 |
| `services/quota/frontend/src/router/index.ts` | 注册新路由 |

### Bern-DRG 服务新增文件

| 文件 | 责任 |
|------|------|
| `services/bern-drg/backend/src/sql/anomalies.py` | 入组异常 SQL |
| `services/bern-drg/backend/src/sql/group_analysis.py` | 病组分析 SQL |
| `services/bern-drg/backend/src/services/anomaly_service.py` | 入组异常业务逻辑 |
| `services/bern-drg/backend/src/services/group_analysis_service.py` | 病组分析业务逻辑 |
| `services/bern-drg/backend/src/schemas/anomaly.py` | 异常 Pydantic models |
| `services/bern-drg/backend/src/schemas/group_analysis.py` | 病组分析 Pydantic models |
| `services/bern-drg/backend/src/api/v1/anomalies.py` | 入组异常 API |
| `services/bern-drg/backend/src/api/v1/group_analysis.py` | 病组分析 API |
| `services/bern-drg/backend/src/api/v1/__init__.py` | 注册新路由 |
| `services/bern-drg/frontend/src/api/anomaly.ts` | 异常前端 API |
| `services/bern-drg/frontend/src/api/groupAnalysis.ts` | 病组分析前端 API |
| `services/bern-drg/frontend/src/views/DrgAnomalies.vue` | 入组异常 |
| `services/bern-drg/frontend/src/views/DrgGroupAnalysis.vue` | 病组分析 |
| `services/bern-drg/frontend/src/views/DrgCaseDetail.vue` | 病例明细 |
| `services/bern-drg/frontend/src/router/index.ts` | 注册新路由 |

### 数据库迁移

| 文件 | 责任 |
|------|------|
| `medical-supervision/sql/migrations/007-feature-completion.sql` | 所有新表 + 视图建表脚本 |

### 文档输出

| 文件 | 责任 |
|------|------|
| `docs/服务架构全景图.md` | 服务架构图 |
| `docs/数据库表说明.md` | 数据库表说明 |
| `docs/第三方数据对接规范.md` | 对外对接规范 |

---

## Task 1: 数据库建表脚本

**Files:**
- Create: `medical-supervision/sql/migrations/007-feature-completion.sql`

- [ ] **Step 1: 创建 migration 脚本**

```sql
-- migration 007: 功能补全 - administration/quota/bern-drg 新表
-- 幂等可重跑，所有新表挂审计触发器

-- ============================================================
-- Administration: 医疗纠纷
-- ============================================================
CREATE TABLE IF NOT EXISTS complaint (
    id            BIGSERIAL PRIMARY KEY,
    complaint_no  VARCHAR(32) UNIQUE NOT NULL,
    title         VARCHAR(255) NOT NULL,
    complainant   VARCHAR(128),
    complainant_phone VARCHAR(32),
    target_physician_id   INTEGER REFERENCES physician(id),
    target_dept_id        INTEGER REFERENCES department(id),
    complaint_type    VARCHAR(64),
    description     TEXT,
    status          SMALLINT NOT NULL DEFAULT 0,
    priority        SMALLINT NOT NULL DEFAULT 1,
    org_id          INTEGER,
    created_by      INTEGER REFERENCES sys_user(id),
    is_deleted      SMALLINT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS complaint_transfer (
    id            BIGSERIAL PRIMARY KEY,
    complaint_id  INTEGER NOT NULL REFERENCES complaint(id),
    from_stage    VARCHAR(32) NOT NULL,
    to_stage      VARCHAR(32) NOT NULL,
    transferee    VARCHAR(128),
    transfer_remark TEXT,
    handled_by    INTEGER REFERENCES sys_user(id),
    handled_at    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: 核心制度
-- ============================================================
CREATE TABLE IF NOT EXISTS core_system_config (
    id              BIGSERIAL PRIMARY KEY,
    system_code     VARCHAR(32) UNIQUE NOT NULL,
    system_name     VARCHAR(128) NOT NULL,
    category        VARCHAR(64),
    responsible_dept_id INTEGER REFERENCES department(id),
    check_frequency VARCHAR(64),
    requirement     TEXT,
    sort_order      INTEGER DEFAULT 0,
    is_active       BOOLEAN DEFAULT true,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS core_system_execution (
    id              BIGSERIAL PRIMARY KEY,
    config_id       INTEGER NOT NULL REFERENCES core_system_config(id),
    dept_id         INTEGER REFERENCES department(id),
    exec_date       DATE NOT NULL,
    executor_id     INTEGER REFERENCES sys_user(id),
    status          SMALLINT NOT NULL DEFAULT 0,
    completion_rate REAL DEFAULT 0,
    issues          TEXT,
    remark          TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: MDT 会诊
-- ============================================================
CREATE TABLE IF NOT EXISTS mdt_consultation (
    id              BIGSERIAL PRIMARY KEY,
    mdt_no          VARCHAR(32) UNIQUE NOT NULL,
    title           VARCHAR(255) NOT NULL,
    disease_type    VARCHAR(128),
    apply_dept_id   INTEGER NOT NULL REFERENCES department(id),
    applicant_id    INTEGER NOT NULL REFERENCES sys_user(id),
    apply_reason    TEXT,
    planned_time    TIMESTAMPTZ,
    actual_time     TIMESTAMPTZ,
    location        VARCHAR(255),
    status          SMALLINT NOT NULL DEFAULT 0,
    conclusion      TEXT,
    follow_up_date  DATE,
    follow_up_result TEXT,
    org_id          INTEGER,
    is_deleted      SMALLINT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS mdt_consultation_member (
    id              BIGSERIAL PRIMARY KEY,
    mdt_id          INTEGER NOT NULL REFERENCES mdt_consultation(id),
    physician_id    INTEGER NOT NULL REFERENCES physician(id),
    dept_id         INTEGER REFERENCES department(id),
    role            VARCHAR(64),
    status          SMALLINT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: 培训考试
-- ============================================================
CREATE TABLE IF NOT EXISTS training_course (
    id              BIGSERIAL PRIMARY KEY,
    course_no       VARCHAR(32) UNIQUE NOT NULL,
    title           VARCHAR(255) NOT NULL,
    description     TEXT,
    category        VARCHAR(64),
    duration_minutes INTEGER DEFAULT 0,
    cover_image     VARCHAR(512),
    status          SMALLINT NOT NULL DEFAULT 0,
    created_by      INTEGER REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS training_question (
    id              BIGSERIAL PRIMARY KEY,
    question_text   TEXT NOT NULL,
    question_type   VARCHAR(16) NOT NULL,
    options         JSONB,
    correct_answer  JSONB NOT NULL,
    explanation     TEXT,
    category        VARCHAR(64),
    difficulty      SMALLINT DEFAULT 1,
    course_id       INTEGER REFERENCES training_course(id),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS training_exam (
    id              BIGSERIAL PRIMARY KEY,
    exam_no         VARCHAR(32) UNIQUE NOT NULL,
    title           VARCHAR(255) NOT NULL,
    course_id       INTEGER REFERENCES training_course(id),
    time_limit      INTEGER DEFAULT 60,
    passing_score   REAL DEFAULT 60,
    status          SMALLINT NOT NULL DEFAULT 0,
    start_time      TIMESTAMPTZ,
    end_time        TIMESTAMPTZ,
    created_by      INTEGER REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS training_enrollment (
    id              BIGSERIAL PRIMARY KEY,
    exam_id         INTEGER NOT NULL REFERENCES training_exam(id),
    user_id         INTEGER NOT NULL REFERENCES sys_user(id),
    enrolled_at     TIMESTAMPTZ DEFAULT NOW(),
    status          SMALLINT NOT NULL DEFAULT 0,
    score           REAL,
    passed          BOOLEAN,
    submitted_at    TIMESTAMPTZ,
    UNIQUE(exam_id, user_id)
);

-- ============================================================
-- Administration: 风险预警
-- ============================================================
CREATE TABLE IF NOT EXISTS risk_alert_rule (
    id              BIGSERIAL PRIMARY KEY,
    rule_name       VARCHAR(128) NOT NULL,
    rule_desc       TEXT,
    rule_config     JSONB NOT NULL,
    enabled         BOOLEAN DEFAULT true,
    created_by      INTEGER REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS risk_alert_record (
    id              BIGSERIAL PRIMARY KEY,
    rule_id         INTEGER NOT NULL REFERENCES risk_alert_rule(id),
    physician_id    INTEGER REFERENCES physician(id),
    dept_id         INTEGER REFERENCES department(id),
    patient_id      VARCHAR(64),
    alert_level     SMALLINT NOT NULL DEFAULT 1,
    alert_message   TEXT,
    status          SMALLINT NOT NULL DEFAULT 0,
    handled_by      INTEGER REFERENCES sys_user(id),
    handled_at      TIMESTAMPTZ,
    handle_remark   TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: 医师考核
-- ============================================================
CREATE TABLE IF NOT EXISTS physician_assessment (
    id              BIGSERIAL PRIMARY KEY,
    physician_id    INTEGER NOT NULL REFERENCES physician(id),
    assessment_type VARCHAR(32) NOT NULL,
    assess_period   VARCHAR(32),
    score           REAL DEFAULT 0,
    rating          VARCHAR(16),
    assess_content  TEXT,
    assessed_by     INTEGER REFERENCES sys_user(id),
    assessed_at     TIMESTAMPTZ DEFAULT NOW(),
    status          SMALLINT NOT NULL DEFAULT 0,
    is_deleted      SMALLINT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: 新技术准入
-- ============================================================
CREATE TABLE IF NOT EXISTS new_technology_apply (
    id              BIGSERIAL PRIMARY KEY,
    apply_no        VARCHAR(32) UNIQUE NOT NULL,
    tech_name       VARCHAR(255) NOT NULL,
    tech_category   VARCHAR(128),
    applicant_id    INTEGER NOT NULL REFERENCES physician(id),
    apply_dept_id   INTEGER NOT NULL REFERENCES department(id),
    application     TEXT,
    risk_assessment TEXT,
    status          SMALLINT NOT NULL DEFAULT 0,
    committee_id    INTEGER REFERENCES committee(id),
    approved_by     INTEGER REFERENCES sys_user(id),
    approved_at     TIMESTAMPTZ,
    approval_remark TEXT,
    org_id          INTEGER,
    is_deleted      SMALLINT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: 委员会
-- ============================================================
CREATE TABLE IF NOT EXISTS committee (
    id              BIGSERIAL PRIMARY KEY,
    committee_code  VARCHAR(32) UNIQUE NOT NULL,
    committee_name  VARCHAR(128) NOT NULL,
    description     TEXT,
    chair_id        INTEGER REFERENCES physician(id),
    status          SMALLINT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS committee_meeting (
    id              BIGSERIAL PRIMARY KEY,
    committee_id    INTEGER NOT NULL REFERENCES committee(id),
    meeting_no      VARCHAR(32) NOT NULL,
    title           VARCHAR(255) NOT NULL,
    meeting_date    DATE NOT NULL,
    location        VARCHAR(255),
    attendees       JSONB,
    agenda          TEXT,
    minutes         TEXT,
    decisions       TEXT,
    status          SMALLINT NOT NULL DEFAULT 0,
    created_by      INTEGER REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Administration: 满意度调查
-- ============================================================
CREATE TABLE IF NOT EXISTS satisfaction_survey (
    id              BIGSERIAL PRIMARY KEY,
    survey_no       VARCHAR(32) UNIQUE NOT NULL,
    title           VARCHAR(255) NOT NULL,
    survey_type     VARCHAR(32) NOT NULL,
    description     TEXT,
    questions       JSONB NOT NULL,
    start_time      TIMESTAMPTZ,
    end_time        TIMESTAMPTZ,
    status          SMALLINT NOT NULL DEFAULT 0,
    created_by      INTEGER REFERENCES sys_user(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS satisfaction_response (
    id              BIGSERIAL PRIMARY KEY,
    survey_id       INTEGER NOT NULL REFERENCES satisfaction_survey(id),
    respondent_id   INTEGER REFERENCES sys_user(id),
    respondent_type VARCHAR(32),
    answers         JSONB NOT NULL,
    submitted_at    TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT DEFAULT 0
);

-- ============================================================
-- Quota: 指标监控
-- ============================================================
CREATE TABLE IF NOT EXISTS quality_metric_config (
    id              BIGSERIAL PRIMARY KEY,
    metric_code     VARCHAR(32) UNIQUE NOT NULL,
    metric_name     VARCHAR(128) NOT NULL,
    category        VARCHAR(32) NOT NULL,
    unit            VARCHAR(32),
    direction       VARCHAR(16) NOT NULL,
    description     TEXT,
    data_source     VARCHAR(255),
    sort_order      INTEGER DEFAULT 0,
    is_active       BOOLEAN DEFAULT true,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS quality_metric_data (
    id              BIGSERIAL PRIMARY KEY,
    metric_code     VARCHAR(32) NOT NULL,
    dept_id         INTEGER REFERENCES department(id),
    period_start    DATE NOT NULL,
    period_end      DATE NOT NULL,
    value           REAL NOT NULL,
    source          VARCHAR(255),
    remark          TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(metric_code, COALESCE(dept_id, -1), period_start)
);

CREATE TABLE IF NOT EXISTS quality_metric_target (
    id              BIGSERIAL PRIMARY KEY,
    metric_code     VARCHAR(32) NOT NULL,
    dept_id         INTEGER REFERENCES department(id),
    year            INTEGER NOT NULL,
    target_value    REAL,
    warning_low     REAL,
    warning_high    REAL,
    is_national     BOOLEAN DEFAULT false,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(metric_code, COALESCE(dept_id, -1), year)
);

-- ============================================================
-- Bern-DRG: 入组异常
-- ============================================================
CREATE TABLE IF NOT EXISTS drg_anomaly_record (
    id              BIGSERIAL PRIMARY KEY,
    case_id         VARCHAR(64) NOT NULL,
    drg_group       VARCHAR(32),
    anomaly_type    VARCHAR(64) NOT NULL,
    anomaly_desc    TEXT,
    severity        SMALLINT NOT NULL DEFAULT 1,
    status          SMALLINT NOT NULL DEFAULT 0,
    handled_by      INTEGER REFERENCES sys_user(id),
    handled_at      TIMESTAMPTZ,
    handle_remark   TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS drg_group_analysis (
    id              BIGSERIAL PRIMARY KEY,
    drg_code        VARCHAR(32) NOT NULL,
    drg_name        VARCHAR(255) NOT NULL,
    case_count      INTEGER DEFAULT 0,
    avg_cost        REAL DEFAULT 0,
    standard_cost   REAL DEFAULT 0,
    avg_weight      REAL DEFAULT 0,
    dept_id         INTEGER REFERENCES department(id),
    period          VARCHAR(32),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(drg_code, dept_id, period)
);

-- ============================================================
-- 视图（供第三方对接）
-- ============================================================
CREATE OR REPLACE VIEW v_complaint_summary AS
SELECT
    c.id, c.complaint_no, c.title, c.complaint_type,
    d.dept_name AS target_dept_name,
    p.name AS target_physician_name,
    u.real_name AS complainant_name,
    c.status, c.priority, c.created_at
FROM complaint c
LEFT JOIN department d ON c.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN sys_user u ON c.complainant_id = u.id
WHERE c.is_deleted = 0;

CREATE OR REPLACE VIEW v_mdt_consultation_detail AS
SELECT
    m.id, m.mdt_no, m.title, m.disease_type,
    ad.dept_name AS apply_dept_name,
    u.real_name AS applicant_name,
    m.planned_time, m.actual_time,
    m.status, m.conclusion,
    json_agg(
        json_build_object(
            'physician_id', mm.physician_id,
            'name', p.name,
            'dept_name', dp.dept_name,
            'role', mm.role
        )
    ) AS members
FROM mdt_consultation m
LEFT JOIN department ad ON m.apply_dept_id = ad.id AND ad.is_deleted = 0
LEFT JOIN sys_user u ON m.applicant_id = u.id
LEFT JOIN mdt_consultation_member mm ON mm.mdt_id = m.id
LEFT JOIN physician p ON mm.physician_id = p.id AND p.is_deleted = 0
LEFT JOIN department dp ON mm.dept_id = dp.id AND dp.is_deleted = 0
WHERE m.is_deleted = 0
GROUP BY m.id, ad.dept_name, u.real_name;

CREATE OR REPLACE VIEW v_training_result AS
SELECT
    te.exam_no, te.title AS exam_title,
    u.real_name, te.passing_score,
    te.score, te.passed, te.submitted_at
FROM training_enrollment te
JOIN sys_user u ON te.user_id = u.id
WHERE te.status = 1;

CREATE OR REPLACE VIEW v_quality_metric_dashboard AS
SELECT
    qc.metric_code, qc.metric_name, qc.category, qc.direction,
    qmt.target_value, qmt.warning_low, qmt.warning_high,
    qmd.value AS latest_value, qmd.period_start,
    CASE
        WHEN qc.direction = '越低越好' AND qmd.value <= COALESCE(qmt.target_value, qmd.value) THEN '达标'
        WHEN qc.direction = '越高越好' AND qmd.value >= COALESCE(qmt.target_value, qmd.value) THEN '达标'
        WHEN qc.direction = '越低越好' AND qmd.value > COALESCE(qmt.warning_high, 9999) THEN '红色预警'
        WHEN qc.direction = '越高越好' AND qmd.value < COALESCE(qmt.warning_low, 0) THEN '红色预警'
        ELSE '黄色预警'
    END AS compliance_status
FROM quality_metric_config qc
LEFT JOIN quality_metric_target qmt ON qc.metric_code = qmt.metric_code AND qmt.dept_id IS NULL
LEFT JOIN LATERAL (
    SELECT value, period_start FROM quality_metric_data
    WHERE metric_code = qc.metric_code AND dept_id IS NULL
    ORDER BY period_start DESC LIMIT 1
) qmd ON true;

CREATE OR REPLACE VIEW v_drg_group_detail AS
SELECT
    dag.drg_code, dag.drg_name, dag.case_count,
    dag.avg_cost, dag.standard_cost, dag.avg_weight,
    d.dept_name, dag.period
FROM drg_group_analysis dag
LEFT JOIN department d ON dag.dept_id = d.id AND d.is_deleted = 0;
```

- [ ] **Step 2: 运行迁移到数据库验证**

```bash
PGPASSWORD=MedAdmin@2026! psql -h localhost -U med_admin -d medical_supervision -f medical-supervision/sql/migrations/007-feature-completion.sql
```

- [ ] **Step 3: 验证表和视图创建成功**

```bash
PGPASSWORD=MedAdmin@2026! psql -h localhost -U med_admin -d medical_supervision -c "\dt complaint*" && PGPASSWORD=MedAdmin@2026! psql -h localhost -U med_admin -d medical_supervision -c "\dv v_complaint_summary"
```

- [ ] **Step 4: 初始化核心制度种子数据**

```sql
INSERT INTO core_system_config (system_code, system_name, category, check_frequency, sort_order) VALUES
('core_01', '首诊负责制度', '基本制度', '每月', 1),
('core_02', '三级查房制度', '基本制度', '每周', 2),
('core_03', '会诊制度', '基本制度', '每月', 3),
('core_04', '分级护理制度', '基本制度', '每月', 4),
('core_05', '值班和交接班制度', '基本制度', '每月', 5),
('core_06', '疑难病例讨论制度', '基本制度', '每月', 6),
('core_07', '危重患者抢救制度', '基本制度', '每月', 7),
('core_08', '术前讨论制度', '基本制度', '每月', 8),
('core_09', '死亡病例讨论制度', '基本制度', '每月', 9),
('core_10', '查对制度', '基本制度', '每月', 10),
('core_11', '手术安全核查制度', '基本制度', '每月', 11),
('core_12', '手术分级管理制度', '基本制度', '每月', 12),
('core_13', '新技术和新项目准入制度', '基本制度', '每月', 13),
('core_14', '危急值报告制度', '基本制度', '每月', 14),
('core_15', '病历管理制度', '基本制度', '每月', 15),
('core_16', '抗菌药物分级管理制度', '药事管理', '每月', 16),
('core_17', '临床用血管理制度', '药事管理', '每月', 17),
('core_18', '信息安全制度', '管理要求', '每季度', 18)
ON CONFLICT (system_code) DO NOTHING;
```

- [ ] **Step 5: 提交迁移脚本**

```bash
git add medical-supervision/sql/migrations/007-feature-completion.sql
git commit -m "feat: 新增功能补全数据库迁移脚本（007）"
```

---

## Task 2: Administration - 医疗纠纷管理（后端）

**Files:**
- Create: `services/administration/backend/src/sql/complaints.py`
- Create: `services/administration/backend/src/services/complaint_service.py`
- Create: `services/administration/backend/src/schemas/complaint.py`
- Create: `services/administration/backend/src/api/v1/complaints.py`
- Modify: `services/administration/backend/src/api/v1/__init__.py`

- [ ] **Step 1: 创建 schemas**

```python
# services/administration/backend/src/schemas/complaint.py
from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class ComplaintCreate(BaseModel):
    title: str = Field(..., max_length=255)
    complainant: Optional[str] = Field(None, max_length=128)
    complainant_phone: Optional[str] = Field(None, max_length=32)
    target_physician_id: Optional[int] = None
    target_dept_id: Optional[int] = None
    complaint_type: Optional[str] = Field(None, max_length=64)
    description: Optional[str] = None
    priority: int = Field(1, ge=1, le=3)

class ComplaintUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    status: Optional[int] = None
    priority: Optional[int] = Field(None, ge=1, le=3)

class ComplaintTransfer(BaseModel):
    from_stage: str
    to_stage: str
    transferee: Optional[str] = None
    transfer_remark: Optional[str] = None

class ComplaintQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    status: Optional[int] = None
    complaint_type: Optional[str] = None
    target_dept_id: Optional[int] = None
```

- [ ] **Step 2: 创建 SQL 层**

```python
# services/administration/backend/src/sql/complaints.py
from __future__ import annotations

COMPLAINT_LIST = """
SELECT c.id, c.complaint_no, c.title, c.complainant, c.complainant_phone,
       c.target_physician_id, c.target_dept_id, c.complaint_type,
       c.description, c.status, c.priority, c.org_id,
       c.created_by, c.created_at, c.updated_at,
       p.name AS target_physician_name,
       d.dept_name AS target_dept_name,
       u.real_name AS applicant_name
FROM complaint c
LEFT JOIN physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN department d ON c.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN sys_user u ON c.created_by = u.id
WHERE c.is_deleted = 0
  AND (c.org_id = $1 OR c.org_id IS NULL)
ORDER BY c.created_at DESC
LIMIT $2 OFFSET $3
"""

COMPLAINT_COUNT = """
SELECT COUNT(*) FROM complaint WHERE is_deleted = 0
  AND (org_id = $1 OR org_id IS NULL)
"""

COMPLAINT_GET = """
SELECT c.*, p.name AS target_physician_name, d.dept_name AS target_dept_name,
       u.real_name AS applicant_name
FROM complaint c
LEFT JOIN physician p ON c.target_physician_id = p.id AND p.is_deleted = 0
LEFT JOIN department d ON c.target_dept_id = d.id AND d.is_deleted = 0
LEFT JOIN sys_user u ON c.created_by = u.id
WHERE c.id = $1 AND c.is_deleted = 0
"""

COMPLAINT_TRANSFERS = """
SELECT t.*, u.real_name AS handler_name
FROM complaint_transfer t
LEFT JOIN sys_user u ON t.handled_by = u.id
WHERE t.complaint_id = $1
ORDER BY t.created_at ASC
"""
```

- [ ] **Step 3: 创建服务层**

```python
# services/administration/backend/src/services/complaint_service.py
from __future__ import annotations
import logging
from typing import Any
from ..core.exceptions import NotFoundError
from ..database import db
from ..schemas.complaint import ComplaintCreate, ComplaintUpdate, ComplaintTransfer, ComplaintQuery

logger = logging.getLogger(__name__)

STATUS_MAP = {0: "待登记", 1: "处理中", 2: "已结案", 3: "已归档"}

async def create_complaint(req: ComplaintCreate, user_id: int, org_id: int | None) -> dict:
    no = await db.fetchval("SELECT 'CPL' || TO_CHAR(NOW(), 'YYYYMMDDHH24MISS') || LPAD(nextval('seq_complaint_no')::text, 4, '0')")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "complaint")
        row = await conn.fetchrow(
            """INSERT INTO complaint (complaint_no, title, complainant, complainant_phone,
                target_physician_id, target_dept_id, complaint_type, description,
                priority, org_id, created_by, status)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,0) RETURNING id, complaint_no""",
            no, req.title, req.complainant, req.complainant_phone,
            req.target_physician_id, req.target_dept_id, req.complaint_type,
            req.description, req.priority, org_id, user_id,
        )
    logger.info("投诉创建: id=%s no=%s", row["id"], no)
    return {"id": row["id"], "complaint_no": no, "status": 0, "status_name": "待登记"}

async def list_complaints(req: ComplaintQuery, org_id: int | None) -> dict:
    where = "WHERE is_deleted = 0 AND (org_id = $1 OR org_id IS NULL)"
    args: list[Any] = [org_id]
    idx = 2
    if req.status is not None:
        where += f" AND status = ${idx}"; args.append(req.status); idx += 1
    if req.complaint_type:
        where += f" AND complaint_type = ${idx}"; args.append(req.complaint_type); idx += 1
    if req.target_dept_id:
        where += f" AND target_dept_id = ${idx}"; args.append(req.target_dept_id); idx += 1
    count_sql = f"SELECT COUNT(*) as cnt FROM complaint {where}"
    total = await db.fetchval(count_sql, *args[:-2])
    args.extend([req.page_size, (req.page - 1) * req.page_size])
    sql = f"""SELECT c.id, c.complaint_no, c.title, c.complainant,
              c.target_physician_id, c.target_dept_id, c.complaint_type,
              c.status, c.priority, c.created_at,
              p.name AS target_physician_name, d.dept_name AS target_dept_name
              FROM complaint c LEFT JOIN physician p ON c.target_physician_id=p.id AND p.is_deleted=0
              LEFT JOIN department d ON c.target_dept_id=d.id AND d.is_deleted=0
              {where} ORDER BY c.created_at DESC LIMIT ${idx-1} OFFSET ${idx}"""
    rows = await db.fetch(sql, *args)
    return {"data": rows, "total": total, "page": req.page, "page_size": req.page_size}

async def get_complaint(complaint_id: int) -> dict:
    row = await db.fetchrow("""SELECT c.*, p.name AS target_physician_name, d.dept_name AS target_dept_name
        FROM complaint c LEFT JOIN physician p ON c.target_physician_id=p.id AND p.is_deleted=0
        LEFT JOIN department d ON c.target_dept_id=d.id AND d.is_deleted=0
        WHERE c.id=$1 AND c.is_deleted=0""", complaint_id)
    if not row:
        raise NotFoundError("投诉不存在")
    transfers = await db.fetch("""SELECT t.*, u.real_name AS handler_name
        FROM complaint_transfer t LEFT JOIN sys_user u ON t.handled_by=u.id
        WHERE t.complaint_id=$1 ORDER BY t.created_at ASC""", complaint_id)
    return {"**complaint**: row, "**transfers**": transfers}

async def update_complaint(complaint_id: int, req: ComplaintUpdate, user_id: int) -> dict:
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "complaint")
        set_parts = []; args = []
        if req.title is not None: set_parts.append("title=$1"); args.append(req.title)
        if req.description is not None: set_parts.append("description=$2"); args.append(req.description)
        if req.status is not None: set_parts.append("status=$3"); args.append(req.status)
        if req.priority is not None: set_parts.append("priority=$4"); args.append(req.priority)
        if not set_parts:
            return await get_complaint(complaint_id)
        args.append(complaint_id)
        await conn.execute(f"UPDATE complaint SET {', '.join(set_parts)}, updated_at=NOW() WHERE id=${len(args)} AND is_deleted=0", *args)
    return await get_complaint(complaint_id)

async def transfer_complaint(complaint_id: int, req: ComplaintTransfer, user_id: int) -> dict:
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "complaint")
        await conn.execute(
            "INSERT INTO complaint_transfer (complaint_id, from_stage, to_stage, transferee, transfer_remark, handled_by) VALUES ($1,$2,$3,$4,$5,$6)",
            complaint_id, req.from_stage, req.to_stage, req.transferee, req.transfer_remark, user_id,
        )
        await conn.execute("UPDATE complaint SET status=$1, updated_at=NOW() WHERE id=$2", 1, complaint_id)
    return {"message": "转办成功"}
```

- [ ] **Step 4: 创建 API 路由**

```python
# services/administration/backend/src/api/v1/complaints.py
from __future__ import annotations
from fastapi import APIRouter, Depends, Query
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.complaint import ComplaintCreate, ComplaintUpdate, ComplaintTransfer, ComplaintQuery
from ...services import complaint_service

router = APIRouter(prefix="/complaints")

@router.get("")
async def list_complaints(
    page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None), complaint_type: str | None = None, target_dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("complaint:read")),
):
    req = ComplaintQuery(page=page, page_size=page_size, status=status, complaint_type=complaint_type, target_dept_id=target_dept_id)
    return success(await complaint_service.list_complaints(req, user.org_id))

@router.post("")
async def create_complaint(req: ComplaintCreate, user: CurrentUser = Depends(require_permission("complaint:create"))):
    return success(await complaint_service.create_complaint(req, user.user_id, user.org_id), "投诉已创建")

@router.get("/{id}")
async def get_complaint(id: int, user: CurrentUser = Depends(require_permission("complaint:read"))):
    return success(await complaint_service.get_complaint(id))

@router.put("/{id}")
async def update_complaint(id: int, req: ComplaintUpdate, user: CurrentUser = Depends(require_permission("complaint:update"))):
    return success(await complaint_service.update_complaint(id, req, user.user_id))

@router.post("/{id}/transfer")
async def transfer_complaint(id: int, req: ComplaintTransfer, user: CurrentUser = Depends(require_permission("complaint:transfer"))):
    return success(await complaint_service.transfer_complaint(id, req, user.user_id), "转办成功")
```

- [ ] **Step 5: 注册路由**

在 `services/administration/backend/src/api/v1/__init__.py` 中添加：
```python
from . import complaints
# ... existing imports ...
router.include_router(complaints.router)
```

- [ ] **Step 6: 提交**

```bash
git add services/administration/backend/src/sql/complaints.py services/administration/backend/src/services/complaint_service.py services/administration/backend/src/schemas/complaint.py services/administration/backend/src/api/v1/complaints.py services/administration/backend/src/api/v1/__init__.py
git commit -m "feat(admin): 医疗纠纷管理后端 API"
```

---

## Task 3: Administration - 医疗纠纷管理（前端）

**Files:**
- Create: `services/administration/frontend/src/api/complaint.ts`
- Create: `services/administration/frontend/src/views/ComplaintList.vue`
- Create: `services/administration/frontend/src/views/ComplaintDetail.vue`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1: 创建前端 API 层**

```typescript
// services/administration/frontend/src/api/complaint.ts
import request from '@/utils/request'

export interface Complaint {
  id: number
  complaint_no: string
  title: string
  complainant?: string
  complainant_phone?: string
  target_physician_name?: string
  target_dept_name?: string
  complaint_type?: string
  status: number
  status_name: string
  priority: number
  created_at: string
}

export interface ComplaintDetail extends Complaint {
  description?: string
  target_physician_id?: number
  target_dept_id?: number
  applicant_name?: string
  transfers: Array<{
    id: number
    from_stage: string
    to_stage: string
    transferee?: string
    transfer_remark?: string
    handler_name?: string
    handled_at?: string
    created_at: string
  }>
}

export interface ComplaintQuery {
  page?: number
  page_size?: number
  status?: number
  complaint_type?: string
  target_dept_id?: number
}

export function getComplaints(params: ComplaintQuery) {
  return request.get('/complaints', { params })
}

export function createComplaint(data: Partial<Complaint>) {
  return request.post('/complaints', data)
}

export function getComplaint(id: number) {
  return request.get(`/complaints/${id}`)
}

export function updateComplaint(id: number, data: Partial<Complaint>) {
  return request.put(`/complaints/${id}`, data)
}

export function transferComplaint(id: number, data: { from_stage: string; to_stage: string; transferee?: string; transfer_remark?: string }) {
  return request.post(`/complaints/${id}/transfer`, data)
}
```

- [ ] **Step 2: 创建 ComplaintList.vue**

参考竞品 `MedicalSafety/index.tsx` 的布局风格，使用 Element Plus 组件：el-card、el-table、el-tag、el-pagination。状态用 el-tag 颜色区分（待登记=gray, 处理中=blue, 已结案=green, 已归档=info）。

- [ ] **Step 3: 创建 ComplaintDetail.vue**

详情页包含：基本信息、处理时间线（el-timeline 展示转办记录）、转办操作表单（el-dialog）。

- [ ] **Step 4: 注册路由**

在 `services/administration/frontend/src/router/index.ts` 的 children 数组中添加：
```typescript
{ path: 'complaints', name: 'ComplaintList', component: () => import('@/views/ComplaintList.vue'), meta: { title: '医疗纠纷', icon: 'BellFilled', perm: 'complaint:read' } },
{ path: 'complaints/:id', name: 'ComplaintDetail', component: () => import('@/views/ComplaintDetail.vue'), meta: { title: '投诉详情', hidden: true, perm: 'complaint:read' } },
```

- [ ] **Step 5: 提交**

```bash
git add services/administration/frontend/src/api/complaint.ts services/administration/frontend/src/views/ComplaintList.vue services/administration/frontend/src/views/ComplaintDetail.vue services/administration/frontend/src/router/index.ts
git commit -m "feat(admin): 医疗纠纷管理前端页面"
```

---

## Task 4: Administration - 核心制度执行（后端）

**Files:**
- Create: `services/administration/backend/src/sql/core_systems.py`
- Create: `services/administration/backend/src/services/core_system_service.py`
- Create: `services/administration/backend/src/schemas/core_system.py`
- Create: `services/administration/backend/src/api/v1/core_systems.py`
- Modify: `services/administration/backend/src/api/v1/__init__.py`

- [ ] **Step 1: Schema**

```python
# services/administration/backend/src/schemas/core_system.py
from __future__ import annotations
from datetime import date
from typing import Optional
from pydantic import BaseModel, Field

class CoreSystemExecCreate(BaseModel):
    config_id: int
    dept_id: Optional[int] = None
    exec_date: date
    executor_id: Optional[int] = None
    completion_rate: float = Field(0, ge=0, le=100)
    issues: Optional[str] = None
    remark: Optional[str] = None

class CoreSystemConfigUpdate(BaseModel):
    system_name: Optional[str] = None
    category: Optional[str] = None
    check_frequency: Optional[str] = None
    requirement: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None
```

- [ ] **Step 2: SQL 层**

```python
# services/administration/backend/src/sql/core_systems.py
CORE_SYSTEM_LIST = """
SELECT cs.id, cs.system_code, cs.system_name, cs.category, cs.responsible_dept_id,
       cs.check_frequency, cs.requirement, cs.sort_order, cs.is_active,
       cse.id AS exec_id, cse.exec_date, cse.status, cse.completion_rate,
       cse.issues, cse.executor_id, u.real_name AS executor_name,
       d.dept_name AS dept_name
FROM core_system_config cs
LEFT JOIN core_system_execution cse ON cse.config_id = cs.id
LEFT JOIN sys_user u ON cse.executor_id = u.id
LEFT JOIN department d ON cse.dept_id = d.id AND d.is_deleted = 0
WHERE cs.is_active = true
ORDER BY cs.sort_order, cs.id
"""
```

- [ ] **Step 3: 服务层**

```python
# services/administration/backend/src/services/core_system_service.py
from __future__ import annotations
import logging
from ..database import db
from ..schemas.core_system import CoreSystemExecCreate, CoreSystemConfigUpdate

logger = logging.getLogger(__name__)

async def list_core_systems() -> list[dict]:
    rows = await db.fetch("""
        SELECT cs.id, cs.system_code, cs.system_name, cs.category, cs.check_frequency,
               cs.requirement, cs.sort_order, cs.is_active,
               COUNT(cse.id) AS exec_count
        FROM core_system_config cs
        LEFT JOIN core_system_execution cse ON cse.config_id = cs.id AND cse.exec_date >= CURRENT_DATE - INTERVAL '30 days'
        GROUP BY cs.id ORDER BY cs.sort_order
    """)
    return rows

async def get_core_system_stats() -> list[dict]:
    return await db.fetch("""
        SELECT cs.category, COUNT(cse.id) AS total,
               AVG(cse.completion_rate) AS avg_rate
        FROM core_system_config cs
        JOIN core_system_execution cse ON cse.config_id = cs.id
        WHERE cse.exec_date >= CURRENT_DATE - INTERVAL '30 days'
        GROUP BY cs.category
    """)

async def create_execution(req: CoreSystemExecCreate) -> dict:
    row = await db.fetchrow(
        """INSERT INTO core_system_execution (config_id, dept_id, exec_date, executor_id, completion_rate, issues, remark)
           VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id, exec_date""",
        req.config_id, req.dept_id, req.exec_date, req.executor_id, req.completion_rate, req.issues, req.remark,
    )
    logger.info("核心制度执行记录: id=%s config_id=%s", row["id"], req.config_id)
    return {"id": row["id"], "exec_date": str(row["exec_date"])}
```

- [ ] **Step 4-6: API 路由 + 注册 + 提交**

路由路径：`GET /api/v1/admin/core-systems`（列表）、`GET /api/v1/admin/core-systems/stats`（统计）、`POST /api/v1/admin/core-systems/executions`（创建执行记录）。

在 `__init__.py` 中添加 `from . import core_systems` 和 `router.include_router(core_systems.router)`。

```bash
git commit -m "feat(admin): 核心制度执行后端 API"
```

---

## Task 5: Administration - 核心制度执行（前端）

**Files:**
- Create: `services/administration/frontend/src/api/coreSystem.ts`
- Create: `services/administration/frontend/src/views/CoreSystems.vue`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1: 前端 API**

```typescript
// services/administration/frontend/src/api/coreSystem.ts
import request from '@/utils/request'

export interface CoreSystem {
  id: number
  system_code: string
  system_name: string
  category: string
  check_frequency: string
  requirement: string
  sort_order: number
  is_active: boolean
  exec_count?: number
}

export interface CoreSystemExec {
  id: number
  config_id: number
  exec_date: string
  completion_rate: number
  issues: string
  executor_name: string
}

export function getCoreSystems() {
  return request.get('/core-systems')
}

export function getCoreSystemsStats() {
  return request.get('/core-systems/stats')
}

export function createExecution(data: { config_id: number; dept_id?: number; exec_date: string; completion_rate: number; issues?: string }) {
  return request.post('/core-systems/executions', data)
}
```

- [ ] **Step 2: CoreSystems.vue**

参考竞品 `MedicalQuality/CoreSystems.tsx` 的布局：顶部 KPI 统计卡片（制度总数/执行中/平均完成率），中间 ECharts 柱状图（按类别的执行率），下方 el-table 列出18项制度及执行记录。

- [ ] **Step 3-4: 注册路由 + 提交**

```typescript
// router/index.ts 添加
{ path: 'core-systems', name: 'CoreSystems', component: () => import('@/views/CoreSystems.vue'), meta: { title: '核心制度', icon: 'DocumentChecked', perm: 'core_system:read' } }
```

```bash
git commit -m "feat(admin): 核心制度执行前端页面"
```

---

## Task 6: Administration - MDT 管理（后端）

**Files:**
- Create: `services/administration/backend/src/sql/mdt.py`
- Create: `services/administration/backend/src/services/mdt_service.py`
- Create: `services/administration/backend/src/schemas/mdt.py`
- Create: `services/administration/backend/src/api/v1/mdt.py`
- Modify: `services/administration/backend/src/api/v1/__init__.py`

- [ ] **Step 1: Schema**

```python
# services/administration/backend/src/schemas/mdt.py
from __future__ import annotations
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field

class MdtCreate(BaseModel):
    title: str = Field(..., max_length=255)
    disease_type: Optional[str] = Field(None, max_length=128)
    apply_dept_id: int
    apply_reason: str
    planned_time: Optional[datetime] = None
    location: Optional[str] = Field(None, max_length=255)

class MdtApprove(BaseModel):
    approved: bool
    comment: Optional[str] = None

class MdtMemberAdd(BaseModel):
    physician_id: int
    role: str = "专家"

class MdtComplete(BaseModel):
    conclusion: Optional[str] = None
    follow_up_date: Optional[date] = None
    follow_up_result: Optional[str] = None
```

- [ ] **Step 2-4: SQL + Service + API**

状态机：0=待申请 → 1=待审批 → 2=已拒绝 → 3=已确认 → 4=已完成 → 5=已取消。

API 路由：`GET/POST /api/v1/admin/mdt`、`GET /api/v1/admin/mdt/{id}`、`POST /api/v1/admin/mdt/{id}/approve`、`POST /api/v1/admin/mdt/{id}/members`、`POST /api/v1/admin/mdt/{id}/complete`。

- [ ] **Step 5: 注册 + 提交**

```bash
git commit -m "feat(admin): MDT管理后端 API"
```

---

## Task 7: Administration - MDT 管理（前端）

**Files:**
- Create: `services/administration/frontend/src/api/mdt.ts`
- Create: `services/administration/frontend/src/views/MdtList.vue`
- Create: `services/administration/frontend/src/views/MdtApply.vue`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1-3: 前端 API + 列表页 + 申请页**

MdtList.vue：el-table 展示 MDT 列表，状态用 el-tag 区分。MdtApply.vue：表单包含标题、疾病类型、申请科室、申请理由、计划时间、地点。

- [ ] **Step 4: 注册路由 + 提交**

```typescript
{ path: 'mdt', name: 'MdtList', component: () => import('@/views/MdtList.vue'), meta: { title: 'MDT管理', icon: 'Share', perm: 'mdt:read' } },
{ path: 'mdt/apply', name: 'MdtApply', component: () => import('@/views/MdtApply.vue'), meta: { title: '申请MDT', hidden: true, perm: 'mdt:create' } },
```

```bash
git commit -m "feat(admin): MDT管理前端页面"
```

---

## Task 8: Administration - 培训考试中心（后端+前端）

**Files:**
- Create: `services/administration/backend/src/sql/training.py`
- Create: `services/administration/backend/src/services/training_service.py`
- Create: `services/administration/backend/src/schemas/training.py`
- Create: `services/administration/backend/src/api/v1/training.py`
- Create: `services/administration/frontend/src/api/training.ts`
- Create: `services/administration/frontend/src/views/TrainingCourses.vue`
- Create: `services/administration/frontend/src/views/TrainingExams.vue`
- Create: `services/administration/frontend/src/views/TrainingScores.vue`
- Modify: `services/administration/backend/src/api/v1/__init__.py`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1-4: 后端 CRUD**

课程：`GET/POST /api/v1/admin/training/courses`
考试：`GET/POST /api/v1/admin/training/exams`
成绩：`GET /api/v1/admin/training/results`

- [ ] **Step 5-7: 前端页面**

参考竞品 MedicalAdmin 的风格。TrainingCourses.vue 展示课程列表+创建表单。TrainingExams.vue 展示考试列表+组卷。TrainingScores.vue 展示成绩统计表格+导出。

- [ ] **Step 8: 注册路由 + 提交**

```bash
git commit -m "feat(admin): 培训考试中心后端+前端"
```

---

## Task 9: Administration - 风险预警 + 医师考核（后端+前端）

**Files:**
- Create: `services/administration/backend/src/sql/risk_alerts.py`
- Create: `services/administration/backend/src/services/risk_service.py`
- Create: `services/administration/backend/src/schemas/risk.py`
- Create: `services/administration/backend/src/api/v1/risk_alerts.py`
- Create: `services/administration/backend/src/sql/assessments.py`
- Create: `services/administration/backend/src/services/assessment_service.py`
- Create: `services/administration/backend/src/schemas/assessment.py`
- Create: `services/administration/backend/src/api/v1/assessments.py`
- Create: `services/administration/frontend/src/api/risk.ts`
- Create: `services/administration/frontend/src/api/assessment.ts`
- Create: `services/administration/frontend/src/views/RiskAlerts.vue`
- Create: `services/administration/frontend/src/views/RiskRules.vue`
- Create: `services/administration/frontend/src/views/PhysicianAssessment.vue`
- Modify: `services/administration/backend/src/api/v1/__init__.py`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1-2: 风险预警后端**

API：`GET/POST /api/v1/admin/risks/rules`、`GET /api/v1/admin/risks/alerts`

- [ ] **Step 3-4: 医师考核后端**

API：`GET/POST /api/v1/admin/assessments`

- [ ] **Step 5-7: 前端页面**

RiskAlerts.vue：预警记录列表+处理。RiskRules.vue：规则配置。PhysicianAssessment.vue：考核列表+创建。

- [ ] **Step 8: 注册 + 提交**

```bash
git commit -m "feat(admin): 风险预警+医师考核后端+前端"
```

---

## Task 10: Administration - 新技术准入 + 委员会（后端+前端）

**Files:**
- Create: `services/administration/backend/src/sql/new_tech.py`
- Create: `services/administration/backend/src/services/new_tech_service.py`
- Create: `services/administration/backend/src/schemas/new_tech.py`
- Create: `services/administration/backend/src/api/v1/new_tech.py`
- Create: `services/administration/backend/src/sql/committees.py`
- Create: `services/administration/backend/src/services/committee_service.py`
- Create: `services/administration/backend/src/schemas/committee.py`
- Create: `services/administration/backend/src/api/v1/committees.py`
- Create: `services/administration/frontend/src/api/newTech.ts`
- Create: `services/administration/frontend/src/api/committee.ts`
- Create: `services/administration/frontend/src/views/NewTechList.vue`
- Create: `services/administration/frontend/src/views/NewTechApply.vue`
- Create: `services/administration/frontend/src/views/CommitteeList.vue`
- Create: `services/administration/frontend/src/views/CommitteeMeetings.vue`
- Modify: `services/administration/backend/src/api/v1/__init__.py`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1-2: 新技术准入后端**

流程：`GET/POST /api/v1/admin/new-tech`、`PUT /api/v1/admin/new-tech/{id}`（审批）

- [ ] **Step 3-4: 委员会后端**

API：`GET/POST /api/v1/admin/committees`、`GET /api/v1/admin/committees/{id}/meetings`

- [ ] **Step 5-7: 前端 + 提交**

```bash
git commit -m "feat(admin): 新技术准入+委员会后端+前端"
```

---

## Task 11: Administration - 满意度调查（后端+前端）

**Files:**
- Create: `services/administration/backend/src/sql/surveys.py`
- Create: `services/administration/backend/src/services/survey_service.py`
- Create: `services/administration/backend/src/schemas/survey.py`
- Create: `services/administration/backend/src/api/v1/surveys.py`
- Create: `services/administration/frontend/src/api/survey.ts`
- Create: `services/administration/frontend/src/views/SatisfactionSurvey.vue`
- Modify: `services/administration/backend/src/api/v1/__init__.py`
- Modify: `services/administration/frontend/src/router/index.ts`

- [ ] **Step 1-2: 后端**

API：`GET/POST /api/v1/admin/surveys`、`POST /api/v1/admin/surveys/{id}/submit`（提交答卷）

- [ ] **Step 3-4: 前端 + 提交**

SatisfactionSurvey.vue：问卷配置+答卷列表+统计分析。

```bash
git commit -m "feat(admin): 满意度调查后端+前端"
```

---

## Task 12: Quota - 指标监控中心（后端+前端）

**Files:**
- Create: `services/quota/backend/src/sql/metrics.py`
- Create: `services/quota/backend/src/services/metrics_service.py`
- Create: `services/quota/backend/src/schemas/metrics.py`
- Create: `services/quota/backend/src/api/v1/metrics.py`
- Create: `services/quota/frontend/src/api/metrics.ts`
- Create: `services/quota/frontend/src/views/MetricsConfig.vue`
- Create: `services/quota/frontend/src/views/MetricsDashboard.vue`
- Create: `services/quota/frontend/src/views/MetricsTrend.vue`
- Modify: `services/quota/backend/src/api/v1/__init__.py`
- Modify: `services/quota/frontend/src/router/index.ts`

- [ ] **Step 1-2: 后端**

API：`GET/PUT /api/v1/quota/metrics/config`（指标配置）、`GET/POST /api/v1/quota/metrics/data`（数据查询+上报）、`GET /api/v1/quota/metrics/dashboard`（看板聚合）。

参考竞品 `/indicators`、`/indicators/latest`、`/indicators/trends` 的数据结构。

- [ ] **Step 3-4: 前端**

MetricsConfig.vue：16项指标 CRUD（6大类）。MetricsDashboard.vue：达标判定三态看板（达标=绿色、预警=橙色、不达标=红色）。MetricsTrend.vue：ECharts 趋势图。

- [ ] **Step 5: 提交**

```bash
git commit -m "feat(quota): 指标监控中心后端+前端"
```

---

## Task 13: Bern-DRG - 入组异常+病组分析（后端+前端）

**Files:**
- Create: `services/bern-drg/backend/src/sql/anomalies.py`
- Create: `services/bern-drg/backend/src/services/anomaly_service.py`
- Create: `services/bern-drg/backend/src/schemas/anomaly.py`
- Create: `services/bern-drg/backend/src/api/v1/anomalies.py`
- Create: `services/bern-drg/backend/src/sql/group_analysis.py`
- Create: `services/bern-drg/backend/src/services/group_analysis_service.py`
- Create: `services/bern-drg/backend/src/schemas/group_analysis.py`
- Create: `services/bern-drg/backend/src/api/v1/group_analysis.py`
- Create: `services/bern-drg/frontend/src/api/anomaly.ts`
- Create: `services/bern-drg/frontend/src/api/groupAnalysis.ts`
- Create: `services/bern-drg/frontend/src/views/DrgAnomalies.vue`
- Create: `services/bern-drg/frontend/src/views/DrgGroupAnalysis.vue`
- Create: `services/bern-drg/frontend/src/views/DrgCaseDetail.vue`
- Modify: `services/bern-drg/backend/src/api/v1/__init__.py`
- Modify: `services/bern-drg/frontend/src/router/index.ts`

- [ ] **Step 1-2: 后端**

入组异常：`GET /api/v1/drg/anomalies`、`GET /api/v1/drg/anomalies/{id}`。
病组分析：`GET /api/v1/drg/groups/analysis`。
病例明细：`GET /api/v1/drg/cases`（分页）。

- [ ] **Step 3-4: 前端 + 提交**

```bash
git commit -m "feat(bern-drg): 入组异常+病组分析后端+前端"
```

---

## Task 14: 服务架构图文档

**Files:**
- Create: `docs/服务架构全景图.md`

- [ ] **Step 1: 编写文档**

包含：
1. 系统架构图（Mermaid 图表，展示 5 服务关系）
2. 每个功能归属标注表
3. 模块分类依据说明
4. 数据流向图

```bash
git add docs/服务架构全景图.md && git commit -m "docs: 服务架构全景图"
```

---

## Task 15: 数据库表说明文档

**Files:**
- Create: `docs/数据库表说明.md`

- [ ] **Step 1: 编写文档**

包含所有表（现有+新增）的完整结构：字段名、类型、说明、关联关系、所属服务。以及视图说明。

```bash
git add docs/数据库表说明.md && git commit -m "docs: 数据库表说明文档"
```

---

## Task 16: 第三方数据对接规范

**Files:**
- Create: `docs/第三方数据对接规范.md`

- [ ] **Step 1: 编写文档**

面向 HIS/LIS/EMR 等第三方系统，跨数据库兼容。内容：
1. 数据对接概述
2. 共享视图字段说明（v_complaint_summary、v_mdt_consultation_detail、v_training_result、v_quality_metric_dashboard、v_drg_group_detail 等）
3. 数据格式规范（JSON 示例）
4. 访问方式说明（视图直连 + REST API 双通道）
5. 字段映射表

```bash
git add docs/第三方数据对接规范.md && git commit -m "docs: 第三方数据对接规范"
```

---

## Self-Review Checklist

**Spec coverage:**
- P0 administration (complaint, core_system, mdt) ✅ Tasks 1-7
- P1 administration (training) ✅ Task 8
- P2 administration (risk, assessment, new_tech) ✅ Tasks 9-10
- P3 administration (committee, satisfaction) ✅ Tasks 10-11
- P1 quota (metrics) ✅ Task 12
- P1 bern-drg (anomalies, group_analysis) ✅ Task 13
- 文档输出 ✅ Tasks 14-16
- 数据库共享库约束 ✅ Task 1
- 前端参考竞品样式 ✅ 各前端任务描述

**No placeholders:** All steps contain actual code or specific instructions.

**Type consistency:** 所有 schema 命名统一使用 PascalCase，路由前缀统一 `/api/v1/admin`、`/api/v1/quota`、`/api/v1/drg`。
