-- V3（uaca-pre 审计侧修复）：
--   UACA-001 [P0] 审计触发器写侧脱敏：sys_user 审计快照不再包含 password_hash /
--         phone_encrypted / id_card_encrypted 三列（敏感键直接不生成）
--   UACA-001 历史清洗：存量 audit_log 快照 JSON_REMOVE 上述三个敏感键（幂等）
--   UACA-002 配套：无
--   UACA-010 [P1] sys_role_permission 增删审计触发器（GRANT/REVOKE 可追溯）
--   UACA-018 [P2] sp_audit_log 落 request_ip / user_agent / user_role（会话变量由应用写入）
--   UACA-019 [P2] dict/sys_config 触发器不再强制 user_id=0/system：有会话上下文时记录真实操作人
--   UACA-020 [P2] tgt_sys_user_upd 登录心跳降噪：仅 last_login_at/login_fail_count/
--         locked_until/updated_at 变化的更新不再写全行审计
-- 全部语句幂等（DROP IF EXISTS / 清洗按存在性匹配，重跑无副作用）。
USE `public`;
SET time_zone = '+08:00';

-- ============================================================
-- 1. sp_audit_log：读取 @app_role/@app_ip/@app_user_agent 会话变量
--    （由 services/uaca-pre backend 在 set_user_context 后写入连接）
-- ============================================================
DELIMITER //
DROP PROCEDURE IF EXISTS `public`.`sp_audit_log` //
CREATE PROCEDURE `public`.`sp_audit_log`(
    IN p_module VARCHAR(32), IN p_action VARCHAR(16), IN p_target_type VARCHAR(64),
    IN p_target_id VARCHAR(64), IN p_before JSON, IN p_after JSON, IN p_system TINYINT)
BEGIN
    -- 审计上下文来自连接级用户变量（由 ywjg_common.database.set_user_context 设置）
    -- p_system 语义（V3 起）：1 = 无会话时允许兜底记 system；0 = 尽量记录真实操作人。
    -- 两种取值都优先消费 @app_user_id/@app_user_name 上下文，仅无上下文时回退 system。
    DECLARE v_uid BIGINT;
    DECLARE v_uname VARCHAR(64);
    DECLARE v_row JSON;
    DECLARE v_tname VARCHAR(128);
    SET v_uid = CAST(IFNULL(NULLIF(@app_user_id, ''), '0') AS UNSIGNED);
    SET v_uname = IFNULL(NULLIF(@app_user_name, ''), IF(v_uid = 0, 'system', NULL));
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
         before_data, after_data, request_ip, user_agent, result, created_at, is_deleted)
    VALUES (v_uid, IFNULL(v_uname, 'system'),
            IFNULL(NULLIF(@app_role, ''), NULL),
            IFNULL(NULLIF(@app_module, ''), p_module), p_action, p_target_type, p_target_id,
            v_tname, p_before, p_after,
            IFNULL(NULLIF(@app_ip, ''), NULL),
            IFNULL(NULLIF(@app_user_agent, ''), NULL),
            1, CURRENT_TIMESTAMP(3), 0);
END //

-- ============================================================
-- 2. sys_user 审计触发器：写侧脱敏（敏感列不生成）+ 心跳降噪
-- ============================================================
DROP TRIGGER IF EXISTS `trg_audit_sys_user_ins` //
CREATE TRIGGER `trg_audit_sys_user_ins` AFTER INSERT ON `sys_user` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_user', 'CREATE', 'sys_user',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'username', NEW.`username`, 'real_name', NEW.`real_name`,
            'email', NEW.`email`, 'role_id', NEW.`role_id`, 'physician_id', NEW.`physician_id`,
            'dept_id', NEW.`dept_id`, 'status', NEW.`status`, 'org_id', NEW.`org_id`,
            'created_at', NEW.`created_at`, 'is_deleted', NEW.`is_deleted`),
        0);
END //
DROP TRIGGER IF EXISTS `trg_audit_sys_user_del` //
CREATE TRIGGER `trg_audit_sys_user_del` AFTER DELETE ON `sys_user` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_user', 'DELETE', 'sys_user',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'username', OLD.`username`, 'real_name', OLD.`real_name`,
            'email', OLD.`email`, 'role_id', OLD.`role_id`, 'physician_id', OLD.`physician_id`,
            'dept_id', OLD.`dept_id`, 'status', OLD.`status`, 'org_id', OLD.`org_id`,
            'is_deleted', OLD.`is_deleted`),
        NULL,
        0);
