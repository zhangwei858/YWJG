-- =====================================================
-- 第6轮：系统管理增强 + 生产部署支持
-- =====================================================

-- =====================================================
-- sys_config 系统配置表
-- =====================================================
CREATE TABLE IF NOT EXISTS sys_config (
    id          BIGSERIAL PRIMARY KEY,
    config_key  VARCHAR(64)  UNIQUE NOT NULL,
    config_value TEXT        NOT NULL,
    category    VARCHAR(32)  NOT NULL,      -- system/notification/security
    description VARCHAR(256),
    updated_by  BIGINT       REFERENCES sys_user(id),
    updated_at  TIMESTAMPTZ  DEFAULT NOW(),
    is_deleted  SMALLINT     DEFAULT 0
);

-- 种子数据
INSERT INTO sys_config (config_key, config_value, category, description) VALUES
    ('system.name', '医院医务监管系统', 'system', '系统名称'),
    ('system.version', '1.0.0', 'system', '系统版本号'),
    ('notice.default_expire_days', '30', 'notification', '通知默认有效期天数'),
    ('incident.level1_auto_notify', 'true', 'notification', 'I级事件自动通知院领导'),
    ('credential.auto_revoke_on_leave', 'true', 'security', '医师离职自动撤销资质')
ON CONFLICT (config_key) DO NOTHING;

-- =====================================================
-- dict_item 字典数据表
-- =====================================================
CREATE TABLE IF NOT EXISTS dict_item (
    id          BIGSERIAL PRIMARY KEY,
    dict_code   VARCHAR(64)  NOT NULL,         -- 字典编码
    dict_value  VARCHAR(64)  NOT NULL,         -- 字典值
    dict_label  VARCHAR(128) NOT NULL,         -- 字典标签
    parent_code VARCHAR(64),                   -- 父字典编码（层级）
    sort_order  INTEGER      NOT NULL DEFAULT 0,
    is_active   SMALLINT     NOT NULL DEFAULT 1,
    remark      VARCHAR(256),
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW(),
    is_deleted  SMALLINT   DEFAULT 0,
    UNIQUE(dict_code, dict_value)
);

CREATE INDEX IF NOT EXISTS idx_dict_code ON dict_item(dict_code, is_active);

-- 职称字典种子数据
INSERT INTO dict_item (dict_code, dict_value, dict_label, sort_order) VALUES
    ('title', '051', '住院医师', 1),
    ('title', '052', '住院医师(高年资)', 2),
    ('title', '053', '住院医师(资深)', 3),
    ('title', '061', '主治医师', 4),
    ('title', '062', '主治医师(高年资)', 5),
    ('title', '071', '副主任医师', 6),
    ('title', '072', '副主任医师(高年资)', 7),
    ('title', '073', '副主任医师(资深)', 8),
    ('title', '081', '主任医师', 9),
    ('title', '082', '主任医师(高年资)', 10),
    ('title', '083', '主任医师(资深)', 11)
ON CONFLICT (dict_code, dict_value) DO NOTHING;

-- =====================================================
-- 触发器：updated_at 自动更新
-- =====================================================
DROP TRIGGER IF EXISTS trg_sys_config_updated_at ON sys_config;
CREATE TRIGGER trg_sys_config_updated_at
    BEFORE UPDATE ON sys_config FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_dict_item_updated_at ON dict_item;
CREATE TRIGGER trg_dict_item_updated_at
    BEFORE UPDATE ON dict_item FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- =====================================================
-- 审计触发器
-- =====================================================
DROP TRIGGER IF EXISTS trg_audit_sys_config ON sys_config;
CREATE TRIGGER trg_audit_sys_config
    AFTER INSERT OR UPDATE OR DELETE ON sys_config
    FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('sys_config');

DROP TRIGGER IF EXISTS trg_audit_dict_item ON dict_item;
CREATE TRIGGER trg_audit_dict_item
    AFTER INSERT OR UPDATE OR DELETE ON dict_item
    FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('dict_item');

-- =====================================================
-- 权限种子
-- =====================================================
-- 先确认权限存在（幂等）
INSERT INTO sys_permission (perm_code, perm_name, module, is_deleted)
VALUES
    ('system:config:read', '系统配置查询', 'system', 0),
    ('system:config:write', '系统配置修改', 'system', 0),
    ('system:dict:read', '字典查询', 'system', 0),
    ('system:dict:write', '字典修改', 'system', 0),
    ('system:audit:read', '审计日志查询', 'system', 0),
    ('system:user:password', '用户密码管理', 'system', 0)
ON CONFLICT (perm_code) DO NOTHING;

-- 将权限绑定到 admin 角色
WITH admin_role AS (SELECT id FROM sys_role WHERE role_code = 'admin' AND is_deleted = 0),
     new_perms AS (SELECT id FROM sys_permission WHERE perm_code IN (
         'system:config:read','system:config:write','system:dict:read',
         'system:dict:write','system:audit:read','system:user:password'
     ) AND is_deleted = 0)
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT ar.id, np.id FROM admin_role ar, new_perms np
ON CONFLICT DO NOTHING;
