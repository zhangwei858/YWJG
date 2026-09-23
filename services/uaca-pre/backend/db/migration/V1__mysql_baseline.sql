-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：
--   D:/代码库/YWJG/services/uaca-pre/backend/db/migration_pg/V1__baseline.sql
--   D:/代码库/YWJG/services/uaca-pre/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql
--   D:/代码库/YWJG/services/uaca-pre/backend/db/migration_pg/V3__add_data_admin_role.sql
-- 生成命令：D:/代码库/YWJG/tools/mysql-migration/ddl_convert.py D:/代码库/YWJG/services/uaca-pre/backend/db/migration_pg/V1__baseline.sql D:/代码库/YWJG/services/uaca-pre/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql D:/代码库/YWJG/services/uaca-pre/backend/db/migration_pg/V3__add_data_admin_role.sql --out D:/代码库/YWJG/services/uaca-pre/backend/db/migration --strict
-- 时区约定：DATETIME(3) 存 +08:00 本地时间，会话固定 time_zone='+08:00'
-- 外键一律在文件末尾以幂等 ALTER 追加；索引同理，可重复执行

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

INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_consultation_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_credential_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_incident_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_mdt_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_surgery_report_no', 0, 1);

-- ==================== public.audit_log ====================
CREATE TABLE IF NOT EXISTS `audit_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT NOT NULL COMMENT 'userID',
  `user_name` VARCHAR(64) NOT NULL COMMENT 'user名称',
  `user_role` VARCHAR(32) NULL COMMENT 'user_role',
  `module` VARCHAR(32) NOT NULL COMMENT 'module',
  `action` VARCHAR(16) NOT NULL COMMENT 'action',
  `target_type` VARCHAR(32) NULL COMMENT 'target_type',
  `target_id` VARCHAR(64) NULL COMMENT 'targetID',
  `target_name` VARCHAR(128) NULL COMMENT 'target名称',
  `before_data` JSON NULL COMMENT 'before_data',
  `after_data` JSON NULL COMMENT 'after_data',
  `request_url` VARCHAR(256) NULL COMMENT 'URL地址',
  `request_method` VARCHAR(8) NULL COMMENT 'request_method',
  `request_ip` VARCHAR(45) NULL COMMENT 'request_ip',
  `user_agent` VARCHAR(256) NULL COMMENT 'user_agent',
  `result` SMALLINT NOT NULL COMMENT 'result',
  `error_msg` TEXT NULL COMMENT 'error_msg',
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC PARTITION BY RANGE COLUMNS (`created_at`) (
    PARTITION `audit_log_p202608` VALUES LESS THAN ('2026-09-01'),
    PARTITION `audit_log_p202609` VALUES LESS THAN ('2026-10-01'),
    PARTITION `audit_log_pmax` VALUES LESS THAN (MAXVALUE)
);

-- ==================== public.dict_item ====================
CREATE TABLE IF NOT EXISTS `dict_item` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `dict_code` VARCHAR(64) NOT NULL COMMENT 'dict编码',
  `dict_value` VARCHAR(64) NOT NULL COMMENT 'dict_value',
  `dict_label` VARCHAR(128) NOT NULL COMMENT 'dict_label',
  `parent_code` VARCHAR(64) NULL COMMENT 'parent编码',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `remark` VARCHAR(256) NULL COMMENT '备注',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `dict_item_dict_code_dict_value_key` (`dict_code`, `dict_value`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== public.sys_config ====================
CREATE TABLE IF NOT EXISTS `sys_config` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `config_key` VARCHAR(64) NOT NULL COMMENT 'config_key',
  `config_value` TEXT NOT NULL COMMENT 'config_value',
  `category` VARCHAR(32) NOT NULL COMMENT '分类',
  `description` VARCHAR(256) NULL COMMENT '描述',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `sys_config_config_key_key` (`config_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== public.sys_permission ====================
