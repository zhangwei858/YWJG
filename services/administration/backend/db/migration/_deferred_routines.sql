-- 以下 PG 对象无法自动翻译（MySQL 触发器不能泛化 to_jsonb(NEW)），
-- 由 tools/mysql-migration/gen_triggers.py 逐表再生为 MySQL 存储过程 + 触发器：

CREATE OR REPLACE FUNCTION public.fn_auto_updated_at()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_auto_audit_log()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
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
$function$;

CREATE OR REPLACE FUNCTION public.fn_audit_trigger()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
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
$function$;

CREATE OR REPLACE FUNCTION public.fn_change_physician_status(p_physician_id bigint, p_new_status smallint, p_operator_id bigint, p_reason character varying DEFAULT NULL::character varying)
 RETURNS boolean
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_old_status SMALLINT;
BEGIN
    SELECT status INTO v_old_status
    FROM physician
    WHERE id = p_physician_id AND is_deleted = 0 FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION '医师不存在: %', p_physician_id;
    END IF;

    IF v_old_status = 2 AND p_new_status = 1 THEN
        RAISE EXCEPTION '离职医师不可直接变更为在职';
    END IF;

    UPDATE physician
    SET status = p_new_status,
        leave_date = CASE WHEN p_new_status IN (2, 3) THEN CURRENT_DATE ELSE leave_date END,
        updated_at = NOW(),
        updated_by = p_operator_id
    WHERE id = p_physician_id;

    IF p_new_status IN (2, 3, 4) THEN
        RAISE NOTICE '医师 % 状态变更为 %, 需同步撤销资质（第2轮实现）', p_physician_id, p_new_status;
    END IF;

    RETURN TRUE;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_consult_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_consultation_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'CON-' || v_date_str || '-' || v_seq;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_credential_no(p_credential_type character varying)
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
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
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_incident_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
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
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_mdt_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_mdt_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'MDT-' || v_date_str || '-' || v_seq;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_physician_code()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_year_str VARCHAR(4);
    v_seq INTEGER;
    v_code VARCHAR(32);
BEGIN
    v_year_str := TO_CHAR(CURRENT_DATE, 'YYYY');
    SELECT COALESCE(MAX(SUBSTRING(physician_code FROM 10)::INTEGER), 0)
    INTO v_seq
    FROM physician
    WHERE physician_code LIKE 'PHY-' || v_year_str || '-%'
      AND is_deleted = 0;
    v_code := 'PHY-' || v_year_str || '-' || LPAD((v_seq + 1)::TEXT, 4, '0');
    RETURN v_code;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_surgery_report_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_surgery_report_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'SRG-' || v_date_str || '-' || v_seq;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_survey_code()
 RETURNS text
 LANGUAGE plpgsql
AS $function$ BEGIN RETURN 'SAT' || TO_CHAR(NOW(), 'YYYYMMDDHH24MISS') || LPAD((NEXTVAL('satisfaction_survey_id_seq'))::text, 4, '0'); END;$function$;

CREATE TRIGGER trg_audit_consultation AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_consult FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_consultation_updated_at BEFORE UPDATE ON admin.t_admin_consult FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_credential_type AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_cred_type FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_credential_type_updated_at BEFORE UPDATE ON admin.t_admin_cred_type FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_credential AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_credential FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_credential_updated_at BEFORE UPDATE ON admin.t_admin_credential FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_drug_usage AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_drug_usage FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_drug_usage_updated_at BEFORE UPDATE ON admin.t_admin_drug_usage FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_incident_report AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_incident FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_incident_report_updated_at BEFORE UPDATE ON admin.t_admin_incident FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_incident_investigation_updated_at BEFORE UPDATE ON admin.t_admin_incident_inv FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_medadmin AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_mod_activities FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_audit_notice AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_notice FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_notice_updated_at BEFORE UPDATE ON admin.t_admin_notice FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_physician_education AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_phys_edu FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_physician_education_updated_at BEFORE UPDATE ON admin.t_admin_phys_edu FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_physician_title_log AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_phys_title_log FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_physician_title_log_updated_at BEFORE UPDATE ON admin.t_admin_phys_title_log FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_physician AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_physician FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_physician_updated_at BEFORE UPDATE ON admin.t_admin_physician FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_policy_doc AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_policy FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_policy_doc_updated_at BEFORE UPDATE ON admin.t_admin_policy FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_qc_alerts AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_qc_alert FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_audit_residency_total AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_residency FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_residency_total_updated_at BEFORE UPDATE ON admin.t_admin_residency FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_schedule AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_schedule FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_schedule_updated_at BEFORE UPDATE ON admin.t_admin_schedule FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_supervision_plan AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_superv_plan FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_supervision_plan_updated_at BEFORE UPDATE ON admin.t_admin_superv_plan FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_supervision_record AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_superv_rec FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_supervision_record_updated_at BEFORE UPDATE ON admin.t_admin_superv_rec FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_surgery_report AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_surg_rep FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_surgery_report_updated_at BEFORE UPDATE ON admin.t_admin_surg_rep FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_virtue_log AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_virtue FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_audit_ward_rounds AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_ward_round FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_ward_rounds_updated_at BEFORE UPDATE ON admin.t_admin_ward_round FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_audit_department AFTER INSERT OR DELETE OR UPDATE ON public.department FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE TRIGGER trg_department_updated_at BEFORE UPDATE ON public.department FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE OR REPLACE FUNCTION public.fn_generate_survey_code()
RETURNS text
LANGUAGE plpgsql
AS $function$
BEGIN
  RETURN 'SAT' || TO_CHAR(NOW(), 'YYYYMMDDHH24MISS')
      || LPAD((NEXTVAL('admin.satisfaction_survey_id_seq'))::text, 4, '0');
END;
$function$;
