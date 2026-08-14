-- sql/init/05-triggers.sql
-- 触发器定义

-- =====================================================
-- fn_auto_updated_at updated_at 自动维护
-- =====================================================
CREATE OR REPLACE FUNCTION fn_auto_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_physician_updated_at ON physician;
CREATE TRIGGER trg_physician_updated_at
    BEFORE UPDATE ON physician FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_department_updated_at ON department;
CREATE TRIGGER trg_department_updated_at
    BEFORE UPDATE ON department FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_sys_user_updated_at ON sys_user;
CREATE TRIGGER trg_sys_user_updated_at
    BEFORE UPDATE ON sys_user FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_sys_role_updated_at ON sys_role;
CREATE TRIGGER trg_sys_role_updated_at
    BEFORE UPDATE ON sys_role FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_sys_permission_updated_at ON sys_permission;
CREATE TRIGGER trg_sys_permission_updated_at
    BEFORE UPDATE ON sys_permission FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_physician_education_updated_at ON physician_education;
CREATE TRIGGER trg_physician_education_updated_at
    BEFORE UPDATE ON physician_education FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

DROP TRIGGER IF EXISTS trg_physician_title_log_updated_at ON physician_title_log;
CREATE TRIGGER trg_physician_title_log_updated_at
    BEFORE UPDATE ON physician_title_log FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- =====================================================
-- fn_audit_trigger 审计日志触发器
-- 通过会话变量 app.user_id / app.user_name / app.module 注入操作人信息
-- =====================================================
CREATE OR REPLACE FUNCTION fn_audit_trigger()
RETURNS TRIGGER AS $$
DECLARE
    v_user_id_str TEXT := current_setting('app.user_id', TRUE);
    v_user_id   BIGINT;
    v_user_name VARCHAR(64) := current_setting('app.user_name', TRUE);
    v_module    VARCHAR(32) := current_setting('app.module', TRUE);
    v_target_name VARCHAR(128);
    v_row JSONB;
BEGIN
    -- 解析用户ID（空字符串或 NULL 时记为 system）
    v_user_id := NULLIF(v_user_id_str, '')::BIGINT;
    IF v_user_id IS NULL THEN
        v_user_id := 0;
        v_user_name := COALESCE(v_user_name, 'system');
    END IF;
    v_module := COALESCE(v_module, TG_TABLE_NAME);

    -- 通过 to_jsonb 取目标名称字段（兼容所有表，避免直接字段访问报错）
    v_row := CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END;
    v_target_name := COALESCE(
        v_row->>'name',
        v_row->>'dept_name',
        v_row->>'real_name',
        v_row->>'role_name',
        v_row->>'username',
        v_row->>'physician_code',
        v_row->>'id'
    );

    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_log (user_id, user_name, user_role, module, action, target_type, target_id,
                               target_name, after_data, result)
        VALUES (v_user_id, v_user_name, NULL, v_module, 'CREATE',
                TG_TABLE_NAME, NEW.id::TEXT, v_target_name,
                to_jsonb(NEW), 1);
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit_log (user_id, user_name, user_role, module, action, target_type, target_id,
                               target_name, before_data, after_data, result)
        VALUES (v_user_id, v_user_name, NULL, v_module, 'UPDATE',
                TG_TABLE_NAME, NEW.id::TEXT, v_target_name,
                to_jsonb(OLD), to_jsonb(NEW), 1);
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (user_id, user_name, user_role, module, action, target_type, target_id,
                               target_name, before_data, result)
        VALUES (v_user_id, v_user_name, NULL, v_module, 'DELETE',
                TG_TABLE_NAME, OLD.id::TEXT, v_target_name,
                to_jsonb(OLD), 1);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- 绑定到核心业务表（注意：UPDATE/DELETE 才记录 before_data）
DROP TRIGGER IF EXISTS trg_audit_physician ON physician;
CREATE TRIGGER trg_audit_physician
    AFTER INSERT OR UPDATE OR DELETE ON physician
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_department ON department;
CREATE TRIGGER trg_audit_department
    AFTER INSERT OR UPDATE OR DELETE ON department
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_sys_user ON sys_user;
CREATE TRIGGER trg_audit_sys_user
    AFTER INSERT OR UPDATE OR DELETE ON sys_user
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_sys_role ON sys_role;
CREATE TRIGGER trg_audit_sys_role
    AFTER INSERT OR UPDATE OR DELETE ON sys_role
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_physician_education ON physician_education;
CREATE TRIGGER trg_audit_physician_education
    AFTER INSERT OR UPDATE OR DELETE ON physician_education
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

DROP TRIGGER IF EXISTS trg_audit_physician_title_log ON physician_title_log;
CREATE TRIGGER trg_audit_physician_title_log
    AFTER INSERT OR UPDATE OR DELETE ON physician_title_log
    FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
