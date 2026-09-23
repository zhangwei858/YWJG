-- ============================================================================
-- 共享数据库函数：PostgreSQL -> MySQL 8.0 人工翻译（YWJG MySQL 迁移 Phase 2）
--
-- PG 侧这 11 个函数按「共享函数冗余分发」约定出现在每个服务的基线里，MySQL 同样随
-- 每个服务的 V2 脚本落一份（全部 DROP + CREATE，可重复执行）。
--
-- 前置条件：binlog 开启时必须 SET GLOBAL log_bin_trust_function_creators = 1，
--          否则声明为 MODIFIES SQL DATA 的函数无法创建（错误 1418）。
--          本地库由 tools/mysql-migration/apply_baselines.py 负责置位，容器库见
--          docker-compose.infra.yml 的 mysql 启动参数。
--
-- 与 PG 的差异（都是不得不改的地方）：
--   1. MySQL 无 SEQUENCE，NEXTVAL() 由 fn_nextval() + public.ywjg_sequence 计数表承担；
--      因此这些编号函数的特征从 PG 的 SECURITY DEFINER 变成 MODIFIES SQL DATA。
--   2. fn_change_physician_status 在 PG 里写的是表 physician，而真实表名是
--      admin.t_admin_physician（源库既有隐患：调用即报 relation "physician" does not exist）。
--      这里按真实表名落实，属行为修正。
--   3. PG 的 RAISE EXCEPTION -> SIGNAL SQLSTATE '45000'；RAISE NOTICE（仅日志）不产出。
--   4. fn_auto_updated_at / fn_audit_trigger / fn_auto_audit_log 是触发器函数，
--      MySQL 由 gen_triggers.py 生成的逐表触发器 + public.sp_audit_log 承担，此处不再翻译。
-- ============================================================================
DELIMITER //

DROP FUNCTION IF EXISTS `public`.`fn_nextval` //
CREATE FUNCTION `public`.`fn_nextval`(p_name VARCHAR(128)) RETURNS BIGINT
MODIFIES SQL DATA
BEGIN
    -- LAST_INSERT_ID(expr) 把新值挂在当前连接上，多连接并发取值不会互相串号
    UPDATE `public`.`ywjg_sequence`
       SET `current_value` = LAST_INSERT_ID(`current_value` + `increment_by`)
     WHERE `name` = p_name;
    IF ROW_COUNT() = 0 THEN
        INSERT INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`)
        VALUES (p_name, 1, 1);
        RETURN 1;
    END IF;
    RETURN LAST_INSERT_ID();
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_consult_no` //
CREATE FUNCTION `public`.`fn_generate_consult_no`() RETURNS VARCHAR(32)
MODIFIES SQL DATA
BEGIN
    RETURN CONCAT('CON-', DATE_FORMAT(CURRENT_DATE, '%Y%m%d'), '-',
                  LPAD(`public`.`fn_nextval`('public.seq_consultation_no'), 4, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_incident_no` //
CREATE FUNCTION `public`.`fn_generate_incident_no`() RETURNS VARCHAR(32)
MODIFIES SQL DATA
BEGIN
    RETURN CONCAT('INC-', DATE_FORMAT(CURRENT_DATE, '%Y%m%d'), '-',
                  LPAD(`public`.`fn_nextval`('public.seq_incident_no'), 4, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_mdt_no` //
CREATE FUNCTION `public`.`fn_generate_mdt_no`() RETURNS VARCHAR(32)
MODIFIES SQL DATA
BEGIN
    RETURN CONCAT('MDT-', DATE_FORMAT(CURRENT_DATE, '%Y%m%d'), '-',
                  LPAD(`public`.`fn_nextval`('public.seq_mdt_no'), 4, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_surgery_report_no` //
CREATE FUNCTION `public`.`fn_generate_surgery_report_no`() RETURNS VARCHAR(32)
MODIFIES SQL DATA
BEGIN
    RETURN CONCAT('SRG-', DATE_FORMAT(CURRENT_DATE, '%Y%m%d'), '-',
                  LPAD(`public`.`fn_nextval`('public.seq_surgery_report_no'), 4, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_credential_no` //
CREATE FUNCTION `public`.`fn_generate_credential_no`(p_credential_type VARCHAR(32))
    RETURNS VARCHAR(32)
MODIFIES SQL DATA
BEGIN
    DECLARE v_prefix VARCHAR(8) DEFAULT 'GEN';
    SET v_prefix = CASE p_credential_type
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
    RETURN CONCAT('CRD-', v_prefix, '-', DATE_FORMAT(CURRENT_DATE, '%Y%m%d'), '-',
                  LPAD(`public`.`fn_nextval`('public.seq_credential_no'), 6, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_survey_code` //
CREATE FUNCTION `public`.`fn_generate_survey_code`() RETURNS VARCHAR(32)
MODIFIES SQL DATA
BEGIN
    -- 序列名沿用 V2 修正后的限定写法 admin.satisfaction_survey_id_seq
    RETURN CONCAT('SAT', DATE_FORMAT(NOW(), '%Y%m%d%H%i%s'), '-',
                  LPAD(`public`.`fn_nextval`('admin.satisfaction_survey_id_seq'), 4, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_generate_physician_code` //
CREATE FUNCTION `public`.`fn_generate_physician_code`() RETURNS VARCHAR(32)
READS SQL DATA
BEGIN
    DECLARE v_year VARCHAR(4) DEFAULT DATE_FORMAT(CURRENT_DATE, '%Y');
    DECLARE v_seq INT DEFAULT 0;
    SELECT COALESCE(MAX(CAST(SUBSTRING(`physician_code`, 10) AS UNSIGNED)), 0) INTO v_seq
      FROM `admin`.`t_admin_physician`
     WHERE `physician_code` LIKE CONCAT('PHY-', v_year, '-%')
       AND COALESCE(`is_deleted`, 0) = 0;
    RETURN CONCAT('PHY-', v_year, '-', LPAD(v_seq + 1, 4, '0'));
END //

DROP FUNCTION IF EXISTS `public`.`fn_change_physician_status` //
CREATE FUNCTION `public`.`fn_change_physician_status`(
    p_physician_id BIGINT, p_new_status SMALLINT, p_operator_id BIGINT, p_reason VARCHAR(255))
    RETURNS TINYINT(1)
MODIFIES SQL DATA
BEGIN
    DECLARE v_old SMALLINT DEFAULT NULL;
    DECLARE v_found INT DEFAULT 0;
    SELECT `status` INTO v_old
      FROM `admin`.`t_admin_physician`
     WHERE `id` = p_physician_id AND COALESCE(`is_deleted`, 0) = 0
     FOR UPDATE;
    SET v_found = ROW_COUNT();
    IF v_found = 0 THEN
        SET @ywjg_msg = CONCAT('医师不存在: ', p_physician_id);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = @ywjg_msg;
    END IF;
    IF v_old = 2 AND p_new_status = 1 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '离职医师不可直接变更为在职';
    END IF;
    UPDATE `admin`.`t_admin_physician`
       SET `status` = p_new_status,
           `leave_date` = IF(p_new_status IN (2, 3), CURRENT_DATE, `leave_date`),
           `updated_at` = NOW(),
           `updated_by` = p_operator_id
     WHERE `id` = p_physician_id;
    -- PG 侧此处只有一条 RAISE NOTICE（提示需同步撤销资质），MySQL 不产出
    RETURN 1;
END //

DELIMITER ;
