-- V7: medical_record_fact 视图日期格式归一（动态数据实测发现）
--
-- 背景：视图 WHERE 与 discharge_date/month_key 解析硬编码 HIS 斜杠格式 '%Y/%m/%d'，
--      标准对接数据（含测试数据导入）为 ISO 'YYYY-MM-DD[ HH:MM:SS]' → 视图恒 0 行，
--      quota/bern-drg 全部病案维度报表空转。
-- 修复：守卫放宽为 '^[0-9]{4}[/-][0-9]{1,2}[/-][0-9]{1,2}'（两种分隔符、允许带时间部分）；
--      解析统一 REPLACE(SUBSTRING_INDEX(...,' ',1),'/','-') 后按 '%Y-%m-%d' 解析。
--      其余列定义与 V1 基线逐字一致（CREATE OR REPLACE 幂等，可重放）。
-- 契约：迁移会话无默认库，文件头必须 USE `drg`（视图内 v_drg_mr_wide/t_drg_dept_dict 为裸名）。

USE `drg`;

CREATE OR REPLACE ALGORITHM=UNDEFINED SQL SECURITY DEFINER VIEW `medical_record_fact` AS select `v`.`id` AS `id`,`v`.`出院科别` AS `dept_code`,coalesce(`d`.`dept_name`,concat('科室',`v`.`出院科别`)) AS `dept_name`,str_to_date(replace(substring_index(`v`.`出院时间`,' ',1),'/','-'),'%Y-%m-%d') AS `discharge_date`,date_format(str_to_date(replace(substring_index(`v`.`出院时间`,' ',1),'/','-'),'%Y-%m-%d'),'%Y-%m') AS `month_key`,(case when regexp_like(`v`.`实际住院（天）`,'^[0-9]+(\\.[0-9]+)?$') then cast(`v`.`实际住院（天）` as decimal(20,6)) else cast(NULL as decimal(20,6)) end) AS `los_days`,(case when regexp_like(`v`.`住院总费用`,'^[0-9]+(\\.[0-9]+)?$') then cast(`v`.`住院总费用` as decimal(20,6)) else cast(NULL as decimal(20,6)) end) AS `total_cost`,(case when regexp_like(`v`.`住院总费用其中自付金额`,'^[0-9]+(\\.[0-9]+)?$') then cast(`v`.`住院总费用其中自付金额` as decimal(20,6)) else cast(NULL as decimal(20,6)) end) AS `self_pay`,`v`.`离院方式` AS `discharge_way`,(`v`.`离院方式` = '5') AS `is_death`,(`v`.`离院方式` = '4') AS `is_noncompliant`,nullif(`v`.`出院主要诊断编码`,'') AS `dx_code`,nullif(`v`.`出院主要诊断名称`,'') AS `dx_name`,nullif(`v`.`主要手术操作名称`,'') AS `surgery_name`,nullif(`v`.`主要手术操作编码`,'') AS `surgery_code`,nullif(`v`.`主要手术操作级别`,'-') AS `surgery_level`,(coalesce(`v`.`主要手术操作级别`,'-') <> '-') AS `has_surgery`,nullif(`v`.`医疗付费方式`,'') AS `pay_way`,nullif(`v`.`入院途径`,'') AS `admission_way`,nullif(`v`.`年龄（岁）`,'') AS `age`,nullif(`v`.`性别`,'') AS `gender`,nullif(`v`.`病案质量`,'') AS `record_quality`,nullif(`v`.`是否为日间手术`,'') AS `day_surgery` from (`v_drg_mr_wide` `v` left join `t_drg_dept_dict` `d` on(((`d`.`dept_code` = `v`.`出院科别`) and (`d`.`is_deleted` = 0)))) where regexp_like(`v`.`出院时间`,'^[0-9]{4}[/-][0-9]{1,2}[/-][0-9]{1,2}');
