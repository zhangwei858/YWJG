-- V6：t_drg_mr 出院主要诊断编码 前缀索引（审核 P1-2 ③）
-- 背景：get_disease_group_detail 按出院主要诊断编码等值查询（v_drg_mr_wide 底表即 t_drg_mr），
-- 该列为 TEXT 无索引 → 全表扫描。ICD-10 编码长度 ≤ 8~20，取前缀 20 即可支撑等值/前缀匹配。

USE `drg`;
SET time_zone = '+08:00';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_mr' AND index_name='idx_t_drg_mr_dx_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_mr_dx_code` ON `drg`.`t_drg_mr` (`出院主要诊断编码`(20))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
