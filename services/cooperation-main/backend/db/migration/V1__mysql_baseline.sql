-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：
--   D:/代码库/YWJG/services/cooperation-main/backend/db/migration_pg/V1__baseline.sql
--   D:/代码库/YWJG/services/cooperation-main/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql
-- 生成命令：D:/代码库/YWJG/tools/mysql-migration/ddl_convert.py D:/代码库/YWJG/services/cooperation-main/backend/db/migration_pg/V1__baseline.sql D:/代码库/YWJG/services/cooperation-main/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql --out D:/代码库/YWJG/services/cooperation-main/backend/db/migration --strict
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

-- ==================== public.institution -- 医疗机构表 ====================
CREATE TABLE IF NOT EXISTS `institution` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `org_code` VARCHAR(32) NOT NULL COMMENT 'org编码',
  `org_name` VARCHAR(128) NOT NULL COMMENT 'org名称',
  `org_level` VARCHAR(32) NULL COMMENT 'org_level',
  `org_type` VARCHAR(32) NOT NULL DEFAULT 'hospital' COMMENT 'org_type',
  `bed_count` INT NULL DEFAULT 0 COMMENT 'bed数量',
  `contact_phone` VARCHAR(32) NULL COMMENT 'contact_phone',
  `address` VARCHAR(256) NULL COMMENT 'address',
  `logo_url` VARCHAR(256) NULL COMMENT 'URL地址',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `institution_org_code_key` (`org_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医疗机构表';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='institution' AND index_name='idx_institution_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_institution_code` ON `public`.`institution` (`org_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='institution' AND index_name='idx_institution_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_institution_status` ON `public`.`institution` (`status`, `is_deleted`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
