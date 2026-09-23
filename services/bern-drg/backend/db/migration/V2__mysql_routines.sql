-- 由 tools/mysql-migration/gen_triggers.py 生成，来源 D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/*.sql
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

USE `drg`;
DELIMITER //
DROP TRIGGER IF EXISTS `trg_audit_cn_drg_catalog_ins` //
CREATE TRIGGER `trg_audit_cn_drg_catalog_ins` AFTER INSERT ON `t_drg_cn_catalog` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_cn_catalog', 'CREATE', 't_drg_cn_catalog',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'mdc_code', NEW.`mdc_code`, 'mdc_name', NEW.`mdc_name`, 'adrg_code', NEW.`adrg_code`,
            'adrg_name', NEW.`adrg_name`, 'drg_code', NEW.`drg_code`, 'drg_name', NEW.`drg_name`, 'specialty', NEW.`specialty`,
            'manual_version', NEW.`manual_version`, 'is_active', NEW.`is_active`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_cn_drg_catalog_del` //
CREATE TRIGGER `trg_audit_cn_drg_catalog_del` AFTER DELETE ON `t_drg_cn_catalog` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_cn_catalog', 'DELETE', 't_drg_cn_catalog',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'mdc_code', OLD.`mdc_code`, 'mdc_name', OLD.`mdc_name`, 'adrg_code', OLD.`adrg_code`,
            'adrg_name', OLD.`adrg_name`, 'drg_code', OLD.`drg_code`, 'drg_name', OLD.`drg_name`, 'specialty', OLD.`specialty`,
            'manual_version', OLD.`manual_version`, 'is_active', OLD.`is_active`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_cn_drg_catalog_upd` //
CREATE TRIGGER `trg_audit_cn_drg_catalog_upd` AFTER UPDATE ON `t_drg_cn_catalog` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_cn_catalog', 'UPDATE', 't_drg_cn_catalog',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'mdc_code', OLD.`mdc_code`, 'mdc_name', OLD.`mdc_name`, 'adrg_code', OLD.`adrg_code`,
            'adrg_name', OLD.`adrg_name`, 'drg_code', OLD.`drg_code`, 'drg_name', OLD.`drg_name`, 'specialty', OLD.`specialty`,
            'manual_version', OLD.`manual_version`, 'is_active', OLD.`is_active`, 'created_at', OLD.`created_at`,
            'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'mdc_code', NEW.`mdc_code`, 'mdc_name', NEW.`mdc_name`, 'adrg_code', NEW.`adrg_code`,
            'adrg_name', NEW.`adrg_name`, 'drg_code', NEW.`drg_code`, 'drg_name', NEW.`drg_name`, 'specialty', NEW.`specialty`,
            'manual_version', NEW.`manual_version`, 'is_active', NEW.`is_active`, 'created_at', NEW.`created_at`,
            'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_cn_drg_catalog_updated_at` //
CREATE TRIGGER `trg_cn_drg_catalog_updated_at` BEFORE UPDATE ON `t_drg_cn_catalog` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_medical_dept_dict_ins` //
CREATE TRIGGER `trg_audit_medical_dept_dict_ins` AFTER INSERT ON `t_drg_dept_dict` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_dept_dict', 'CREATE', 't_drg_dept_dict',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'dept_code', NEW.`dept_code`, 'dept_name', NEW.`dept_name`, 'dept_category', NEW.`dept_category`,
            'source_note', NEW.`source_note`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_medical_dept_dict_del` //
CREATE TRIGGER `trg_audit_medical_dept_dict_del` AFTER DELETE ON `t_drg_dept_dict` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_dept_dict', 'DELETE', 't_drg_dept_dict',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'dept_code', OLD.`dept_code`, 'dept_name', OLD.`dept_name`, 'dept_category', OLD.`dept_category`,
            'source_note', OLD.`source_note`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_medical_dept_dict_upd` //
CREATE TRIGGER `trg_audit_medical_dept_dict_upd` AFTER UPDATE ON `t_drg_dept_dict` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_dept_dict', 'UPDATE', 't_drg_dept_dict',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'dept_code', OLD.`dept_code`, 'dept_name', OLD.`dept_name`, 'dept_category', OLD.`dept_category`,
            'source_note', OLD.`source_note`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'dept_code', NEW.`dept_code`, 'dept_name', NEW.`dept_name`, 'dept_category', NEW.`dept_category`,
            'source_note', NEW.`source_note`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_medical_dept_dict_updated_at` //
CREATE TRIGGER `trg_medical_dept_dict_updated_at` BEFORE UPDATE ON `t_drg_dept_dict` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_hqms_field_mapping_ins` //
CREATE TRIGGER `trg_audit_hqms_field_mapping_ins` AFTER INSERT ON `t_drg_hqms_map` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_hqms_map', 'CREATE', 't_drg_hqms_map',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'field_name', NEW.`field_name`, 'hqms_code', NEW.`hqms_code`, 'xiyi_wt_code', NEW.`xiyi_wt_code`,
            'zhongyi_wt_code', NEW.`zhongyi_wt_code`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_hqms_field_mapping_del` //
CREATE TRIGGER `trg_audit_hqms_field_mapping_del` AFTER DELETE ON `t_drg_hqms_map` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_hqms_map', 'DELETE', 't_drg_hqms_map',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'field_name', OLD.`field_name`, 'hqms_code', OLD.`hqms_code`, 'xiyi_wt_code', OLD.`xiyi_wt_code`,
            'zhongyi_wt_code', OLD.`zhongyi_wt_code`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_hqms_field_mapping_upd` //
CREATE TRIGGER `trg_audit_hqms_field_mapping_upd` AFTER UPDATE ON `t_drg_hqms_map` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_hqms_map', 'UPDATE', 't_drg_hqms_map',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'field_name', OLD.`field_name`, 'hqms_code', OLD.`hqms_code`, 'xiyi_wt_code', OLD.`xiyi_wt_code`,
            'zhongyi_wt_code', OLD.`zhongyi_wt_code`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'field_name', NEW.`field_name`, 'hqms_code', NEW.`hqms_code`, 'xiyi_wt_code', NEW.`xiyi_wt_code`,
            'zhongyi_wt_code', NEW.`zhongyi_wt_code`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_hqms_field_mapping_updated_at` //
CREATE TRIGGER `trg_hqms_field_mapping_updated_at` BEFORE UPDATE ON `t_drg_hqms_map` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_medical_record_ins` //
CREATE TRIGGER `trg_audit_medical_record_ins` AFTER INSERT ON `t_drg_mr` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_mr', 'CREATE', 't_drg_mr',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, '组织机构代码', NEW.`组织机构代码`, '医疗机构名称', NEW.`医疗机构名称`, '病案号', NEW.`病案号`, '住院次数', NEW.`住院次数`,
            '入院时间', NEW.`入院时间`, '出院时间', NEW.`出院时间`, '健康卡号', NEW.`健康卡号`, '医疗付费方式', NEW.`医疗付费方式`, '姓名', NEW.`姓名`,
            '性别', NEW.`性别`, '出生日期', NEW.`出生日期`, '年龄（岁）', NEW.`年龄（岁）`, '国籍', NEW.`国籍`, '婚姻', NEW.`婚姻`, '职业', NEW.`职业`,
            '民族', NEW.`民族`, '证件类别', NEW.`证件类别`, '籍贯省（自治区、直辖市）', NEW.`籍贯省（自治区、直辖市）`, '户口地址', NEW.`户口地址`, '户口地址邮政编码', NEW.`户口地址邮政编码`,
            '现住址', NEW.`现住址`, '现住址电话', NEW.`现住址电话`, '现住址邮政编码', NEW.`现住址邮政编码`, '工作单位及地址', NEW.`工作单位及地址`, '工作单位电话', NEW.`工作单位电话`,
            '工作单位邮政编码', NEW.`工作单位邮政编码`, '联系人姓名', NEW.`联系人姓名`, '联系人关系', NEW.`联系人关系`, '联系人地址', NEW.`联系人地址`, '联系人电话', NEW.`联系人电话`,
            '是否为日间手术', NEW.`是否为日间手术`, '入院途径', NEW.`入院途径`, '入院科别', NEW.`入院科别`, '入院病房', NEW.`入院病房`, '转科科别', NEW.`转科科别`,
            '出院科别', NEW.`出院科别`, '出院病房', NEW.`出院病房`, '实际住院（天）', NEW.`实际住院（天）`, '门（急）诊诊断编码', NEW.`门（急）诊诊断编码`, '门（急）诊诊断名称', NEW.`门（急）诊诊断名称`,
            '入院时情况', NEW.`入院时情况`, '入院诊断编码', NEW.`入院诊断编码`, '入院诊断名称', NEW.`入院诊断名称`, '入院后确诊日期', NEW.`入院后确诊日期`, '出院主要诊断编码', NEW.`出院主要诊断编码`,
            '出院主要诊断名称', NEW.`出院主要诊断名称`, '出院主要诊断入院病情', NEW.`出院主要诊断入院病情`, '主要诊断出院情况', NEW.`主要诊断出院情况`, '病理诊断编码', NEW.`病理诊断编码`,
            '病理诊断名称', NEW.`病理诊断名称`, '病理号', NEW.`病理号`, '病理诊断编码1', NEW.`病理诊断编码1`, '病理诊断名称1', NEW.`病理诊断名称1`, '病理号1', NEW.`病理号1`,
            '病理诊断编码2', NEW.`病理诊断编码2`, '病理诊断名称2', NEW.`病理诊断名称2`, '病理号2', NEW.`病理号2`, '损伤、中毒外部原因编码', NEW.`损伤、中毒外部原因编码`,
            '损伤、中毒外部原因名称', NEW.`损伤、中毒外部原因名称`, '有无药物过敏', NEW.`有无药物过敏`, '过敏药物名称', NEW.`过敏药物名称`, 'HBsAg', NEW.`HBsAg`,
            'HCV-Ab', NEW.`HCV-Ab`, 'HIV-Ab', NEW.`HIV-Ab`, '科主任编码', NEW.`科主任编码`, '科主任', NEW.`科主任`, '主（副主）任医师编码', NEW.`主（副主）任医师编码`,
            '主（副主）任医师', NEW.`主（副主）任医师`, '主治医师编码', NEW.`主治医师编码`, '主治医师', NEW.`主治医师`, '住院医师编码', NEW.`住院医师编码`, '住院医师', NEW.`住院医师`,
            '责任护士编码', NEW.`责任护士编码`, '责任护士', NEW.`责任护士`, '进修医师', NEW.`进修医师`, '实习医师', NEW.`实习医师`, '编码员', NEW.`编码员`,
            '病案质量', NEW.`病案质量`, '质控医师', NEW.`质控医师`, '质控护师', NEW.`质控护师`, '质控日期', NEW.`质控日期`, '死亡患者尸检', NEW.`死亡患者尸检`,
            'ABO血型', NEW.`ABO血型`, 'Rh血型', NEW.`Rh血型`, '特级护理天数', NEW.`特级护理天数`, '一级护理天数', NEW.`一级护理天数`, '二级护理天数', NEW.`二级护理天数`,
            '三级护理天数', NEW.`三级护理天数`, '输血反应', NEW.`输血反应`, '红细胞', NEW.`红细胞`, '血小板', NEW.`血小板`, '血浆', NEW.`血浆`, '全血', NEW.`全血`,
            '自体血回输', NEW.`自体血回输`, '年龄不足1周岁的年龄（天）', NEW.`年龄不足1周岁的年龄（天）`, '新生儿出生体重（克）', NEW.`新生儿出生体重（克）`, '新生儿出生体重（克）2', NEW.`新生儿出生体重（克）2`,
            '新生儿出生体重（克）3', NEW.`新生儿出生体重（克）3`, '新生儿出生体重（克）4', NEW.`新生儿出生体重（克）4`, '新生儿出生体重（克）5', NEW.`新生儿出生体重（克）5`,
            '新生儿入院体重（克）', NEW.`新生儿入院体重（克）`, '颅脑损伤患者入院前昏迷时间（天）', NEW.`颅脑损伤患者入院前昏迷时间（天）`, '颅脑损伤患者入院前昏迷时间（小时）', NEW.`颅脑损伤患者入院前昏迷时间（小时）`,
            '颅脑损伤患者入院前昏迷时间（分钟）', NEW.`颅脑损伤患者入院前昏迷时间（分钟）`, '颅脑损伤患者入院后昏迷时间（天）', NEW.`颅脑损伤患者入院后昏迷时间（天）`, '颅脑损伤患者入院后昏迷时间（小时）', NEW.`颅脑损伤患者入院后昏迷时间（小时）`,
            '颅脑损伤患者入院后昏迷时间（分钟）', NEW.`颅脑损伤患者入院后昏迷时间（分钟）`, '有创呼吸机使用时间', NEW.`有创呼吸机使用时间`, '重症监护室名称1', NEW.`重症监护室名称1`,
            '进入时间1', NEW.`进入时间1`, '退出时间1', NEW.`退出时间1`, '重症监护室名称2', NEW.`重症监护室名称2`, '进入时间2', NEW.`进入时间2`, '退出时间2', NEW.`退出时间2`,
            '重症监护室名称3', NEW.`重症监护室名称3`, '进入时间3', NEW.`进入时间3`, '退出时间3', NEW.`退出时间3`, '重症监护室名称4', NEW.`重症监护室名称4`,
            '进入时间4', NEW.`进入时间4`, '退出时间4', NEW.`退出时间4`, '重症监护室名称5', NEW.`重症监护室名称5`, '进入时间5', NEW.`进入时间5`, '退出时间5', NEW.`退出时间5`,
            '是否有出院31日内再住院计划', NEW.`是否有出院31日内再住院计划`, '出院31天再住院计划目的', NEW.`出院31天再住院计划目的`, '离院方式', NEW.`离院方式`, '医嘱转院社区或乡镇卫生院名称', NEW.`医嘱转院社区或乡镇卫生院名称`,
            '住院总费用', NEW.`住院总费用`, '住院总费用其中自付金额', NEW.`住院总费用其中自付金额`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_medical_record_del` //
CREATE TRIGGER `trg_audit_medical_record_del` AFTER DELETE ON `t_drg_mr` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_mr', 'DELETE', 't_drg_mr',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, '组织机构代码', OLD.`组织机构代码`, '医疗机构名称', OLD.`医疗机构名称`, '病案号', OLD.`病案号`, '住院次数', OLD.`住院次数`,
            '入院时间', OLD.`入院时间`, '出院时间', OLD.`出院时间`, '健康卡号', OLD.`健康卡号`, '医疗付费方式', OLD.`医疗付费方式`, '姓名', OLD.`姓名`,
            '性别', OLD.`性别`, '出生日期', OLD.`出生日期`, '年龄（岁）', OLD.`年龄（岁）`, '国籍', OLD.`国籍`, '婚姻', OLD.`婚姻`, '职业', OLD.`职业`,
            '民族', OLD.`民族`, '证件类别', OLD.`证件类别`, '籍贯省（自治区、直辖市）', OLD.`籍贯省（自治区、直辖市）`, '户口地址', OLD.`户口地址`, '户口地址邮政编码', OLD.`户口地址邮政编码`,
            '现住址', OLD.`现住址`, '现住址电话', OLD.`现住址电话`, '现住址邮政编码', OLD.`现住址邮政编码`, '工作单位及地址', OLD.`工作单位及地址`, '工作单位电话', OLD.`工作单位电话`,
            '工作单位邮政编码', OLD.`工作单位邮政编码`, '联系人姓名', OLD.`联系人姓名`, '联系人关系', OLD.`联系人关系`, '联系人地址', OLD.`联系人地址`, '联系人电话', OLD.`联系人电话`,
            '是否为日间手术', OLD.`是否为日间手术`, '入院途径', OLD.`入院途径`, '入院科别', OLD.`入院科别`, '入院病房', OLD.`入院病房`, '转科科别', OLD.`转科科别`,
            '出院科别', OLD.`出院科别`, '出院病房', OLD.`出院病房`, '实际住院（天）', OLD.`实际住院（天）`, '门（急）诊诊断编码', OLD.`门（急）诊诊断编码`, '门（急）诊诊断名称', OLD.`门（急）诊诊断名称`,
            '入院时情况', OLD.`入院时情况`, '入院诊断编码', OLD.`入院诊断编码`, '入院诊断名称', OLD.`入院诊断名称`, '入院后确诊日期', OLD.`入院后确诊日期`, '出院主要诊断编码', OLD.`出院主要诊断编码`,
            '出院主要诊断名称', OLD.`出院主要诊断名称`, '出院主要诊断入院病情', OLD.`出院主要诊断入院病情`, '主要诊断出院情况', OLD.`主要诊断出院情况`, '病理诊断编码', OLD.`病理诊断编码`,
            '病理诊断名称', OLD.`病理诊断名称`, '病理号', OLD.`病理号`, '病理诊断编码1', OLD.`病理诊断编码1`, '病理诊断名称1', OLD.`病理诊断名称1`, '病理号1', OLD.`病理号1`,
            '病理诊断编码2', OLD.`病理诊断编码2`, '病理诊断名称2', OLD.`病理诊断名称2`, '病理号2', OLD.`病理号2`, '损伤、中毒外部原因编码', OLD.`损伤、中毒外部原因编码`,
            '损伤、中毒外部原因名称', OLD.`损伤、中毒外部原因名称`, '有无药物过敏', OLD.`有无药物过敏`, '过敏药物名称', OLD.`过敏药物名称`, 'HBsAg', OLD.`HBsAg`,
            'HCV-Ab', OLD.`HCV-Ab`, 'HIV-Ab', OLD.`HIV-Ab`, '科主任编码', OLD.`科主任编码`, '科主任', OLD.`科主任`, '主（副主）任医师编码', OLD.`主（副主）任医师编码`,
            '主（副主）任医师', OLD.`主（副主）任医师`, '主治医师编码', OLD.`主治医师编码`, '主治医师', OLD.`主治医师`, '住院医师编码', OLD.`住院医师编码`, '住院医师', OLD.`住院医师`,
            '责任护士编码', OLD.`责任护士编码`, '责任护士', OLD.`责任护士`, '进修医师', OLD.`进修医师`, '实习医师', OLD.`实习医师`, '编码员', OLD.`编码员`,
            '病案质量', OLD.`病案质量`, '质控医师', OLD.`质控医师`, '质控护师', OLD.`质控护师`, '质控日期', OLD.`质控日期`, '死亡患者尸检', OLD.`死亡患者尸检`,
            'ABO血型', OLD.`ABO血型`, 'Rh血型', OLD.`Rh血型`, '特级护理天数', OLD.`特级护理天数`, '一级护理天数', OLD.`一级护理天数`, '二级护理天数', OLD.`二级护理天数`,
            '三级护理天数', OLD.`三级护理天数`, '输血反应', OLD.`输血反应`, '红细胞', OLD.`红细胞`, '血小板', OLD.`血小板`, '血浆', OLD.`血浆`, '全血', OLD.`全血`,
            '自体血回输', OLD.`自体血回输`, '年龄不足1周岁的年龄（天）', OLD.`年龄不足1周岁的年龄（天）`, '新生儿出生体重（克）', OLD.`新生儿出生体重（克）`, '新生儿出生体重（克）2', OLD.`新生儿出生体重（克）2`,
            '新生儿出生体重（克）3', OLD.`新生儿出生体重（克）3`, '新生儿出生体重（克）4', OLD.`新生儿出生体重（克）4`, '新生儿出生体重（克）5', OLD.`新生儿出生体重（克）5`,
            '新生儿入院体重（克）', OLD.`新生儿入院体重（克）`, '颅脑损伤患者入院前昏迷时间（天）', OLD.`颅脑损伤患者入院前昏迷时间（天）`, '颅脑损伤患者入院前昏迷时间（小时）', OLD.`颅脑损伤患者入院前昏迷时间（小时）`,
            '颅脑损伤患者入院前昏迷时间（分钟）', OLD.`颅脑损伤患者入院前昏迷时间（分钟）`, '颅脑损伤患者入院后昏迷时间（天）', OLD.`颅脑损伤患者入院后昏迷时间（天）`, '颅脑损伤患者入院后昏迷时间（小时）', OLD.`颅脑损伤患者入院后昏迷时间（小时）`,
            '颅脑损伤患者入院后昏迷时间（分钟）', OLD.`颅脑损伤患者入院后昏迷时间（分钟）`, '有创呼吸机使用时间', OLD.`有创呼吸机使用时间`, '重症监护室名称1', OLD.`重症监护室名称1`,
            '进入时间1', OLD.`进入时间1`, '退出时间1', OLD.`退出时间1`, '重症监护室名称2', OLD.`重症监护室名称2`, '进入时间2', OLD.`进入时间2`, '退出时间2', OLD.`退出时间2`,
            '重症监护室名称3', OLD.`重症监护室名称3`, '进入时间3', OLD.`进入时间3`, '退出时间3', OLD.`退出时间3`, '重症监护室名称4', OLD.`重症监护室名称4`,
            '进入时间4', OLD.`进入时间4`, '退出时间4', OLD.`退出时间4`, '重症监护室名称5', OLD.`重症监护室名称5`, '进入时间5', OLD.`进入时间5`, '退出时间5', OLD.`退出时间5`,
            '是否有出院31日内再住院计划', OLD.`是否有出院31日内再住院计划`, '出院31天再住院计划目的', OLD.`出院31天再住院计划目的`, '离院方式', OLD.`离院方式`, '医嘱转院社区或乡镇卫生院名称', OLD.`医嘱转院社区或乡镇卫生院名称`,
            '住院总费用', OLD.`住院总费用`, '住院总费用其中自付金额', OLD.`住院总费用其中自付金额`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_medical_record_upd` //
CREATE TRIGGER `trg_audit_medical_record_upd` AFTER UPDATE ON `t_drg_mr` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_mr', 'UPDATE', 't_drg_mr',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, '组织机构代码', OLD.`组织机构代码`, '医疗机构名称', OLD.`医疗机构名称`, '病案号', OLD.`病案号`, '住院次数', OLD.`住院次数`,
            '入院时间', OLD.`入院时间`, '出院时间', OLD.`出院时间`, '健康卡号', OLD.`健康卡号`, '医疗付费方式', OLD.`医疗付费方式`, '姓名', OLD.`姓名`,
            '性别', OLD.`性别`, '出生日期', OLD.`出生日期`, '年龄（岁）', OLD.`年龄（岁）`, '国籍', OLD.`国籍`, '婚姻', OLD.`婚姻`, '职业', OLD.`职业`,
            '民族', OLD.`民族`, '证件类别', OLD.`证件类别`, '籍贯省（自治区、直辖市）', OLD.`籍贯省（自治区、直辖市）`, '户口地址', OLD.`户口地址`, '户口地址邮政编码', OLD.`户口地址邮政编码`,
            '现住址', OLD.`现住址`, '现住址电话', OLD.`现住址电话`, '现住址邮政编码', OLD.`现住址邮政编码`, '工作单位及地址', OLD.`工作单位及地址`, '工作单位电话', OLD.`工作单位电话`,
            '工作单位邮政编码', OLD.`工作单位邮政编码`, '联系人姓名', OLD.`联系人姓名`, '联系人关系', OLD.`联系人关系`, '联系人地址', OLD.`联系人地址`, '联系人电话', OLD.`联系人电话`,
            '是否为日间手术', OLD.`是否为日间手术`, '入院途径', OLD.`入院途径`, '入院科别', OLD.`入院科别`, '入院病房', OLD.`入院病房`, '转科科别', OLD.`转科科别`,
            '出院科别', OLD.`出院科别`, '出院病房', OLD.`出院病房`, '实际住院（天）', OLD.`实际住院（天）`, '门（急）诊诊断编码', OLD.`门（急）诊诊断编码`, '门（急）诊诊断名称', OLD.`门（急）诊诊断名称`,
            '入院时情况', OLD.`入院时情况`, '入院诊断编码', OLD.`入院诊断编码`, '入院诊断名称', OLD.`入院诊断名称`, '入院后确诊日期', OLD.`入院后确诊日期`, '出院主要诊断编码', OLD.`出院主要诊断编码`,
            '出院主要诊断名称', OLD.`出院主要诊断名称`, '出院主要诊断入院病情', OLD.`出院主要诊断入院病情`, '主要诊断出院情况', OLD.`主要诊断出院情况`, '病理诊断编码', OLD.`病理诊断编码`,
            '病理诊断名称', OLD.`病理诊断名称`, '病理号', OLD.`病理号`, '病理诊断编码1', OLD.`病理诊断编码1`, '病理诊断名称1', OLD.`病理诊断名称1`, '病理号1', OLD.`病理号1`,
            '病理诊断编码2', OLD.`病理诊断编码2`, '病理诊断名称2', OLD.`病理诊断名称2`, '病理号2', OLD.`病理号2`, '损伤、中毒外部原因编码', OLD.`损伤、中毒外部原因编码`,
            '损伤、中毒外部原因名称', OLD.`损伤、中毒外部原因名称`, '有无药物过敏', OLD.`有无药物过敏`, '过敏药物名称', OLD.`过敏药物名称`, 'HBsAg', OLD.`HBsAg`,
            'HCV-Ab', OLD.`HCV-Ab`, 'HIV-Ab', OLD.`HIV-Ab`, '科主任编码', OLD.`科主任编码`, '科主任', OLD.`科主任`, '主（副主）任医师编码', OLD.`主（副主）任医师编码`,
            '主（副主）任医师', OLD.`主（副主）任医师`, '主治医师编码', OLD.`主治医师编码`, '主治医师', OLD.`主治医师`, '住院医师编码', OLD.`住院医师编码`, '住院医师', OLD.`住院医师`,
            '责任护士编码', OLD.`责任护士编码`, '责任护士', OLD.`责任护士`, '进修医师', OLD.`进修医师`, '实习医师', OLD.`实习医师`, '编码员', OLD.`编码员`,
            '病案质量', OLD.`病案质量`, '质控医师', OLD.`质控医师`, '质控护师', OLD.`质控护师`, '质控日期', OLD.`质控日期`, '死亡患者尸检', OLD.`死亡患者尸检`,
            'ABO血型', OLD.`ABO血型`, 'Rh血型', OLD.`Rh血型`, '特级护理天数', OLD.`特级护理天数`, '一级护理天数', OLD.`一级护理天数`, '二级护理天数', OLD.`二级护理天数`,
            '三级护理天数', OLD.`三级护理天数`, '输血反应', OLD.`输血反应`, '红细胞', OLD.`红细胞`, '血小板', OLD.`血小板`, '血浆', OLD.`血浆`, '全血', OLD.`全血`,
            '自体血回输', OLD.`自体血回输`, '年龄不足1周岁的年龄（天）', OLD.`年龄不足1周岁的年龄（天）`, '新生儿出生体重（克）', OLD.`新生儿出生体重（克）`, '新生儿出生体重（克）2', OLD.`新生儿出生体重（克）2`,
            '新生儿出生体重（克）3', OLD.`新生儿出生体重（克）3`, '新生儿出生体重（克）4', OLD.`新生儿出生体重（克）4`, '新生儿出生体重（克）5', OLD.`新生儿出生体重（克）5`,
            '新生儿入院体重（克）', OLD.`新生儿入院体重（克）`, '颅脑损伤患者入院前昏迷时间（天）', OLD.`颅脑损伤患者入院前昏迷时间（天）`, '颅脑损伤患者入院前昏迷时间（小时）', OLD.`颅脑损伤患者入院前昏迷时间（小时）`,
            '颅脑损伤患者入院前昏迷时间（分钟）', OLD.`颅脑损伤患者入院前昏迷时间（分钟）`, '颅脑损伤患者入院后昏迷时间（天）', OLD.`颅脑损伤患者入院后昏迷时间（天）`, '颅脑损伤患者入院后昏迷时间（小时）', OLD.`颅脑损伤患者入院后昏迷时间（小时）`,
            '颅脑损伤患者入院后昏迷时间（分钟）', OLD.`颅脑损伤患者入院后昏迷时间（分钟）`, '有创呼吸机使用时间', OLD.`有创呼吸机使用时间`, '重症监护室名称1', OLD.`重症监护室名称1`,
            '进入时间1', OLD.`进入时间1`, '退出时间1', OLD.`退出时间1`, '重症监护室名称2', OLD.`重症监护室名称2`, '进入时间2', OLD.`进入时间2`, '退出时间2', OLD.`退出时间2`,
            '重症监护室名称3', OLD.`重症监护室名称3`, '进入时间3', OLD.`进入时间3`, '退出时间3', OLD.`退出时间3`, '重症监护室名称4', OLD.`重症监护室名称4`,
            '进入时间4', OLD.`进入时间4`, '退出时间4', OLD.`退出时间4`, '重症监护室名称5', OLD.`重症监护室名称5`, '进入时间5', OLD.`进入时间5`, '退出时间5', OLD.`退出时间5`,
            '是否有出院31日内再住院计划', OLD.`是否有出院31日内再住院计划`, '出院31天再住院计划目的', OLD.`出院31天再住院计划目的`, '离院方式', OLD.`离院方式`, '医嘱转院社区或乡镇卫生院名称', OLD.`医嘱转院社区或乡镇卫生院名称`,
            '住院总费用', OLD.`住院总费用`, '住院总费用其中自付金额', OLD.`住院总费用其中自付金额`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`, 'org_id', OLD.`org_id`),
        JSON_OBJECT(
            'id', NEW.`id`, '组织机构代码', NEW.`组织机构代码`, '医疗机构名称', NEW.`医疗机构名称`, '病案号', NEW.`病案号`, '住院次数', NEW.`住院次数`,
            '入院时间', NEW.`入院时间`, '出院时间', NEW.`出院时间`, '健康卡号', NEW.`健康卡号`, '医疗付费方式', NEW.`医疗付费方式`, '姓名', NEW.`姓名`,
            '性别', NEW.`性别`, '出生日期', NEW.`出生日期`, '年龄（岁）', NEW.`年龄（岁）`, '国籍', NEW.`国籍`, '婚姻', NEW.`婚姻`, '职业', NEW.`职业`,
            '民族', NEW.`民族`, '证件类别', NEW.`证件类别`, '籍贯省（自治区、直辖市）', NEW.`籍贯省（自治区、直辖市）`, '户口地址', NEW.`户口地址`, '户口地址邮政编码', NEW.`户口地址邮政编码`,
            '现住址', NEW.`现住址`, '现住址电话', NEW.`现住址电话`, '现住址邮政编码', NEW.`现住址邮政编码`, '工作单位及地址', NEW.`工作单位及地址`, '工作单位电话', NEW.`工作单位电话`,
            '工作单位邮政编码', NEW.`工作单位邮政编码`, '联系人姓名', NEW.`联系人姓名`, '联系人关系', NEW.`联系人关系`, '联系人地址', NEW.`联系人地址`, '联系人电话', NEW.`联系人电话`,
            '是否为日间手术', NEW.`是否为日间手术`, '入院途径', NEW.`入院途径`, '入院科别', NEW.`入院科别`, '入院病房', NEW.`入院病房`, '转科科别', NEW.`转科科别`,
            '出院科别', NEW.`出院科别`, '出院病房', NEW.`出院病房`, '实际住院（天）', NEW.`实际住院（天）`, '门（急）诊诊断编码', NEW.`门（急）诊诊断编码`, '门（急）诊诊断名称', NEW.`门（急）诊诊断名称`,
            '入院时情况', NEW.`入院时情况`, '入院诊断编码', NEW.`入院诊断编码`, '入院诊断名称', NEW.`入院诊断名称`, '入院后确诊日期', NEW.`入院后确诊日期`, '出院主要诊断编码', NEW.`出院主要诊断编码`,
            '出院主要诊断名称', NEW.`出院主要诊断名称`, '出院主要诊断入院病情', NEW.`出院主要诊断入院病情`, '主要诊断出院情况', NEW.`主要诊断出院情况`, '病理诊断编码', NEW.`病理诊断编码`,
            '病理诊断名称', NEW.`病理诊断名称`, '病理号', NEW.`病理号`, '病理诊断编码1', NEW.`病理诊断编码1`, '病理诊断名称1', NEW.`病理诊断名称1`, '病理号1', NEW.`病理号1`,
            '病理诊断编码2', NEW.`病理诊断编码2`, '病理诊断名称2', NEW.`病理诊断名称2`, '病理号2', NEW.`病理号2`, '损伤、中毒外部原因编码', NEW.`损伤、中毒外部原因编码`,
            '损伤、中毒外部原因名称', NEW.`损伤、中毒外部原因名称`, '有无药物过敏', NEW.`有无药物过敏`, '过敏药物名称', NEW.`过敏药物名称`, 'HBsAg', NEW.`HBsAg`,
            'HCV-Ab', NEW.`HCV-Ab`, 'HIV-Ab', NEW.`HIV-Ab`, '科主任编码', NEW.`科主任编码`, '科主任', NEW.`科主任`, '主（副主）任医师编码', NEW.`主（副主）任医师编码`,
            '主（副主）任医师', NEW.`主（副主）任医师`, '主治医师编码', NEW.`主治医师编码`, '主治医师', NEW.`主治医师`, '住院医师编码', NEW.`住院医师编码`, '住院医师', NEW.`住院医师`,
            '责任护士编码', NEW.`责任护士编码`, '责任护士', NEW.`责任护士`, '进修医师', NEW.`进修医师`, '实习医师', NEW.`实习医师`, '编码员', NEW.`编码员`,
            '病案质量', NEW.`病案质量`, '质控医师', NEW.`质控医师`, '质控护师', NEW.`质控护师`, '质控日期', NEW.`质控日期`, '死亡患者尸检', NEW.`死亡患者尸检`,
            'ABO血型', NEW.`ABO血型`, 'Rh血型', NEW.`Rh血型`, '特级护理天数', NEW.`特级护理天数`, '一级护理天数', NEW.`一级护理天数`, '二级护理天数', NEW.`二级护理天数`,
            '三级护理天数', NEW.`三级护理天数`, '输血反应', NEW.`输血反应`, '红细胞', NEW.`红细胞`, '血小板', NEW.`血小板`, '血浆', NEW.`血浆`, '全血', NEW.`全血`,
            '自体血回输', NEW.`自体血回输`, '年龄不足1周岁的年龄（天）', NEW.`年龄不足1周岁的年龄（天）`, '新生儿出生体重（克）', NEW.`新生儿出生体重（克）`, '新生儿出生体重（克）2', NEW.`新生儿出生体重（克）2`,
            '新生儿出生体重（克）3', NEW.`新生儿出生体重（克）3`, '新生儿出生体重（克）4', NEW.`新生儿出生体重（克）4`, '新生儿出生体重（克）5', NEW.`新生儿出生体重（克）5`,
            '新生儿入院体重（克）', NEW.`新生儿入院体重（克）`, '颅脑损伤患者入院前昏迷时间（天）', NEW.`颅脑损伤患者入院前昏迷时间（天）`, '颅脑损伤患者入院前昏迷时间（小时）', NEW.`颅脑损伤患者入院前昏迷时间（小时）`,
            '颅脑损伤患者入院前昏迷时间（分钟）', NEW.`颅脑损伤患者入院前昏迷时间（分钟）`, '颅脑损伤患者入院后昏迷时间（天）', NEW.`颅脑损伤患者入院后昏迷时间（天）`, '颅脑损伤患者入院后昏迷时间（小时）', NEW.`颅脑损伤患者入院后昏迷时间（小时）`,
            '颅脑损伤患者入院后昏迷时间（分钟）', NEW.`颅脑损伤患者入院后昏迷时间（分钟）`, '有创呼吸机使用时间', NEW.`有创呼吸机使用时间`, '重症监护室名称1', NEW.`重症监护室名称1`,
            '进入时间1', NEW.`进入时间1`, '退出时间1', NEW.`退出时间1`, '重症监护室名称2', NEW.`重症监护室名称2`, '进入时间2', NEW.`进入时间2`, '退出时间2', NEW.`退出时间2`,
            '重症监护室名称3', NEW.`重症监护室名称3`, '进入时间3', NEW.`进入时间3`, '退出时间3', NEW.`退出时间3`, '重症监护室名称4', NEW.`重症监护室名称4`,
            '进入时间4', NEW.`进入时间4`, '退出时间4', NEW.`退出时间4`, '重症监护室名称5', NEW.`重症监护室名称5`, '进入时间5', NEW.`进入时间5`, '退出时间5', NEW.`退出时间5`,
            '是否有出院31日内再住院计划', NEW.`是否有出院31日内再住院计划`, '出院31天再住院计划目的', NEW.`出院31天再住院计划目的`, '离院方式', NEW.`离院方式`, '医嘱转院社区或乡镇卫生院名称', NEW.`医嘱转院社区或乡镇卫生院名称`,
            '住院总费用', NEW.`住院总费用`, '住院总费用其中自付金额', NEW.`住院总费用其中自付金额`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`, 'org_id', NEW.`org_id`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_medical_record_updated_at` //
CREATE TRIGGER `trg_medical_record_updated_at` BEFORE UPDATE ON `t_drg_mr` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_performance_indicator_ins` //
CREATE TRIGGER `trg_audit_performance_indicator_ins` AFTER INSERT ON `t_drg_perf_ind` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_perf_ind', 'CREATE', 't_drg_perf_ind',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_no', NEW.`indicator_no`, 'indicator_code', NEW.`indicator_code`, 'indicator_name', NEW.`indicator_name`,
            'is_national', NEW.`is_national`, 'indicator_type', NEW.`indicator_type`, 'unit', NEW.`unit`, 'orientation', NEW.`orientation`,
            'formula', NEW.`formula`, 'numerator_desc', NEW.`numerator_desc`, 'denominator_desc', NEW.`denominator_desc`,
            'notes', NEW.`notes`, 'data_source', NEW.`data_source`, 'interpreter', NEW.`interpreter`, 'manual_version', NEW.`manual_version`,
            'sort_order', NEW.`sort_order`, 'is_active', NEW.`is_active`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_performance_indicator_del` //
CREATE TRIGGER `trg_audit_performance_indicator_del` AFTER DELETE ON `t_drg_perf_ind` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_perf_ind', 'DELETE', 't_drg_perf_ind',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_no', OLD.`indicator_no`, 'indicator_code', OLD.`indicator_code`, 'indicator_name', OLD.`indicator_name`,
            'is_national', OLD.`is_national`, 'indicator_type', OLD.`indicator_type`, 'unit', OLD.`unit`, 'orientation', OLD.`orientation`,
            'formula', OLD.`formula`, 'numerator_desc', OLD.`numerator_desc`, 'denominator_desc', OLD.`denominator_desc`,
            'notes', OLD.`notes`, 'data_source', OLD.`data_source`, 'interpreter', OLD.`interpreter`, 'manual_version', OLD.`manual_version`,
            'sort_order', OLD.`sort_order`, 'is_active', OLD.`is_active`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_performance_indicator_upd` //
CREATE TRIGGER `trg_audit_performance_indicator_upd` AFTER UPDATE ON `t_drg_perf_ind` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_perf_ind', 'UPDATE', 't_drg_perf_ind',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_no', OLD.`indicator_no`, 'indicator_code', OLD.`indicator_code`, 'indicator_name', OLD.`indicator_name`,
            'is_national', OLD.`is_national`, 'indicator_type', OLD.`indicator_type`, 'unit', OLD.`unit`, 'orientation', OLD.`orientation`,
            'formula', OLD.`formula`, 'numerator_desc', OLD.`numerator_desc`, 'denominator_desc', OLD.`denominator_desc`,
            'notes', OLD.`notes`, 'data_source', OLD.`data_source`, 'interpreter', OLD.`interpreter`, 'manual_version', OLD.`manual_version`,
            'sort_order', OLD.`sort_order`, 'is_active', OLD.`is_active`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_no', NEW.`indicator_no`, 'indicator_code', NEW.`indicator_code`, 'indicator_name', NEW.`indicator_name`,
            'is_national', NEW.`is_national`, 'indicator_type', NEW.`indicator_type`, 'unit', NEW.`unit`, 'orientation', NEW.`orientation`,
            'formula', NEW.`formula`, 'numerator_desc', NEW.`numerator_desc`, 'denominator_desc', NEW.`denominator_desc`,
            'notes', NEW.`notes`, 'data_source', NEW.`data_source`, 'interpreter', NEW.`interpreter`, 'manual_version', NEW.`manual_version`,
            'sort_order', NEW.`sort_order`, 'is_active', NEW.`is_active`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_performance_indicator_updated_at` //
CREATE TRIGGER `trg_performance_indicator_updated_at` BEFORE UPDATE ON `t_drg_perf_ind` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_performance_indicator_ext_ins` //
CREATE TRIGGER `trg_audit_performance_indicator_ext_ins` AFTER INSERT ON `t_drg_perf_ind_ext` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_perf_ind_ext', 'CREATE', 't_drg_perf_ind_ext',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_id', NEW.`indicator_id`, 'ext_no', NEW.`ext_no`, 'ext_name', NEW.`ext_name`,
            'ext_formula', NEW.`ext_formula`, 'ext_unit', NEW.`ext_unit`, 'ext_orientation', NEW.`ext_orientation`,
            'ext_notes', NEW.`ext_notes`, 'sort_order', NEW.`sort_order`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_performance_indicator_ext_del` //
CREATE TRIGGER `trg_audit_performance_indicator_ext_del` AFTER DELETE ON `t_drg_perf_ind_ext` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_perf_ind_ext', 'DELETE', 't_drg_perf_ind_ext',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_id', OLD.`indicator_id`, 'ext_no', OLD.`ext_no`, 'ext_name', OLD.`ext_name`,
            'ext_formula', OLD.`ext_formula`, 'ext_unit', OLD.`ext_unit`, 'ext_orientation', OLD.`ext_orientation`,
            'ext_notes', OLD.`ext_notes`, 'sort_order', OLD.`sort_order`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_performance_indicator_ext_upd` //
CREATE TRIGGER `trg_audit_performance_indicator_ext_upd` AFTER UPDATE ON `t_drg_perf_ind_ext` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_perf_ind_ext', 'UPDATE', 't_drg_perf_ind_ext',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'indicator_id', OLD.`indicator_id`, 'ext_no', OLD.`ext_no`, 'ext_name', OLD.`ext_name`,
            'ext_formula', OLD.`ext_formula`, 'ext_unit', OLD.`ext_unit`, 'ext_orientation', OLD.`ext_orientation`,
            'ext_notes', OLD.`ext_notes`, 'sort_order', OLD.`sort_order`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`,
            'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'indicator_id', NEW.`indicator_id`, 'ext_no', NEW.`ext_no`, 'ext_name', NEW.`ext_name`,
            'ext_formula', NEW.`ext_formula`, 'ext_unit', NEW.`ext_unit`, 'ext_orientation', NEW.`ext_orientation`,
            'ext_notes', NEW.`ext_notes`, 'sort_order', NEW.`sort_order`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`,
            'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_performance_indicator_ext_updated_at` //
CREATE TRIGGER `trg_performance_indicator_ext_updated_at` BEFORE UPDATE ON `t_drg_perf_ind_ext` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_single_disease_catalog_ins` //
CREATE TRIGGER `trg_audit_single_disease_catalog_ins` AFTER INSERT ON `t_drg_single_disease` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_single_disease', 'CREATE', 't_drg_single_disease',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'disease_code', NEW.`disease_code`, 'disease_name', NEW.`disease_name`, 'system_name', NEW.`system_name`,
            'keywords', NEW.`keywords`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_single_disease_catalog_del` //
CREATE TRIGGER `trg_audit_single_disease_catalog_del` AFTER DELETE ON `t_drg_single_disease` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_single_disease', 'DELETE', 't_drg_single_disease',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'disease_code', OLD.`disease_code`, 'disease_name', OLD.`disease_name`, 'system_name', OLD.`system_name`,
            'keywords', OLD.`keywords`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_single_disease_catalog_upd` //
CREATE TRIGGER `trg_audit_single_disease_catalog_upd` AFTER UPDATE ON `t_drg_single_disease` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_single_disease', 'UPDATE', 't_drg_single_disease',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'disease_code', OLD.`disease_code`, 'disease_name', OLD.`disease_name`, 'system_name', OLD.`system_name`,
            'keywords', OLD.`keywords`, 'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'disease_code', NEW.`disease_code`, 'disease_name', NEW.`disease_name`, 'system_name', NEW.`system_name`,
            'keywords', NEW.`keywords`, 'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_single_disease_catalog_updated_at` //
CREATE TRIGGER `trg_single_disease_catalog_updated_at` BEFORE UPDATE ON `t_drg_single_disease` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DROP TRIGGER IF EXISTS `trg_audit_surgery_level_catalog_ins` //
CREATE TRIGGER `trg_audit_surgery_level_catalog_ins` AFTER INSERT ON `t_drg_surgery_catalog` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_surgery_catalog', 'CREATE', 't_drg_surgery_catalog',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'catalog_type', NEW.`catalog_type`, 'procedure_code', NEW.`procedure_code`, 'procedure_name', NEW.`procedure_name`,
            'category', NEW.`category`, 'level', NEW.`level`, 'is_minimally_invasive', NEW.`is_minimally_invasive`,
            'source_version', NEW.`source_version`, 'manual_version', NEW.`manual_version`, 'is_active', NEW.`is_active`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_surgery_level_catalog_del` //
CREATE TRIGGER `trg_audit_surgery_level_catalog_del` AFTER DELETE ON `t_drg_surgery_catalog` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_surgery_catalog', 'DELETE', 't_drg_surgery_catalog',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'catalog_type', OLD.`catalog_type`, 'procedure_code', OLD.`procedure_code`, 'procedure_name', OLD.`procedure_name`,
            'category', OLD.`category`, 'level', OLD.`level`, 'is_minimally_invasive', OLD.`is_minimally_invasive`,
            'source_version', OLD.`source_version`, 'manual_version', OLD.`manual_version`, 'is_active', OLD.`is_active`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_surgery_level_catalog_upd` //
CREATE TRIGGER `trg_audit_surgery_level_catalog_upd` AFTER UPDATE ON `t_drg_surgery_catalog` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('t_drg_surgery_catalog', 'UPDATE', 't_drg_surgery_catalog',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'catalog_type', OLD.`catalog_type`, 'procedure_code', OLD.`procedure_code`, 'procedure_name', OLD.`procedure_name`,
            'category', OLD.`category`, 'level', OLD.`level`, 'is_minimally_invasive', OLD.`is_minimally_invasive`,
            'source_version', OLD.`source_version`, 'manual_version', OLD.`manual_version`, 'is_active', OLD.`is_active`,
            'created_at', OLD.`created_at`, 'updated_at', OLD.`updated_at`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'catalog_type', NEW.`catalog_type`, 'procedure_code', NEW.`procedure_code`, 'procedure_name', NEW.`procedure_name`,
            'category', NEW.`category`, 'level', NEW.`level`, 'is_minimally_invasive', NEW.`is_minimally_invasive`,
            'source_version', NEW.`source_version`, 'manual_version', NEW.`manual_version`, 'is_active', NEW.`is_active`,
            'created_at', NEW.`created_at`, 'updated_at', NEW.`updated_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_surgery_level_catalog_updated_at` //
CREATE TRIGGER `trg_surgery_level_catalog_updated_at` BEFORE UPDATE ON `t_drg_surgery_catalog` FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //
DELIMITER ;
