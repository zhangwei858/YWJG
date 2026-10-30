-- V7: 患者姓名列扩容（P0-D：患者姓名改 AES-256-GCM 加密存储，配套迁移）。
-- 来源注：原 V4 因 DATABASE() 守卫在无默认库的迁移会话中未生效，2026-10-30 合并整合时
-- 重编号为本版并修复守卫（硬编码 'quota'）；原 V6 重试版随版本重排并入本版，不再单列。
-- 背景：t_quota_rec_qc / t_quota_home_qc.patient_name 原为 VARCHAR(64) 明文，
--      改用共享层 ywjg_common.security.get_aes() 加密后，存储值为
--      base64(nonce 12B + ciphertext + tag 16B)。
--      长度核算：15 汉字 UTF-8 = 45B，密文 45+12+16 = 73B，
--      base64 编码 = ceil(73/3)*4 = 100 字符 < 255，VARCHAR(255) 安全。
-- 存量明文数据由一次性脚本 tools/encrypt_existing_patient_names.py 迁移（不自动执行）。
-- 幂等：仅当列宽 < 255 时才 MODIFY。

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
