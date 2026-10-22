-- 审计请求上下文收口——统一 sp_audit_log 消费的会话变量命名（CM-010 回归修复）
-- 本文件是各服务的 tail 迁移（cooperation V4 / uaca V5 / administration V6 /
-- bern-drg V4 / quota V4 / data-front V3），六份逐字相同以保证校验和一致。
--
-- 背景：sp_audit_log 是共享存储过程，按 docs/数据库Schema所有权与变更约定.md
--       随各服务幂等冗余分发（owner=uaca-pre）。此前 cooperation-main V3 与
--       uaca-pre V3 两份内容各自演化的副本被先后应用，后应用的覆盖先应用的，
--       结果库里只剩 uaca 版：它不写 request_url/request_method，且读
--       @app_role/@app_user_agent，而 cooperation 应用层写的是
--       @app_user_role/@app_ua/@app_url/@app_method → 无人消费，四列恒空。
--
-- 本次收口：以 ywjg_common.audit_context.AUDIT_CONTEXT_VARS 为唯一命名口径重建存储过程，
--          六个服务分发逐字相同的同一份体（校验和一致，重复应用无副作用）：
--          @app_user_id / @app_user_name / @app_module / @app_role /
--          @app_ip / @app_user_agent / @app_url / @app_method
--          request_url、request_method 恢复写入；p_system=1 归属系统操作。
-- 不修改任何已应用版本（校验和不可变）；全量 DROP+CREATE 可重放。

USE `public`;
SET time_zone = '+08:00';

DELIMITER //

DROP PROCEDURE IF EXISTS `public`.`sp_audit_log` //
CREATE PROCEDURE `public`.`sp_audit_log`(
    IN p_module VARCHAR(32), IN p_action VARCHAR(16), IN p_target_type VARCHAR(64),
    IN p_target_id VARCHAR(64), IN p_before JSON, IN p_after JSON, IN p_system TINYINT)
BEGIN
    -- 审计上下文来自连接级会话变量（由 ywjg_common.set_user_context 一次写满八项，
    -- 事务退出统一复位；触发器读取时以 IFNULL/NULLIF 兜空串）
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
    VALUES (v_uid, IFNULL(v_uname, 'system'),
            IFNULL(NULLIF(@app_role, ''), NULL),
            IFNULL(NULLIF(@app_module, ''), p_module), p_action, p_target_type, p_target_id,
            v_tname, p_before, p_after,
            IFNULL(NULLIF(@app_url, ''), NULL),
            IFNULL(NULLIF(@app_method, ''), NULL),
            IFNULL(NULLIF(@app_ip, ''), NULL),
            IFNULL(NULLIF(@app_user_agent, ''), NULL),
            1, CURRENT_TIMESTAMP(3), 0);
END //

DELIMITER ;
