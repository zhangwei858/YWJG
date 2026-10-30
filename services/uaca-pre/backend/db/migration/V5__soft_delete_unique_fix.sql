-- V5（uaca-pre 软删+唯一索引冲突修复，2026-10-28 代码审核批次）：
--   UACA-P1C [P1] 规范 §3.4 点名的"软删行占位唯一索引"经典坑：
--     - sys_user 唯一索引 uk_sys_user_username_active 仅含 username，软删行仍占位，
--       删除后重建同名账号 INSERT 必撞 1062 → 500；
--     - dict_item 表内 UNIQUE KEY (dict_code, dict_value) 同病，删除后重建同值必 500。
--   修复策略：
--     1) 两表各加 deleted_at BIGINT NOT NULL DEFAULT 0（0=未删除）；
--     2) 唯一索引改为含 deleted_at 的组合唯一（username, deleted_at /
--        dict_code, dict_value, deleted_at）——活动行 deleted_at=0 保持唯一约束语义，
--        软删行 deleted_at=id（行 id 全表自增互异，比时间戳更稳：同事务多行也不会撞）；
--     3) 存量软删行回填 deleted_at=id，保证唯一索引可直接创建（幂等）；
--     4) 顺带删除被新唯一索引左前缀完全覆盖的冗余索引 idx_sys_user_username。
--   服务层配套：user_service.delete_user / dict_service.delete_dict_item 软删时
--   SET deleted_at = id；INSERT/UPDATE 捕获 IntegrityError 转 ConflictError/409。
-- 全部语句幂等（information_schema 存在性守卫 + 回填按条件匹配，重跑无副作用）。
USE `public`;

-- ============================================================
-- 1. sys_user：加 deleted_at 列
-- ============================================================
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'sys_user' AND column_name = 'deleted_at') = 0,
    'ALTER TABLE `public`.`sys_user` ADD COLUMN `deleted_at` BIGINT NOT NULL DEFAULT 0 COMMENT ''软删世代：0=未删除；软删时置为行 id，让出唯一索引组合位（UACA-P1C）''',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ============================================================
-- 2. 存量软删行回填 deleted_at = id（行 id 互异，保证组合唯一可直接创建）
-- ============================================================
UPDATE `public`.`sys_user`
SET `deleted_at` = `id`
WHERE `is_deleted` = 1 AND `deleted_at` = 0;

-- ============================================================
-- 3. sys_user 唯一索引：username → (username, deleted_at)
-- ============================================================
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = DATABASE() AND table_name = 'sys_user' AND index_name = 'uk_sys_user_username_active') > 0,
    'DROP INDEX `uk_sys_user_username_active` ON `public`.`sys_user`',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = DATABASE() AND table_name = 'sys_user' AND index_name = 'uk_sys_user_username') > 0,
    'SELECT 1',
    'CREATE UNIQUE INDEX `uk_sys_user_username` ON `public`.`sys_user` (`username`, `deleted_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- 冗余清理：idx_sys_user_username 与新唯一索引左前缀完全重复
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = DATABASE() AND table_name = 'sys_user' AND index_name = 'idx_sys_user_username') > 0,
    'DROP INDEX `idx_sys_user_username` ON `public`.`sys_user`',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ============================================================
-- 4. dict_item：加 deleted_at 列 + 回填
-- ============================================================
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = DATABASE() AND table_name = 'dict_item' AND column_name = 'deleted_at') = 0,
    'ALTER TABLE `public`.`dict_item` ADD COLUMN `deleted_at` BIGINT NOT NULL DEFAULT 0 COMMENT ''软删世代：0=未删除；软删时置为行 id，让出唯一索引组合位（UACA-P1C）''',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

UPDATE `public`.`dict_item`
SET `deleted_at` = `id`
WHERE `is_deleted` = 1 AND `deleted_at` = 0;

-- ============================================================
-- 5. dict_item 唯一键：(dict_code, dict_value) → (dict_code, dict_value, deleted_at)
--    （V1 表定义内联 UNIQUE KEY `dict_item_dict_code_dict_value_key`）
-- ============================================================
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = DATABASE() AND table_name = 'dict_item' AND index_name = 'dict_item_dict_code_dict_value_key') > 0,
    'DROP INDEX `dict_item_dict_code_dict_value_key` ON `public`.`dict_item`',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = DATABASE() AND table_name = 'dict_item' AND index_name = 'uk_dict_item_code_value') > 0,
    'SELECT 1',
    'CREATE UNIQUE INDEX `uk_dict_item_code_value` ON `public`.`dict_item` (`dict_code`, `dict_value`, `deleted_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
