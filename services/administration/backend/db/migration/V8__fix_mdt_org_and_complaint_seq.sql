-- administration 修复批次 2（2026-10-28 代码审核修复，B5 批）
-- 目的：
--   1. t_admin_mdt 补 org_id 列（P1-1A：create_mdt 收了 org_id 参数但 INSERT/表均无该列，
--      写路径落 NULL → 对所有机构可见；对齐 V4 对 t_admin_new_tech 的修复模式 ADMIN-007）
--   2. ywjg_sequence 增投诉编号序列（P1-6：秒级时间戳编号并发撞唯一键，
--      改 fn_nextval 原子递增，对齐 V4 序列种子模式 ADMIN-015）

-- ==== 1. t_admin_mdt.org_id（存在性守卫，防重复执行报错） ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'admin' AND table_name = 't_admin_mdt' AND column_name = 'org_id') > 0,
    'SELECT 1',
    'ALTER TABLE `admin`.`t_admin_mdt` ADD COLUMN `org_id` BIGINT NULL COMMENT ''所属机构ID''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'admin' AND table_name = 't_admin_mdt' AND index_name = 'idx_mdt_org') > 0,
    'SELECT 1',
    'CREATE INDEX `idx_mdt_org` ON `admin`.`t_admin_mdt` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- 回填：MDT 申请按申请人所属机构归属（对齐 V4 回填口径）
UPDATE `admin`.`t_admin_mdt` t
  LEFT JOIN `public`.`sys_user` u ON u.id = t.created_by AND u.is_deleted = 0
   SET t.org_id = u.org_id
 WHERE t.org_id IS NULL
   AND u.id IS NOT NULL
   AND u.org_id IS NOT NULL;

-- ==== 2. 投诉编号序列种子（P1-6：CPL 前缀保持，流水改 fn_nextval 原子取号） ====
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`)
VALUES ('admin.seq_complaint_no', 0, 1);
