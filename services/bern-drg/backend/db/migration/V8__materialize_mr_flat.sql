-- V8: 病案宽视图物化平表 t_drg_mr_flat + 全量刷新过程 sp_refresh_mr_flat（P1-2 性能修复）
--
-- 背景：drg.v_drg_mr_wide（V1 基线，814 列兼容视图）内部 LEFT JOIN 三个 GROUP BY mr_id
--      派生表（t_drg_diag/t_drg_oper/t_drg_fee 全量聚合），medical_record_fact 再叠一层——
--      bern-drg / quota 每次报表请求都全量重算，62k 病案实测 bern 医疗安全全周期 28s、
--      quota records/export 全周期 40s（前端 axios 30s 超时触顶）。
-- 方案：消费链路 ods_ba → drg_case_batch（唯一程序化写者）→ t_drg_mr 家族，因此把报表
--      读路径切到物化平表：t_drg_mr_flat 列集 = 两服务所有报表查询实际消费的
--      v_drg_mr_wide / medical_record_fact 列并集（67 列），另加两个真实计算列
--      all_dx_codes / all_oper_codes（t_drg_diag / t_drg_oper 该病案明细编码 GROUP_CONCAT，
--      供医疗安全指标 / 并发症 ICD 前缀匹配使用）。
--      v_drg_mr_wide 与 medical_record_fact 视图保留不动（其他潜在消费方兼容）。
--
-- 列分组：
--   1) 直通列（TEXT）：v_drg_mr_wide 原值透传，供报表 SQL 按原表达式（REGEXP 守卫、
--      LIKE 前缀）同口径消费；
--   2) fact 投影列：medical_record_fact（V7 口径）逐列物化——dept_name 出自
--      t_drg_dept_dict（COALESCE 兜底）、discharge_date/month_key 由 出院时间 归一解析、
--      los_days/total_cost/self_pay 按纯数字正则守卫 CAST DECIMAL(20,6)；
--   3) 数值列（DECIMAL(20,6)）：费用分项按同一 REGEXP 守卫 CAST，供报表 _num 守卫简化
--      为直接列引用（旧表达式 CAST DECIMAL(20,6) → 平表同型列，聚合结果逐位一致）；
--   4) all_dx_codes / all_oper_codes：诊断/手术明细编码 GROUP_CONCAT（换行分隔）。
--      口径对齐说明：医疗安全指标 / 并发症原按 出院其他诊断编码1..40 逐列 ICD 前缀
--      OR 展开，其列源即 t_drg_diag diag_type=2 AND seq BETWEEN 1 AND 40（is_deleted=0）
--      的 dx_code（见 V1 视图派生表），故 GROUP_CONCAT 限定同一行集，元素集与
--      1..40 列的非空值严格一致；单病种/HQMS 的 JSON_TABLE 拆的是规则侧前缀清单、
--      病案侧命中列为 出院主要诊断编码 / 主要手术操作编码（主诊断/主手术），
--      与 all_dx_codes（其他诊断全集）语义不同，读路径改写保持原列不改口径。
--
-- 刷新时机（sp_refresh_mr_flat，全量重建，事务内 DELETE+INSERT）：
--   1) bern-drg 跑批 drg_case_batch 末尾自动 CALL（src/consume/runners.py，挂 set_state
--      之后；刷新失败抛异常让批次标 failed——数据未刷新比旧数据更危险）；
--   2) 手动运维：CALL `drg`.`sp_refresh_mr_flat`();
--      注意 t_drg_dept_dict（科室字典）重命名后 dept_name 快照滞后，需手动 CALL 刷新；
--   3) 本迁移末尾 CALL 一次完成首次物化。
-- 成本：62k 行一次性 DELETE+INSERT ... SELECT（视图派生表聚合）秒级，可随批执行。
--
-- 契约（前车之鉴，与 V2/V7 同模式）：文件头 USE `drg`；禁止 DATABASE()；禁止裸名
-- 多表 DELETE 别名写法（本文件 DELETE 为单表无条件全删）；例程 DROP+CREATE 可重放。

USE `drg`;

