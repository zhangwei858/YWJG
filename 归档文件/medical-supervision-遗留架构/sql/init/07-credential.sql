-- sql/init/07-credential.sql
-- 资质授权模块：credential + credential_type + rule_definition + 序列 + 函数 + 种子数据
-- 第2轮新增

-- =====================================================
-- 1. credential 资质授权主表
-- =====================================================
CREATE TABLE IF NOT EXISTS credential (
    id                      BIGSERIAL PRIMARY KEY,
    apply_no                VARCHAR(32)  UNIQUE,             -- 申请单号 CRD-PRS-YYYYMMDD-NNNNNN
    physician_id            BIGINT       NOT NULL REFERENCES physician(id),
    credential_type         VARCHAR(32)  NOT NULL,           -- 类型: prescription/surgery/tech_access
    credential_subtype      VARCHAR(64),                     -- 子类型: 抗菌药物/麻精药品/一级手术等
    scope                   VARCHAR(256),                     -- 授权范围描述
    status                  SMALLINT     NOT NULL DEFAULT 0, -- 0待审批 1有效 2已过期 3已撤销 4已拒绝
    apply_date              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    effective_date          DATE,                            -- 生效日期
    expiry_date             DATE,                            -- 到期日期
    approved_by             BIGINT,                          -- 最终审批人ID
    approved_at             TIMESTAMPTZ,                      -- 审批完成时间
    approve_comment         TEXT,                             -- 审批意见
    revoked_reason          VARCHAR(256),                     -- 撤销原因
    revoked_at              TIMESTAMPTZ,                      -- 撤销时间
    certificate_file        VARCHAR(128),                     -- 证书文件存储路径
    workflow_instance_id    VARCHAR(64),                      -- 关联审批流程实例
    created_by              BIGINT,                           -- 创建人（申请人）
    updated_by              BIGINT,                           -- 更新人
    created_at              TIMESTAMPTZ DEFAULT NOW(),
    updated_at              TIMESTAMPTZ DEFAULT NOW(),
    is_deleted              SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_credential_physician ON credential(physician_id, status);
CREATE INDEX IF NOT EXISTS idx_credential_expiry ON credential(expiry_date, status) WHERE is_deleted = 0;
CREATE INDEX IF NOT EXISTS idx_credential_type ON credential(credential_type, credential_subtype, status);
CREATE INDEX IF NOT EXISTS idx_credential_apply_no ON credential(apply_no);

COMMENT ON TABLE credential IS '资质授权记录表 — 处方权/手术权/技术准入的全生命周期';
COMMENT ON COLUMN credential.credential_type IS '类型: prescription=处方权, surgery=手术权, tech_access=技术准入';
COMMENT ON COLUMN credential.credential_subtype IS '子类型: 如 antibiotic(抗菌药物), narcotic(麻精药品), level_1(一级手术)等';
COMMENT ON COLUMN credential.status IS '0=待审批 1=有效 2=已过期 3=已撤销 4=已拒绝';

-- =====================================================
-- 2. credential_type 资质类型配置表
-- =====================================================
CREATE TABLE IF NOT EXISTS credential_type (
    id              BIGSERIAL PRIMARY KEY,
    type_code       VARCHAR(32)  UNIQUE NOT NULL,
    type_name       VARCHAR(64)  NOT NULL,
    parent_code     VARCHAR(32),
    required_title  VARCHAR(16),                           -- 最低职称要求
    need_training   SMALLINT     NOT NULL DEFAULT 0,
    training_doc    VARCHAR(256),
    validity_years  INTEGER      NOT NULL DEFAULT 2,
    auto_expire     SMALLINT     NOT NULL DEFAULT 1,
    sort_order      INTEGER      NOT NULL DEFAULT 0,
    is_active       SMALLINT     NOT NULL DEFAULT 1,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_cred_type_parent ON credential_type(parent_code, is_active);

COMMENT ON TABLE credential_type IS '资质类型配置表';
COMMENT ON COLUMN credential_type.required_title IS '最低职称代码（对应 physician.title_code）';

-- =====================================================
-- 3. rule_definition 规则定义表
-- =====================================================
CREATE TABLE IF NOT EXISTS rule_definition (
    id              BIGSERIAL PRIMARY KEY,
    rule_id         VARCHAR(32)  UNIQUE NOT NULL,
    rule_name       VARCHAR(128) NOT NULL,
    rule_group      VARCHAR(32)  NOT NULL,
    description     TEXT,
    priority        INTEGER      NOT NULL DEFAULT 0,
    status          SMALLINT     NOT NULL DEFAULT 1,        -- 1启用 0禁用
    rule_config     JSONB        NOT NULL,
    version         VARCHAR(16)  NOT NULL DEFAULT '1.0.0',
    effective_date  DATE,
    expiry_date     DATE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    is_deleted      SMALLINT   DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_rule_group ON rule_definition(rule_group, status);
CREATE INDEX IF NOT EXISTS idx_rule_id ON rule_definition(rule_id);

COMMENT ON TABLE rule_definition IS '规则引擎定义表 — JSON 配置化规则';

-- =====================================================
-- 4. 序列：资质编号生成
-- =====================================================
CREATE SEQUENCE IF NOT EXISTS seq_credential_no START WITH 1 INCREMENT BY 1;

-- =====================================================
-- 5. 函数：fn_generate_credential_no
--    格式: CRD-{TYPE_PREFIX}-{YYYYMMDD}-{NNNNNN}
-- =====================================================
CREATE OR REPLACE FUNCTION fn_generate_credential_no(
    p_credential_type VARCHAR
) RETURNS VARCHAR AS $$
DECLARE
    v_type_prefix VARCHAR(8);
    v_date_str    VARCHAR(8);
    v_seq         VARCHAR(6);
    v_no          VARCHAR(32);
BEGIN
    v_type_prefix := CASE p_credential_type
        WHEN 'prescription'            THEN 'PRS'
        WHEN 'prescription_antibiotic' THEN 'PRA'
        WHEN 'prescription_narcotic'   THEN 'PRN'
        WHEN 'prescription_special'    THEN 'PSP'
        WHEN 'surgery'                 THEN 'SRG'
        WHEN 'surgery_level_1'         THEN 'SR1'
        WHEN 'surgery_level_2'         THEN 'SR2'
        WHEN 'surgery_level_3'         THEN 'SR3'
        WHEN 'surgery_level_4'         THEN 'SR4'
        WHEN 'tech_access'             THEN 'TEC'
        ELSE 'GEN'
    END;
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_credential_no')::TEXT), 6, '0')
    INTO v_seq;
    v_no := 'CRD-' || v_type_prefix || '-' || v_date_str || '-' || v_seq;
    RETURN v_no;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =====================================================
-- 6. 种子数据：资质类型
-- =====================================================
INSERT INTO credential_type (type_code, type_name, parent_code, required_title, need_training, training_doc, validity_years, sort_order)
VALUES
    -- 处方权
    ('prescription',            '处方权',           NULL,           NULL,    0, NULL,       2,  1),
    ('prescription_antibiotic', '抗菌药物处方权',   'prescription', '061',   1, 'antibiotic_training_cert.pdf', 2, 2),
    ('prescription_narcotic',   '麻精药品处方权',   'prescription', '071',   1, 'narcotic_training_cert.pdf', 1, 3),
    ('prescription_special',    '特殊使用级处方权', 'prescription', '071',   1, 'special_antibiotic_cert.pdf', 1, 4),
    -- 手术权
    ('surgery',            '手术权',       NULL,      NULL,    0, NULL, 2, 10),
    ('surgery_level_1',    '一级手术权限', 'surgery', '051',   0, NULL, 2, 11),
    ('surgery_level_2',    '二级手术权限', 'surgery', '051',   0, NULL, 2, 12),
    ('surgery_level_3',    '三级手术权限', 'surgery', '061',   0, NULL, 2, 13),
    ('surgery_level_4',    '四级手术权限', 'surgery', '071',   0, NULL, 2, 14)
ON CONFLICT (type_code) DO NOTHING;

-- =====================================================
-- 7. 种子数据：资质授权规则
-- =====================================================
INSERT INTO rule_definition (rule_id, rule_name, rule_group, description, priority, status, rule_config, version)
VALUES
    ('R-CRE-001', '处方权职称匹配校验', 'credential.apply', '申请抗菌药物/麻精药品处方权需主治医师以上职称', 1, 1,
     '{"conditions":[{"field":"credential_type","operator":"IN","value":["prescription_antibiotic","prescription_narcotic"]},{"field":"title_code","operator":"NOT_IN","value":["051","052","053"]}],"actions":[{"type":"REJECT","message":"抗菌药物/麻精药品处方权需主治医师及以上职称"}]}',
     '1.0.0'),
    ('R-CRE-002', '麻精药品培训合格前置', 'credential.apply', '麻精药品处方权须提供培训合格证书', 2, 1,
     '{"conditions":[{"field":"credential_type","operator":"IN","value":["prescription_narcotic"]}],"actions":[{"type":"WARN","message":"麻精药品处方权需提供培训合格证书","require_attachment":true}]}',
     '1.0.0'),
    ('R-CRE-003', '手术权限职称匹配', 'credential.apply', '四级手术需副主任医师以上职称', 1, 1,
     '{"conditions":[{"field":"credential_type","operator":"IN","value":["surgery_level_4"]},{"field":"title_code","operator":"NOT_IN","value":["071","072","073"]}],"actions":[{"type":"REJECT","message":"四级手术需副主任医师及以上职称"}]}',
     '1.0.0'),
    ('R-CRE-004', '重复申请校验', 'credential.apply', '同一类型资质已有有效记录或待审批申请时拒绝（service 层实现）', 3, 1,
     '{"conditions":[],"actions":[{"type":"REJECT","message":"该资质类型已有有效记录或待审批申请，请勿重复提交"}]}',
     '1.0.0'),
    ('R-CRE-005', '资质到期前预警', 'credential.expiry_check', '到期前30/15/7天自动预警', 0, 1,
     '{"conditions":[],"actions":[{"type":"NOTIFY","channels":["system","sms"]}]}',
     '1.0.0')
ON CONFLICT (rule_id) DO NOTHING;

-- =====================================================
-- 8. 种子数据：新增权限（sys_permission）
-- =====================================================
INSERT INTO sys_permission (perm_code, perm_name, module, sort_order)
VALUES
    ('credential:read',    '资质查询',     'credential', 1),
    ('credential:apply',   '资质申请',     'credential', 2),
    ('credential:approve', '资质审批',     'credential', 3),
    ('credential:revoke',  '资质撤销',     'credential', 4),
    ('credential:config',  '资质类型配置', 'credential', 5)
ON CONFLICT (perm_code) DO NOTHING;

-- 给管理员角色（id=1）分配资质权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 1, p.id FROM sys_permission p
WHERE p.perm_code IN ('credential:read','credential:apply','credential:approve','credential:revoke','credential:config')
  AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 给医务专员角色（id=3，role_code='medical_affairs'）分配资质审批权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT 3, p.id FROM sys_permission p
WHERE p.perm_code IN ('credential:read','credential:approve','credential:revoke')
  AND p.is_deleted = 0
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- =====================================================
-- 9. 触发器：updated_at 自动维护 + 审计日志（复用第1轮的 fn_auto_updated_at / fn_audit_trigger）
-- =====================================================
DROP TRIGGER IF EXISTS trg_credential_updated_at ON credential;
CREATE TRIGGER trg_credential_updated_at
    BEFORE UPDATE ON credential FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_credential_type_updated_at ON credential_type;
CREATE TRIGGER trg_credential_type_updated_at
    BEFORE UPDATE ON credential_type FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_audit_credential ON credential;
CREATE TRIGGER trg_audit_credential
    AFTER INSERT OR UPDATE OR DELETE ON credential
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_credential_type ON credential_type;
CREATE TRIGGER trg_audit_credential_type
    AFTER INSERT OR UPDATE OR DELETE ON credential_type
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
