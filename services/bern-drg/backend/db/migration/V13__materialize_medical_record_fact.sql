-- 病案读模型物化（性能，quota records/export 回归修复）：drg.medical_record_fact 是
-- v_drg_mr_wide（→ mv_drg_mr_wide 814 列物化表）上的实时投影视图（逐行 STR_TO_DATE/
-- regexp_like 清洗 + 科室字典 JOIN）。quota 病案明细/导出为游标分批拉取（每批 1000 行、
-- 全周期 63 批），每批都要全量重算该视图——单批固定 ~0.31s（深页/空页同耗，实测坐实
-- 与 OFFSET 无关），全周期导出 28.3s，贴近前端 axios 30s 超时（2026-10-31 实测）。
--
-- MySQL 没有原生物化视图：照 V6 mv_drg_mr_wide 同款做法落成真实表
-- drg.mv_medical_record_fact（23 列），并用 sp_refresh_mv_medical_record_fact()
-- 全量重算（事务内 DELETE+INSERT，InnoDB MVCC 保证读方看到的仍是完整旧快照）。
--
-- 原视图体保留为 drg.medical_record_fact_src（刷新源，SELECT 体逐字取自 2026-10-31
-- 库内 SHOW CREATE VIEW 活定义，含日期双格式兼容与 regexp_like 守卫），
-- drg.medical_record_fact 改为读物化表，列名/列序/列类型不变，
-- 下游 bern-drg（同库读）与 quota（跨库读）零语义变化、透明提速。
--
-- 刷新时机：任何写入 drg.t_drg_mr 家族的批处理（src/consume/runners.py drg_case_batch）
-- 结束后，随 sp_refresh_mv_drg_mr_wide() 一并调用本过程（见 runners.py 批末挂钩）。
--
-- 部署顺序：本迁移归属 bern-drg（drg 域 owner）；quota 读路径已切换到 mv 表，
-- 需在本迁移应用之后重启/部署 quota（跨库读登记见约定文档 3.1 与 schema_check）。

USE `drg`;

-- 1) 保留实时口径为刷新源（视图体 = 库内活定义逐字复制，禁止改动表达式）
DROP VIEW IF EXISTS `drg`.`medical_record_fact_src`;
CREATE VIEW `drg`.`medical_record_fact_src` AS select `v`.`id` AS `id`,`v`.`出院科别` AS `dept_code`,coalesce(`d`.`dept_name`,concat('科室',`v`.`出院科别`)) AS `dept_name`,str_to_date(replace(substring_index(`v`.`出院时间`,' ',1),'/','-'),'%Y-%m-%d') AS `discharge_date`,date_format(str_to_date(replace(substring_index(`v`.`出院时间`,' ',1),'/','-'),'%Y-%m-%d'),'%Y-%m') AS `month_key`,(case when regexp_like(`v`.`实际住院（天）`,'^[0-9]+(\\.[0-9]+)?$') then cast(`v`.`实际住院（天）` as decimal(20,6)) else cast(NULL as decimal(20,6)) end) AS `los_days`,(case when regexp_like(`v`.`住院总费用`,'^[0-9]+(\\.[0-9]+)?$') then cast(`v`.`住院总费用` as decimal(20,6)) else cast(NULL as decimal(20,6)) end) AS `total_cost`,(case when regexp_like(`v`.`住院总费用其中自付金额`,'^[0-9]+(\\.[0-9]+)?$') then cast(`v`.`住院总费用其中自付金额` as decimal(20,6)) else cast(NULL as decimal(20,6)) end) AS `self_pay`,`v`.`离院方式` AS `discharge_way`,(`v`.`离院方式` = '5') AS `is_death`,(`v`.`离院方式` = '4') AS `is_noncompliant`,nullif(`v`.`出院主要诊断编码`,'') AS `dx_code`,nullif(`v`.`出院主要诊断名称`,'') AS `dx_name`,nullif(`v`.`主要手术操作名称`,'') AS `surgery_name`,nullif(`v`.`主要手术操作编码`,'') AS `surgery_code`,nullif(`v`.`主要手术操作级别`,'-') AS `surgery_level`,(coalesce(`v`.`主要手术操作级别`,'-') <> '-') AS `has_surgery`,nullif(`v`.`医疗付费方式`,'') AS `pay_way`,nullif(`v`.`入院途径`,'') AS `admission_way`,nullif(`v`.`年龄（岁）`,'') AS `age`,nullif(`v`.`性别`,'') AS `gender`,nullif(`v`.`病案质量`,'') AS `record_quality`,nullif(`v`.`是否为日间手术`,'') AS `day_surgery` from (`v_drg_mr_wide` `v` left join `t_drg_dept_dict` `d` on(((`d`.`dept_code` = `v`.`出院科别`) and (`d`.`is_deleted` = 0)))) where regexp_like(`v`.`出院时间`,'^[0-9]{4}[/-][0-9]{1,2}[/-][0-9]{1,2}');

-- 2) 物化表（CTAS 即首次物化，列类型 = 视图元数据）+ 常用过滤/排序列索引
CREATE TABLE IF NOT EXISTS `drg`.`mv_medical_record_fact` AS
SELECT * FROM `drg`.`medical_record_fact_src`;

ALTER TABLE `drg`.`mv_medical_record_fact`
  ADD PRIMARY KEY (`id`),
  ADD KEY `idx_mrf_month` (`month_key`),
  ADD KEY `idx_mrf_dept` (`dept_code`(64)),
  ADD KEY `idx_mrf_discharge` (`discharge_date`);

-- 3) 对外视图改读物化表（列集合与 medical_record_fact_src 完全一致）
CREATE OR REPLACE VIEW `drg`.`medical_record_fact` AS
SELECT * FROM `drg`.`mv_medical_record_fact`;

-- ==================== 刷新过程：全量重算 + 事务内原子替换 ====================
DROP PROCEDURE IF EXISTS `drg`.`sp_refresh_mv_medical_record_fact`;
DELIMITER //
CREATE PROCEDURE `drg`.`sp_refresh_mv_medical_record_fact`()
BEGIN
    START TRANSACTION;
    DELETE FROM `drg`.`mv_medical_record_fact`;
    INSERT INTO `drg`.`mv_medical_record_fact`
    SELECT * FROM `drg`.`medical_record_fact_src`;
    COMMIT;
    ANALYZE TABLE `drg`.`mv_medical_record_fact`;
END //
DELIMITER ;
