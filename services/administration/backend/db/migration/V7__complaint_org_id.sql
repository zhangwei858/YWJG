-- administration 纠纷表机构隔离补列（P1-1 收口，2026-10-29）
-- 目的：
--   t_admin_complaint 补 org_id 列（P1-1：create_complaint 只落 created_by，
--   表亦无 org_id 列 → 投诉数据对所有机构可见；对齐 V6 对 t_admin_mdt 的
--   修复模式，列 + 索引 + 按 created_by 回填）。
-- 契约：
--   迁移会话无默认库，先 USE `admin`；跨域表显式写 `public`.`sys_user`；
--   禁止 DATABASE()；本脚本无多表 DELETE（该场景禁止裸名别名）。
USE `admin`;

-- ==== 1. t_admin_complaint.org_id（information_schema 存在性守卫，可重放） ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'admin' AND table_name = 't_admin_complaint' AND column_name = 'org_id') > 0,
    'SELECT 1',
    'ALTER TABLE `admin`.`t_admin_complaint` ADD COLUMN `org_id` BIGINT NULL COMMENT ''所属机构ID''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'admin' AND table_name = 't_admin_complaint' AND index_name = 'idx_complaint_org') > 0,
    'SELECT 1',
    'CREATE INDEX `idx_complaint_org` ON `admin`.`t_admin_complaint` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2. 回填：投诉按创建人所属机构归属（对齐 V6 回填口径，org_id IS NULL 守卫可重放） ====
UPDATE `admin`.`t_admin_complaint` t
  LEFT JOIN `public`.`sys_user` u ON u.id = t.created_by AND u.is_deleted = 0
   SET t.org_id = u.org_id
 WHERE t.org_id IS NULL
   AND u.id IS NOT NULL
   AND u.org_id IS NOT NULL;
