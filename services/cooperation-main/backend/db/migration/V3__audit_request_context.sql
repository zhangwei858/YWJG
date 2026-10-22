-- V3: 审计触发器回填请求上下文（CM-010）
-- audit_log.request_url/request_method/request_ip/user_agent/user_role 此前恒空：
-- sp_audit_log 仅依赖 @app_user_id/@app_user_name/@app_module 三个会话变量。
-- 本次重建存储过程：新增读取 @app_ip / @app_ua / @app_url / @app_method / @app_user_role
-- 五个连接级会话变量（由 services/cooperation-main 写路径在事务内经 SET 设置）。
-- 未设置这些变量的调用方（其他服务、系统级写入）行为不变：字段落 NULL。
-- 仅重建存储过程，不修改任何已应用版本；全量 DROP+CREATE 可重放。
-- 注意：前端未传 UA 时列可能为空串，与列默认 NULL 语义一致处理为 NULL。

USE `public`;
SET time_zone = '+08:00';

DELIMITER //

DROP PROCEDURE IF EXISTS `public`.`sp_audit_log` //
CREATE PROCEDURE `public`.`sp_audit_log`(
    IN p_module VARCHAR(32), IN p_action VARCHAR(16), IN p_target_type VARCHAR(64),
    IN p_target_id VARCHAR(64), IN p_before JSON, IN p_after JSON, IN p_system TINYINT)
BEGIN
    -- 审计上下文来自连接级用户变量（由 set_user_context / 写路径设置）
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
         before_data, after_data, request_url, request_method, request_ip, user_agent,
         result, created_at, is_deleted)
    VALUES (v_uid, v_uname, IFNULL(NULLIF(@app_user_role, ''), NULL),
            IFNULL(NULLIF(@app_module, ''), p_module), p_action, p_target_type, p_target_id,
            v_tname, p_before, p_after,
            IFNULL(NULLIF(@app_url, ''), NULL),
            IFNULL(NULLIF(@app_method, ''), NULL),
            IFNULL(NULLIF(@app_ip, ''), NULL),
            IFNULL(NULLIF(@app_ua, ''), NULL),
            1, CURRENT_TIMESTAMP(3), 0);
END //

DELIMITER ;
