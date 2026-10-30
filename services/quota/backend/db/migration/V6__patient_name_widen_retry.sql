-- V6: 患者姓名列扩容重做（修复 V4 未生效问题）
--
-- 背景：V4__widen_patient_name_for_encrypt.sql 的存在性守卫使用了
--      `table_schema = DATABASE()`，而自研 Migration Runner 的迁移会话
--      不带默认库（packages/shared-python/ywjg_common/migration.py 调
--      connect_kwargs() 不传 db），DATABASE() 恒为 NULL → 守卫不命中，
--      ALTER 未执行但版本已登记（校验和锁定不可改），故本版重做扩列。
--
-- 契约提醒（所有增量迁移适用）：迁移会话无默认库，information_schema
-- 守卫与 DDL 一律硬编码库名（'quota' / `quota`.`表`），禁止依赖 DATABASE()。
--
-- 幂等：仅当列宽 < 255 时才 MODIFY，可重放。

SET @ywjg_ddl = IF(
    (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.COLUMNS
     WHERE table_schema = 'quota'
       AND table_name = 't_quota_rec_qc'
       AND column_name = 'patient_name') < 255,
    'ALTER TABLE `quota`.`t_quota_rec_qc` MODIFY COLUMN `patient_name` VARCHAR(255) NULL COMMENT ''patient名称（AES-256-GCM 密文，base64 编码）''',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.COLUMNS
     WHERE table_schema = 'quota'
       AND table_name = 't_quota_home_qc'
       AND column_name = 'patient_name') < 255,
    'ALTER TABLE `quota`.`t_quota_home_qc` MODIFY COLUMN `patient_name` VARCHAR(255) NULL COMMENT ''patient名称（AES-256-GCM 密文，base64 编码）''',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