END //
-- UACA-020：last_login_at/login_fail_count/locked_until 的变化（登录心跳/失败计数/锁定
-- /登出复位）不再产生全行审计；仅业务字段变化时记录。
DROP TRIGGER IF EXISTS `trg_audit_sys_user_upd` //
CREATE TRIGGER `trg_audit_sys_user_upd` AFTER UPDATE ON `sys_user` FOR EACH ROW
BEGIN
    DECLARE v_material TINYINT DEFAULT 0;
    IF NOT (NEW.username <=> OLD.username)
        OR NOT (NEW.password_hash <=> OLD.password_hash)
        OR NOT (NEW.real_name <=> OLD.real_name)
        OR NOT (NEW.phone_encrypted <=> OLD.phone_encrypted)
        OR NOT (NEW.email <=> OLD.email)
        OR NOT (NEW.id_card_encrypted <=> OLD.id_card_encrypted)
        OR NOT (NEW.role_id <=> OLD.role_id)
        OR NOT (NEW.physician_id <=> OLD.physician_id)
        OR NOT (NEW.dept_id <=> OLD.dept_id)
        OR NOT (NEW.status <=> OLD.status)
        OR NOT (NEW.password_expired_at <=> OLD.password_expired_at)
        OR NOT (NEW.org_id <=> OLD.org_id)
        OR NOT (NEW.is_deleted <=> OLD.is_deleted)
    THEN
        SET v_material = 1;
    END IF;
    IF v_material = 1 THEN
        CALL `public`.`sp_audit_log`('sys_user', 'UPDATE', 'sys_user',
            CAST(`NEW`.`id` AS CHAR),
            JSON_OBJECT(
                'id', OLD.`id`, 'username', OLD.`username`, 'real_name', OLD.`real_name`,
                'email', OLD.`email`, 'role_id', OLD.`role_id`, 'physician_id', OLD.`physician_id`,
                'dept_id', OLD.`dept_id`, 'status', OLD.`status`, 'org_id', OLD.`org_id`,
                'is_deleted', OLD.`is_deleted`),
            JSON_OBJECT(
                'id', NEW.`id`, 'username', NEW.`username`, 'real_name', NEW.`real_name`,
                'email', NEW.`email`, 'role_id', NEW.`role_id`, 'physician_id', NEW.`physician_id`,
                'dept_id', NEW.`dept_id`, 'status', NEW.`status`, 'org_id', NEW.`org_id`,
                'is_deleted', NEW.`is_deleted`),
            0);
    END IF;
END //

-- ============================================================
-- 3. dict_item / sys_config 触发器：p_system=1 改为"无会话兜底"语义
--    （service 已 set_user_context，操作人不再被强制记为 system）
-- ============================================================
DROP TRIGGER IF EXISTS `trg_audit_dict_item_ins` //
CREATE TRIGGER `trg_audit_dict_item_ins` AFTER INSERT ON `dict_item` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('dict_item', 'CREATE', 'dict_item',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'dict_code', NEW.`dict_code`, 'dict_value', NEW.`dict_value`, 'dict_label', NEW.`dict_label`,
            'parent_code', NEW.`parent_code`, 'sort_order', NEW.`sort_order`, 'is_active', NEW.`is_active`, 'remark', NEW.`remark`,
            'is_deleted', NEW.`is_deleted`),
        1);
END //
DROP TRIGGER IF EXISTS `trg_audit_dict_item_del` //
CREATE TRIGGER `trg_audit_dict_item_del` AFTER DELETE ON `dict_item` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('dict_item', 'DELETE', 'dict_item',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'dict_code', OLD.`dict_code`, 'dict_value', OLD.`dict_value`, 'dict_label', OLD.`dict_label`,
            'parent_code', OLD.`parent_code`, 'sort_order', OLD.`sort_order`, 'is_active', OLD.`is_active`, 'remark', OLD.`remark`,
            'is_deleted', OLD.`is_deleted`),
        NULL,
        1);
END //
DROP TRIGGER IF EXISTS `trg_audit_dict_item_upd` //
CREATE TRIGGER `trg_audit_dict_item_upd` AFTER UPDATE ON `dict_item` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('dict_item', 'UPDATE', 'dict_item',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'dict_code', OLD.`dict_code`, 'dict_value', OLD.`dict_value`, 'dict_label', OLD.`dict_label`,
            'parent_code', OLD.`parent_code`, 'sort_order', OLD.`sort_order`, 'is_active', OLD.`is_active`, 'remark', OLD.`remark`,
            'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'dict_code', NEW.`dict_code`, 'dict_value', NEW.`dict_value`, 'dict_label', NEW.`dict_label`,
            'parent_code', NEW.`parent_code`, 'sort_order', NEW.`sort_order`, 'is_active', NEW.`is_active`, 'remark', NEW.`remark`,
            'is_deleted', NEW.`is_deleted`),
        1);
