-- quota 绩效考核目录去重 + 国考定义对齐（冗余治理批次2，2026-11-04）
-- 背景：
--   1. t_quota_ph_ind/t_quota_ph_score 各 76 行，实为 38 项指标被并发播种两遍
--      （开发环境双实例同时启动，count 检查与插入之间无锁）；界面"指标详情"按 76 行展示。
--   2. 国考定义以 drg.t_drg_perf_ind（56 项官方目录）为唯一权威；本表仅保留
--      考核维度/权重/目标值，名称与单位在读路径按 DRG_INDICATOR_CODE 映射取国考定义。
-- 契约：先 USE `quota`；跨库表显式写 `drg`；存在性守卫可重放。
USE `quota`;

-- ==== 1. 重复指标去重（每个 indicator_code 保留最小 id） ====
DELETE FROM `quota`.`t_quota_ph_score`
WHERE `indicator_id` NOT IN (
    SELECT keep_id FROM (
        SELECT MIN(`id`) AS keep_id FROM `quota`.`t_quota_ph_ind` GROUP BY `indicator_code`
    ) k
);

DELETE FROM `quota`.`t_quota_ph_ind`
WHERE `id` NOT IN (
    SELECT keep_id FROM (
        SELECT MIN(`id`) AS keep_id FROM `quota`.`t_quota_ph_ind` GROUP BY `indicator_code`
    ) k
);

-- ==== 2. 指标编码唯一键（防再次并发重复播种） ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'quota' AND table_name = 't_quota_ph_ind' AND index_name = 'uk_ph_ind_code') > 0,
    'SELECT 1',
    'ALTER TABLE `quota`.`t_quota_ph_ind` ADD UNIQUE KEY `uk_ph_ind_code` (`indicator_code`(32))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3. 国考目录映射列 ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'quota' AND table_name = 't_quota_ph_ind' AND column_name = 'drg_indicator_code') > 0,
    'SELECT 1',
    'ALTER TABLE `quota`.`t_quota_ph_ind` ADD COLUMN `drg_indicator_code` VARCHAR(32) NULL COMMENT ''对应国考目录编码（drg.t_drg_perf_ind.indicator_code，名称/单位定义以该表为准）'' AFTER `indicator_code`');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- 回填：与国考官方目录同名/同义的 19 项（其余为院内扩展项，保持本表自维护）
UPDATE `quota`.`t_quota_ph_ind`
SET `drg_indicator_code` = CASE `indicator_code`
    WHEN 'D-01' THEN 'PF004'
    WHEN 'D-02' THEN 'PF005'
    WHEN 'D-04' THEN 'PF006'
    WHEN 'D-05' THEN 'PF008'
    WHEN 'D-06' THEN 'PF009'
    WHEN 'D-08' THEN 'PF100'
    WHEN 'D-09' THEN 'PF014'
    WHEN 'E-04' THEN 'PF029'
    WHEN 'E-05' THEN 'PF030'
    WHEN 'E-08' THEN 'PF026'
    WHEN 'F-05' THEN 'PF040'
    WHEN 'F-06' THEN 'PF041'
    WHEN 'G-01' THEN 'PF038'
    WHEN 'G-02' THEN 'PF025'
    WHEN 'G-03' THEN 'PF039'
    WHEN 'N-01' THEN 'PF017'
    WHEN 'N-06' THEN 'PF011'
    WHEN 'N-07' THEN 'PF015'
    WHEN 'N-08' THEN 'PF003'
    ELSE `drg_indicator_code`
END
WHERE `indicator_code` IN (
    'D-01','D-02','D-04','D-05','D-06','D-08','D-09',
    'E-04','E-05','E-08','F-05','F-06',
    'G-01','G-02','G-03',
    'N-01','N-06','N-07','N-08'
);

-- ==== 4. 表语义收敛：本表=考核配置（维度/权重/目标），定义以国考目录为准 ====
ALTER TABLE `quota`.`t_quota_ph_ind`
    COMMENT = '绩效考核指标配置表（维度/权重/目标；名称/单位以 drg.t_drg_perf_ind 为准，drg_indicator_code 为映射）';
