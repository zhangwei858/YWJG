-- 由 tools/mysql-migration/gen_triggers.py 生成，来源 D:/代码库/YWJG/services/administration/backend/db/migration_pg/*.sql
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

USE `admin`;
DELIMITER //
DROP TRIGGER IF EXISTS `trg_audit_consultation_ins` //
CREATE TRIGGER `trg_audit_consultation_ins` AFTER INSERT ON `t_admin_consult` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_consult', 'CREATE', 't_admin_consult',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'consult_no', NEW.`consult_no`, 'type', NEW.`type`, 'apply_dept_id', NEW.`apply_dept_id`,
            'applicant_id', NEW.`applicant_id`, 'target_dept_id', NEW.`target_dept_id`, 'target_physician_id', NEW.`target_physician_id`,
            'consult_reason', NEW.`consult_reason`, 'consult_type', NEW.`consult_type`, 'required_time', NEW.`required_time`,
            'status', NEW.`status`, 'approve_comment', NEW.`approve_comment`, 'consulted_at', NEW.`consulted_at`,
            'consult_opinion', NEW.`consult_opinion`, 'sms_notified', NEW.`sms_notified`, 'created_by', NEW.`created_by`,
            'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_consultation_del` //
CREATE TRIGGER `trg_audit_consultation_del` AFTER DELETE ON `t_admin_consult` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_consult', 'DELETE', 't_admin_consult',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'consult_no', OLD.`consult_no`, 'type', OLD.`type`, 'apply_dept_id', OLD.`apply_dept_id`,
            'applicant_id', OLD.`applicant_id`, 'target_dept_id', OLD.`target_dept_id`, 'target_physician_id', OLD.`target_physician_id`,
            'consult_reason', OLD.`consult_reason`, 'consult_type', OLD.`consult_type`, 'required_time', OLD.`required_time`,
            'status', OLD.`status`, 'approve_comment', OLD.`approve_comment`, 'consulted_at', OLD.`consulted_at`,
            'consult_opinion', OLD.`consult_opinion`, 'sms_notified', OLD.`sms_notified`, 'created_by', OLD.`created_by`,
            'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_consultation_upd` //
CREATE TRIGGER `trg_audit_consultation_upd` AFTER UPDATE ON `t_admin_consult` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_consult', 'UPDATE', 't_admin_consult',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'consult_no', OLD.`consult_no`, 'type', OLD.`type`, 'apply_dept_id', OLD.`apply_dept_id`,
            'applicant_id', OLD.`applicant_id`, 'target_dept_id', OLD.`target_dept_id`, 'target_physician_id', OLD.`target_physician_id`,
            'consult_reason', OLD.`consult_reason`, 'consult_type', OLD.`consult_type`, 'required_time', OLD.`required_time`,
            'status', OLD.`status`, 'approve_comment', OLD.`approve_comment`, 'consulted_at', OLD.`consulted_at`,
            'consult_opinion', OLD.`consult_opinion`, 'sms_notified', OLD.`sms_notified`, 'created_by', OLD.`created_by`,
            'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'consult_no', NEW.`consult_no`, 'type', NEW.`type`, 'apply_dept_id', NEW.`apply_dept_id`,
            'applicant_id', NEW.`applicant_id`, 'target_dept_id', NEW.`target_dept_id`, 'target_physician_id', NEW.`target_physician_id`,
            'consult_reason', NEW.`consult_reason`, 'consult_type', NEW.`consult_type`, 'required_time', NEW.`required_time`,
            'status', NEW.`status`, 'approve_comment', NEW.`approve_comment`, 'consulted_at', NEW.`consulted_at`,
            'consult_opinion', NEW.`consult_opinion`, 'sms_notified', NEW.`sms_notified`, 'created_by', NEW.`created_by`,
            'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_consultation_updated_at` //
CREATE TRIGGER `trg_consultation_updated_at` BEFORE UPDATE ON `t_admin_consult` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_credential_type_ins` //
CREATE TRIGGER `trg_audit_credential_type_ins` AFTER INSERT ON `t_admin_cred_type` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_cred_type', 'CREATE', 't_admin_cred_type',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'type_code', NEW.`type_code`, 'type_name', NEW.`type_name`, 'parent_code', NEW.`parent_code`,
            'required_title', NEW.`required_title`, 'need_training', NEW.`need_training`, 'training_doc', NEW.`training_doc`,
            'validity_years', NEW.`validity_years`, 'auto_expire', NEW.`auto_expire`, 'sort_order', NEW.`sort_order`,
            'is_active', NEW.`is_active`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_credential_type_del` //
CREATE TRIGGER `trg_audit_credential_type_del` AFTER DELETE ON `t_admin_cred_type` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_cred_type', 'DELETE', 't_admin_cred_type',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'type_code', OLD.`type_code`, 'type_name', OLD.`type_name`, 'parent_code', OLD.`parent_code`,
            'required_title', OLD.`required_title`, 'need_training', OLD.`need_training`, 'training_doc', OLD.`training_doc`,
            'validity_years', OLD.`validity_years`, 'auto_expire', OLD.`auto_expire`, 'sort_order', OLD.`sort_order`,
            'is_active', OLD.`is_active`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_credential_type_upd` //
CREATE TRIGGER `trg_audit_credential_type_upd` AFTER UPDATE ON `t_admin_cred_type` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_cred_type', 'UPDATE', 't_admin_cred_type',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'type_code', OLD.`type_code`, 'type_name', OLD.`type_name`, 'parent_code', OLD.`parent_code`,
            'required_title', OLD.`required_title`, 'need_training', OLD.`need_training`, 'training_doc', OLD.`training_doc`,
            'validity_years', OLD.`validity_years`, 'auto_expire', OLD.`auto_expire`, 'sort_order', OLD.`sort_order`,
            'is_active', OLD.`is_active`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'type_code', NEW.`type_code`, 'type_name', NEW.`type_name`, 'parent_code', NEW.`parent_code`,
            'required_title', NEW.`required_title`, 'need_training', NEW.`need_training`, 'training_doc', NEW.`training_doc`,
            'validity_years', NEW.`validity_years`, 'auto_expire', NEW.`auto_expire`, 'sort_order', NEW.`sort_order`,
            'is_active', NEW.`is_active`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_credential_type_updated_at` //
CREATE TRIGGER `trg_credential_type_updated_at` BEFORE UPDATE ON `t_admin_cred_type` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_credential_ins` //
CREATE TRIGGER `trg_audit_credential_ins` AFTER INSERT ON `t_admin_credential` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_credential', 'CREATE', 't_admin_credential',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'apply_no', NEW.`apply_no`, 'physician_id', NEW.`physician_id`, 'credential_type', NEW.`credential_type`,
            'credential_subtype', NEW.`credential_subtype`, 'scope', NEW.`scope`, 'status', NEW.`status`, 'apply_date', NEW.`apply_date`,
            'effective_date', NEW.`effective_date`, 'expiry_date', NEW.`expiry_date`, 'approved_by', NEW.`approved_by`,
            'approved_at', NEW.`approved_at`, 'approve_comment', NEW.`approve_comment`, 'revoked_reason', NEW.`revoked_reason`,
            'revoked_at', NEW.`revoked_at`, 'certificate_file', NEW.`certificate_file`, 'workflow_instance_id', NEW.`workflow_instance_id`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_credential_del` //
CREATE TRIGGER `trg_audit_credential_del` AFTER DELETE ON `t_admin_credential` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_credential', 'DELETE', 't_admin_credential',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'apply_no', OLD.`apply_no`, 'physician_id', OLD.`physician_id`, 'credential_type', OLD.`credential_type`,
            'credential_subtype', OLD.`credential_subtype`, 'scope', OLD.`scope`, 'status', OLD.`status`, 'apply_date', OLD.`apply_date`,
            'effective_date', OLD.`effective_date`, 'expiry_date', OLD.`expiry_date`, 'approved_by', OLD.`approved_by`,
            'approved_at', OLD.`approved_at`, 'approve_comment', OLD.`approve_comment`, 'revoked_reason', OLD.`revoked_reason`,
            'revoked_at', OLD.`revoked_at`, 'certificate_file', OLD.`certificate_file`, 'workflow_instance_id', OLD.`workflow_instance_id`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_credential_upd` //
CREATE TRIGGER `trg_audit_credential_upd` AFTER UPDATE ON `t_admin_credential` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_credential', 'UPDATE', 't_admin_credential',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'apply_no', OLD.`apply_no`, 'physician_id', OLD.`physician_id`, 'credential_type', OLD.`credential_type`,
            'credential_subtype', OLD.`credential_subtype`, 'scope', OLD.`scope`, 'status', OLD.`status`, 'apply_date', OLD.`apply_date`,
            'effective_date', OLD.`effective_date`, 'expiry_date', OLD.`expiry_date`, 'approved_by', OLD.`approved_by`,
            'approved_at', OLD.`approved_at`, 'approve_comment', OLD.`approve_comment`, 'revoked_reason', OLD.`revoked_reason`,
            'revoked_at', OLD.`revoked_at`, 'certificate_file', OLD.`certificate_file`, 'workflow_instance_id', OLD.`workflow_instance_id`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'apply_no', NEW.`apply_no`, 'physician_id', NEW.`physician_id`, 'credential_type', NEW.`credential_type`,
            'credential_subtype', NEW.`credential_subtype`, 'scope', NEW.`scope`, 'status', NEW.`status`, 'apply_date', NEW.`apply_date`,
            'effective_date', NEW.`effective_date`, 'expiry_date', NEW.`expiry_date`, 'approved_by', NEW.`approved_by`,
            'approved_at', NEW.`approved_at`, 'approve_comment', NEW.`approve_comment`, 'revoked_reason', NEW.`revoked_reason`,
            'revoked_at', NEW.`revoked_at`, 'certificate_file', NEW.`certificate_file`, 'workflow_instance_id', NEW.`workflow_instance_id`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_credential_updated_at` //
CREATE TRIGGER `trg_credential_updated_at` BEFORE UPDATE ON `t_admin_credential` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_drug_usage_ins` //
CREATE TRIGGER `trg_audit_drug_usage_ins` AFTER INSERT ON `t_admin_drug_usage` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_drug_usage', 'CREATE', 't_admin_drug_usage',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'drug_category', NEW.`drug_category`, 'usage_rate', NEW.`usage_rate`,
            'ddd_value', NEW.`ddd_value`, 'audit_count', NEW.`audit_count`, 'unreasonable_count', NEW.`unreasonable_count`,
            'record_month', NEW.`record_month`, 'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_drug_usage_del` //
CREATE TRIGGER `trg_audit_drug_usage_del` AFTER DELETE ON `t_admin_drug_usage` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_drug_usage', 'DELETE', 't_admin_drug_usage',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'drug_category', OLD.`drug_category`, 'usage_rate', OLD.`usage_rate`,
            'ddd_value', OLD.`ddd_value`, 'audit_count', OLD.`audit_count`, 'unreasonable_count', OLD.`unreasonable_count`,
            'record_month', OLD.`record_month`, 'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_drug_usage_upd` //
CREATE TRIGGER `trg_audit_drug_usage_upd` AFTER UPDATE ON `t_admin_drug_usage` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_drug_usage', 'UPDATE', 't_admin_drug_usage',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'drug_category', OLD.`drug_category`, 'usage_rate', OLD.`usage_rate`,
            'ddd_value', OLD.`ddd_value`, 'audit_count', OLD.`audit_count`, 'unreasonable_count', OLD.`unreasonable_count`,
            'record_month', OLD.`record_month`, 'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'drug_category', NEW.`drug_category`, 'usage_rate', NEW.`usage_rate`,
            'ddd_value', NEW.`ddd_value`, 'audit_count', NEW.`audit_count`, 'unreasonable_count', NEW.`unreasonable_count`,
            'record_month', NEW.`record_month`, 'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_drug_usage_updated_at` //
CREATE TRIGGER `trg_drug_usage_updated_at` BEFORE UPDATE ON `t_admin_drug_usage` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_incident_report_ins` //
CREATE TRIGGER `trg_audit_incident_report_ins` AFTER INSERT ON `t_admin_incident` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_incident', 'CREATE', 't_admin_incident',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'report_no', NEW.`report_no`, 'reporter_id', NEW.`reporter_id`, 'physician_id', NEW.`physician_id`,
            'dept_id', NEW.`dept_id`, 'incident_type', NEW.`incident_type`, 'incident_level', NEW.`incident_level`,
            'occur_time', NEW.`occur_time`, 'description', NEW.`description`, 'patient_influence', NEW.`patient_influence`,
            'immediate_measure', NEW.`immediate_measure`, 'status', NEW.`status`, 'investigator_id', NEW.`investigator_id`,
            'investigation_result', NEW.`investigation_result`, 'root_cause', NEW.`root_cause`, 'rectification_plan', NEW.`rectification_plan`,
            'rectified_at', NEW.`rectified_at`, 'is_anonymous', NEW.`is_anonymous`, 'created_by', NEW.`created_by`,
            'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_incident_report_del` //
CREATE TRIGGER `trg_audit_incident_report_del` AFTER DELETE ON `t_admin_incident` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_incident', 'DELETE', 't_admin_incident',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'report_no', OLD.`report_no`, 'reporter_id', OLD.`reporter_id`, 'physician_id', OLD.`physician_id`,
            'dept_id', OLD.`dept_id`, 'incident_type', OLD.`incident_type`, 'incident_level', OLD.`incident_level`,
            'occur_time', OLD.`occur_time`, 'description', OLD.`description`, 'patient_influence', OLD.`patient_influence`,
            'immediate_measure', OLD.`immediate_measure`, 'status', OLD.`status`, 'investigator_id', OLD.`investigator_id`,
            'investigation_result', OLD.`investigation_result`, 'root_cause', OLD.`root_cause`, 'rectification_plan', OLD.`rectification_plan`,
            'rectified_at', OLD.`rectified_at`, 'is_anonymous', OLD.`is_anonymous`, 'created_by', OLD.`created_by`,
            'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_incident_report_upd` //
CREATE TRIGGER `trg_audit_incident_report_upd` AFTER UPDATE ON `t_admin_incident` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_incident', 'UPDATE', 't_admin_incident',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'report_no', OLD.`report_no`, 'reporter_id', OLD.`reporter_id`, 'physician_id', OLD.`physician_id`,
            'dept_id', OLD.`dept_id`, 'incident_type', OLD.`incident_type`, 'incident_level', OLD.`incident_level`,
            'occur_time', OLD.`occur_time`, 'description', OLD.`description`, 'patient_influence', OLD.`patient_influence`,
            'immediate_measure', OLD.`immediate_measure`, 'status', OLD.`status`, 'investigator_id', OLD.`investigator_id`,
            'investigation_result', OLD.`investigation_result`, 'root_cause', OLD.`root_cause`, 'rectification_plan', OLD.`rectification_plan`,
            'rectified_at', OLD.`rectified_at`, 'is_anonymous', OLD.`is_anonymous`, 'created_by', OLD.`created_by`,
            'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`,
            'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'report_no', NEW.`report_no`, 'reporter_id', NEW.`reporter_id`, 'physician_id', NEW.`physician_id`,
            'dept_id', NEW.`dept_id`, 'incident_type', NEW.`incident_type`, 'incident_level', NEW.`incident_level`,
            'occur_time', NEW.`occur_time`, 'description', NEW.`description`, 'patient_influence', NEW.`patient_influence`,
            'immediate_measure', NEW.`immediate_measure`, 'status', NEW.`status`, 'investigator_id', NEW.`investigator_id`,
            'investigation_result', NEW.`investigation_result`, 'root_cause', NEW.`root_cause`, 'rectification_plan', NEW.`rectification_plan`,
            'rectified_at', NEW.`rectified_at`, 'is_anonymous', NEW.`is_anonymous`, 'created_by', NEW.`created_by`,
            'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`,
            'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_incident_report_updated_at` //
CREATE TRIGGER `trg_incident_report_updated_at` BEFORE UPDATE ON `t_admin_incident` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_incident_investigation_updated_at` //
CREATE TRIGGER `trg_incident_investigation_updated_at` BEFORE UPDATE ON `t_admin_incident_inv` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_medadmin_ins` //
CREATE TRIGGER `trg_audit_medadmin_ins` AFTER INSERT ON `t_admin_mod_activities` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_mod_activities', 'CREATE', 't_admin_mod_activities',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'module_id', NEW.`module_id`, 'department_id', NEW.`department_id`, 'activity_type', NEW.`activity_type`,
            'title', NEW.`title`, 'description', NEW.`description`, 'status', NEW.`status`, 'priority', NEW.`priority`,
            'responsible_person', NEW.`responsible_person`, 'created_date', NEW.`created_date`, 'due_date', NEW.`due_date`,
            'completed_date', NEW.`completed_date`, 'created_by', NEW.`created_by`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_medadmin_del` //
CREATE TRIGGER `trg_audit_medadmin_del` AFTER DELETE ON `t_admin_mod_activities` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_mod_activities', 'DELETE', 't_admin_mod_activities',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'module_id', OLD.`module_id`, 'department_id', OLD.`department_id`, 'activity_type', OLD.`activity_type`,
            'title', OLD.`title`, 'description', OLD.`description`, 'status', OLD.`status`, 'priority', OLD.`priority`,
            'responsible_person', OLD.`responsible_person`, 'created_date', OLD.`created_date`, 'due_date', OLD.`due_date`,
            'completed_date', OLD.`completed_date`, 'created_by', OLD.`created_by`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_medadmin_upd` //
CREATE TRIGGER `trg_audit_medadmin_upd` AFTER UPDATE ON `t_admin_mod_activities` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_mod_activities', 'UPDATE', 't_admin_mod_activities',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'module_id', OLD.`module_id`, 'department_id', OLD.`department_id`, 'activity_type', OLD.`activity_type`,
            'title', OLD.`title`, 'description', OLD.`description`, 'status', OLD.`status`, 'priority', OLD.`priority`,
            'responsible_person', OLD.`responsible_person`, 'created_date', OLD.`created_date`, 'due_date', OLD.`due_date`,
            'completed_date', OLD.`completed_date`, 'created_by', OLD.`created_by`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'module_id', NEW.`module_id`, 'department_id', NEW.`department_id`, 'activity_type', NEW.`activity_type`,
            'title', NEW.`title`, 'description', NEW.`description`, 'status', NEW.`status`, 'priority', NEW.`priority`,
            'responsible_person', NEW.`responsible_person`, 'created_date', NEW.`created_date`, 'due_date', NEW.`due_date`,
            'completed_date', NEW.`completed_date`, 'created_by', NEW.`created_by`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_notice_ins` //
CREATE TRIGGER `trg_audit_notice_ins` AFTER INSERT ON `t_admin_notice` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_notice', 'CREATE', 't_admin_notice',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'title', NEW.`title`, 'content', NEW.`content`, 'notice_type', NEW.`notice_type`, 'target_scope', NEW.`target_scope`,
            'target_dept_ids', NEW.`target_dept_ids`, 'target_role_codes', NEW.`target_role_codes`, 'publisher_id', NEW.`publisher_id`,
            'published_at', NEW.`published_at`, 'status', NEW.`status`, 'expire_date', NEW.`expire_date`, 'read_count', NEW.`read_count`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_notice_del` //
CREATE TRIGGER `trg_audit_notice_del` AFTER DELETE ON `t_admin_notice` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_notice', 'DELETE', 't_admin_notice',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'title', OLD.`title`, 'content', OLD.`content`, 'notice_type', OLD.`notice_type`, 'target_scope', OLD.`target_scope`,
            'target_dept_ids', OLD.`target_dept_ids`, 'target_role_codes', OLD.`target_role_codes`, 'publisher_id', OLD.`publisher_id`,
            'published_at', OLD.`published_at`, 'status', OLD.`status`, 'expire_date', OLD.`expire_date`, 'read_count', OLD.`read_count`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_notice_upd` //
CREATE TRIGGER `trg_audit_notice_upd` AFTER UPDATE ON `t_admin_notice` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_notice', 'UPDATE', 't_admin_notice',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'title', OLD.`title`, 'content', OLD.`content`, 'notice_type', OLD.`notice_type`, 'target_scope', OLD.`target_scope`,
            'target_dept_ids', OLD.`target_dept_ids`, 'target_role_codes', OLD.`target_role_codes`, 'publisher_id', OLD.`publisher_id`,
            'published_at', OLD.`published_at`, 'status', OLD.`status`, 'expire_date', OLD.`expire_date`, 'read_count', OLD.`read_count`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'title', NEW.`title`, 'content', NEW.`content`, 'notice_type', NEW.`notice_type`, 'target_scope', NEW.`target_scope`,
            'target_dept_ids', NEW.`target_dept_ids`, 'target_role_codes', NEW.`target_role_codes`, 'publisher_id', NEW.`publisher_id`,
            'published_at', NEW.`published_at`, 'status', NEW.`status`, 'expire_date', NEW.`expire_date`, 'read_count', NEW.`read_count`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_notice_updated_at` //
CREATE TRIGGER `trg_notice_updated_at` BEFORE UPDATE ON `t_admin_notice` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_education_ins` //
CREATE TRIGGER `trg_audit_physician_education_ins` AFTER INSERT ON `t_admin_phys_edu` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_phys_edu', 'CREATE', 't_admin_phys_edu',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'education_level', NEW.`education_level`, 'school', NEW.`school`,
            'major', NEW.`major`, 'degree', NEW.`degree`, 'start_date', NEW.`start_date`, 'graduate_date', NEW.`graduate_date`,
            'is_primary', NEW.`is_primary`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_education_del` //
CREATE TRIGGER `trg_audit_physician_education_del` AFTER DELETE ON `t_admin_phys_edu` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_phys_edu', 'DELETE', 't_admin_phys_edu',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'education_level', OLD.`education_level`, 'school', OLD.`school`,
            'major', OLD.`major`, 'degree', OLD.`degree`, 'start_date', OLD.`start_date`, 'graduate_date', OLD.`graduate_date`,
            'is_primary', OLD.`is_primary`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_education_upd` //
CREATE TRIGGER `trg_audit_physician_education_upd` AFTER UPDATE ON `t_admin_phys_edu` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_phys_edu', 'UPDATE', 't_admin_phys_edu',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'education_level', OLD.`education_level`, 'school', OLD.`school`,
            'major', OLD.`major`, 'degree', OLD.`degree`, 'start_date', OLD.`start_date`, 'graduate_date', OLD.`graduate_date`,
            'is_primary', OLD.`is_primary`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'education_level', NEW.`education_level`, 'school', NEW.`school`,
            'major', NEW.`major`, 'degree', NEW.`degree`, 'start_date', NEW.`start_date`, 'graduate_date', NEW.`graduate_date`,
            'is_primary', NEW.`is_primary`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_physician_education_updated_at` //
CREATE TRIGGER `trg_physician_education_updated_at` BEFORE UPDATE ON `t_admin_phys_edu` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_title_log_ins` //
CREATE TRIGGER `trg_audit_physician_title_log_ins` AFTER INSERT ON `t_admin_phys_title_log` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_phys_title_log', 'CREATE', 't_admin_phys_title_log',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'old_title_code', NEW.`old_title_code`, 'old_title_name', NEW.`old_title_name`,
            'new_title_code', NEW.`new_title_code`, 'new_title_name', NEW.`new_title_name`, 'change_reason', NEW.`change_reason`,
            'approved_by', NEW.`approved_by`, 'approved_at', NEW.`approved_at`, 'workflow_instance_id', NEW.`workflow_instance_id`,
            'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_title_log_del` //
CREATE TRIGGER `trg_audit_physician_title_log_del` AFTER DELETE ON `t_admin_phys_title_log` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_phys_title_log', 'DELETE', 't_admin_phys_title_log',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'old_title_code', OLD.`old_title_code`, 'old_title_name', OLD.`old_title_name`,
            'new_title_code', OLD.`new_title_code`, 'new_title_name', OLD.`new_title_name`, 'change_reason', OLD.`change_reason`,
            'approved_by', OLD.`approved_by`, 'approved_at', OLD.`approved_at`, 'workflow_instance_id', OLD.`workflow_instance_id`,
            'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_title_log_upd` //
CREATE TRIGGER `trg_audit_physician_title_log_upd` AFTER UPDATE ON `t_admin_phys_title_log` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_phys_title_log', 'UPDATE', 't_admin_phys_title_log',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'old_title_code', OLD.`old_title_code`, 'old_title_name', OLD.`old_title_name`,
            'new_title_code', OLD.`new_title_code`, 'new_title_name', OLD.`new_title_name`, 'change_reason', OLD.`change_reason`,
            'approved_by', OLD.`approved_by`, 'approved_at', OLD.`approved_at`, 'workflow_instance_id', OLD.`workflow_instance_id`,
            'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'old_title_code', NEW.`old_title_code`, 'old_title_name', NEW.`old_title_name`,
            'new_title_code', NEW.`new_title_code`, 'new_title_name', NEW.`new_title_name`, 'change_reason', NEW.`change_reason`,
            'approved_by', NEW.`approved_by`, 'approved_at', NEW.`approved_at`, 'workflow_instance_id', NEW.`workflow_instance_id`,
            'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_physician_title_log_updated_at` //
CREATE TRIGGER `trg_physician_title_log_updated_at` BEFORE UPDATE ON `t_admin_phys_title_log` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_ins` //
CREATE TRIGGER `trg_audit_physician_ins` AFTER INSERT ON `t_admin_physician` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_physician', 'CREATE', 't_admin_physician',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_code', NEW.`physician_code`, 'practitioner_no', NEW.`practitioner_no`, 'name', NEW.`name`,
            'gender', NEW.`gender`, 'birth_date', NEW.`birth_date`, 'id_card_encrypted', NEW.`id_card_encrypted`,
            'phone_encrypted', NEW.`phone_encrypted`, 'dept_id', NEW.`dept_id`, 'title_code', NEW.`title_code`,
            'title_name', NEW.`title_name`, 'practice_category', NEW.`practice_category`, 'practice_scope', NEW.`practice_scope`,
            'practice_location', NEW.`practice_location`, 'photo_url', NEW.`photo_url`, 'status', NEW.`status`,
            'hire_date', NEW.`hire_date`, 'leave_date', NEW.`leave_date`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_del` //
CREATE TRIGGER `trg_audit_physician_del` AFTER DELETE ON `t_admin_physician` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_physician', 'DELETE', 't_admin_physician',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_code', OLD.`physician_code`, 'practitioner_no', OLD.`practitioner_no`, 'name', OLD.`name`,
            'gender', OLD.`gender`, 'birth_date', OLD.`birth_date`, 'id_card_encrypted', OLD.`id_card_encrypted`,
            'phone_encrypted', OLD.`phone_encrypted`, 'dept_id', OLD.`dept_id`, 'title_code', OLD.`title_code`,
            'title_name', OLD.`title_name`, 'practice_category', OLD.`practice_category`, 'practice_scope', OLD.`practice_scope`,
            'practice_location', OLD.`practice_location`, 'photo_url', OLD.`photo_url`, 'status', OLD.`status`,
            'hire_date', OLD.`hire_date`, 'leave_date', OLD.`leave_date`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_physician_upd` //
CREATE TRIGGER `trg_audit_physician_upd` AFTER UPDATE ON `t_admin_physician` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_physician', 'UPDATE', 't_admin_physician',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_code', OLD.`physician_code`, 'practitioner_no', OLD.`practitioner_no`, 'name', OLD.`name`,
            'gender', OLD.`gender`, 'birth_date', OLD.`birth_date`, 'id_card_encrypted', OLD.`id_card_encrypted`,
            'phone_encrypted', OLD.`phone_encrypted`, 'dept_id', OLD.`dept_id`, 'title_code', OLD.`title_code`,
            'title_name', OLD.`title_name`, 'practice_category', OLD.`practice_category`, 'practice_scope', OLD.`practice_scope`,
            'practice_location', OLD.`practice_location`, 'photo_url', OLD.`photo_url`, 'status', OLD.`status`,
            'hire_date', OLD.`hire_date`, 'leave_date', OLD.`leave_date`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_code', NEW.`physician_code`, 'practitioner_no', NEW.`practitioner_no`, 'name', NEW.`name`,
            'gender', NEW.`gender`, 'birth_date', NEW.`birth_date`, 'id_card_encrypted', NEW.`id_card_encrypted`,
            'phone_encrypted', NEW.`phone_encrypted`, 'dept_id', NEW.`dept_id`, 'title_code', NEW.`title_code`,
            'title_name', NEW.`title_name`, 'practice_category', NEW.`practice_category`, 'practice_scope', NEW.`practice_scope`,
            'practice_location', NEW.`practice_location`, 'photo_url', NEW.`photo_url`, 'status', NEW.`status`,
            'hire_date', NEW.`hire_date`, 'leave_date', NEW.`leave_date`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_physician_updated_at` //
CREATE TRIGGER `trg_physician_updated_at` BEFORE UPDATE ON `t_admin_physician` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_policy_doc_ins` //
CREATE TRIGGER `trg_audit_policy_doc_ins` AFTER INSERT ON `t_admin_policy` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_policy', 'CREATE', 't_admin_policy',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'doc_code', NEW.`doc_code`, 'category', NEW.`category`, 'title', NEW.`title`, 'version', NEW.`version`,
            'content', NEW.`content`, 'file_path', NEW.`file_path`, 'publish_date', NEW.`publish_date`, 'expire_date', NEW.`expire_date`,
            'is_active', NEW.`is_active`, 'publisher_id', NEW.`publisher_id`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_policy_doc_del` //
CREATE TRIGGER `trg_audit_policy_doc_del` AFTER DELETE ON `t_admin_policy` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_policy', 'DELETE', 't_admin_policy',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'doc_code', OLD.`doc_code`, 'category', OLD.`category`, 'title', OLD.`title`, 'version', OLD.`version`,
            'content', OLD.`content`, 'file_path', OLD.`file_path`, 'publish_date', OLD.`publish_date`, 'expire_date', OLD.`expire_date`,
            'is_active', OLD.`is_active`, 'publisher_id', OLD.`publisher_id`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_policy_doc_upd` //
CREATE TRIGGER `trg_audit_policy_doc_upd` AFTER UPDATE ON `t_admin_policy` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_policy', 'UPDATE', 't_admin_policy',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'doc_code', OLD.`doc_code`, 'category', OLD.`category`, 'title', OLD.`title`, 'version', OLD.`version`,
            'content', OLD.`content`, 'file_path', OLD.`file_path`, 'publish_date', OLD.`publish_date`, 'expire_date', OLD.`expire_date`,
            'is_active', OLD.`is_active`, 'publisher_id', OLD.`publisher_id`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'doc_code', NEW.`doc_code`, 'category', NEW.`category`, 'title', NEW.`title`, 'version', NEW.`version`,
            'content', NEW.`content`, 'file_path', NEW.`file_path`, 'publish_date', NEW.`publish_date`, 'expire_date', NEW.`expire_date`,
            'is_active', NEW.`is_active`, 'publisher_id', NEW.`publisher_id`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_policy_doc_updated_at` //
CREATE TRIGGER `trg_policy_doc_updated_at` BEFORE UPDATE ON `t_admin_policy` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_qc_alerts_ins` //
CREATE TRIGGER `trg_audit_qc_alerts_ins` AFTER INSERT ON `t_admin_qc_alert` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_qc_alert', 'CREATE', 't_admin_qc_alert',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'indicator_id', NEW.`indicator_id`, 'level', NEW.`level`,
            'title', NEW.`title`, 'message', NEW.`message`, 'status', NEW.`status`, 'handler', NEW.`handler`, 'handled_at', NEW.`handled_at`,
            'created_at', NEW.`created_at`, 'created_by', NEW.`created_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_qc_alerts_del` //
CREATE TRIGGER `trg_audit_qc_alerts_del` AFTER DELETE ON `t_admin_qc_alert` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_qc_alert', 'DELETE', 't_admin_qc_alert',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'indicator_id', OLD.`indicator_id`, 'level', OLD.`level`,
            'title', OLD.`title`, 'message', OLD.`message`, 'status', OLD.`status`, 'handler', OLD.`handler`, 'handled_at', OLD.`handled_at`,
            'created_at', OLD.`created_at`, 'created_by', OLD.`created_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_qc_alerts_upd` //
CREATE TRIGGER `trg_audit_qc_alerts_upd` AFTER UPDATE ON `t_admin_qc_alert` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_qc_alert', 'UPDATE', 't_admin_qc_alert',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'indicator_id', OLD.`indicator_id`, 'level', OLD.`level`,
            'title', OLD.`title`, 'message', OLD.`message`, 'status', OLD.`status`, 'handler', OLD.`handler`, 'handled_at', OLD.`handled_at`,
            'created_at', OLD.`created_at`, 'created_by', OLD.`created_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'indicator_id', NEW.`indicator_id`, 'level', NEW.`level`,
            'title', NEW.`title`, 'message', NEW.`message`, 'status', NEW.`status`, 'handler', NEW.`handler`, 'handled_at', NEW.`handled_at`,
            'created_at', NEW.`created_at`, 'created_by', NEW.`created_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_residency_total_ins` //
CREATE TRIGGER `trg_audit_residency_total_ins` AFTER INSERT ON `t_admin_residency` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_residency', 'CREATE', 't_admin_residency',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`, 'start_date', NEW.`start_date`,
            'end_date', NEW.`end_date`, 'status', NEW.`status`, 'approve_comment', NEW.`approve_comment`, 'approved_by', NEW.`approved_by`,
            'approved_at', NEW.`approved_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_residency_total_del` //
CREATE TRIGGER `trg_audit_residency_total_del` AFTER DELETE ON `t_admin_residency` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_residency', 'DELETE', 't_admin_residency',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`, 'start_date', OLD.`start_date`,
            'end_date', OLD.`end_date`, 'status', OLD.`status`, 'approve_comment', OLD.`approve_comment`, 'approved_by', OLD.`approved_by`,
            'approved_at', OLD.`approved_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_residency_total_upd` //
CREATE TRIGGER `trg_audit_residency_total_upd` AFTER UPDATE ON `t_admin_residency` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_residency', 'UPDATE', 't_admin_residency',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`, 'start_date', OLD.`start_date`,
            'end_date', OLD.`end_date`, 'status', OLD.`status`, 'approve_comment', OLD.`approve_comment`, 'approved_by', OLD.`approved_by`,
            'approved_at', OLD.`approved_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`, 'start_date', NEW.`start_date`,
            'end_date', NEW.`end_date`, 'status', NEW.`status`, 'approve_comment', NEW.`approve_comment`, 'approved_by', NEW.`approved_by`,
            'approved_at', NEW.`approved_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_residency_total_updated_at` //
CREATE TRIGGER `trg_residency_total_updated_at` BEFORE UPDATE ON `t_admin_residency` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_schedule_ins` //
CREATE TRIGGER `trg_audit_schedule_ins` AFTER INSERT ON `t_admin_schedule` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_schedule', 'CREATE', 't_admin_schedule',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`, 'schedule_date', NEW.`schedule_date`,
            'shift_type', NEW.`shift_type`, 'status', NEW.`status`, 'substitute_id', NEW.`substitute_id`, 'remark', NEW.`remark`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_schedule_del` //
CREATE TRIGGER `trg_audit_schedule_del` AFTER DELETE ON `t_admin_schedule` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_schedule', 'DELETE', 't_admin_schedule',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`, 'schedule_date', OLD.`schedule_date`,
            'shift_type', OLD.`shift_type`, 'status', OLD.`status`, 'substitute_id', OLD.`substitute_id`, 'remark', OLD.`remark`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_schedule_upd` //
CREATE TRIGGER `trg_audit_schedule_upd` AFTER UPDATE ON `t_admin_schedule` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_schedule', 'UPDATE', 't_admin_schedule',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`, 'schedule_date', OLD.`schedule_date`,
            'shift_type', OLD.`shift_type`, 'status', OLD.`status`, 'substitute_id', OLD.`substitute_id`, 'remark', OLD.`remark`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`, 'schedule_date', NEW.`schedule_date`,
            'shift_type', NEW.`shift_type`, 'status', NEW.`status`, 'substitute_id', NEW.`substitute_id`, 'remark', NEW.`remark`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_schedule_updated_at` //
CREATE TRIGGER `trg_schedule_updated_at` BEFORE UPDATE ON `t_admin_schedule` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_supervision_plan_ins` //
CREATE TRIGGER `trg_audit_supervision_plan_ins` AFTER INSERT ON `t_admin_superv_plan` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_superv_plan', 'CREATE', 't_admin_superv_plan',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'plan_name', NEW.`plan_name`, 'check_type', NEW.`check_type`, 'frequency', NEW.`frequency`,
            'start_date', NEW.`start_date`, 'end_date', NEW.`end_date`, 'target_dept_ids', NEW.`target_dept_ids`,
            'inspector_ids', NEW.`inspector_ids`, 'status', NEW.`status`, 'created_by', NEW.`created_by`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_supervision_plan_del` //
CREATE TRIGGER `trg_audit_supervision_plan_del` AFTER DELETE ON `t_admin_superv_plan` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_superv_plan', 'DELETE', 't_admin_superv_plan',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'plan_name', OLD.`plan_name`, 'check_type', OLD.`check_type`, 'frequency', OLD.`frequency`,
            'start_date', OLD.`start_date`, 'end_date', OLD.`end_date`, 'target_dept_ids', OLD.`target_dept_ids`,
            'inspector_ids', OLD.`inspector_ids`, 'status', OLD.`status`, 'created_by', OLD.`created_by`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_supervision_plan_upd` //
CREATE TRIGGER `trg_audit_supervision_plan_upd` AFTER UPDATE ON `t_admin_superv_plan` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_superv_plan', 'UPDATE', 't_admin_superv_plan',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'plan_name', OLD.`plan_name`, 'check_type', OLD.`check_type`, 'frequency', OLD.`frequency`,
            'start_date', OLD.`start_date`, 'end_date', OLD.`end_date`, 'target_dept_ids', OLD.`target_dept_ids`,
            'inspector_ids', OLD.`inspector_ids`, 'status', OLD.`status`, 'created_by', OLD.`created_by`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'plan_name', NEW.`plan_name`, 'check_type', NEW.`check_type`, 'frequency', NEW.`frequency`,
            'start_date', NEW.`start_date`, 'end_date', NEW.`end_date`, 'target_dept_ids', NEW.`target_dept_ids`,
            'inspector_ids', NEW.`inspector_ids`, 'status', NEW.`status`, 'created_by', NEW.`created_by`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_supervision_plan_updated_at` //
CREATE TRIGGER `trg_supervision_plan_updated_at` BEFORE UPDATE ON `t_admin_superv_plan` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_supervision_record_ins` //
CREATE TRIGGER `trg_audit_supervision_record_ins` AFTER INSERT ON `t_admin_superv_rec` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_superv_rec', 'CREATE', 't_admin_superv_rec',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'plan_id', NEW.`plan_id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`,
            'check_type', NEW.`check_type`, 'check_date', NEW.`check_date`, 'status', NEW.`status`, 'result', NEW.`result`,
            'issue_desc', NEW.`issue_desc`, 'rectification_deadline', NEW.`rectification_deadline`, 'rectification_result', NEW.`rectification_result`,
            'rectification_file', NEW.`rectification_file`, 'rectified_at', NEW.`rectified_at`, 'inspector_id', NEW.`inspector_id`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_supervision_record_del` //
CREATE TRIGGER `trg_audit_supervision_record_del` AFTER DELETE ON `t_admin_superv_rec` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_superv_rec', 'DELETE', 't_admin_superv_rec',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'plan_id', OLD.`plan_id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`,
            'check_type', OLD.`check_type`, 'check_date', OLD.`check_date`, 'status', OLD.`status`, 'result', OLD.`result`,
            'issue_desc', OLD.`issue_desc`, 'rectification_deadline', OLD.`rectification_deadline`, 'rectification_result', OLD.`rectification_result`,
            'rectification_file', OLD.`rectification_file`, 'rectified_at', OLD.`rectified_at`, 'inspector_id', OLD.`inspector_id`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_supervision_record_upd` //
CREATE TRIGGER `trg_audit_supervision_record_upd` AFTER UPDATE ON `t_admin_superv_rec` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_superv_rec', 'UPDATE', 't_admin_superv_rec',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'plan_id', OLD.`plan_id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`,
            'check_type', OLD.`check_type`, 'check_date', OLD.`check_date`, 'status', OLD.`status`, 'result', OLD.`result`,
            'issue_desc', OLD.`issue_desc`, 'rectification_deadline', OLD.`rectification_deadline`, 'rectification_result', OLD.`rectification_result`,
            'rectification_file', OLD.`rectification_file`, 'rectified_at', OLD.`rectified_at`, 'inspector_id', OLD.`inspector_id`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'plan_id', NEW.`plan_id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`,
            'check_type', NEW.`check_type`, 'check_date', NEW.`check_date`, 'status', NEW.`status`, 'result', NEW.`result`,
            'issue_desc', NEW.`issue_desc`, 'rectification_deadline', NEW.`rectification_deadline`, 'rectification_result', NEW.`rectification_result`,
            'rectification_file', NEW.`rectification_file`, 'rectified_at', NEW.`rectified_at`, 'inspector_id', NEW.`inspector_id`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_supervision_record_updated_at` //
CREATE TRIGGER `trg_supervision_record_updated_at` BEFORE UPDATE ON `t_admin_superv_rec` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_surgery_report_ins` //
CREATE TRIGGER `trg_audit_surgery_report_ins` AFTER INSERT ON `t_admin_surg_rep` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_surg_rep', 'CREATE', 't_admin_surg_rep',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'report_no', NEW.`report_no`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`,
            'surgery_name', NEW.`surgery_name`, 'surgery_level', NEW.`surgery_level`, 'surgery_date', NEW.`surgery_date`,
            'anesthesiologist_id', NEW.`anesthesiologist_id`, 'assistant_ids', NEW.`assistant_ids`, 'report_reason', NEW.`report_reason`,
            'status', NEW.`status`, 'approve_comment', NEW.`approve_comment`, 'approved_by', NEW.`approved_by`,
            'approved_at', NEW.`approved_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_surgery_report_del` //
CREATE TRIGGER `trg_audit_surgery_report_del` AFTER DELETE ON `t_admin_surg_rep` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_surg_rep', 'DELETE', 't_admin_surg_rep',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'report_no', OLD.`report_no`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`,
            'surgery_name', OLD.`surgery_name`, 'surgery_level', OLD.`surgery_level`, 'surgery_date', OLD.`surgery_date`,
            'anesthesiologist_id', OLD.`anesthesiologist_id`, 'assistant_ids', OLD.`assistant_ids`, 'report_reason', OLD.`report_reason`,
            'status', OLD.`status`, 'approve_comment', OLD.`approve_comment`, 'approved_by', OLD.`approved_by`,
            'approved_at', OLD.`approved_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_surgery_report_upd` //
CREATE TRIGGER `trg_audit_surgery_report_upd` AFTER UPDATE ON `t_admin_surg_rep` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_surg_rep', 'UPDATE', 't_admin_surg_rep',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'report_no', OLD.`report_no`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`,
            'surgery_name', OLD.`surgery_name`, 'surgery_level', OLD.`surgery_level`, 'surgery_date', OLD.`surgery_date`,
            'anesthesiologist_id', OLD.`anesthesiologist_id`, 'assistant_ids', OLD.`assistant_ids`, 'report_reason', OLD.`report_reason`,
            'status', OLD.`status`, 'approve_comment', OLD.`approve_comment`, 'approved_by', OLD.`approved_by`,
            'approved_at', OLD.`approved_at`, 'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'report_no', NEW.`report_no`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`,
            'surgery_name', NEW.`surgery_name`, 'surgery_level', NEW.`surgery_level`, 'surgery_date', NEW.`surgery_date`,
            'anesthesiologist_id', NEW.`anesthesiologist_id`, 'assistant_ids', NEW.`assistant_ids`, 'report_reason', NEW.`report_reason`,
            'status', NEW.`status`, 'approve_comment', NEW.`approve_comment`, 'approved_by', NEW.`approved_by`,
            'approved_at', NEW.`approved_at`, 'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_surgery_report_updated_at` //
CREATE TRIGGER `trg_surgery_report_updated_at` BEFORE UPDATE ON `t_admin_surg_rep` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_virtue_log_ins` //
CREATE TRIGGER `trg_audit_virtue_log_ins` AFTER INSERT ON `t_admin_virtue` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_virtue', 'CREATE', 't_admin_virtue',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`, 'event_type', NEW.`event_type`,
            'event_date', NEW.`event_date`, 'description', NEW.`description`, 'file_path', NEW.`file_path`, 'reported_by', NEW.`reported_by`,
            'created_at', NEW.`created_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_virtue_log_del` //
CREATE TRIGGER `trg_audit_virtue_log_del` AFTER DELETE ON `t_admin_virtue` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_virtue', 'DELETE', 't_admin_virtue',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`, 'event_type', OLD.`event_type`,
            'event_date', OLD.`event_date`, 'description', OLD.`description`, 'file_path', OLD.`file_path`, 'reported_by', OLD.`reported_by`,
            'created_at', OLD.`created_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_virtue_log_upd` //
CREATE TRIGGER `trg_audit_virtue_log_upd` AFTER UPDATE ON `t_admin_virtue` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_virtue', 'UPDATE', 't_admin_virtue',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'physician_id', OLD.`physician_id`, 'dept_id', OLD.`dept_id`, 'event_type', OLD.`event_type`,
            'event_date', OLD.`event_date`, 'description', OLD.`description`, 'file_path', OLD.`file_path`, 'reported_by', OLD.`reported_by`,
            'created_at', OLD.`created_at`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'physician_id', NEW.`physician_id`, 'dept_id', NEW.`dept_id`, 'event_type', NEW.`event_type`,
            'event_date', NEW.`event_date`, 'description', NEW.`description`, 'file_path', NEW.`file_path`, 'reported_by', NEW.`reported_by`,
            'created_at', NEW.`created_at`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_ward_rounds_ins` //
CREATE TRIGGER `trg_audit_ward_rounds_ins` AFTER INSERT ON `t_admin_ward_round` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_ward_round', 'CREATE', 't_admin_ward_round',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'round_level', NEW.`round_level`, 'doctor_name', NEW.`doctor_name`,
            'patient_count', NEW.`patient_count`, 'round_date', NEW.`round_date`, 'record_quality', NEW.`record_quality`,
            'issues', NEW.`issues`, 'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_ward_rounds_del` //
CREATE TRIGGER `trg_audit_ward_rounds_del` AFTER DELETE ON `t_admin_ward_round` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_ward_round', 'DELETE', 't_admin_ward_round',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'round_level', OLD.`round_level`, 'doctor_name', OLD.`doctor_name`,
            'patient_count', OLD.`patient_count`, 'round_date', OLD.`round_date`, 'record_quality', OLD.`record_quality`,
            'issues', OLD.`issues`, 'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_ward_rounds_upd` //
CREATE TRIGGER `trg_audit_ward_rounds_upd` AFTER UPDATE ON `t_admin_ward_round` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_admin_ward_round', 'UPDATE', 't_admin_ward_round',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'department_id', OLD.`department_id`, 'round_level', OLD.`round_level`, 'doctor_name', OLD.`doctor_name`,
            'patient_count', OLD.`patient_count`, 'round_date', OLD.`round_date`, 'record_quality', OLD.`record_quality`,
            'issues', OLD.`issues`, 'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'created_by', OLD.`created_by`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'department_id', NEW.`department_id`, 'round_level', NEW.`round_level`, 'doctor_name', NEW.`doctor_name`,
            'patient_count', NEW.`patient_count`, 'round_date', NEW.`round_date`, 'record_quality', NEW.`record_quality`,
            'issues', NEW.`issues`, 'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'created_by', NEW.`created_by`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_ward_rounds_updated_at` //
CREATE TRIGGER `trg_ward_rounds_updated_at` BEFORE UPDATE ON `t_admin_ward_round` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DELIMITER ;

USE `public`;
DELIMITER //
DROP TRIGGER IF EXISTS `trg_audit_department_ins` //
CREATE TRIGGER `trg_audit_department_ins` AFTER INSERT ON `department` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('department', 'CREATE', 'department',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'dept_code', NEW.`dept_code`, 'dept_name', NEW.`dept_name`, 'parent_id', NEW.`parent_id`,
            'category', NEW.`category`, 'sort_order', NEW.`sort_order`, 'contact_phone', NEW.`contact_phone`, 'contact_person', NEW.`contact_person`,
            'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`,
            'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_department_del` //
CREATE TRIGGER `trg_audit_department_del` AFTER DELETE ON `department` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('department', 'DELETE', 'department',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'dept_code', OLD.`dept_code`, 'dept_name', OLD.`dept_name`, 'parent_id', OLD.`parent_id`,
            'category', OLD.`category`, 'sort_order', OLD.`sort_order`, 'contact_phone', OLD.`contact_phone`, 'contact_person', OLD.`contact_person`,
            'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`,
            'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_department_upd` //
CREATE TRIGGER `trg_audit_department_upd` AFTER UPDATE ON `department` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('department', 'UPDATE', 'department',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'dept_code', OLD.`dept_code`, 'dept_name', OLD.`dept_name`, 'parent_id', OLD.`parent_id`,
            'category', OLD.`category`, 'sort_order', OLD.`sort_order`, 'contact_phone', OLD.`contact_phone`, 'contact_person', OLD.`contact_person`,
            'status', OLD.`status`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'created_by', OLD.`created_by`,
            'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, 'dept_code', NEW.`dept_code`, 'dept_name', NEW.`dept_name`, 'parent_id', NEW.`parent_id`,
            'category', NEW.`category`, 'sort_order', NEW.`sort_order`, 'contact_phone', NEW.`contact_phone`, 'contact_person', NEW.`contact_person`,
            'status', NEW.`status`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'created_by', NEW.`created_by`,
            'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_department_updated_at` //
CREATE TRIGGER `trg_department_updated_at` BEFORE UPDATE ON `department` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DELIMITER ;
