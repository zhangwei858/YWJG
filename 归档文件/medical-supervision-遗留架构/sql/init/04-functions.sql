-- sql/init/04-functions.sql
-- 数据库函数定义

-- =====================================================
-- fn_generate_physician_code 医师工号生成
-- 格式: PHY-YYYY-NNNN
-- =====================================================
CREATE OR REPLACE FUNCTION fn_generate_physician_code()
RETURNS VARCHAR AS $$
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
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- =====================================================
-- fn_change_physician_status 医师状态变更（联动撤销资质在第2轮实现）
-- =====================================================
CREATE OR REPLACE FUNCTION fn_change_physician_status(
    p_physician_id BIGINT,
    p_new_status   SMALLINT,
    p_operator_id  BIGINT,
    p_reason       VARCHAR(256) DEFAULT NULL
) RETURNS BOOLEAN AS $$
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
$$ LANGUAGE plpgsql SECURITY DEFINER;
