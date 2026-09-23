-- 由 tools/mysql-migration/gen_triggers.py 生成，来源 D:/代码库/YWJG/services/quota/backend/db/migration_pg/*.sql
-- PG 的通用触发器函数已拆为：通用存储过程 sp_audit_log + 逐表逐事件触发器
-- 前置条件：binlog 开启时须 SET GLOBAL log_bin_trust_function_creators = 1
-- 共享函数随每个服务落一份（与 PG 侧「共享函数冗余分发」约定一致），全量 DROP+CREATE 可重放

USE `public`;
SET time_zone = '+08:00';

-- ==================== public.ywjg_sequence（PG SEQUENCE 等价物） ====================
-- MySQL 没有序列对象。列默认值用的那些已并入 AUTO_INCREMENT，只有被函数/DML 用
-- NEXTVAL() 显式取值的序列需要落成计数表，由 fn_nextval() 递增取值。
CREATE TABLE IF NOT EXISTS `public`.`ywjg_sequence` (
  `name` VARCHAR(128) NOT NULL COMMENT '原 PG 序列全名（schema.seq）',
  `current_value` BIGINT NOT NULL COMMENT '最近一次发出的值',
  `increment_by` INT NOT NULL DEFAULT 1 COMMENT '步长',
  PRIMARY KEY (`name`)
) ENGINE=InnoDB COMMENT='PG SEQUENCE 在 MySQL 的等价物，配合 fn_nextval() 使用';

INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('admin.satisfaction_survey_id_seq', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_consultation_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_credential_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_incident_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_mdt_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_surgery_report_no', 0, 1);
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
DELIMITER //
DROP PROCEDURE IF EXISTS `public`.`sp_audit_log` //
CREATE PROCEDURE `public`.`sp_audit_log`(
    IN p_module VARCHAR(32), IN p_action VARCHAR(16), IN p_target_type VARCHAR(64),
    IN p_target_id VARCHAR(64), IN p_before JSON, IN p_after JSON, IN p_system TINYINT)
BEGIN
    -- 审计上下文来自连接级用户变量（由 ywjg_common.database.set_user_context 设置）
    DECLARE v_uid BIGINT;
    DECLARE v_uname VARCHAR(64);
    DECLARE v_row JSON;
    DECLARE v_tname VARCHAR(128);
    SET v_uid = IF(p_system = 1, 0, CAST(IFNULL(NULLIF(@app_user_id, ''), '0') AS UNSIGNED));
    SET v_uname = IF(p_system = 1, 'system',
                     IFNULL(NULLIF(@app_user_name, ''), IF(v_uid = 0, 'system', NULL)));
    SET v_row = IFNULL(p_after, p_before);
    IF v_row IS NOT NULL THEN
        SET v_tname = COALESCE(
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.dept_name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.real_name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.role_name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.username')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.physician_code')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.code')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.id')));
    END IF;
    INSERT INTO `public`.`audit_log`
        (user_id, user_name, user_role, module, action, target_type, target_id, target_name,
         before_data, after_data, result, created_at, is_deleted)
    VALUES (v_uid, v_uname, NULL,
            IFNULL(NULLIF(@app_module, ''), p_module), p_action, p_target_type, p_target_id,
            v_tname, p_before, p_after, 1, CURRENT_TIMESTAMP(3), 0);
END //
DELIMITER ;

USE `quota`;
DELIMITER //
DROP TRIGGER IF EXISTS `trg_accred_updated_at` //
CREATE TRIGGER `trg_accred_updated_at` BEFORE UPDATE ON `t_quota_acc_score` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_accred_ins` //
CREATE TRIGGER `trg_audit_accred_ins` AFTER INSERT ON `t_quota_acc_score` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_acc_score', 'CREATE', 't_quota_acc_score',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'indicator_id', NEW.`indicator_id`, 'score', NEW.`score`,
            'max_score', NEW.`max_score`, 'compliance_rate', NEW.`compliance_rate`, 'status', NEW.`status`, 'evaluator', NEW.`evaluator`,
            'eval_date', NEW.`eval_date`, 'evidence', NEW.`evidence`, 'issues', NEW.`issues`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`, 'is_deleted', NEW.`is_deleted`, 'updated_by', NEW.`updated_by`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_accred_del` //
CREATE TRIGGER `trg_audit_accred_del` AFTER DELETE ON `t_quota_acc_score` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_acc_score', 'DELETE', 't_quota_acc_score',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'indicator_id', OLD.`indicator_id`, 'score', OLD.`score`,
            'max_score', OLD.`max_score`, 'compliance_rate', OLD.`compliance_rate`, 'status', OLD.`status`, 'evaluator', OLD.`evaluator`,
            'eval_date', OLD.`eval_date`, 'evidence', OLD.`evidence`, 'issues', OLD.`issues`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`, 'is_deleted', OLD.`is_deleted`, 'updated_by', OLD.`updated_by`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_accred_upd` //
CREATE TRIGGER `trg_audit_accred_upd` AFTER UPDATE ON `t_quota_acc_score` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_acc_score', 'UPDATE', 't_quota_acc_score',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'indicator_id', OLD.`indicator_id`, 'score', OLD.`score`,
            'max_score', OLD.`max_score`, 'compliance_rate', OLD.`compliance_rate`, 'status', OLD.`status`, 'evaluator', OLD.`evaluator`,
            'eval_date', OLD.`eval_date`, 'evidence', OLD.`evidence`, 'issues', OLD.`issues`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`, 'is_deleted', OLD.`is_deleted`, 'updated_by', OLD.`updated_by`),
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'indicator_id', NEW.`indicator_id`, 'score', NEW.`score`,
            'max_score', NEW.`max_score`, 'compliance_rate', NEW.`compliance_rate`, 'status', NEW.`status`, 'evaluator', NEW.`evaluator`,
            'eval_date', NEW.`eval_date`, 'evidence', NEW.`evidence`, 'issues', NEW.`issues`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`, 'is_deleted', NEW.`is_deleted`, 'updated_by', NEW.`updated_by`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_homepage_qc_ins` //
CREATE TRIGGER `trg_audit_homepage_qc_ins` AFTER INSERT ON `t_quota_home_qc` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_home_qc', 'CREATE', 't_quota_home_qc',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'patient_name', NEW.`patient_name`, 'record_id', NEW.`record_id`,
            'score', NEW.`score`, 'defect_count', NEW.`defect_count`, 'defects', NEW.`defects`, 'qc_type', NEW.`qc_type`,
            'checker_id', NEW.`checker_id`, 'check_date', NEW.`check_date`, 'status', NEW.`status`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_homepage_qc_del` //
CREATE TRIGGER `trg_audit_homepage_qc_del` AFTER DELETE ON `t_quota_home_qc` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_home_qc', 'DELETE', 't_quota_home_qc',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'patient_name', OLD.`patient_name`, 'record_id', OLD.`record_id`,
            'score', OLD.`score`, 'defect_count', OLD.`defect_count`, 'defects', OLD.`defects`, 'qc_type', OLD.`qc_type`,
            'checker_id', OLD.`checker_id`, 'check_date', OLD.`check_date`, 'status', OLD.`status`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_homepage_qc_upd` //
CREATE TRIGGER `trg_audit_homepage_qc_upd` AFTER UPDATE ON `t_quota_home_qc` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_home_qc', 'UPDATE', 't_quota_home_qc',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'patient_name', OLD.`patient_name`, 'record_id', OLD.`record_id`,
            'score', OLD.`score`, 'defect_count', OLD.`defect_count`, 'defects', OLD.`defects`, 'qc_type', OLD.`qc_type`,
            'checker_id', OLD.`checker_id`, 'check_date', OLD.`check_date`, 'status', OLD.`status`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'patient_name', NEW.`patient_name`, 'record_id', NEW.`record_id`,
            'score', NEW.`score`, 'defect_count', NEW.`defect_count`, 'defects', NEW.`defects`, 'qc_type', NEW.`qc_type`,
            'checker_id', NEW.`checker_id`, 'check_date', NEW.`check_date`, 'status', NEW.`status`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_homepage_qc_updated_at` //
CREATE TRIGGER `trg_homepage_qc_updated_at` BEFORE UPDATE ON `t_quota_home_qc` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_quality_data_ins` //
CREATE TRIGGER `trg_audit_quality_data_ins` AFTER INSERT ON `t_quota_qc_data` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_qc_data', 'CREATE', 't_quota_qc_data',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_code', NEW.`indicator_code`, 'dept_id', NEW.`dept_id`, 'period_start', NEW.`period_start`,
            'period_end', NEW.`period_end`, 'value', NEW.`value`, 'unit', NEW.`unit`, 'source_note', NEW.`source_note`,
            'created_by', NEW.`created_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_quality_data_del` //
CREATE TRIGGER `trg_audit_quality_data_del` AFTER DELETE ON `t_quota_qc_data` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_qc_data', 'DELETE', 't_quota_qc_data',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_code', OLD.`indicator_code`, 'dept_id', OLD.`dept_id`, 'period_start', OLD.`period_start`,
            'period_end', OLD.`period_end`, 'value', OLD.`value`, 'unit', OLD.`unit`, 'source_note', OLD.`source_note`,
            'created_by', OLD.`created_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_quality_data_upd` //
CREATE TRIGGER `trg_audit_quality_data_upd` AFTER UPDATE ON `t_quota_qc_data` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_qc_data', 'UPDATE', 't_quota_qc_data',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_code', OLD.`indicator_code`, 'dept_id', OLD.`dept_id`, 'period_start', OLD.`period_start`,
            'period_end', OLD.`period_end`, 'value', OLD.`value`, 'unit', OLD.`unit`, 'source_note', OLD.`source_note`,
            'created_by', OLD.`created_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_code', NEW.`indicator_code`, 'dept_id', NEW.`dept_id`, 'period_start', NEW.`period_start`,
            'period_end', NEW.`period_end`, 'value', NEW.`value`, 'unit', NEW.`unit`, 'source_note', NEW.`source_note`,
            'created_by', NEW.`created_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_quality_data_updated_at` //
CREATE TRIGGER `trg_quality_data_updated_at` BEFORE UPDATE ON `t_quota_qc_data` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_quality_indicator_ins` //
CREATE TRIGGER `trg_audit_quality_indicator_ins` AFTER INSERT ON `t_quota_qc_ind` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_qc_ind', 'CREATE', 't_quota_qc_ind',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_code', NEW.`indicator_code`, 'indicator_name', NEW.`indicator_name`, 'category', NEW.`category`,
            'formula', NEW.`formula`, 'data_source', NEW.`data_source`, 'target_value', NEW.`target_value`, 'threshold_low', NEW.`threshold_low`,
            'threshold_high', NEW.`threshold_high`, 'unit', NEW.`unit`, 'refresh_cycle', NEW.`refresh_cycle`, 'is_active', NEW.`is_active`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_quality_indicator_del` //
CREATE TRIGGER `trg_audit_quality_indicator_del` AFTER DELETE ON `t_quota_qc_ind` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_qc_ind', 'DELETE', 't_quota_qc_ind',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_code', OLD.`indicator_code`, 'indicator_name', OLD.`indicator_name`, 'category', OLD.`category`,
            'formula', OLD.`formula`, 'data_source', OLD.`data_source`, 'target_value', OLD.`target_value`, 'threshold_low', OLD.`threshold_low`,
            'threshold_high', OLD.`threshold_high`, 'unit', OLD.`unit`, 'refresh_cycle', OLD.`refresh_cycle`, 'is_active', OLD.`is_active`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_quality_indicator_upd` //
CREATE TRIGGER `trg_audit_quality_indicator_upd` AFTER UPDATE ON `t_quota_qc_ind` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_qc_ind', 'UPDATE', 't_quota_qc_ind',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_code', OLD.`indicator_code`, 'indicator_name', OLD.`indicator_name`, 'category', OLD.`category`,
            'formula', OLD.`formula`, 'data_source', OLD.`data_source`, 'target_value', OLD.`target_value`, 'threshold_low', OLD.`threshold_low`,
            'threshold_high', OLD.`threshold_high`, 'unit', OLD.`unit`, 'refresh_cycle', OLD.`refresh_cycle`, 'is_active', OLD.`is_active`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_code', NEW.`indicator_code`, 'indicator_name', NEW.`indicator_name`, 'category', NEW.`category`,
            'formula', NEW.`formula`, 'data_source', NEW.`data_source`, 'target_value', NEW.`target_value`, 'threshold_low', NEW.`threshold_low`,
            'threshold_high', NEW.`threshold_high`, 'unit', NEW.`unit`, 'refresh_cycle', NEW.`refresh_cycle`, 'is_active', NEW.`is_active`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_quality_indicator_updated_at` //
CREATE TRIGGER `trg_quality_indicator_updated_at` BEFORE UPDATE ON `t_quota_qc_ind` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_record_qc_ins` //
CREATE TRIGGER `trg_audit_record_qc_ins` AFTER INSERT ON `t_quota_rec_qc` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_rec_qc', 'CREATE', 't_quota_rec_qc',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'patient_name', NEW.`patient_name`, 'record_type', NEW.`record_type`,
            'qc_type', NEW.`qc_type`, 'score', NEW.`score`, 'diagnosis_logic', NEW.`diagnosis_logic`, 'treatment_rationality', NEW.`treatment_rationality`,
            'record_timeliness', NEW.`record_timeliness`, 'logic_consistency', NEW.`logic_consistency`, 'defect_count', NEW.`defect_count`,
            'defects', NEW.`defects`, 'qc_person_id', NEW.`qc_person_id`, 'qc_date', NEW.`qc_date`, 'status', NEW.`status`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_record_qc_del` //
CREATE TRIGGER `trg_audit_record_qc_del` AFTER DELETE ON `t_quota_rec_qc` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_rec_qc', 'DELETE', 't_quota_rec_qc',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'patient_name', OLD.`patient_name`, 'record_type', OLD.`record_type`,
            'qc_type', OLD.`qc_type`, 'score', OLD.`score`, 'diagnosis_logic', OLD.`diagnosis_logic`, 'treatment_rationality', OLD.`treatment_rationality`,
            'record_timeliness', OLD.`record_timeliness`, 'logic_consistency', OLD.`logic_consistency`, 'defect_count', OLD.`defect_count`,
            'defects', OLD.`defects`, 'qc_person_id', OLD.`qc_person_id`, 'qc_date', OLD.`qc_date`, 'status', OLD.`status`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_record_qc_upd` //
CREATE TRIGGER `trg_audit_record_qc_upd` AFTER UPDATE ON `t_quota_rec_qc` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_quota_rec_qc', 'UPDATE', 't_quota_rec_qc',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'patient_name', OLD.`patient_name`, 'record_type', OLD.`record_type`,
            'qc_type', OLD.`qc_type`, 'score', OLD.`score`, 'diagnosis_logic', OLD.`diagnosis_logic`, 'treatment_rationality', OLD.`treatment_rationality`,
            'record_timeliness', OLD.`record_timeliness`, 'logic_consistency', OLD.`logic_consistency`, 'defect_count', OLD.`defect_count`,
            'defects', OLD.`defects`, 'qc_person_id', OLD.`qc_person_id`, 'qc_date', OLD.`qc_date`, 'status', OLD.`status`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'patient_name', NEW.`patient_name`, 'record_type', NEW.`record_type`,
            'qc_type', NEW.`qc_type`, 'score', NEW.`score`, 'diagnosis_logic', NEW.`diagnosis_logic`, 'treatment_rationality', NEW.`treatment_rationality`,
            'record_timeliness', NEW.`record_timeliness`, 'logic_consistency', NEW.`logic_consistency`, 'defect_count', NEW.`defect_count`,
            'defects', NEW.`defects`, 'qc_person_id', NEW.`qc_person_id`, 'qc_date', NEW.`qc_date`, 'status', NEW.`status`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_record_qc_updated_at` //
CREATE TRIGGER `trg_record_qc_updated_at` BEFORE UPDATE ON `t_quota_rec_qc` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DELIMITER ;