END //
DROP TRIGGER IF EXISTS `trg_audit_sys_config_ins` //
CREATE TRIGGER `trg_audit_sys_config_ins` AFTER INSERT ON `sys_config` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_config', 'CREATE', 'sys_config',
        CAST(`NEW`.`id` AS CHAR),
        NULL,
        JSON_OBJECT(
            'id', NEW.`id`, 'config_key', NEW.`config_key`, 'config_value', NEW.`config_value`, 'category', NEW.`category`,
            'description', NEW.`description`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`),
        1);
END //
DROP TRIGGER IF EXISTS `trg_audit_sys_config_del` //
CREATE TRIGGER `trg_audit_sys_config_del` AFTER DELETE ON `sys_config` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_config', 'DELETE', 'sys_config',
        CAST(`OLD`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'config_key', OLD.`config_key`, 'config_value', OLD.`config_value`, 'category', OLD.`category`,
            'description', OLD.`description`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`),
        NULL,
        1);
END //
DROP TRIGGER IF EXISTS `trg_audit_sys_config_upd` //
CREATE TRIGGER `trg_audit_sys_config_upd` AFTER UPDATE ON `sys_config` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_config', 'UPDATE', 'sys_config',
        CAST(`NEW`.`id` AS CHAR),
        JSON_OBJECT(
            'id', OLD.`id`, 'config_key', OLD.`config_key`, 'config_value', OLD.`config_value`, 'category', OLD.`category`,
            'description', OLD.`description`, 'updated_by', OLD.`updated_by`, 'is_deleted', OLD.`is_deleted`),
        JSON_OBJECT(
            'id', NEW.`id`, 'config_key', NEW.`config_key`, 'config_value', NEW.`config_value`, 'category', NEW.`category`,
            'description', NEW.`description`, 'updated_by', NEW.`updated_by`, 'is_deleted', NEW.`is_deleted`),
        1);
END //

-- ============================================================
-- 4. sys_role_permission 审计触发器（UACA-010）
-- ============================================================
DROP TRIGGER IF EXISTS `trg_audit_role_perm_ins` //
CREATE TRIGGER `trg_audit_role_perm_ins` AFTER INSERT ON `sys_role_permission` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_role_permission', 'GRANT', 'sys_role_permission',
        CONCAT(CAST(NEW.role_id AS CHAR), ':', CAST(NEW.perm_id AS CHAR)),
        NULL,
        JSON_OBJECT('role_id', NEW.role_id, 'perm_id', NEW.perm_id), 0);
END //
DROP TRIGGER IF EXISTS `trg_audit_role_perm_del` //
CREATE TRIGGER `trg_audit_role_perm_del` AFTER DELETE ON `sys_role_permission` FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`('sys_role_permission', 'REVOKE', 'sys_role_permission',
        CONCAT(CAST(OLD.role_id AS CHAR), ':', CAST(OLD.perm_id AS CHAR)),
        JSON_OBJECT('role_id', OLD.role_id, 'perm_id', OLD.perm_id),
        NULL, 0);
END //
DELIMITER ;

-- ============================================================
-- 5. 历史清洗：存量审计快照中的 password_hash / phone_encrypted /
--    id_card_encrypted 一并抠除（JSON_REMOVE 对不存在路径原样返回 → 幂等）
--    audit_log 为追加审计表，本 UPDATE 属一次性数据治理并留有迁移记录。
-- ============================================================
UPDATE `audit_log`
SET `before_data` = JSON_REMOVE(`before_data`, '$.password_hash', '$.phone_encrypted', '$.id_card_encrypted')
WHERE `before_data` LIKE '%"password_hash"%'
   OR `before_data` LIKE '%"phone_encrypted"%'
   OR `before_data` LIKE '%"id_card_encrypted"%';

UPDATE `audit_log`
SET `after_data` = JSON_REMOVE(`after_data`, '$.password_hash', '$.phone_encrypted', '$.id_card_encrypted')
WHERE `after_data` LIKE '%"password_hash"%'
   OR `after_data` LIKE '%"phone_encrypted"%'
   OR `after_data` LIKE '%"id_card_encrypted"%';