-- ==================== drg.t_drg_mr_flat -- 病案宽视图物化平表（读模型） ====================
CREATE TABLE IF NOT EXISTS `drg`.`t_drg_mr_flat` (
  `id` BIGINT NOT NULL COMMENT '病案 id（= t_drg_mr.id = v_drg_mr_wide.id）',
  -- ---- 1) 直通列（v_drg_mr_wide 原值，TEXT） ----
  `出院科别` TEXT NULL COMMENT '直通列：v_drg_mr_wide.出院科别',
  `出院时间` TEXT NULL COMMENT '直通列：HIS 原始串（斜杠/横杠、可带时间部分）',
  `出院主要诊断编码` TEXT NULL COMMENT '直通列',
  `出院主要诊断名称` TEXT NULL COMMENT '直通列',
  `主要手术操作编码` TEXT NULL COMMENT '直通列（视图源：t_drg_oper oper_type=1）',
  `主要手术操作名称` TEXT NULL COMMENT '直通列',
  `主要手术操作级别` TEXT NULL COMMENT '直通列',
  `主要手术操作切口愈合等级` TEXT NULL COMMENT '直通列',
  `离院方式` TEXT NULL COMMENT '直通列（5=死亡 4=非医嘱离院 3=下转）',
  `年龄（岁）` TEXT NULL COMMENT '直通列',
  `性别` TEXT NULL COMMENT '直通列',
  `病案质量` TEXT NULL COMMENT '直通列',
  `是否为日间手术` TEXT NULL COMMENT '直通列',
  `医疗付费方式` TEXT NULL COMMENT '直通列',
  `入院途径` TEXT NULL COMMENT '直通列',
  `实际住院（天）` TEXT NULL COMMENT '直通列（脏数据保留原串，数值口径见 los_days）',
  `住院总费用` TEXT NULL COMMENT '直通列',
  `住院总费用其中自付金额` TEXT NULL COMMENT '直通列',
  `其中：抗菌药物费` TEXT NULL COMMENT '直通列（费用分项 f_13a）',
  `1.一般医疗服务费` TEXT NULL COMMENT '直通列（费用分项 f_01）',
  `2.一般治疗操作费` TEXT NULL COMMENT '直通列（f_02）',
  `3.护理费` TEXT NULL COMMENT '直通列（f_03）',
  `5.病理诊断费` TEXT NULL COMMENT '直通列（f_05）',
  `6.实验室诊断费` TEXT NULL COMMENT '直通列（f_06）',
  `7.影像学诊断费` TEXT NULL COMMENT '直通列（f_07）',
  `10.手术治疗费` TEXT NULL COMMENT '直通列（f_10）',
  `11.康复费` TEXT NULL COMMENT '直通列（f_11）',
  `13.西药费` TEXT NULL COMMENT '直通列（f_13）',
  `14.中成药费` TEXT NULL COMMENT '直通列（f_14）',
  `15.中草药费` TEXT NULL COMMENT '直通列（f_15）',
  `21.检查用一次性医用材料费` TEXT NULL COMMENT '直通列（f_21）',
  `22.治疗用一次性医用材料费` TEXT NULL COMMENT '直通列（f_22）',
  `23.手术用一次性医用材料费` TEXT NULL COMMENT '直通列（f_23）',
  `24.其他费：` TEXT NULL COMMENT '直通列（f_24）',
  -- ---- 2) fact 投影列（medical_record_fact V7 口径逐列物化） ----
  `dept_code` TEXT NULL COMMENT 'fact 投影：出院科别（与直通列同值，读模型冗余列）',
  `dept_name` TEXT NULL COMMENT 'fact 投影：COALESCE(科室字典名, 科室||出院科别)',
  `discharge_date` DATE NULL COMMENT 'fact 投影：出院时间归一解析（REPLACE+SUBSTRING_INDEX）',
  `month_key` CHAR(7) NULL COMMENT 'fact 投影：DATE_FORMAT(discharge_date, %Y-%m)',
  `los_days` DECIMAL(20,6) NULL COMMENT 'fact 投影：实际住院（天）纯数字守卫 CAST',
  `total_cost` DECIMAL(20,6) NULL COMMENT 'fact 投影：住院总费用纯数字守卫 CAST',
  `self_pay` DECIMAL(20,6) NULL COMMENT 'fact 投影：自付金额纯数字守卫 CAST',
  `discharge_way` TEXT NULL COMMENT 'fact 投影：离院方式',
  `is_death` SMALLINT NULL COMMENT 'fact 投影：离院方式=5（1/0/NULL）',
  `is_noncompliant` SMALLINT NULL COMMENT 'fact 投影：离院方式=4（1/0/NULL）',
  `dx_code` TEXT NULL COMMENT 'fact 投影：NULLIF(出院主要诊断编码, '''')',
  `dx_name` TEXT NULL COMMENT 'fact 投影：NULLIF(出院主要诊断名称, '''')',
  `surgery_name` TEXT NULL COMMENT 'fact 投影：NULLIF(主要手术操作名称, '''')',
  `surgery_code` TEXT NULL COMMENT 'fact 投影：NULLIF(主要手术操作编码, '''')',
  `surgery_level` TEXT NULL COMMENT 'fact 投影：NULLIF(主要手术操作级别, ''-'')',
  `has_surgery` SMALLINT NULL COMMENT 'fact 投影：COALESCE(级别,''-'') <> ''-''',
  `pay_way` TEXT NULL COMMENT 'fact 投影：NULLIF(医疗付费方式, '''')',
  `admission_way` TEXT NULL COMMENT 'fact 投影：NULLIF(入院途径, '''')',
  `age` TEXT NULL COMMENT 'fact 投影：NULLIF(年龄（岁）, '''')',
  `gender` TEXT NULL COMMENT 'fact 投影：NULLIF(性别, '''')',
  `record_quality` TEXT NULL COMMENT 'fact 投影：NULLIF(病案质量, '''')',
  `day_surgery` TEXT NULL COMMENT 'fact 投影：NULLIF(是否为日间手术, '''')',
  -- ---- 3) 数值列（费用分项，同一 REGEXP 守卫 CAST，供 _num 简化引用） ----
  `antibiotic_fee` DECIMAL(20,6) NULL COMMENT '其中：抗菌药物费 数值列',
  `surgery_treatment_fee` DECIMAL(20,6) NULL COMMENT '10.手术治疗费 数值列',
  `western_drug_fee` DECIMAL(20,6) NULL COMMENT '13.西药费 数值列',
  `chinese_patent_drug_fee` DECIMAL(20,6) NULL COMMENT '14.中成药费 数值列',
  `chinese_herb_drug_fee` DECIMAL(20,6) NULL COMMENT '15.中草药费 数值列',
  `exam_material_fee` DECIMAL(20,6) NULL COMMENT '21.检查用一次性医用材料费 数值列',
  `treatment_material_fee` DECIMAL(20,6) NULL COMMENT '22.治疗用一次性医用材料费 数值列',
  `surgery_material_fee` DECIMAL(20,6) NULL COMMENT '23.手术用一次性医用材料费 数值列',
  -- ---- 4) 诊断/手术明细编码聚合（换行分隔，元素=单条编码） ----
  `all_dx_codes` TEXT NULL COMMENT 't_drg_diag diag_type=2 seq 1..40 全部诊断编码 GROUP_CONCAT（\\n 分隔，与视图 出院其他诊断编码1..40 列同源同行集）',
  `all_oper_codes` TEXT NULL COMMENT 't_drg_oper oper_type=2 seq 1..40 全部其他手术编码 GROUP_CONCAT（\\n 分隔）',
  PRIMARY KEY (`id`),
  KEY `idx_flat_month` (`month_key`),
  KEY `idx_flat_dept` (`dept_code`(191)),
  KEY `idx_flat_discharge` (`discharge_date`),
  KEY `idx_flat_dx` (`出院主要诊断编码`(32))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC
  COMMENT='病案宽视图物化平表（读模型）：随 drg_case_batch 跑批末尾 / sp_refresh_mr_flat 全量刷新';

