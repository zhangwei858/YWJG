-- 单病种报表按规则前缀匹配（`出院主要诊断编码` LIKE 'J44.0%' / `主要手术操作编码` LIKE '26.2%'）。
-- 物化表 mv_drg_mr_wide 原先只有科室/出院时间索引，55 条规则各自全表扫描 5.8 万行，
-- 单次接口 27~41s（前端 axios 30s 超时，页面打不开）。补两个前缀索引后实测 1.2~1.8s。
--
-- 注：检查条件显式写 table_schema='drg'（迁移会话默认库是 public，DATABASE() 会恒为 0）。

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics
                    WHERE table_schema='drg' AND table_name='mv_drg_mr_wide'
                      AND index_name='idx_mv_dx') > 0,
                   'SELECT 1',
                   'CREATE INDEX `idx_mv_dx` ON `drg`.`mv_drg_mr_wide` (`出院主要诊断编码`(16))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics
                    WHERE table_schema='drg' AND table_name='mv_drg_mr_wide'
                      AND index_name='idx_mv_oper') > 0,
                   'SELECT 1',
                   'CREATE INDEX `idx_mv_oper` ON `drg`.`mv_drg_mr_wide` (`主要手术操作编码`(16))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