CREATE TABLE IF NOT EXISTS `sys_permission` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `perm_code` VARCHAR(128) NOT NULL COMMENT 'perm编码',
  `perm_name` VARCHAR(128) NOT NULL COMMENT 'perm名称',
  `module` VARCHAR(32) NOT NULL COMMENT 'module',
  `parent_id` BIGINT NULL COMMENT 'parentID',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `is_system` SMALLINT NOT NULL DEFAULT 0 COMMENT '是否系统内置',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `sys_permission_perm_code_key` (`perm_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== public.sys_role ====================
CREATE TABLE IF NOT EXISTS `sys_role` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `role_code` VARCHAR(32) NOT NULL COMMENT 'role编码',
  `role_name` VARCHAR(64) NOT NULL COMMENT 'role名称',
  `description` VARCHAR(256) NULL COMMENT '描述',
  `is_system` SMALLINT NOT NULL DEFAULT 0 COMMENT '是否系统内置',
  `level` INT NOT NULL DEFAULT 0 COMMENT '级别',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `sys_role_role_code_key` (`role_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== public.sys_role_permission ====================
CREATE TABLE IF NOT EXISTS `sys_role_permission` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `role_id` BIGINT NOT NULL COMMENT 'roleID',
  `perm_id` BIGINT NOT NULL COMMENT 'permID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `sys_role_permission_role_id_perm_id_key` (`role_id`, `perm_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== public.sys_user -- 系统登录用户表 ====================
CREATE TABLE IF NOT EXISTS `sys_user` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `username` VARCHAR(64) NOT NULL COMMENT 'username',
  `password_hash` VARCHAR(256) NOT NULL COMMENT 'password_hash',
  `real_name` VARCHAR(64) NOT NULL COMMENT 'real名称',
  `phone_encrypted` VARCHAR(256) NULL COMMENT '手机号(AES加密)',
  `email` VARCHAR(128) NULL COMMENT 'email',
  `id_card_encrypted` VARCHAR(256) NULL COMMENT '身份证号(AES加密)',
  `role_id` BIGINT NOT NULL COMMENT 'roleID',
  `physician_id` BIGINT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `last_login_at` DATETIME(3) NULL COMMENT '时间',
  `login_fail_count` INT NOT NULL DEFAULT 0 COMMENT 'login_fail数量',
  `locked_until` DATETIME(3) NULL COMMENT '锁定截止时间',
  `password_expired_at` DATETIME(3) NULL COMMENT '时间',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '系统登录用户表';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='audit_log' AND index_name='idx_audit_module_time') > 0, 'SELECT 1', 'CREATE INDEX `idx_audit_module_time` ON `public`.`audit_log` (`module`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='audit_log' AND index_name='idx_audit_target') > 0, 'SELECT 1', 'CREATE INDEX `idx_audit_target` ON `public`.`audit_log` (`target_type`, `target_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='audit_log' AND index_name='idx_audit_user_time') > 0, 'SELECT 1', 'CREATE INDEX `idx_audit_user_time` ON `public`.`audit_log` (`user_id`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='dict_item' AND index_name='idx_dict_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_dict_code` ON `public`.`dict_item` (`dict_code`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_permission' AND index_name='idx_sys_perm_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_perm_code` ON `public`.`sys_permission` (`perm_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_permission' AND index_name='idx_sys_perm_module') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_perm_module` ON `public`.`sys_permission` (`module`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_role' AND index_name='idx_sys_role_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_role_code` ON `public`.`sys_role` (`role_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_role_permission' AND index_name='idx_role_perm_role') > 0, 'SELECT 1', 'CREATE INDEX `idx_role_perm_role` ON `public`.`sys_role_permission` (`role_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_user' AND index_name='idx_sys_user_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_user_dept` ON `public`.`sys_user` (`dept_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_user' AND index_name='idx_sys_user_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_user_org` ON `public`.`sys_user` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_user' AND index_name='idx_sys_user_role') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_user_role` ON `public`.`sys_user` (`role_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_user' AND index_name='idx_sys_user_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_user_status` ON `public`.`sys_user` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_user' AND index_name='idx_sys_user_username') > 0, 'SELECT 1', 'CREATE INDEX `idx_sys_user_username` ON `public`.`sys_user` (`username`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='sys_user' AND index_name='uk_sys_user_username_active') > 0, 'SELECT 1', 'CREATE UNIQUE INDEX `uk_sys_user_username_active` ON `public`.`sys_user` (`username`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

INSERT INTO public.sys_permission (perm_code, perm_name, module, is_system)
SELECT v.perm_code, v.perm_name, 'data-front', 1
FROM (SELECT 'df:connection:write' AS `perm_code`, '连接管理' AS `perm_name` UNION ALL SELECT 'df:view:write', '视图对接配置' UNION ALL SELECT 'df:task:write', '跑批任务配置' UNION ALL SELECT 'df:batch:operate', '批次操作（重跑/回补）' UNION ALL SELECT 'df:import:write', '绩效文件导入' UNION ALL SELECT 'df:monitor:read', '运行监控与数据预览') AS `v`
WHERE NOT EXISTS (SELECT 1 FROM public.sys_permission p WHERE p.perm_code = v.perm_code);

INSERT INTO public.sys_role (role_code, role_name, description, level, is_system)
SELECT v.role_code, v.role_name, v.description, v.level, v.is_system
FROM (SELECT 'data_admin' AS `role_code`, '数据管理员' AS `role_name`, 'data-front 数据接入配置与监控' AS `description`, 80 AS `level`, 1 AS `is_system`) AS `v`
WHERE NOT EXISTS (SELECT 1 FROM public.sys_role r WHERE r.role_code = v.role_code);

INSERT INTO public.sys_role_permission (role_id, perm_id)
SELECT r.id, p.id
FROM public.sys_role r, public.sys_permission p
WHERE r.role_code = 'data_admin' AND p.perm_code LIKE 'df:%'
  AND NOT EXISTS (
    SELECT 1 FROM public.sys_role_permission rp
    WHERE rp.role_id = r.id AND rp.perm_id = p.id
  );
