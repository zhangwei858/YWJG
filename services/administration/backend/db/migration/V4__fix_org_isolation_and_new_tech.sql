-- administration 修复批次（2026-10-22，B4 批）
-- 目的：
--   1. t_admin_new_tech 补 org_id 列（ADMIN-007：代码引用了建表未包含的 org_id，机构过滤必 500）
--   2. t_admin_physician 回填错误 org_id（ADMIN-002：创建时误把 operator user_id 写入 org_id）
--   3. t_admin_schedule 回填 NULL org_id（ADMIN-017：写路径长期不带 org_id）
--   4. ywjg_sequence 增申请单号/会议号序列（ADMIN-015：COUNT+1 并发撞号）

-- ==== 1. t_admin_new_tech.org_id（存在性守卫，防重复执行报错） ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'admin' AND table_name = 't_admin_new_tech' AND column_name = 'org_id') > 0,
    'SELECT 1',
    'ALTER TABLE `admin`.`t_admin_new_tech` ADD COLUMN `org_id` BIGINT NULL COMMENT ''所属机构ID''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'admin' AND table_name = 't_admin_new_tech' AND index_name = 'idx_tech_org') > 0,
    'SELECT 1',
    'CREATE INDEX `idx_tech_org` ON `admin`.`t_admin_new_tech` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- 回填：新技术申请按创建人所属机构归属
UPDATE `admin`.`t_admin_new_tech` t
  LEFT JOIN `public`.`sys_user` u ON u.id = t.created_by AND u.is_deleted = 0
   SET t.org_id = u.org_id
 WHERE t.org_id IS NULL
   AND u.id IS NOT NULL;

-- ==== 2. t_admin_physician.org_id 回填（历史缺陷：org_id 存了创建人 user_id） ====
-- 判定错误：org_id 不在 public.institution 中（机构表正主），或恰好等于创建人 user_id。
UPDATE `admin`.`t_admin_physician` p
  LEFT JOIN `public`.`sys_user` u ON u.id = p.created_by AND u.is_deleted = 0
   SET p.org_id = u.org_id
 WHERE (
        NOT EXISTS (SELECT 1 FROM `public`.`institution` ins WHERE ins.id = p.org_id)
        OR (p.org_id = p.created_by AND EXISTS (
              SELECT 1 FROM `public`.`institution` ins2 WHERE ins2.id = u.org_id))
       )
   AND u.id IS NOT NULL
   AND u.org_id IS NOT NULL
   AND p.is_deleted = 0;

-- ==== 3. t_admin_schedule.org_id 回填（历史缺陷：写路径不带 org_id） ====
UPDATE `admin`.`t_admin_schedule` s
  LEFT JOIN `public`.`sys_user` u ON u.id = s.created_by AND u.is_deleted = 0
   SET s.org_id = u.org_id
 WHERE s.org_id IS NULL
   AND u.id IS NOT NULL
   AND u.org_id IS NOT NULL;

-- ==== 4. 序列种子（ADMIN-015：申请号/会议号改 fn_nextval 原子递增） ====
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`)
VALUES ('admin.seq_new_tech_no', 0, 1);
