-- V4：t_drg_mr 存量去重 + 删除键索引
-- 背景（审核 P0-A）：跑批删除键错位（values[0]=组织机构代码被当病案号匹配），
-- 幂等替换失效导致按（病案号,住院次数）出现重复行。代码修复后需一次性清理存量。
-- 策略：按（病案号,住院次数）分组，保留 id 最大一行，其余删除；仅处理未软删行。
-- 可重放：无重复时 DELETE 影响行数为 0，重复执行无副作用。

USE `drg`;
SET time_zone = '+08:00';

-- 1. 删除键索引（幂等）：病案号/住院次数为 TEXT，需前缀索引；
--    同时服务跑批 DELETE ... WHERE 病案号=$1 AND 住院次数=$2 的检索路径
SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_mr' AND index_name='idx_t_drg_mr_bah_zycs') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_mr_bah_zycs` ON `drg`.`t_drg_mr` (`病案号`(64), `住院次数`(32))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- 2. 自连接去重：同（病案号,住院次数）保留 id 最大一行（m2.id > m1.id 保证不删光、不误删保留行）
--    空病案号/软删行不参与去重（跑批本就跳过空病案号）。
--    性能注（2026-10-31 整合）：JOIN 条件禁止对索引列包 COALESCE（函数包裹使
--    idx_t_drg_mr_bah_zycs 失效，62k 行退化为 O(n²) 全表文本比较、迁移卡死），
--    改为裸列等值 + 显式 NULL 过滤，走前缀索引。
DELETE m1 FROM `t_drg_mr` m1
JOIN `t_drg_mr` m2
  ON m2.`病案号` = m1.`病案号`
 AND m2.`住院次数` = m1.`住院次数`
 AND m2.id > m1.id
 AND COALESCE(m1.`is_deleted`, 0) = 0
 AND COALESCE(m2.`is_deleted`, 0) = 0
 AND m1.`病案号` IS NOT NULL AND m1.`病案号` <> ''
 AND m2.`病案号` IS NOT NULL AND m2.`病案号` <> '';
