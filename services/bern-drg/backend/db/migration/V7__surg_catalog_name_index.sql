-- 微创手术判定走「按编码、按名称」两条独立 EXISTS，各自命中索引。
-- 原先写成单条 EXISTS (procedure_name = X OR procedure_code = Y)：
-- procedure_name 上没有索引，MySQL 只能对每条病案全表扫目录，
-- 5.8 万病案下 quota/bern-drg 的微创相关查询约 14s；拆成两条后走
-- idx_surg_catalog_name / idx_surg_catalog_code，实测 1.15s，结果逐科室一致。
--
-- 注：检查条件显式写 table_schema='drg'，迁移会话默认库是 public，
-- 用 DATABASE() 判存在会恒为 0，重复执行时报 Duplicate key name。

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics
                    WHERE table_schema='drg' AND table_name='t_drg_surgery_catalog'
                      AND index_name='idx_surg_catalog_name') > 0,
                   'SELECT 1',
                   'CREATE INDEX `idx_surg_catalog_name` ON `drg`.`t_drg_surgery_catalog` (`procedure_name`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
