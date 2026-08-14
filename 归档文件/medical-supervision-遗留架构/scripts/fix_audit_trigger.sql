-- 修复 fn_auto_audit_log 函数，使其写入 audit_log 的所有必需列
-- 原函数只插入了 10 列，但 audit_log 表有 19 列
-- PostgreSQL 触发器函数不能声明参数，使用 TG_ARGV[0] 获取调用时传入的参数

DROP FUNCTION IF EXISTS fn_auto_audit_log();

CREATE OR REPLACE FUNCTION fn_auto_audit_log()
RETURNS TRIGGER AS $$
DECLARE
    v_module VARCHAR(32);
BEGIN
    v_module := COALESCE(TG_ARGV[0], TG_TABLE_NAME);
    INSERT INTO audit_log (
        user_id, user_name, user_role, module,
        action, target_type, target_id, target_name,
        before_data, after_data,
        request_url, request_method, request_ip, user_agent,
        result, error_msg, created_at, is_deleted
    )
    VALUES (
        0, 'system', NULL, v_module,
        CASE WHEN TG_OP = 'INSERT' THEN 'CREATE'
             WHEN TG_OP = 'UPDATE' THEN 'UPDATE'
             WHEN TG_OP = 'DELETE' THEN 'DELETE'
        END,
        TG_TABLE_NAME,
        CASE WHEN TG_OP != 'DELETE' THEN COALESCE(NEW.id::TEXT, '')
             ELSE COALESCE(OLD.id::TEXT, '')
        END,
        NULL,
        CASE WHEN TG_OP != 'DELETE' THEN to_jsonb(NEW) ELSE NULL END,
        CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE NULL END,
        NULL, NULL, NULL, NULL,
        1, NULL, NOW(), 0
    );
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$ LANGUAGE plpgsql;

-- 重新绑定触发器到 sys_config 和 dict_item
DROP TRIGGER IF EXISTS trg_audit_sys_config ON sys_config;
CREATE TRIGGER trg_audit_sys_config
    AFTER INSERT OR UPDATE OR DELETE ON sys_config
    FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('sys_config');

DROP TRIGGER IF EXISTS trg_audit_dict_item ON dict_item;
CREATE TRIGGER trg_audit_dict_item
    AFTER INSERT OR UPDATE OR DELETE ON dict_item
    FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('dict_item');