-- ==================== drg.sp_refresh_mr_flat -- 平表全量刷新过程 ====================
DELIMITER //

DROP PROCEDURE IF EXISTS `drg`.`sp_refresh_mr_flat` //

CREATE PROCEDURE `drg`.`sp_refresh_mr_flat`()
MODIFIES SQL DATA
COMMENT '病案平表全量刷新：事务内 DELETE+INSERT ... SELECT FROM v_drg_mr_wide（列表达式与视图派生表逐字对齐）'
BEGIN
  -- 调用时机：
  --   1) drg_case_batch 跑批末尾（src/consume/runners.py set_state 之后）自动 CALL；
  --   2) t_drg_dept_dict 科室字典变更后手动 CALL（dept_name 为刷新期快照）；
  --   3) 首次部署由迁移脚本末尾 CALL 一次。
  -- 幂等：全量重建，可重复执行；失败 ROLLBACK + RESIGNAL（跑批侧批次标 failed）。
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  -- GROUP_CONCAT 默认 1024 字节可能截断 40 条编码，显式放宽（会话级）
  SET SESSION group_concat_max_len = 1048576;

  START TRANSACTION;

  DELETE FROM `drg`.`t_drg_mr_flat`;

  INSERT INTO `drg`.`t_drg_mr_flat` (
    `id`,
    `出院科别`, `出院时间`, `出院主要诊断编码`, `出院主要诊断名称`,
    `主要手术操作编码`, `主要手术操作名称`, `主要手术操作级别`, `主要手术操作切口愈合等级`,
    `离院方式`, `年龄（岁）`, `性别`, `病案质量`, `是否为日间手术`,
    `医疗付费方式`, `入院途径`, `实际住院（天）`, `住院总费用`, `住院总费用其中自付金额`,
    `其中：抗菌药物费`,
    `1.一般医疗服务费`, `2.一般治疗操作费`, `3.护理费`, `5.病理诊断费`, `6.实验室诊断费`,
    `7.影像学诊断费`, `10.手术治疗费`, `11.康复费`, `13.西药费`, `14.中成药费`,
    `15.中草药费`, `21.检查用一次性医用材料费`, `22.治疗用一次性医用材料费`,
    `23.手术用一次性医用材料费`, `24.其他费：`,
    `dept_code`, `dept_name`, `discharge_date`, `month_key`,
    `los_days`, `total_cost`, `self_pay`, `discharge_way`, `is_death`, `is_noncompliant`,
    `dx_code`, `dx_name`, `surgery_name`, `surgery_code`, `surgery_level`, `has_surgery`,
    `pay_way`, `admission_way`, `age`, `gender`, `record_quality`, `day_surgery`,
    `antibiotic_fee`, `surgery_treatment_fee`, `western_drug_fee`,
    `chinese_patent_drug_fee`, `chinese_herb_drug_fee`, `exam_material_fee`,
    `treatment_material_fee`, `surgery_material_fee`,
    `all_dx_codes`, `all_oper_codes`
  )
  SELECT
    v.`id`,
    -- ---- 直通列 ----
    v.`出院科别`, v.`出院时间`, v.`出院主要诊断编码`, v.`出院主要诊断名称`,
    v.`主要手术操作编码`, v.`主要手术操作名称`, v.`主要手术操作级别`,
    v.`主要手术操作切口愈合等级`, v.`离院方式`, v.`年龄（岁）`, v.`性别`, v.`病案质量`,
    v.`是否为日间手术`, v.`医疗付费方式`, v.`入院途径`, v.`实际住院（天）`, v.`住院总费用`,
    v.`住院总费用其中自付金额`, v.`其中：抗菌药物费`,
    v.`1.一般医疗服务费`, v.`2.一般治疗操作费`, v.`3.护理费`, v.`5.病理诊断费`,
    v.`6.实验室诊断费`, v.`7.影像学诊断费`, v.`10.手术治疗费`, v.`11.康复费`,
    v.`13.西药费`, v.`14.中成药费`, v.`15.中草药费`, v.`21.检查用一次性医用材料费`,
    v.`22.治疗用一次性医用材料费`, v.`23.手术用一次性医用材料费`, v.`24.其他费：`,
    -- ---- fact 投影列（与 medical_record_fact V7 定义逐字对齐） ----
    v.`出院科别` AS `dept_code`,
    COALESCE(d.dept_name, CONCAT('科室', v.`出院科别`)) AS `dept_name`,
    STR_TO_DATE(REPLACE(SUBSTRING_INDEX(v.`出院时间`, ' ', 1), '/', '-'), '%Y-%m-%d') AS `discharge_date`,
    DATE_FORMAT(STR_TO_DATE(REPLACE(SUBSTRING_INDEX(v.`出院时间`, ' ', 1), '/', '-'), '%Y-%m-%d'), '%Y-%m') AS `month_key`,
    CASE WHEN v.`实际住院（天）` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`实际住院（天）` AS DECIMAL(20,6)) ELSE NULL END AS `los_days`,
    CASE WHEN v.`住院总费用` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`住院总费用` AS DECIMAL(20,6)) ELSE NULL END AS `total_cost`,
    CASE WHEN v.`住院总费用其中自付金额` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`住院总费用其中自付金额` AS DECIMAL(20,6)) ELSE NULL END AS `self_pay`,
    v.`离院方式` AS `discharge_way`,
    (v.`离院方式` = '5') AS `is_death`,
    (v.`离院方式` = '4') AS `is_noncompliant`,
    NULLIF(v.`出院主要诊断编码`, '') AS `dx_code`,
    NULLIF(v.`出院主要诊断名称`, '') AS `dx_name`,
    NULLIF(v.`主要手术操作名称`, '') AS `surgery_name`,
    NULLIF(v.`主要手术操作编码`, '') AS `surgery_code`,
    NULLIF(v.`主要手术操作级别`, '-') AS `surgery_level`,
    (COALESCE(v.`主要手术操作级别`, '-') <> '-') AS `has_surgery`,
    NULLIF(v.`医疗付费方式`, '') AS `pay_way`,
    NULLIF(v.`入院途径`, '') AS `admission_way`,
    NULLIF(v.`年龄（岁）`, '') AS `age`,
    NULLIF(v.`性别`, '') AS `gender`,
    NULLIF(v.`病案质量`, '') AS `record_quality`,
    NULLIF(v.`是否为日间手术`, '') AS `day_surgery`,
    -- ---- 数值列（与报表 _num 守卫 CASE REGEXP + CAST DECIMAL(20,6) 逐字对齐） ----
    CASE WHEN v.`其中：抗菌药物费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`其中：抗菌药物费` AS DECIMAL(20,6)) ELSE NULL END AS `antibiotic_fee`,
    CASE WHEN v.`10.手术治疗费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`10.手术治疗费` AS DECIMAL(20,6)) ELSE NULL END AS `surgery_treatment_fee`,
    CASE WHEN v.`13.西药费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`13.西药费` AS DECIMAL(20,6)) ELSE NULL END AS `western_drug_fee`,
    CASE WHEN v.`14.中成药费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`14.中成药费` AS DECIMAL(20,6)) ELSE NULL END AS `chinese_patent_drug_fee`,
    CASE WHEN v.`15.中草药费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`15.中草药费` AS DECIMAL(20,6)) ELSE NULL END AS `chinese_herb_drug_fee`,
    CASE WHEN v.`21.检查用一次性医用材料费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`21.检查用一次性医用材料费` AS DECIMAL(20,6)) ELSE NULL END AS `exam_material_fee`,
    CASE WHEN v.`22.治疗用一次性医用材料费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`22.治疗用一次性医用材料费` AS DECIMAL(20,6)) ELSE NULL END AS `treatment_material_fee`,
    CASE WHEN v.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\.[0-9]+)?$'
         THEN CAST(v.`23.手术用一次性医用材料费` AS DECIMAL(20,6)) ELSE NULL END AS `surgery_material_fee`,
    -- ---- 明细编码聚合（行集与 V1 视图 1..40 派生表逐字对齐） ----
    dxall.all_dx_codes AS `all_dx_codes`,
    opall.all_oper_codes AS `all_oper_codes`
  FROM `drg`.`v_drg_mr_wide` v
  LEFT JOIN `drg`.`t_drg_dept_dict` d
         ON d.dept_code = v.`出院科别` AND d.is_deleted = 0
  LEFT JOIN (
    SELECT mr_id,
           GROUP_CONCAT(CASE WHEN COALESCE(dx_code, '') = '' THEN NULL ELSE dx_code END
                        ORDER BY seq SEPARATOR '\n') AS all_dx_codes
    FROM `drg`.`t_drg_diag`
    WHERE diag_type = 2 AND seq BETWEEN 1 AND 40 AND COALESCE(is_deleted, 0) = 0
    GROUP BY mr_id
  ) dxall ON dxall.mr_id = v.`id`
  LEFT JOIN (
    SELECT mr_id,
           GROUP_CONCAT(CASE WHEN COALESCE(oper_code, '') = '' THEN NULL ELSE oper_code END
                        ORDER BY seq SEPARATOR '\n') AS all_oper_codes
    FROM `drg`.`t_drg_oper`
    WHERE oper_type = 2 AND seq BETWEEN 1 AND 40 AND COALESCE(is_deleted, 0) = 0
    GROUP BY mr_id
  ) opall ON opall.mr_id = v.`id`
  -- 守卫与 medical_record_fact（V7）一致：非法出院时间整行排除（平表行集=视图守卫行集）
  WHERE v.`出院时间` REGEXP '^[0-9]{4}[/-][0-9]{1,2}[/-][0-9]{1,2}';

  COMMIT;
END //

DELIMITER ;

-- 首次物化（迁移末尾执行一次）
CALL `drg`.`sp_refresh_mr_flat`();
