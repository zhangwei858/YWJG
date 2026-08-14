-- sql/init/02-tables.sql
-- 表结构定义（按依赖顺序：sys_role → sys_permission → sys_role_permission → department → sys_user → physician → physician_education → physician_title_log → audit_log）

-- =====================================================
-- 1. sys_role 系统角色表
-- =====================================================
CREATE TABLE IF NOT EXISTS sys_role (
    id          BIGSERIAL PRIMARY KEY,
    role_code   VARCHAR(32)  UNIQUE NOT NULL,
    role_name   VARCHAR(64)  NOT NULL,
    description VARCHAR(256),
    is_system   SMALLINT     NOT NULL DEFAULT 0,
    level       INTEGER      NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW(),
    is_deleted  SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sys_role_code ON sys_role(role_code);

-- =====================================================
-- 2. sys_permission 权限定义表
-- =====================================================
CREATE TABLE IF NOT EXISTS sys_permission (
    id          BIGSERIAL PRIMARY KEY,
    perm_code   VARCHAR(128) UNIQUE NOT NULL,
    perm_name   VARCHAR(128) NOT NULL,
    module      VARCHAR(32)  NOT NULL,
    parent_id   BIGINT       REFERENCES sys_permission(id),
    sort_order  INTEGER      NOT NULL DEFAULT 0,
    is_system   SMALLINT     NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW(),
    is_deleted  SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sys_perm_code ON sys_permission(perm_code);
CREATE INDEX IF NOT EXISTS idx_sys_perm_module ON sys_permission(module);

-- =====================================================
-- 3. sys_role_permission 角色-权限映射
-- =====================================================
CREATE TABLE IF NOT EXISTS sys_role_permission (
    id      BIGSERIAL PRIMARY KEY,
    role_id BIGINT NOT NULL REFERENCES sys_role(id),
    perm_id BIGINT NOT NULL REFERENCES sys_permission(id),
    UNIQUE(role_id, perm_id)
);
CREATE INDEX IF NOT EXISTS idx_role_perm_role ON sys_role_permission(role_id);

-- =====================================================
-- 4. department 科室表（parent_id 为 BIGINT，需先建表再插入种子数据）
--    注：设计稿中 created_by/updated_by REFERENCES sys_user(id) 与 sys_user.dept_id REFERENCES department(id)
--    存在循环依赖。此处去掉 department 的 FK 约束（保留字段，仅作为创建人记录）
-- =====================================================
CREATE TABLE IF NOT EXISTS department (
    id            BIGSERIAL PRIMARY KEY,
    dept_code     VARCHAR(32)  UNIQUE NOT NULL,
    dept_name     VARCHAR(128) NOT NULL,
    parent_id     BIGINT       REFERENCES department(id),
    category      VARCHAR(32)  NOT NULL DEFAULT 'clinical',
    sort_order    INTEGER      NOT NULL DEFAULT 0,
    contact_phone VARCHAR(32),
    contact_person VARCHAR(64),
    status        SMALLINT     NOT NULL DEFAULT 1,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW(),
    created_by    BIGINT,
    updated_by    BIGINT,
    is_deleted    SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_dept_parent ON department(parent_id);
CREATE INDEX IF NOT EXISTS idx_dept_category ON department(category, status);
CREATE INDEX IF NOT EXISTS idx_dept_code ON department(dept_code);

-- =====================================================
-- 5. sys_user 系统用户表
-- =====================================================
CREATE TABLE IF NOT EXISTS sys_user (
    id                  BIGSERIAL PRIMARY KEY,
    username            VARCHAR(64)  UNIQUE NOT NULL,
    password_hash       VARCHAR(256) NOT NULL,
    real_name           VARCHAR(64)  NOT NULL,
    phone_encrypted     VARCHAR(256),
    email               VARCHAR(128),
    id_card_encrypted   VARCHAR(256),
    role_id             BIGINT       NOT NULL REFERENCES sys_role(id),
    physician_id        BIGINT,
    dept_id             BIGINT       REFERENCES department(id),
    status              SMALLINT     NOT NULL DEFAULT 1,
    last_login_at       TIMESTAMPTZ,
    login_fail_count    INTEGER      NOT NULL DEFAULT 0,
    locked_until        TIMESTAMPTZ,
    password_expired_at TIMESTAMPTZ,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    is_deleted          SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sys_user_username ON sys_user(username);
CREATE INDEX IF NOT EXISTS idx_sys_user_role ON sys_user(role_id);
CREATE INDEX IF NOT EXISTS idx_sys_user_dept ON sys_user(dept_id);
CREATE INDEX IF NOT EXISTS idx_sys_user_status ON sys_user(status);

-- =====================================================
-- 6. physician 医师档案表
-- =====================================================
CREATE TABLE IF NOT EXISTS physician (
    id                  BIGSERIAL PRIMARY KEY,
    physician_code      VARCHAR(32)  UNIQUE NOT NULL,
    practitioner_no     VARCHAR(32)  UNIQUE NOT NULL,
    name                VARCHAR(64)  NOT NULL,
    gender              SMALLINT     NOT NULL,
    birth_date          DATE,
    id_card_encrypted   VARCHAR(256),
    phone_encrypted     VARCHAR(256),
    dept_id             BIGINT       REFERENCES department(id),
    title_code          VARCHAR(16),
    title_name          VARCHAR(64),
    practice_category   VARCHAR(16),
    practice_scope      VARCHAR(256),
    practice_location   VARCHAR(128),
    photo_url           VARCHAR(256),
    status              SMALLINT     NOT NULL DEFAULT 1,
    hire_date           DATE        NOT NULL,
    leave_date          DATE,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    created_by          BIGINT       NOT NULL REFERENCES sys_user(id),
    updated_by          BIGINT,
    is_deleted          SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_physician_dept_status ON physician(dept_id, status);
CREATE INDEX IF NOT EXISTS idx_physician_practitioner ON physician(practitioner_no);
CREATE INDEX IF NOT EXISTS idx_physician_name ON physician(name);
CREATE INDEX IF NOT EXISTS idx_physician_code ON physician(physician_code);

-- =====================================================
-- 7. physician_education 医师教育经历表
-- =====================================================
CREATE TABLE IF NOT EXISTS physician_education (
    id              BIGSERIAL PRIMARY KEY,
    physician_id    BIGINT       NOT NULL REFERENCES physician(id) ON DELETE CASCADE,
    education_level VARCHAR(32)  NOT NULL,
    school          VARCHAR(128) NOT NULL,
    major           VARCHAR(128),
    degree          VARCHAR(32),
    start_date      DATE,
    graduate_date   DATE,
    is_primary      SMALLINT     NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_edu_physician ON physician_education(physician_id);

-- =====================================================
-- 8. physician_title_log 职称变更记录表
-- =====================================================
CREATE TABLE IF NOT EXISTS physician_title_log (
    id                     BIGSERIAL PRIMARY KEY,
    physician_id           BIGINT       NOT NULL REFERENCES physician(id) ON DELETE CASCADE,
    old_title_code         VARCHAR(16),
    old_title_name         VARCHAR(64),
    new_title_code         VARCHAR(16)  NOT NULL,
    new_title_name         VARCHAR(64)  NOT NULL,
    change_reason          VARCHAR(256),
    approved_by            BIGINT       REFERENCES sys_user(id),
    approved_at            TIMESTAMPTZ,
    workflow_instance_id   VARCHAR(64),
    status                 SMALLINT     NOT NULL DEFAULT 0,
    created_at             TIMESTAMPTZ DEFAULT NOW(),
    updated_at             TIMESTAMPTZ DEFAULT NOW(),
    is_deleted             SMALLINT     DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_title_log_physician ON physician_title_log(physician_id);
CREATE INDEX IF NOT EXISTS idx_title_log_status ON physician_title_log(status, created_at);

-- =====================================================
-- 9. audit_log 审计日志表（按月分区，等保三级要求）
-- =====================================================
CREATE TABLE IF NOT EXISTS audit_log (
    id              BIGSERIAL,
    user_id         BIGINT       NOT NULL,
    user_name       VARCHAR(64)  NOT NULL,
    user_role       VARCHAR(32),
    module          VARCHAR(32)  NOT NULL,
    action          VARCHAR(16)  NOT NULL,
    target_type     VARCHAR(32),
    target_id       VARCHAR(64),
    target_name     VARCHAR(128),
    before_data     JSONB,
    after_data      JSONB,
    request_url     VARCHAR(256),
    request_method  VARCHAR(8),
    request_ip      VARCHAR(45),
    user_agent      VARCHAR(256),
    result          SMALLINT     NOT NULL,
    error_msg       TEXT,
    is_deleted      SMALLINT     DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (id, created_at)
) PARTITION BY RANGE(created_at);

-- 创建分区（如已存在则跳过）
CREATE TABLE IF NOT EXISTS audit_log_p202608
    PARTITION OF audit_log FOR VALUES FROM (MINVALUE) TO ('2026-09-01');
CREATE TABLE IF NOT EXISTS audit_log_p202609
    PARTITION OF audit_log FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');
CREATE TABLE IF NOT EXISTS audit_log_pmax
    PARTITION OF audit_log DEFAULT;

CREATE INDEX IF NOT EXISTS idx_audit_user_time ON audit_log(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_module_time ON audit_log(module, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_log(target_type, target_id);
CREATE INDEX IF NOT EXISTS idx_audit_after_gin ON audit_log USING GIN (after_data);
