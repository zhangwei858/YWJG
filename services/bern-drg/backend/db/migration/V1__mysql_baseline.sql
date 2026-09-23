-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：
--   D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V1__baseline.sql
--   D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql
--   D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V3__consume_state.sql
--   D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V4__mr_split.sql
--   D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V5__single_disease_icd_catalog.sql
--   D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V6__fix_hqms_pneumonia_age.sql
-- 人工覆写：D:/代码库/YWJG/tools/mysql-migration/manual/bern-drg.manual.sql
-- 生成命令：D:/代码库/YWJG/tools/mysql-migration/ddl_convert.py D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V1__baseline.sql D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V3__consume_state.sql D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V4__mr_split.sql D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V5__single_disease_icd_catalog.sql D:/代码库/YWJG/services/bern-drg/backend/db/migration_pg/V6__fix_hqms_pneumonia_age.sql --out D:/代码库/YWJG/services/bern-drg/backend/db/migration --strict --manual D:/代码库/YWJG/tools/mysql-migration/manual/bern-drg.manual.sql
-- 时区约定：DATETIME(3) 存 +08:00 本地时间，会话固定 time_zone='+08:00'
-- 外键一律在文件末尾以幂等 ALTER 追加；索引同理，可重复执行

USE `public`;
SET time_zone = '+08:00';

-- ==================== public.ywjg_sequence（PG SEQUENCE 等价物） ====================
-- MySQL 没有序列对象。列默认值用的那些已并入 AUTO_INCREMENT，只有被函数/DML 用
-- NEXTVAL() 显式取值的序列需要落成计数表，由 fn_nextval() 递增取值。
CREATE TABLE IF NOT EXISTS `public`.`ywjg_sequence` (
  `name` VARCHAR(128) NOT NULL COMMENT '原 PG 序列全名（schema.seq）',
  `current_value` BIGINT NOT NULL COMMENT '最近一次发出的值',
  `increment_by` INT NOT NULL DEFAULT 1 COMMENT '步长',
  PRIMARY KEY (`name`)
) ENGINE=InnoDB COMMENT='PG SEQUENCE 在 MySQL 的等价物，配合 fn_nextval() 使用';

INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_consultation_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_credential_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_incident_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_mdt_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_surgery_report_no', 0, 1);



USE `drg`;
SET time_zone = '+08:00';

-- ==================== drg.t_drg_anomaly -- DRG入组异常记录表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_anomaly` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `record_id` BIGINT NOT NULL COMMENT 'recordID',
  `drg_code` VARCHAR(16) NOT NULL COMMENT 'drg编码',
  `drg_name` VARCHAR(256) NULL COMMENT 'drg名称',
  `anomaly_type` VARCHAR(32) NOT NULL COMMENT 'anomaly_type',
  `anomaly_detail` TEXT NULL COMMENT 'anomaly_detail',
  `severity` SMALLINT NOT NULL DEFAULT 1 COMMENT 'severity',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `reviewer_id` BIGINT NULL COMMENT 'reviewerID',
  `reviewed_at` DATETIME(3) NULL COMMENT '时间',
  `review_comment` TEXT NULL COMMENT 'review_comment',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'DRG入组异常记录表';

-- ==================== drg.t_drg_cn_catalog -- CN-DRG分组目录表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_cn_catalog` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `mdc_code` VARCHAR(8) NOT NULL COMMENT 'mdc编码',
  `mdc_name` VARCHAR(128) NOT NULL COMMENT 'mdc名称',
  `adrg_code` VARCHAR(8) NOT NULL COMMENT 'adrg编码',
  `adrg_name` VARCHAR(256) NULL COMMENT 'adrg名称',
  `drg_code` VARCHAR(8) NOT NULL COMMENT 'drg编码',
  `drg_name` VARCHAR(512) NOT NULL COMMENT 'drg名称',
  `specialty` VARCHAR(256) NULL COMMENT 'specialty',
  `manual_version` VARCHAR(16) NOT NULL DEFAULT '2025' COMMENT 'manual_version',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `cn_drg_catalog_mdc_code_adrg_code_drg_code_manual_version_key` (`mdc_code`, `adrg_code`, `drg_code`, `manual_version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'CN-DRG分组目录表';

-- ==================== drg.t_drg_dept_dict -- 医疗科室标准字典表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_dept_dict` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `dept_code` VARCHAR(16) NOT NULL COMMENT 'dept编码',
  `dept_name` VARCHAR(64) NOT NULL COMMENT 'dept名称',
  `dept_category` VARCHAR(32) NULL DEFAULT '临床' COMMENT 'dept_category',
  `source_note` TEXT NULL COMMENT 'source_note',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `medical_dept_dict_dept_code_key` (`dept_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医疗科室标准字典表';

-- ==================== drg.t_drg_group -- 病组深度分析表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_group` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `drg_code` VARCHAR(16) NOT NULL COMMENT 'drg编码',
  `drg_name` VARCHAR(256) NULL COMMENT 'drg名称',
  `mdc_code` VARCHAR(8) NULL COMMENT 'mdc编码',
  `analysis_period` VARCHAR(8) NOT NULL COMMENT 'analysis_period',
  `case_count` INT NOT NULL DEFAULT 0 COMMENT 'case数量',
  `avg_length_of_stay` DECIMAL(20,6) NULL COMMENT 'avg_length_of_stay',
  `avg_cost` DECIMAL(20,6) NULL COMMENT 'avg_cost',
  `cost_range_low` DECIMAL(20,6) NULL COMMENT 'cost_range_low',
  `cost_range_high` DECIMAL(20,6) NULL COMMENT 'cost_range_high',
  `mortality_count` INT NOT NULL DEFAULT 0 COMMENT 'mortality数量',
  `readmission_count` INT NOT NULL DEFAULT 0 COMMENT 'readmission数量',
  `complication_count` INT NOT NULL DEFAULT 0 COMMENT 'complication数量',
  `weight_total` DECIMAL(20,6) NULL COMMENT 'weight_total',
  `points_total` DECIMAL(20,6) NULL COMMENT 'points_total',
  `risk_level` SMALLINT NULL DEFAULT 1 COMMENT 'risk_level',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '病组深度分析表';

-- ==================== drg.t_drg_hqms_map -- 病案首页字段映射表（HQMS=西医卫通=中医卫通） ====================
CREATE TABLE IF NOT EXISTS `t_drg_hqms_map` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `field_name` VARCHAR(128) NOT NULL COMMENT 'field名称',
  `hqms_code` VARCHAR(32) NOT NULL COMMENT 'hqms编码',
  `xiyi_wt_code` VARCHAR(64) NULL COMMENT 'xiyi_wt编码',
  `zhongyi_wt_code` VARCHAR(64) NULL COMMENT 'zhongyi_wt编码',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `hqms_field_mapping_hqms_code_key` (`hqms_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '病案首页字段映射表（HQMS=西医卫通=中医卫通）';

-- ==================== drg.t_drg_main -- DRG分组主表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_main` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `record_id` BIGINT NOT NULL,
  `drg_code` VARCHAR(16) NOT NULL,
  `drg_name` VARCHAR(256) NULL,
  `mdc_code` VARCHAR(8) NULL,
  `mdc_name` VARCHAR(128) NULL,
  `weight` DECIMAL(6,4) NULL,
  `cmi` DECIMAL(6,4) NULL,
  `avg_cost` DECIMAL(12,2) NULL,
  `length_of_stay` DECIMAL(6,2) NULL,
  `status` SMALLINT NULL DEFAULT 0,
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'DRG分组主表';

-- ==================== drg.t_drg_mr -- 病案首页原始数据宽表（外部ETL导入，只读） ====================
CREATE TABLE IF NOT EXISTS `t_drg_mr` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `组织机构代码` TEXT NULL COMMENT '组织机构代码',
  `医疗机构名称` TEXT NULL COMMENT '医疗机构名称',
  `病案号` TEXT NULL COMMENT '病案号',
  `住院次数` TEXT NULL COMMENT '住院次数',
  `入院时间` TEXT NULL COMMENT '入院时间',
  `出院时间` TEXT NULL COMMENT '出院时间',
  `健康卡号` TEXT NULL COMMENT '健康卡号',
  `医疗付费方式` TEXT NULL COMMENT '医疗付费方式',
  `姓名` TEXT NULL COMMENT '姓名',
  `性别` TEXT NULL COMMENT '性别',
  `出生日期` TEXT NULL COMMENT '出生日期',
  `年龄（岁）` TEXT NULL COMMENT '年龄（岁）',
  `国籍` TEXT NULL COMMENT '国籍',
  `婚姻` TEXT NULL COMMENT '婚姻',
  `职业` TEXT NULL COMMENT '职业',
  `民族` TEXT NULL COMMENT '民族',
  `证件类别` TEXT NULL COMMENT '证件类别',
  `籍贯省（自治区、直辖市）` TEXT NULL COMMENT '籍贯省（自治区、直辖市）',
  `户口地址` TEXT NULL COMMENT '户口地址',
  `户口地址邮政编码` TEXT NULL COMMENT '户口地址邮政编码',
  `现住址` TEXT NULL COMMENT '现住址',
  `现住址电话` TEXT NULL COMMENT '现住址电话',
  `现住址邮政编码` TEXT NULL COMMENT '现住址邮政编码',
  `工作单位及地址` TEXT NULL COMMENT '工作单位及地址',
  `工作单位电话` TEXT NULL COMMENT '工作单位电话',
  `工作单位邮政编码` TEXT NULL COMMENT '工作单位邮政编码',
  `联系人姓名` TEXT NULL COMMENT '联系人姓名',
  `联系人关系` TEXT NULL COMMENT '联系人关系',
  `联系人地址` TEXT NULL COMMENT '联系人地址',
  `联系人电话` TEXT NULL COMMENT '联系人电话',
  `是否为日间手术` TEXT NULL COMMENT '是否为日间手术',
  `入院途径` TEXT NULL COMMENT '入院途径',
  `入院科别` TEXT NULL COMMENT '入院科别',
  `入院病房` TEXT NULL COMMENT '入院病房',
  `转科科别` TEXT NULL COMMENT '转科科别',
  `出院科别` TEXT NULL COMMENT '出院科别',
  `出院病房` TEXT NULL COMMENT '出院病房',
  `实际住院（天）` TEXT NULL COMMENT '实际住院（天）',
  `门（急）诊诊断编码` TEXT NULL COMMENT '门（急）诊诊断编码',
  `门（急）诊诊断名称` TEXT NULL COMMENT '门（急）诊诊断名称',
  `入院时情况` TEXT NULL COMMENT '入院时情况',
  `入院诊断编码` TEXT NULL COMMENT '入院诊断编码',
  `入院诊断名称` TEXT NULL COMMENT '入院诊断名称',
  `入院后确诊日期` TEXT NULL COMMENT '入院后确诊日期',
  `出院主要诊断编码` TEXT NULL COMMENT '出院主要诊断编码',
  `出院主要诊断名称` TEXT NULL COMMENT '出院主要诊断名称',
  `出院主要诊断入院病情` TEXT NULL COMMENT '出院主要诊断入院病情',
  `主要诊断出院情况` TEXT NULL COMMENT '主要诊断出院情况',
  `病理诊断编码` TEXT NULL COMMENT '病理诊断编码',
  `病理诊断名称` TEXT NULL COMMENT '病理诊断名称',
  `病理号` TEXT NULL COMMENT '病理号',
  `病理诊断编码1` TEXT NULL COMMENT '病理诊断编码1',
  `病理诊断名称1` TEXT NULL COMMENT '病理诊断名称1',
  `病理号1` TEXT NULL COMMENT '病理号1',
  `病理诊断编码2` TEXT NULL COMMENT '病理诊断编码2',
  `病理诊断名称2` TEXT NULL COMMENT '病理诊断名称2',
  `病理号2` TEXT NULL COMMENT '病理号2',
  `损伤、中毒外部原因编码` TEXT NULL COMMENT '损伤、中毒外部原因编码',
  `损伤、中毒外部原因名称` TEXT NULL COMMENT '损伤、中毒外部原因名称',
  `有无药物过敏` TEXT NULL COMMENT '有无药物过敏',
  `过敏药物名称` TEXT NULL COMMENT '过敏药物名称',
  `HBsAg` TEXT NULL COMMENT 'HQMS: F10 / 西医卫通: RYH_XS / 中医卫通: ZFJE',
  `HCV-Ab` TEXT NULL COMMENT 'HQMS: F11 / 西医卫通: ZFY / 中医卫通: YLFWF',
  `HIV-Ab` TEXT NULL COMMENT 'HQMS: F12 / 西医卫通: ZFJE / 中医卫通: BZLZF',
  `科主任编码` TEXT NULL COMMENT '科主任编码',
  `科主任` TEXT NULL COMMENT '科主任',
  `主（副主）任医师编码` TEXT NULL COMMENT '主（副主）任医师编码',
  `主（副主）任医师` TEXT NULL COMMENT '主（副主）任医师',
  `主治医师编码` TEXT NULL COMMENT '主治医师编码',
  `主治医师` TEXT NULL COMMENT '主治医师',
  `住院医师编码` TEXT NULL COMMENT '住院医师编码',
  `住院医师` TEXT NULL COMMENT '住院医师',
  `责任护士编码` TEXT NULL COMMENT '责任护士编码',
  `责任护士` TEXT NULL COMMENT '责任护士',
  `进修医师` TEXT NULL COMMENT '进修医师',
  `实习医师` TEXT NULL COMMENT '实习医师',
  `编码员` TEXT NULL COMMENT '编码员',
  `病案质量` TEXT NULL COMMENT '病案质量',
  `质控医师` TEXT NULL COMMENT '质控医师',
  `质控护师` TEXT NULL COMMENT '质控护师',
  `质控日期` TEXT NULL COMMENT '质控日期',
  `死亡患者尸检` TEXT NULL COMMENT '死亡患者尸检',
  `ABO血型` TEXT NULL COMMENT 'HQMS: C26C / 西医卫通: ZCYF1 / 中医卫通: ZCYJF',
  `Rh血型` TEXT NULL COMMENT 'HQMS: C27C / 西医卫通: XF / 中医卫通: ZYTNZL',
  `特级护理天数` TEXT NULL COMMENT '特级护理天数',
  `一级护理天数` TEXT NULL COMMENT '一级护理天数',
  `二级护理天数` TEXT NULL COMMENT '二级护理天数',
  `三级护理天数` TEXT NULL COMMENT '三级护理天数',
  `输血反应` TEXT NULL COMMENT '输血反应',
  `红细胞` TEXT NULL COMMENT '红细胞',
  `血小板` TEXT NULL COMMENT '血小板',
  `血浆` TEXT NULL COMMENT '血浆',
  `全血` TEXT NULL COMMENT '全血',
  `自体血回输` TEXT NULL COMMENT '自体血回输',
  `年龄不足1周岁的年龄（天）` TEXT NULL COMMENT '年龄不足1周岁的年龄（天）',
  `新生儿出生体重（克）` TEXT NULL COMMENT '新生儿出生体重（克）',
  `新生儿出生体重（克）2` TEXT NULL COMMENT '新生儿出生体重（克）2',
  `新生儿出生体重（克）3` TEXT NULL COMMENT '新生儿出生体重（克）3',
  `新生儿出生体重（克）4` TEXT NULL COMMENT '新生儿出生体重（克）4',
  `新生儿出生体重（克）5` TEXT NULL COMMENT '新生儿出生体重（克）5',
  `新生儿入院体重（克）` TEXT NULL COMMENT '新生儿入院体重（克）',
  `颅脑损伤患者入院前昏迷时间（天）` TEXT NULL COMMENT '颅脑损伤患者入院前昏迷时间（天）',
  `颅脑损伤患者入院前昏迷时间（小时）` TEXT NULL COMMENT '颅脑损伤患者入院前昏迷时间（小时）',
  `颅脑损伤患者入院前昏迷时间（分钟）` TEXT NULL COMMENT '颅脑损伤患者入院前昏迷时间（分钟）',
  `颅脑损伤患者入院后昏迷时间（天）` TEXT NULL COMMENT '颅脑损伤患者入院后昏迷时间（天）',
  `颅脑损伤患者入院后昏迷时间（小时）` TEXT NULL COMMENT '颅脑损伤患者入院后昏迷时间（小时）',
  `颅脑损伤患者入院后昏迷时间（分钟）` TEXT NULL COMMENT '颅脑损伤患者入院后昏迷时间（分钟）',
  `有创呼吸机使用时间` TEXT NULL COMMENT '有创呼吸机使用时间',
  `重症监护室名称1` TEXT NULL COMMENT '重症监护室名称1',
  `进入时间1` TEXT NULL COMMENT '进入时间1',
  `退出时间1` TEXT NULL COMMENT '退出时间1',
  `重症监护室名称2` TEXT NULL COMMENT '重症监护室名称2',
  `进入时间2` TEXT NULL COMMENT '进入时间2',
  `退出时间2` TEXT NULL COMMENT '退出时间2',
  `重症监护室名称3` TEXT NULL COMMENT '重症监护室名称3',
  `进入时间3` TEXT NULL COMMENT '进入时间3',
  `退出时间3` TEXT NULL COMMENT '退出时间3',
  `重症监护室名称4` TEXT NULL COMMENT '重症监护室名称4',
  `进入时间4` TEXT NULL COMMENT '进入时间4',
  `退出时间4` TEXT NULL COMMENT '退出时间4',
  `重症监护室名称5` TEXT NULL COMMENT '重症监护室名称5',
  `进入时间5` TEXT NULL COMMENT '进入时间5',
  `退出时间5` TEXT NULL COMMENT '退出时间5',
  `是否有出院31日内再住院计划` TEXT NULL COMMENT '是否有出院31日内再住院计划',
  `出院31天再住院计划目的` TEXT NULL COMMENT '出院31天再住院计划目的',
  `离院方式` TEXT NULL COMMENT '离院方式',
  `医嘱转院社区或乡镇卫生院名称` TEXT NULL COMMENT '医嘱转院社区或乡镇卫生院名称',
  `住院总费用` TEXT NULL COMMENT '住院总费用',
  `住院总费用其中自付金额` TEXT NULL COMMENT '住院总费用其中自付金额',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '病案首页原始数据宽表（外部ETL导入，只读）';

-- ==================== drg.t_drg_perf_ind -- 国考绩效监测指标定义表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_perf_ind` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `indicator_no` VARCHAR(16) NOT NULL COMMENT '编码',
  `indicator_code` VARCHAR(32) NOT NULL COMMENT 'indicator编码',
  `indicator_name` VARCHAR(128) NOT NULL COMMENT 'indicator名称',
  `is_national` SMALLINT NOT NULL DEFAULT 0 COMMENT '是否国考指标',
  `indicator_type` VARCHAR(16) NOT NULL DEFAULT 'quantitative' COMMENT 'indicator_type',
  `unit` VARCHAR(32) NULL COMMENT 'unit',
  `orientation` VARCHAR(32) NULL COMMENT 'orientation',
  `formula` TEXT NOT NULL COMMENT 'formula',
  `numerator_desc` TEXT NULL COMMENT '描述',
  `denominator_desc` TEXT NULL COMMENT '描述',
  `notes` TEXT NULL COMMENT 'notes',
  `data_source` VARCHAR(128) NULL COMMENT 'data_source',
  `interpreter` VARCHAR(128) NULL COMMENT 'interpreter',
  `manual_version` VARCHAR(16) NOT NULL DEFAULT '2025' COMMENT 'manual_version',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `performance_indicator_indicator_code_key` (`indicator_code`),
  UNIQUE KEY `performance_indicator_indicator_no_key` (`indicator_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '国考绩效监测指标定义表';

-- ==================== drg.t_drg_perf_ind_ext -- 指标延伸/子项公式表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_perf_ind_ext` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `indicator_id` BIGINT NOT NULL COMMENT 'indicatorID',
  `ext_no` VARCHAR(16) NOT NULL COMMENT '编码',
  `ext_name` VARCHAR(128) NOT NULL COMMENT 'ext名称',
  `ext_formula` TEXT NOT NULL COMMENT 'ext_formula',
  `ext_unit` VARCHAR(32) NULL COMMENT 'ext_unit',
  `ext_orientation` VARCHAR(32) NULL COMMENT 'ext_orientation',
  `ext_notes` TEXT NULL COMMENT 'ext_notes',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `performance_indicator_ext_indicator_id_ext_no_key` (`indicator_id`, `ext_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '指标延伸/子项公式表';

-- ==================== drg.t_drg_single_disease -- 单病种目录表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_single_disease` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `disease_code` VARCHAR(32) NOT NULL COMMENT 'disease编码',
  `disease_name` VARCHAR(128) NOT NULL COMMENT 'disease名称',
  `system_name` VARCHAR(64) NULL COMMENT 'system名称',
  `keywords` TEXT NOT NULL COMMENT 'keywords',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `single_disease_catalog_disease_code_key` (`disease_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '单病种目录表';

-- ==================== drg.t_drg_surgery_catalog -- 手术级别目录表 ====================
CREATE TABLE IF NOT EXISTS `t_drg_surgery_catalog` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `catalog_type` VARCHAR(32) NOT NULL COMMENT 'catalog_type',
  `procedure_code` VARCHAR(32) NOT NULL COMMENT 'procedure编码',
  `procedure_name` VARCHAR(256) NOT NULL COMMENT 'procedure名称',
  `category` VARCHAR(16) NULL COMMENT '分类',
  `level` SMALLINT NULL COMMENT '级别',
  `is_minimally_invasive` SMALLINT NOT NULL DEFAULT 0 COMMENT 'is_minimally_invasive',
  `source_version` VARCHAR(32) NULL COMMENT 'source_version',
  `manual_version` VARCHAR(16) NOT NULL DEFAULT '2025' COMMENT 'manual_version',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `surgery_level_catalog_catalog_type_procedure_code_key` (`catalog_type`, `procedure_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '手术级别目录表';

-- ==================== drg.t_drg_consume_state -- bern-drg 消费任务运行状态（水位/累计行数） ====================
CREATE TABLE IF NOT EXISTS `t_drg_consume_state` (
  `task_code` VARCHAR(64) NOT NULL,
  `watermark_value` TEXT NULL,
  `rows_processed` BIGINT NOT NULL DEFAULT 0,
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`task_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'bern-drg 消费任务运行状态（水位/累计行数）';

-- ==================== drg.t_drg_diag ====================
CREATE TABLE IF NOT EXISTS `t_drg_diag` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `mr_id` BIGINT NOT NULL,
  `diag_type` SMALLINT NOT NULL DEFAULT 2,
  `seq` INT NOT NULL,
  `dx_code` TEXT NULL,
  `dx_name` TEXT NULL,
  `admission_condition` TEXT NULL,
  `discharge_condition` TEXT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_deleted` SMALLINT NOT NULL DEFAULT 0,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY (`mr_id`, `diag_type`, `seq`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== drg.t_drg_oper ====================
CREATE TABLE IF NOT EXISTS `t_drg_oper` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `mr_id` BIGINT NOT NULL,
  `oper_type` SMALLINT NOT NULL,
  `seq` INT NOT NULL,
  `oper_code` TEXT NULL,
  `oper_name` TEXT NULL,
  `oper_date` TEXT NULL,
  `oper_level` TEXT NULL,
  `duration_min` TEXT NULL,
  `surgeon` TEXT NULL,
  `assistant1` TEXT NULL,
  `assistant2` TEXT NULL,
  `incision_healing` TEXT NULL,
  `anesthesia` TEXT NULL,
  `anesthesia_grade` TEXT NULL,
  `anesthetist` TEXT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_deleted` SMALLINT NOT NULL DEFAULT 0,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY (`mr_id`, `oper_type`, `seq`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== drg.t_drg_fee ====================
CREATE TABLE IF NOT EXISTS `t_drg_fee` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `mr_id` BIGINT NOT NULL,
  `fee_code` VARCHAR(255) NOT NULL,
  `fee_name` TEXT NULL,
  `amount` TEXT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `is_deleted` SMALLINT NOT NULL DEFAULT 0,
  `org_id` BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY (`mr_id`, `fee_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== drg.t_drg_hqms_single_disease -- HQMS 单病种目录表（10组，按 ICD 编码精确匹配） ====================
CREATE TABLE IF NOT EXISTS `t_drg_hqms_single_disease` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `disease_code` VARCHAR(32) NOT NULL,
  `disease_name` VARCHAR(128) NOT NULL,
  `icd_dx` TEXT NULL COMMENT '主要诊断ICD-10前缀，匹配出院主要诊断编码 LIKE',
  `icd_oper` TEXT NULL COMMENT '主要手术ICD-9-CM-3前缀，匹配主要手术操作编码 LIKE',
  `exclude_dx` TEXT NULL COMMENT '排除诊断ICD-10前缀（逗号分隔）',
  `age_from` INT NULL COMMENT '年龄下限（岁）',
  `age_to` INT NULL COMMENT '年龄上限（岁）',
  `is_deleted` SMALLINT NULL DEFAULT 0,
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `hqms_single_disease_code_key` (`disease_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'HQMS 单病种目录表（10组，按 ICD 编码精确匹配）';

-- ==================== drg.t_drg_clinical_path_single_disease -- 临床路径/术种公式单病种目录表（55组，按 ICD 编码精确匹配） ====================
CREATE TABLE IF NOT EXISTS `t_drg_clinical_path_single_disease` (
  `id` BIGINT NOT NULL AUTO_INCREMENT,
  `disease_code` VARCHAR(32) NOT NULL,
  `disease_name` VARCHAR(128) NOT NULL,
  `icd_dx` TEXT NULL COMMENT '主要诊断ICD-10前缀，匹配出院主要诊断编码 LIKE',
  `icd_oper` TEXT NULL COMMENT '主要手术ICD-9-CM-3前缀，匹配主要手术操作编码 LIKE',
  `exclude_dx` TEXT NULL COMMENT '排除诊断ICD-10前缀（逗号分隔）',
  `age_from` INT NULL COMMENT '年龄下限（岁）',
  `age_to` INT NULL COMMENT '年龄上限（岁）',
  `is_deleted` SMALLINT NULL DEFAULT 0,
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `clinical_path_single_disease_code_key` (`disease_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '临床路径/术种公式单病种目录表（55组，按 ICD 编码精确匹配）';

-- ==================== drg.v_drg_mr_wide ====================
CREATE OR REPLACE VIEW drg.v_drg_mr_wide AS
SELECT
 mr.`id`,
 mr.`组织机构代码`,
 mr.`医疗机构名称`,
 mr.`病案号`,
 mr.`住院次数`,
 mr.`入院时间`,
 mr.`出院时间`,
 mr.`健康卡号`,
 mr.`医疗付费方式`,
 mr.`姓名`,
 mr.`性别`,
 mr.`出生日期`,
 mr.`年龄（岁）`,
 mr.`国籍`,
 mr.`婚姻`,
 mr.`职业`,
 mr.`民族`,
 mr.`证件类别`,
 mr.`籍贯省（自治区、直辖市）`,
 mr.`户口地址`,
 mr.`户口地址邮政编码`,
 mr.`现住址`,
 mr.`现住址电话`,
 mr.`现住址邮政编码`,
 mr.`工作单位及地址`,
 mr.`工作单位电话`,
 mr.`工作单位邮政编码`,
 mr.`联系人姓名`,
 mr.`联系人关系`,
 mr.`联系人地址`,
 mr.`联系人电话`,
 mr.`是否为日间手术`,
 mr.`入院途径`,
 mr.`入院科别`,
 mr.`入院病房`,
 mr.`转科科别`,
 mr.`出院科别`,
 mr.`出院病房`,
 mr.`实际住院（天）`,
 mr.`门（急）诊诊断编码`,
 mr.`门（急）诊诊断名称`,
 mr.`入院时情况`,
 mr.`入院诊断编码`,
 mr.`入院诊断名称`,
 mr.`入院后确诊日期`,
 mr.`出院主要诊断编码`,
 mr.`出院主要诊断名称`,
 mr.`出院主要诊断入院病情`,
 mr.`主要诊断出院情况`,
 mr.`病理诊断编码`,
 mr.`病理诊断名称`,
 mr.`病理号`,
 mr.`病理诊断编码1`,
 mr.`病理诊断名称1`,
 mr.`病理号1`,
 mr.`病理诊断编码2`,
 mr.`病理诊断名称2`,
 mr.`病理号2`,
 mr.`损伤、中毒外部原因编码`,
 mr.`损伤、中毒外部原因名称`,
 mr.`有无药物过敏`,
 mr.`过敏药物名称`,
 mr.`HBsAg`,
 mr.`HCV-Ab`,
 mr.`HIV-Ab`,
 mr.`科主任编码`,
 mr.`科主任`,
 mr.`主（副主）任医师编码`,
 mr.`主（副主）任医师`,
 mr.`主治医师编码`,
 mr.`主治医师`,
 mr.`住院医师编码`,
 mr.`住院医师`,
 mr.`责任护士编码`,
 mr.`责任护士`,
 mr.`进修医师`,
 mr.`实习医师`,
 mr.`编码员`,
 mr.`病案质量`,
 mr.`质控医师`,
 mr.`质控护师`,
 mr.`质控日期`,
 mr.`死亡患者尸检`,
 mr.`ABO血型`,
 mr.`Rh血型`,
 mr.`特级护理天数`,
 mr.`一级护理天数`,
 mr.`二级护理天数`,
 mr.`三级护理天数`,
 mr.`输血反应`,
 mr.`红细胞`,
 mr.`血小板`,
 mr.`血浆`,
 mr.`全血`,
 mr.`自体血回输`,
 mr.`年龄不足1周岁的年龄（天）`,
 mr.`新生儿出生体重（克）`,
 mr.`新生儿出生体重（克）2`,
 mr.`新生儿出生体重（克）3`,
 mr.`新生儿出生体重（克）4`,
 mr.`新生儿出生体重（克）5`,
 mr.`新生儿入院体重（克）`,
 mr.`颅脑损伤患者入院前昏迷时间（天）`,
 mr.`颅脑损伤患者入院前昏迷时间（小时）`,
 mr.`颅脑损伤患者入院前昏迷时间（分钟）`,
 mr.`颅脑损伤患者入院后昏迷时间（天）`,
 mr.`颅脑损伤患者入院后昏迷时间（小时）`,
 mr.`颅脑损伤患者入院后昏迷时间（分钟）`,
 mr.`有创呼吸机使用时间`,
 mr.`重症监护室名称1`,
 mr.`进入时间1`,
 mr.`退出时间1`,
 mr.`重症监护室名称2`,
 mr.`进入时间2`,
 mr.`退出时间2`,
 mr.`重症监护室名称3`,
 mr.`进入时间3`,
 mr.`退出时间3`,
 mr.`重症监护室名称4`,
 mr.`进入时间4`,
 mr.`退出时间4`,
 mr.`重症监护室名称5`,
 mr.`进入时间5`,
 mr.`退出时间5`,
 mr.`是否有出院31日内再住院计划`,
 mr.`出院31天再住院计划目的`,
 mr.`离院方式`,
 mr.`医嘱转院社区或乡镇卫生院名称`,
 mr.`住院总费用`,
 mr.`住院总费用其中自付金额`,
 mr.`created_at`,
 mr.`updated_at`,
 mr.`is_deleted`,
 mr.`org_id`
 
 , dx.c1 AS `出院其他诊断编码1`
 , dx.n1 AS `出院其他诊断名称1`
 , dx.g1 AS `出院其他诊断入院病情1`
 , dx.d1 AS `其他诊断出院情况1`
 , dx.c2 AS `出院其他诊断编码2`
 , dx.n2 AS `出院其他诊断名称2`
 , dx.g2 AS `出院其他诊断入院病情2`
 , dx.d2 AS `其他诊断出院情况2`
 , dx.c3 AS `出院其他诊断编码3`
 , dx.n3 AS `出院其他诊断名称3`
 , dx.g3 AS `出院其他诊断入院病情3`
 , dx.d3 AS `其他诊断出院情况3`
 , dx.c4 AS `出院其他诊断编码4`
 , dx.n4 AS `出院其他诊断名称4`
 , dx.g4 AS `出院其他诊断入院病情4`
 , dx.d4 AS `其他诊断出院情况4`
 , dx.c5 AS `出院其他诊断编码5`
 , dx.n5 AS `出院其他诊断名称5`
 , dx.g5 AS `出院其他诊断入院病情5`
 , dx.d5 AS `其他诊断出院情况5`
 , dx.c6 AS `出院其他诊断编码6`
 , dx.n6 AS `出院其他诊断名称6`
 , dx.g6 AS `出院其他诊断入院病情6`
 , dx.d6 AS `其他诊断出院情况6`
 , dx.c7 AS `出院其他诊断编码7`
 , dx.n7 AS `出院其他诊断名称7`
 , dx.g7 AS `出院其他诊断入院病情7`
 , dx.d7 AS `其他诊断出院情况7`
 , dx.c8 AS `出院其他诊断编码8`
 , dx.n8 AS `出院其他诊断名称8`
 , dx.g8 AS `出院其他诊断入院病情8`
 , dx.d8 AS `其他诊断出院情况8`
 , dx.c9 AS `出院其他诊断编码9`
 , dx.n9 AS `出院其他诊断名称9`
 , dx.g9 AS `出院其他诊断入院病情9`
 , dx.d9 AS `其他诊断出院情况9`
 , dx.c10 AS `出院其他诊断编码10`
 , dx.n10 AS `出院其他诊断名称10`
 , dx.g10 AS `出院其他诊断入院病情10`
 , dx.d10 AS `其他诊断出院情况10`
 , dx.c11 AS `出院其他诊断编码11`
 , dx.n11 AS `出院其他诊断名称11`
 , dx.g11 AS `出院其他诊断入院病情11`
 , dx.d11 AS `其他诊断出院情况11`
 , dx.c12 AS `出院其他诊断编码12`
 , dx.n12 AS `出院其他诊断名称12`
 , dx.g12 AS `出院其他诊断入院病情12`
 , dx.d12 AS `其他诊断出院情况12`
 , dx.c13 AS `出院其他诊断编码13`
 , dx.n13 AS `出院其他诊断名称13`
 , dx.g13 AS `出院其他诊断入院病情13`
 , dx.d13 AS `其他诊断出院情况13`
 , dx.c14 AS `出院其他诊断编码14`
 , dx.n14 AS `出院其他诊断名称14`
 , dx.g14 AS `出院其他诊断入院病情14`
 , dx.d14 AS `其他诊断出院情况14`
 , dx.c15 AS `出院其他诊断编码15`
 , dx.n15 AS `出院其他诊断名称15`
 , dx.g15 AS `出院其他诊断入院病情15`
 , dx.d15 AS `其他诊断出院情况15`
 , dx.c16 AS `出院其他诊断编码16`
 , dx.n16 AS `出院其他诊断名称16`
 , dx.g16 AS `出院其他诊断入院病情16`
 , dx.d16 AS `其他诊断出院情况16`
 , dx.c17 AS `出院其他诊断编码17`
 , dx.n17 AS `出院其他诊断名称17`
 , dx.g17 AS `出院其他诊断入院病情17`
 , dx.d17 AS `其他诊断出院情况17`
 , dx.c18 AS `出院其他诊断编码18`
 , dx.n18 AS `出院其他诊断名称18`
 , dx.g18 AS `出院其他诊断入院病情18`
 , dx.d18 AS `其他诊断出院情况18`
 , dx.c19 AS `出院其他诊断编码19`
 , dx.n19 AS `出院其他诊断名称19`
 , dx.g19 AS `出院其他诊断入院病情19`
 , dx.d19 AS `其他诊断出院情况19`
 , dx.c20 AS `出院其他诊断编码20`
 , dx.n20 AS `出院其他诊断名称20`
 , dx.g20 AS `出院其他诊断入院病情20`
 , dx.d20 AS `其他诊断出院情况20`
 , dx.c21 AS `出院其他诊断编码21`
 , dx.n21 AS `出院其他诊断名称21`
 , dx.g21 AS `出院其他诊断入院病情21`
 , dx.d21 AS `其他诊断出院情况21`
 , dx.c22 AS `出院其他诊断编码22`
 , dx.n22 AS `出院其他诊断名称22`
 , dx.g22 AS `出院其他诊断入院病情22`
 , dx.d22 AS `其他诊断出院情况22`
 , dx.c23 AS `出院其他诊断编码23`
 , dx.n23 AS `出院其他诊断名称23`
 , dx.g23 AS `出院其他诊断入院病情23`
 , dx.d23 AS `其他诊断出院情况23`
 , dx.c24 AS `出院其他诊断编码24`
 , dx.n24 AS `出院其他诊断名称24`
 , dx.g24 AS `出院其他诊断入院病情24`
 , dx.d24 AS `其他诊断出院情况24`
 , dx.c25 AS `出院其他诊断编码25`
 , dx.n25 AS `出院其他诊断名称25`
 , dx.g25 AS `出院其他诊断入院病情25`
 , dx.d25 AS `其他诊断出院情况25`
 , dx.c26 AS `出院其他诊断编码26`
 , dx.n26 AS `出院其他诊断名称26`
 , dx.g26 AS `出院其他诊断入院病情26`
 , dx.d26 AS `其他诊断出院情况26`
 , dx.c27 AS `出院其他诊断编码27`
 , dx.n27 AS `出院其他诊断名称27`
 , dx.g27 AS `出院其他诊断入院病情27`
 , dx.d27 AS `其他诊断出院情况27`
 , dx.c28 AS `出院其他诊断编码28`
 , dx.n28 AS `出院其他诊断名称28`
 , dx.g28 AS `出院其他诊断入院病情28`
 , dx.d28 AS `其他诊断出院情况28`
 , dx.c29 AS `出院其他诊断编码29`
 , dx.n29 AS `出院其他诊断名称29`
 , dx.g29 AS `出院其他诊断入院病情29`
 , dx.d29 AS `其他诊断出院情况29`
 , dx.c30 AS `出院其他诊断编码30`
 , dx.n30 AS `出院其他诊断名称30`
 , dx.g30 AS `出院其他诊断入院病情30`
 , dx.d30 AS `其他诊断出院情况30`
 , dx.c31 AS `出院其他诊断编码31`
 , dx.n31 AS `出院其他诊断名称31`
 , dx.g31 AS `出院其他诊断入院病情31`
 , dx.d31 AS `其他诊断出院情况31`
 , dx.c32 AS `出院其他诊断编码32`
 , dx.n32 AS `出院其他诊断名称32`
 , dx.g32 AS `出院其他诊断入院病情32`
 , dx.d32 AS `其他诊断出院情况32`
 , dx.c33 AS `出院其他诊断编码33`
 , dx.n33 AS `出院其他诊断名称33`
 , dx.g33 AS `出院其他诊断入院病情33`
 , dx.d33 AS `其他诊断出院情况33`
 , dx.c34 AS `出院其他诊断编码34`
 , dx.n34 AS `出院其他诊断名称34`
 , dx.g34 AS `出院其他诊断入院病情34`
 , dx.d34 AS `其他诊断出院情况34`
 , dx.c35 AS `出院其他诊断编码35`
 , dx.n35 AS `出院其他诊断名称35`
 , dx.g35 AS `出院其他诊断入院病情35`
 , dx.d35 AS `其他诊断出院情况35`
 , dx.c36 AS `出院其他诊断编码36`
 , dx.n36 AS `出院其他诊断名称36`
 , dx.g36 AS `出院其他诊断入院病情36`
 , dx.d36 AS `其他诊断出院情况36`
 , dx.c37 AS `出院其他诊断编码37`
 , dx.n37 AS `出院其他诊断名称37`
 , dx.g37 AS `出院其他诊断入院病情37`
 , dx.d37 AS `其他诊断出院情况37`
 , dx.c38 AS `出院其他诊断编码38`
 , dx.n38 AS `出院其他诊断名称38`
 , dx.g38 AS `出院其他诊断入院病情38`
 , dx.d38 AS `其他诊断出院情况38`
 , dx.c39 AS `出院其他诊断编码39`
 , dx.n39 AS `出院其他诊断名称39`
 , dx.g39 AS `出院其他诊断入院病情39`
 , dx.d39 AS `其他诊断出院情况39`
 , dx.c40 AS `出院其他诊断编码40`
 , dx.n40 AS `出院其他诊断名称40`
 , dx.g40 AS `出院其他诊断入院病情40`
 , dx.d40 AS `其他诊断出院情况40`
 
 , om.oper_code AS `主要手术操作编码`
 , om.oper_name AS `主要手术操作名称`
 , om.oper_date AS `主要手术操作日期`
 , om.oper_level AS `主要手术操作级别`
 , om.duration_min AS `主要手术持续时间`
 , om.surgeon AS `主要手术操作术者`
 , om.assistant1 AS `主要手术操作Ⅰ助`
 , om.assistant2 AS `主要手术操作Ⅱ助`
 , om.incision_healing AS `主要手术操作切口愈合等级`
 , om.anesthesia AS `主要手术操作麻醉方式`
 , om.anesthesia_grade AS `主要手术麻醉分级`
 , om.anesthetist AS `主要手术操作麻醉医师`
 
 , oo.x1_oper_code AS `其他手术操作编码1`
 , oo.x1_oper_name AS `其他手术操作名称1`
 , oo.x1_oper_date AS `其他手术操作日期1`
 , oo.x1_oper_level AS `其他手术操作级别1`
 , oo.x1_duration_min AS `其他手术持续时间1`
 , oo.x1_surgeon AS `其他手术操作术者1`
 , oo.x1_assistant1 AS `其他手术操作Ⅰ助1`
 , oo.x1_assistant2 AS `其他手术操作Ⅱ助1`
 , oo.x1_incision_healing AS `其他手术操作切口愈合等级1`
 , oo.x1_anesthesia AS `其他手术操作麻醉方式1`
 , oo.x1_anesthesia_grade AS `其他手术麻醉分级1`
 , oo.x1_anesthetist AS `其他手术操作麻醉医师1`
 , oo.x2_oper_code AS `其他手术操作编码2`
 , oo.x2_oper_name AS `其他手术操作名称2`
 , oo.x2_oper_date AS `其他手术操作日期2`
 , oo.x2_oper_level AS `其他手术操作级别2`
 , oo.x2_duration_min AS `其他手术持续时间2`
 , oo.x2_surgeon AS `其他手术操作术者2`
 , oo.x2_assistant1 AS `其他手术操作Ⅰ助2`
 , oo.x2_assistant2 AS `其他手术操作Ⅱ助2`
 , oo.x2_incision_healing AS `其他手术操作切口愈合等级2`
 , oo.x2_anesthesia AS `其他手术操作麻醉方式2`
 , oo.x2_anesthesia_grade AS `其他手术麻醉分级2`
 , oo.x2_anesthetist AS `其他手术操作麻醉医师2`
 , oo.x3_oper_code AS `其他手术操作编码3`
 , oo.x3_oper_name AS `其他手术操作名称3`
 , oo.x3_oper_date AS `其他手术操作日期3`
 , oo.x3_oper_level AS `其他手术操作级别3`
 , oo.x3_duration_min AS `其他手术持续时间3`
 , oo.x3_surgeon AS `其他手术操作术者3`
 , oo.x3_assistant1 AS `其他手术操作Ⅰ助3`
 , oo.x3_assistant2 AS `其他手术操作Ⅱ助3`
 , oo.x3_incision_healing AS `其他手术操作切口愈合等级3`
 , oo.x3_anesthesia AS `其他手术操作麻醉方式3`
 , oo.x3_anesthesia_grade AS `其他手术麻醉分级3`
 , oo.x3_anesthetist AS `其他手术操作麻醉医师3`
 , oo.x4_oper_code AS `其他手术操作编码4`
 , oo.x4_oper_name AS `其他手术操作名称4`
 , oo.x4_oper_date AS `其他手术操作日期4`
 , oo.x4_oper_level AS `其他手术操作级别4`
 , oo.x4_duration_min AS `其他手术持续时间4`
 , oo.x4_surgeon AS `其他手术操作术者4`
 , oo.x4_assistant1 AS `其他手术操作Ⅰ助4`
 , oo.x4_assistant2 AS `其他手术操作Ⅱ助4`
 , oo.x4_incision_healing AS `其他手术操作切口愈合等级4`
 , oo.x4_anesthesia AS `其他手术操作麻醉方式4`
 , oo.x4_anesthesia_grade AS `其他手术麻醉分级4`
 , oo.x4_anesthetist AS `其他手术操作麻醉医师4`
 , oo.x5_oper_code AS `其他手术操作编码5`
 , oo.x5_oper_name AS `其他手术操作名称5`
 , oo.x5_oper_date AS `其他手术操作日期5`
 , oo.x5_oper_level AS `其他手术操作级别5`
 , oo.x5_duration_min AS `其他手术持续时间5`
 , oo.x5_surgeon AS `其他手术操作术者5`
 , oo.x5_assistant1 AS `其他手术操作Ⅰ助5`
 , oo.x5_assistant2 AS `其他手术操作Ⅱ助5`
 , oo.x5_incision_healing AS `其他手术操作切口愈合等级5`
 , oo.x5_anesthesia AS `其他手术操作麻醉方式5`
 , oo.x5_anesthesia_grade AS `其他手术麻醉分级5`
 , oo.x5_anesthetist AS `其他手术操作麻醉医师5`
 , oo.x6_oper_code AS `其他手术操作编码6`
 , oo.x6_oper_name AS `其他手术操作名称6`
 , oo.x6_oper_date AS `其他手术操作日期6`
 , oo.x6_oper_level AS `其他手术操作级别6`
 , oo.x6_duration_min AS `其他手术持续时间6`
 , oo.x6_surgeon AS `其他手术操作术者6`
 , oo.x6_assistant1 AS `其他手术操作Ⅰ助6`
 , oo.x6_assistant2 AS `其他手术操作Ⅱ助6`
 , oo.x6_incision_healing AS `其他手术操作切口愈合等级6`
 , oo.x6_anesthesia AS `其他手术操作麻醉方式6`
 , oo.x6_anesthesia_grade AS `其他手术麻醉分级6`
 , oo.x6_anesthetist AS `其他手术操作麻醉医师6`
 , oo.x7_oper_code AS `其他手术操作编码7`
 , oo.x7_oper_name AS `其他手术操作名称7`
 , oo.x7_oper_date AS `其他手术操作日期7`
 , oo.x7_oper_level AS `其他手术操作级别7`
 , oo.x7_duration_min AS `其他手术持续时间7`
 , oo.x7_surgeon AS `其他手术操作术者7`
 , oo.x7_assistant1 AS `其他手术操作Ⅰ助7`
 , oo.x7_assistant2 AS `其他手术操作Ⅱ助7`
 , oo.x7_incision_healing AS `其他手术操作切口愈合等级7`
 , oo.x7_anesthesia AS `其他手术操作麻醉方式7`
 , oo.x7_anesthesia_grade AS `其他手术麻醉分级7`
 , oo.x7_anesthetist AS `其他手术操作麻醉医师7`
 , oo.x8_oper_code AS `其他手术操作编码8`
 , oo.x8_oper_name AS `其他手术操作名称8`
 , oo.x8_oper_date AS `其他手术操作日期8`
 , oo.x8_oper_level AS `其他手术操作级别8`
 , oo.x8_duration_min AS `其他手术持续时间8`
 , oo.x8_surgeon AS `其他手术操作术者8`
 , oo.x8_assistant1 AS `其他手术操作Ⅰ助8`
 , oo.x8_assistant2 AS `其他手术操作Ⅱ助8`
 , oo.x8_incision_healing AS `其他手术操作切口愈合等级8`
 , oo.x8_anesthesia AS `其他手术操作麻醉方式8`
 , oo.x8_anesthesia_grade AS `其他手术麻醉分级8`
 , oo.x8_anesthetist AS `其他手术操作麻醉医师8`
 , oo.x9_oper_code AS `其他手术操作编码9`
 , oo.x9_oper_name AS `其他手术操作名称9`
 , oo.x9_oper_date AS `其他手术操作日期9`
 , oo.x9_oper_level AS `其他手术操作级别9`
 , oo.x9_duration_min AS `其他手术持续时间9`
 , oo.x9_surgeon AS `其他手术操作术者9`
 , oo.x9_assistant1 AS `其他手术操作Ⅰ助9`
 , oo.x9_assistant2 AS `其他手术操作Ⅱ助9`
 , oo.x9_incision_healing AS `其他手术操作切口愈合等级9`
 , oo.x9_anesthesia AS `其他手术操作麻醉方式9`
 , oo.x9_anesthesia_grade AS `其他手术麻醉分级9`
 , oo.x9_anesthetist AS `其他手术操作麻醉医师9`
 , oo.x10_oper_code AS `其他手术操作编码10`
 , oo.x10_oper_name AS `其他手术操作名称10`
 , oo.x10_oper_date AS `其他手术操作日期10`
 , oo.x10_oper_level AS `其他手术操作级别10`
 , oo.x10_duration_min AS `其他手术持续时间10`
 , oo.x10_surgeon AS `其他手术操作术者10`
 , oo.x10_assistant1 AS `其他手术操作Ⅰ助10`
 , oo.x10_assistant2 AS `其他手术操作Ⅱ助10`
 , oo.x10_incision_healing AS `其他手术操作切口愈合等级10`
 , oo.x10_anesthesia AS `其他手术操作麻醉方式10`
 , oo.x10_anesthesia_grade AS `其他手术麻醉分级10`
 , oo.x10_anesthetist AS `其他手术操作麻醉医师10`
 , oo.x11_oper_code AS `其他手术操作编码11`
 , oo.x11_oper_name AS `其他手术操作名称11`
 , oo.x11_oper_date AS `其他手术操作日期11`
 , oo.x11_oper_level AS `其他手术操作级别11`
 , oo.x11_duration_min AS `其他手术持续时间11`
 , oo.x11_surgeon AS `其他手术操作术者11`
 , oo.x11_assistant1 AS `其他手术操作Ⅰ助11`
 , oo.x11_assistant2 AS `其他手术操作Ⅱ助11`
 , oo.x11_incision_healing AS `其他手术操作切口愈合等级11`
 , oo.x11_anesthesia AS `其他手术操作麻醉方式11`
 , oo.x11_anesthesia_grade AS `其他手术麻醉分级11`
 , oo.x11_anesthetist AS `其他手术操作麻醉医师11`
 , oo.x12_oper_code AS `其他手术操作编码12`
 , oo.x12_oper_name AS `其他手术操作名称12`
 , oo.x12_oper_date AS `其他手术操作日期12`
 , oo.x12_oper_level AS `其他手术操作级别12`
 , oo.x12_duration_min AS `其他手术持续时间12`
 , oo.x12_surgeon AS `其他手术操作术者12`
 , oo.x12_assistant1 AS `其他手术操作Ⅰ助12`
 , oo.x12_assistant2 AS `其他手术操作Ⅱ助12`
 , oo.x12_incision_healing AS `其他手术操作切口愈合等级12`
 , oo.x12_anesthesia AS `其他手术操作麻醉方式12`
 , oo.x12_anesthesia_grade AS `其他手术麻醉分级12`
 , oo.x12_anesthetist AS `其他手术操作麻醉医师12`
 , oo.x13_oper_code AS `其他手术操作编码13`
 , oo.x13_oper_name AS `其他手术操作名称13`
 , oo.x13_oper_date AS `其他手术操作日期13`
 , oo.x13_oper_level AS `其他手术操作级别13`
 , oo.x13_duration_min AS `其他手术持续时间13`
 , oo.x13_surgeon AS `其他手术操作术者13`
 , oo.x13_assistant1 AS `其他手术操作Ⅰ助13`
 , oo.x13_assistant2 AS `其他手术操作Ⅱ助13`
 , oo.x13_incision_healing AS `其他手术操作切口愈合等级13`
 , oo.x13_anesthesia AS `其他手术操作麻醉方式13`
 , oo.x13_anesthesia_grade AS `其他手术麻醉分级13`
 , oo.x13_anesthetist AS `其他手术操作麻醉医师13`
 , oo.x14_oper_code AS `其他手术操作编码14`
 , oo.x14_oper_name AS `其他手术操作名称14`
 , oo.x14_oper_date AS `其他手术操作日期14`
 , oo.x14_oper_level AS `其他手术操作级别14`
 , oo.x14_duration_min AS `其他手术持续时间14`
 , oo.x14_surgeon AS `其他手术操作术者14`
 , oo.x14_assistant1 AS `其他手术操作Ⅰ助14`
 , oo.x14_assistant2 AS `其他手术操作Ⅱ助14`
 , oo.x14_incision_healing AS `其他手术操作切口愈合等级14`
 , oo.x14_anesthesia AS `其他手术操作麻醉方式14`
 , oo.x14_anesthesia_grade AS `其他手术麻醉分级14`
 , oo.x14_anesthetist AS `其他手术操作麻醉医师14`
 , oo.x15_oper_code AS `其他手术操作编码15`
 , oo.x15_oper_name AS `其他手术操作名称15`
 , oo.x15_oper_date AS `其他手术操作日期15`
 , oo.x15_oper_level AS `其他手术操作级别15`
 , oo.x15_duration_min AS `其他手术持续时间15`
 , oo.x15_surgeon AS `其他手术操作术者15`
 , oo.x15_assistant1 AS `其他手术操作Ⅰ助15`
 , oo.x15_assistant2 AS `其他手术操作Ⅱ助15`
 , oo.x15_incision_healing AS `其他手术操作切口愈合等级15`
 , oo.x15_anesthesia AS `其他手术操作麻醉方式15`
 , oo.x15_anesthesia_grade AS `其他手术麻醉分级15`
 , oo.x15_anesthetist AS `其他手术操作麻醉医师15`
 , oo.x16_oper_code AS `其他手术操作编码16`
 , oo.x16_oper_name AS `其他手术操作名称16`
 , oo.x16_oper_date AS `其他手术操作日期16`
 , oo.x16_oper_level AS `其他手术操作级别16`
 , oo.x16_duration_min AS `其他手术持续时间16`
 , oo.x16_surgeon AS `其他手术操作术者16`
 , oo.x16_assistant1 AS `其他手术操作Ⅰ助16`
 , oo.x16_assistant2 AS `其他手术操作Ⅱ助16`
 , oo.x16_incision_healing AS `其他手术操作切口愈合等级16`
 , oo.x16_anesthesia AS `其他手术操作麻醉方式16`
 , oo.x16_anesthesia_grade AS `其他手术麻醉分级16`
 , oo.x16_anesthetist AS `其他手术操作麻醉医师16`
 , oo.x17_oper_code AS `其他手术操作编码17`
 , oo.x17_oper_name AS `其他手术操作名称17`
 , oo.x17_oper_date AS `其他手术操作日期17`
 , oo.x17_oper_level AS `其他手术操作级别17`
 , oo.x17_duration_min AS `其他手术持续时间17`
 , oo.x17_surgeon AS `其他手术操作术者17`
 , oo.x17_assistant1 AS `其他手术操作Ⅰ助17`
 , oo.x17_assistant2 AS `其他手术操作Ⅱ助17`
 , oo.x17_incision_healing AS `其他手术操作切口愈合等级17`
 , oo.x17_anesthesia AS `其他手术操作麻醉方式17`
 , oo.x17_anesthesia_grade AS `其他手术麻醉分级17`
 , oo.x17_anesthetist AS `其他手术操作麻醉医师17`
 , oo.x18_oper_code AS `其他手术操作编码18`
 , oo.x18_oper_name AS `其他手术操作名称18`
 , oo.x18_oper_date AS `其他手术操作日期18`
 , oo.x18_oper_level AS `其他手术操作级别18`
 , oo.x18_duration_min AS `其他手术持续时间18`
 , oo.x18_surgeon AS `其他手术操作术者18`
 , oo.x18_assistant1 AS `其他手术操作Ⅰ助18`
 , oo.x18_assistant2 AS `其他手术操作Ⅱ助18`
 , oo.x18_incision_healing AS `其他手术操作切口愈合等级18`
 , oo.x18_anesthesia AS `其他手术操作麻醉方式18`
 , oo.x18_anesthesia_grade AS `其他手术麻醉分级18`
 , oo.x18_anesthetist AS `其他手术操作麻醉医师18`
 , oo.x19_oper_code AS `其他手术操作编码19`
 , oo.x19_oper_name AS `其他手术操作名称19`
 , oo.x19_oper_date AS `其他手术操作日期19`
 , oo.x19_oper_level AS `其他手术操作级别19`
 , oo.x19_duration_min AS `其他手术持续时间19`
 , oo.x19_surgeon AS `其他手术操作术者19`
 , oo.x19_assistant1 AS `其他手术操作Ⅰ助19`
 , oo.x19_assistant2 AS `其他手术操作Ⅱ助19`
 , oo.x19_incision_healing AS `其他手术操作切口愈合等级19`
 , oo.x19_anesthesia AS `其他手术操作麻醉方式19`
 , oo.x19_anesthesia_grade AS `其他手术麻醉分级19`
 , oo.x19_anesthetist AS `其他手术操作麻醉医师19`
 , oo.x20_oper_code AS `其他手术操作编码20`
 , oo.x20_oper_name AS `其他手术操作名称20`
 , oo.x20_oper_date AS `其他手术操作日期20`
 , oo.x20_oper_level AS `其他手术操作级别20`
 , oo.x20_duration_min AS `其他手术持续时间20`
 , oo.x20_surgeon AS `其他手术操作术者20`
 , oo.x20_assistant1 AS `其他手术操作Ⅰ助20`
 , oo.x20_assistant2 AS `其他手术操作Ⅱ助20`
 , oo.x20_incision_healing AS `其他手术操作切口愈合等级20`
 , oo.x20_anesthesia AS `其他手术操作麻醉方式20`
 , oo.x20_anesthesia_grade AS `其他手术麻醉分级20`
 , oo.x20_anesthetist AS `其他手术操作麻醉医师20`
 , oo.x21_oper_code AS `其他手术操作编码21`
 , oo.x21_oper_name AS `其他手术操作名称21`
 , oo.x21_oper_date AS `其他手术操作日期21`
 , oo.x21_oper_level AS `其他手术操作级别21`
 , oo.x21_duration_min AS `其他手术持续时间21`
 , oo.x21_surgeon AS `其他手术操作术者21`
 , oo.x21_assistant1 AS `其他手术操作Ⅰ助21`
 , oo.x21_assistant2 AS `其他手术操作Ⅱ助21`
 , oo.x21_incision_healing AS `其他手术操作切口愈合等级21`
 , oo.x21_anesthesia AS `其他手术操作麻醉方式21`
 , oo.x21_anesthesia_grade AS `其他手术麻醉分级21`
 , oo.x21_anesthetist AS `其他手术操作麻醉医师21`
 , oo.x22_oper_code AS `其他手术操作编码22`
 , oo.x22_oper_name AS `其他手术操作名称22`
 , oo.x22_oper_date AS `其他手术操作日期22`
 , oo.x22_oper_level AS `其他手术操作级别22`
 , oo.x22_duration_min AS `其他手术持续时间22`
 , oo.x22_surgeon AS `其他手术操作术者22`
 , oo.x22_assistant1 AS `其他手术操作Ⅰ助22`
 , oo.x22_assistant2 AS `其他手术操作Ⅱ助22`
 , oo.x22_incision_healing AS `其他手术操作切口愈合等级22`
 , oo.x22_anesthesia AS `其他手术操作麻醉方式22`
 , oo.x22_anesthesia_grade AS `其他手术麻醉分级22`
 , oo.x22_anesthetist AS `其他手术操作麻醉医师22`
 , oo.x23_oper_code AS `其他手术操作编码23`
 , oo.x23_oper_name AS `其他手术操作名称23`
 , oo.x23_oper_date AS `其他手术操作日期23`
 , oo.x23_oper_level AS `其他手术操作级别23`
 , oo.x23_duration_min AS `其他手术持续时间23`
 , oo.x23_surgeon AS `其他手术操作术者23`
 , oo.x23_assistant1 AS `其他手术操作Ⅰ助23`
 , oo.x23_assistant2 AS `其他手术操作Ⅱ助23`
 , oo.x23_incision_healing AS `其他手术操作切口愈合等级23`
 , oo.x23_anesthesia AS `其他手术操作麻醉方式23`
 , oo.x23_anesthesia_grade AS `其他手术麻醉分级23`
 , oo.x23_anesthetist AS `其他手术操作麻醉医师23`
 , oo.x24_oper_code AS `其他手术操作编码24`
 , oo.x24_oper_name AS `其他手术操作名称24`
 , oo.x24_oper_date AS `其他手术操作日期24`
 , oo.x24_oper_level AS `其他手术操作级别24`
 , oo.x24_duration_min AS `其他手术持续时间24`
 , oo.x24_surgeon AS `其他手术操作术者24`
 , oo.x24_assistant1 AS `其他手术操作Ⅰ助24`
 , oo.x24_assistant2 AS `其他手术操作Ⅱ助24`
 , oo.x24_incision_healing AS `其他手术操作切口愈合等级24`
 , oo.x24_anesthesia AS `其他手术操作麻醉方式24`
 , oo.x24_anesthesia_grade AS `其他手术麻醉分级24`
 , oo.x24_anesthetist AS `其他手术操作麻醉医师24`
 , oo.x25_oper_code AS `其他手术操作编码25`
 , oo.x25_oper_name AS `其他手术操作名称25`
 , oo.x25_oper_date AS `其他手术操作日期25`
 , oo.x25_oper_level AS `其他手术操作级别25`
 , oo.x25_duration_min AS `其他手术持续时间25`
 , oo.x25_surgeon AS `其他手术操作术者25`
 , oo.x25_assistant1 AS `其他手术操作Ⅰ助25`
 , oo.x25_assistant2 AS `其他手术操作Ⅱ助25`
 , oo.x25_incision_healing AS `其他手术操作切口愈合等级25`
 , oo.x25_anesthesia AS `其他手术操作麻醉方式25`
 , oo.x25_anesthesia_grade AS `其他手术麻醉分级25`
 , oo.x25_anesthetist AS `其他手术操作麻醉医师25`
 , oo.x26_oper_code AS `其他手术操作编码26`
 , oo.x26_oper_name AS `其他手术操作名称26`
 , oo.x26_oper_date AS `其他手术操作日期26`
 , oo.x26_oper_level AS `其他手术操作级别26`
 , oo.x26_duration_min AS `其他手术持续时间26`
 , oo.x26_surgeon AS `其他手术操作术者26`
 , oo.x26_assistant1 AS `其他手术操作Ⅰ助26`
 , oo.x26_assistant2 AS `其他手术操作Ⅱ助26`
 , oo.x26_incision_healing AS `其他手术操作切口愈合等级26`
 , oo.x26_anesthesia AS `其他手术操作麻醉方式26`
 , oo.x26_anesthesia_grade AS `其他手术麻醉分级26`
 , oo.x26_anesthetist AS `其他手术操作麻醉医师26`
 , oo.x27_oper_code AS `其他手术操作编码27`
 , oo.x27_oper_name AS `其他手术操作名称27`
 , oo.x27_oper_date AS `其他手术操作日期27`
 , oo.x27_oper_level AS `其他手术操作级别27`
 , oo.x27_duration_min AS `其他手术持续时间27`
 , oo.x27_surgeon AS `其他手术操作术者27`
 , oo.x27_assistant1 AS `其他手术操作Ⅰ助27`
 , oo.x27_assistant2 AS `其他手术操作Ⅱ助27`
 , oo.x27_incision_healing AS `其他手术操作切口愈合等级27`
 , oo.x27_anesthesia AS `其他手术操作麻醉方式27`
 , oo.x27_anesthesia_grade AS `其他手术麻醉分级27`
 , oo.x27_anesthetist AS `其他手术操作麻醉医师27`
 , oo.x28_oper_code AS `其他手术操作编码28`
 , oo.x28_oper_name AS `其他手术操作名称28`
 , oo.x28_oper_date AS `其他手术操作日期28`
 , oo.x28_oper_level AS `其他手术操作级别28`
 , oo.x28_duration_min AS `其他手术持续时间28`
 , oo.x28_surgeon AS `其他手术操作术者28`
 , oo.x28_assistant1 AS `其他手术操作Ⅰ助28`
 , oo.x28_assistant2 AS `其他手术操作Ⅱ助28`
 , oo.x28_incision_healing AS `其他手术操作切口愈合等级28`
 , oo.x28_anesthesia AS `其他手术操作麻醉方式28`
 , oo.x28_anesthesia_grade AS `其他手术麻醉分级28`
 , oo.x28_anesthetist AS `其他手术操作麻醉医师28`
 , oo.x29_oper_code AS `其他手术操作编码29`
 , oo.x29_oper_name AS `其他手术操作名称29`
 , oo.x29_oper_date AS `其他手术操作日期29`
 , oo.x29_oper_level AS `其他手术操作级别29`
 , oo.x29_duration_min AS `其他手术持续时间29`
 , oo.x29_surgeon AS `其他手术操作术者29`
 , oo.x29_assistant1 AS `其他手术操作Ⅰ助29`
 , oo.x29_assistant2 AS `其他手术操作Ⅱ助29`
 , oo.x29_incision_healing AS `其他手术操作切口愈合等级29`
 , oo.x29_anesthesia AS `其他手术操作麻醉方式29`
 , oo.x29_anesthesia_grade AS `其他手术麻醉分级29`
 , oo.x29_anesthetist AS `其他手术操作麻醉医师29`
 , oo.x30_oper_code AS `其他手术操作编码30`
 , oo.x30_oper_name AS `其他手术操作名称30`
 , oo.x30_oper_date AS `其他手术操作日期30`
 , oo.x30_oper_level AS `其他手术操作级别30`
 , oo.x30_duration_min AS `其他手术持续时间30`
 , oo.x30_surgeon AS `其他手术操作术者30`
 , oo.x30_assistant1 AS `其他手术操作Ⅰ助30`
 , oo.x30_assistant2 AS `其他手术操作Ⅱ助30`
 , oo.x30_incision_healing AS `其他手术操作切口愈合等级30`
 , oo.x30_anesthesia AS `其他手术操作麻醉方式30`
 , oo.x30_anesthesia_grade AS `其他手术麻醉分级30`
 , oo.x30_anesthetist AS `其他手术操作麻醉医师30`
 , oo.x31_oper_code AS `其他手术操作编码31`
 , oo.x31_oper_name AS `其他手术操作名称31`
 , oo.x31_oper_date AS `其他手术操作日期31`
 , oo.x31_oper_level AS `其他手术操作级别31`
 , oo.x31_duration_min AS `其他手术持续时间31`
 , oo.x31_surgeon AS `其他手术操作术者31`
 , oo.x31_assistant1 AS `其他手术操作Ⅰ助31`
 , oo.x31_assistant2 AS `其他手术操作Ⅱ助31`
 , oo.x31_incision_healing AS `其他手术操作切口愈合等级31`
 , oo.x31_anesthesia AS `其他手术操作麻醉方式31`
 , oo.x31_anesthesia_grade AS `其他手术麻醉分级31`
 , oo.x31_anesthetist AS `其他手术操作麻醉医师31`
 , oo.x32_oper_code AS `其他手术操作编码32`
 , oo.x32_oper_name AS `其他手术操作名称32`
 , oo.x32_oper_date AS `其他手术操作日期32`
 , oo.x32_oper_level AS `其他手术操作级别32`
 , oo.x32_duration_min AS `其他手术持续时间32`
 , oo.x32_surgeon AS `其他手术操作术者32`
 , oo.x32_assistant1 AS `其他手术操作Ⅰ助32`
 , oo.x32_assistant2 AS `其他手术操作Ⅱ助32`
 , oo.x32_incision_healing AS `其他手术操作切口愈合等级32`
 , oo.x32_anesthesia AS `其他手术操作麻醉方式32`
 , oo.x32_anesthesia_grade AS `其他手术麻醉分级32`
 , oo.x32_anesthetist AS `其他手术操作麻醉医师32`
 , oo.x33_oper_code AS `其他手术操作编码33`
 , oo.x33_oper_name AS `其他手术操作名称33`
 , oo.x33_oper_date AS `其他手术操作日期33`
 , oo.x33_oper_level AS `其他手术操作级别33`
 , oo.x33_duration_min AS `其他手术持续时间33`
 , oo.x33_surgeon AS `其他手术操作术者33`
 , oo.x33_assistant1 AS `其他手术操作Ⅰ助33`
 , oo.x33_assistant2 AS `其他手术操作Ⅱ助33`
 , oo.x33_incision_healing AS `其他手术操作切口愈合等级33`
 , oo.x33_anesthesia AS `其他手术操作麻醉方式33`
 , oo.x33_anesthesia_grade AS `其他手术麻醉分级33`
 , oo.x33_anesthetist AS `其他手术操作麻醉医师33`
 , oo.x34_oper_code AS `其他手术操作编码34`
 , oo.x34_oper_name AS `其他手术操作名称34`
 , oo.x34_oper_date AS `其他手术操作日期34`
 , oo.x34_oper_level AS `其他手术操作级别34`
 , oo.x34_duration_min AS `其他手术持续时间34`
 , oo.x34_surgeon AS `其他手术操作术者34`
 , oo.x34_assistant1 AS `其他手术操作Ⅰ助34`
 , oo.x34_assistant2 AS `其他手术操作Ⅱ助34`
 , oo.x34_incision_healing AS `其他手术操作切口愈合等级34`
 , oo.x34_anesthesia AS `其他手术操作麻醉方式34`
 , oo.x34_anesthesia_grade AS `其他手术麻醉分级34`
 , oo.x34_anesthetist AS `其他手术操作麻醉医师34`
 , oo.x35_oper_code AS `其他手术操作编码35`
 , oo.x35_oper_name AS `其他手术操作名称35`
 , oo.x35_oper_date AS `其他手术操作日期35`
 , oo.x35_oper_level AS `其他手术操作级别35`
 , oo.x35_duration_min AS `其他手术持续时间35`
 , oo.x35_surgeon AS `其他手术操作术者35`
 , oo.x35_assistant1 AS `其他手术操作Ⅰ助35`
 , oo.x35_assistant2 AS `其他手术操作Ⅱ助35`
 , oo.x35_incision_healing AS `其他手术操作切口愈合等级35`
 , oo.x35_anesthesia AS `其他手术操作麻醉方式35`
 , oo.x35_anesthesia_grade AS `其他手术麻醉分级35`
 , oo.x35_anesthetist AS `其他手术操作麻醉医师35`
 , oo.x36_oper_code AS `其他手术操作编码36`
 , oo.x36_oper_name AS `其他手术操作名称36`
 , oo.x36_oper_date AS `其他手术操作日期36`
 , oo.x36_oper_level AS `其他手术操作级别36`
 , oo.x36_duration_min AS `其他手术持续时间36`
 , oo.x36_surgeon AS `其他手术操作术者36`
 , oo.x36_assistant1 AS `其他手术操作Ⅰ助36`
 , oo.x36_assistant2 AS `其他手术操作Ⅱ助36`
 , oo.x36_incision_healing AS `其他手术操作切口愈合等级36`
 , oo.x36_anesthesia AS `其他手术操作麻醉方式36`
 , oo.x36_anesthesia_grade AS `其他手术麻醉分级36`
 , oo.x36_anesthetist AS `其他手术操作麻醉医师36`
 , oo.x37_oper_code AS `其他手术操作编码37`
 , oo.x37_oper_name AS `其他手术操作名称37`
 , oo.x37_oper_date AS `其他手术操作日期37`
 , oo.x37_oper_level AS `其他手术操作级别37`
 , oo.x37_duration_min AS `其他手术持续时间37`
 , oo.x37_surgeon AS `其他手术操作术者37`
 , oo.x37_assistant1 AS `其他手术操作Ⅰ助37`
 , oo.x37_assistant2 AS `其他手术操作Ⅱ助37`
 , oo.x37_incision_healing AS `其他手术操作切口愈合等级37`
 , oo.x37_anesthesia AS `其他手术操作麻醉方式37`
 , oo.x37_anesthesia_grade AS `其他手术麻醉分级37`
 , oo.x37_anesthetist AS `其他手术操作麻醉医师37`
 , oo.x38_oper_code AS `其他手术操作编码38`
 , oo.x38_oper_name AS `其他手术操作名称38`
 , oo.x38_oper_date AS `其他手术操作日期38`
 , oo.x38_oper_level AS `其他手术操作级别38`
 , oo.x38_duration_min AS `其他手术持续时间38`
 , oo.x38_surgeon AS `其他手术操作术者38`
 , oo.x38_assistant1 AS `其他手术操作Ⅰ助38`
 , oo.x38_assistant2 AS `其他手术操作Ⅱ助38`
 , oo.x38_incision_healing AS `其他手术操作切口愈合等级38`
 , oo.x38_anesthesia AS `其他手术操作麻醉方式38`
 , oo.x38_anesthesia_grade AS `其他手术麻醉分级38`
 , oo.x38_anesthetist AS `其他手术作麻醉医师38`
 , oo.x39_oper_code AS `其他手术操作编码39`
 , oo.x39_oper_name AS `其他手术操作名称39`
 , oo.x39_oper_date AS `其他手术操作日期39`
 , oo.x39_oper_level AS `其他手术操作级别39`
 , oo.x39_duration_min AS `其他手术持续时间39`
 , oo.x39_surgeon AS `其他手术操作术者39`
 , oo.x39_assistant1 AS `其他手术操作Ⅰ助39`
 , oo.x39_assistant2 AS `其他手术操作Ⅱ助39`
 , oo.x39_incision_healing AS `其他手术操作切口愈合等级39`
 , oo.x39_anesthesia AS `其他手术操作麻醉方式39`
 , oo.x39_anesthesia_grade AS `其他手术麻醉分级39`
 , oo.x39_anesthetist AS `其他手术操作麻醉医师39`
 , oo.x40_oper_code AS `其他手术操作编码40`
 , oo.x40_oper_name AS `其他手术操作名称40`
 , oo.x40_oper_date AS `其他手术操作日期40`
 , oo.x40_oper_level AS `其他手术操作级别40`
 , oo.x40_duration_min AS `其他手术持续时间40`
 , oo.x40_surgeon AS `其他手术操作术者40`
 , oo.x40_assistant1 AS `其他手术操作Ⅰ助40`
 , oo.x40_assistant2 AS `其他手术操作Ⅱ助40`
 , oo.x40_incision_healing AS `其他手术操作切口愈合等级40`
 , oo.x40_anesthesia AS `其他手术操作麻醉方式40`
 , oo.x40_anesthesia_grade AS `其他手术麻醉分级40`
 , oo.x40_anesthetist AS `其他手术操作麻醉医师40`
 
 , f.f_01 AS `1.一般医疗服务费`
 , f.f_02 AS `2.一般治疗操作费`
 , f.f_03 AS `3.护理费`
 , f.f_04 AS `4.综合医疗服务类其他费用`
 , f.f_05 AS `5.病理诊断费`
 , f.f_06 AS `6.实验室诊断费`
 , f.f_07 AS `7.影像学诊断费`
 , f.f_08 AS `8.临床诊断项目费`
 , f.f_09 AS `9.非手术治疗项目费`
 , f.f_09a AS `其中：临床物理治疗费`
 , f.f_10 AS `10.手术治疗费`
 , f.f_10a AS `其中：麻醉费`
 , f.f_10b AS `其中：手术费`
 , f.f_11 AS `11.康复费`
 , f.f_12 AS `12.中医治疗费`
 , f.f_13 AS `13.西药费`
 , f.f_13a AS `其中：抗菌药物费`
 , f.f_14 AS `14.中成药费`
 , f.f_15 AS `15.中草药费`
 , f.f_16 AS `16.血费`
 , f.f_17 AS `17.白蛋白类制品费`
 , f.f_18 AS `18.球蛋白类制品费`
 , f.f_19 AS `19.凝血因子类制品费`
 , f.f_20 AS `20.细胞因子类制品费`
 , f.f_21 AS `21.检查用一次性医用材料费`
 , f.f_22 AS `22.治疗用一次性医用材料费`
 , f.f_23 AS `23.手术用一次性医用材料费`
 , f.f_24 AS `24.其他费：`
FROM drg.t_drg_mr mr
LEFT JOIN (
 SELECT mr_id,
 MAX(CASE WHEN seq=1 THEN dx_code END) AS c1,
 MAX(CASE WHEN seq=1 THEN dx_name END) AS n1,
 MAX(CASE WHEN seq=1 THEN admission_condition END) AS g1,
 MAX(CASE WHEN seq=1 THEN discharge_condition END) AS d1,
 MAX(CASE WHEN seq=2 THEN dx_code END) AS c2,
 MAX(CASE WHEN seq=2 THEN dx_name END) AS n2,
 MAX(CASE WHEN seq=2 THEN admission_condition END) AS g2,
 MAX(CASE WHEN seq=2 THEN discharge_condition END) AS d2,
 MAX(CASE WHEN seq=3 THEN dx_code END) AS c3,
 MAX(CASE WHEN seq=3 THEN dx_name END) AS n3,
 MAX(CASE WHEN seq=3 THEN admission_condition END) AS g3,
 MAX(CASE WHEN seq=3 THEN discharge_condition END) AS d3,
 MAX(CASE WHEN seq=4 THEN dx_code END) AS c4,
 MAX(CASE WHEN seq=4 THEN dx_name END) AS n4,
 MAX(CASE WHEN seq=4 THEN admission_condition END) AS g4,
 MAX(CASE WHEN seq=4 THEN discharge_condition END) AS d4,
 MAX(CASE WHEN seq=5 THEN dx_code END) AS c5,
 MAX(CASE WHEN seq=5 THEN dx_name END) AS n5,
 MAX(CASE WHEN seq=5 THEN admission_condition END) AS g5,
 MAX(CASE WHEN seq=5 THEN discharge_condition END) AS d5,
 MAX(CASE WHEN seq=6 THEN dx_code END) AS c6,
 MAX(CASE WHEN seq=6 THEN dx_name END) AS n6,
 MAX(CASE WHEN seq=6 THEN admission_condition END) AS g6,
 MAX(CASE WHEN seq=6 THEN discharge_condition END) AS d6,
 MAX(CASE WHEN seq=7 THEN dx_code END) AS c7,
 MAX(CASE WHEN seq=7 THEN dx_name END) AS n7,
 MAX(CASE WHEN seq=7 THEN admission_condition END) AS g7,
 MAX(CASE WHEN seq=7 THEN discharge_condition END) AS d7,
 MAX(CASE WHEN seq=8 THEN dx_code END) AS c8,
 MAX(CASE WHEN seq=8 THEN dx_name END) AS n8,
 MAX(CASE WHEN seq=8 THEN admission_condition END) AS g8,
 MAX(CASE WHEN seq=8 THEN discharge_condition END) AS d8,
 MAX(CASE WHEN seq=9 THEN dx_code END) AS c9,
 MAX(CASE WHEN seq=9 THEN dx_name END) AS n9,
 MAX(CASE WHEN seq=9 THEN admission_condition END) AS g9,
 MAX(CASE WHEN seq=9 THEN discharge_condition END) AS d9,
 MAX(CASE WHEN seq=10 THEN dx_code END) AS c10,
 MAX(CASE WHEN seq=10 THEN dx_name END) AS n10,
 MAX(CASE WHEN seq=10 THEN admission_condition END) AS g10,
 MAX(CASE WHEN seq=10 THEN discharge_condition END) AS d10,
 MAX(CASE WHEN seq=11 THEN dx_code END) AS c11,
 MAX(CASE WHEN seq=11 THEN dx_name END) AS n11,
 MAX(CASE WHEN seq=11 THEN admission_condition END) AS g11,
 MAX(CASE WHEN seq=11 THEN discharge_condition END) AS d11,
 MAX(CASE WHEN seq=12 THEN dx_code END) AS c12,
 MAX(CASE WHEN seq=12 THEN dx_name END) AS n12,
 MAX(CASE WHEN seq=12 THEN admission_condition END) AS g12,
 MAX(CASE WHEN seq=12 THEN discharge_condition END) AS d12,
 MAX(CASE WHEN seq=13 THEN dx_code END) AS c13,
 MAX(CASE WHEN seq=13 THEN dx_name END) AS n13,
 MAX(CASE WHEN seq=13 THEN admission_condition END) AS g13,
 MAX(CASE WHEN seq=13 THEN discharge_condition END) AS d13,
 MAX(CASE WHEN seq=14 THEN dx_code END) AS c14,
 MAX(CASE WHEN seq=14 THEN dx_name END) AS n14,
 MAX(CASE WHEN seq=14 THEN admission_condition END) AS g14,
 MAX(CASE WHEN seq=14 THEN discharge_condition END) AS d14,
 MAX(CASE WHEN seq=15 THEN dx_code END) AS c15,
 MAX(CASE WHEN seq=15 THEN dx_name END) AS n15,
 MAX(CASE WHEN seq=15 THEN admission_condition END) AS g15,
 MAX(CASE WHEN seq=15 THEN discharge_condition END) AS d15,
 MAX(CASE WHEN seq=16 THEN dx_code END) AS c16,
 MAX(CASE WHEN seq=16 THEN dx_name END) AS n16,
 MAX(CASE WHEN seq=16 THEN admission_condition END) AS g16,
 MAX(CASE WHEN seq=16 THEN discharge_condition END) AS d16,
 MAX(CASE WHEN seq=17 THEN dx_code END) AS c17,
 MAX(CASE WHEN seq=17 THEN dx_name END) AS n17,
 MAX(CASE WHEN seq=17 THEN admission_condition END) AS g17,
 MAX(CASE WHEN seq=17 THEN discharge_condition END) AS d17,
 MAX(CASE WHEN seq=18 THEN dx_code END) AS c18,
 MAX(CASE WHEN seq=18 THEN dx_name END) AS n18,
 MAX(CASE WHEN seq=18 THEN admission_condition END) AS g18,
 MAX(CASE WHEN seq=18 THEN discharge_condition END) AS d18,
 MAX(CASE WHEN seq=19 THEN dx_code END) AS c19,
 MAX(CASE WHEN seq=19 THEN dx_name END) AS n19,
 MAX(CASE WHEN seq=19 THEN admission_condition END) AS g19,
 MAX(CASE WHEN seq=19 THEN discharge_condition END) AS d19,
 MAX(CASE WHEN seq=20 THEN dx_code END) AS c20,
 MAX(CASE WHEN seq=20 THEN dx_name END) AS n20,
 MAX(CASE WHEN seq=20 THEN admission_condition END) AS g20,
 MAX(CASE WHEN seq=20 THEN discharge_condition END) AS d20,
 MAX(CASE WHEN seq=21 THEN dx_code END) AS c21,
 MAX(CASE WHEN seq=21 THEN dx_name END) AS n21,
 MAX(CASE WHEN seq=21 THEN admission_condition END) AS g21,
 MAX(CASE WHEN seq=21 THEN discharge_condition END) AS d21,
 MAX(CASE WHEN seq=22 THEN dx_code END) AS c22,
 MAX(CASE WHEN seq=22 THEN dx_name END) AS n22,
 MAX(CASE WHEN seq=22 THEN admission_condition END) AS g22,
 MAX(CASE WHEN seq=22 THEN discharge_condition END) AS d22,
 MAX(CASE WHEN seq=23 THEN dx_code END) AS c23,
 MAX(CASE WHEN seq=23 THEN dx_name END) AS n23,
 MAX(CASE WHEN seq=23 THEN admission_condition END) AS g23,
 MAX(CASE WHEN seq=23 THEN discharge_condition END) AS d23,
 MAX(CASE WHEN seq=24 THEN dx_code END) AS c24,
 MAX(CASE WHEN seq=24 THEN dx_name END) AS n24,
 MAX(CASE WHEN seq=24 THEN admission_condition END) AS g24,
 MAX(CASE WHEN seq=24 THEN discharge_condition END) AS d24,
 MAX(CASE WHEN seq=25 THEN dx_code END) AS c25,
 MAX(CASE WHEN seq=25 THEN dx_name END) AS n25,
 MAX(CASE WHEN seq=25 THEN admission_condition END) AS g25,
 MAX(CASE WHEN seq=25 THEN discharge_condition END) AS d25,
 MAX(CASE WHEN seq=26 THEN dx_code END) AS c26,
 MAX(CASE WHEN seq=26 THEN dx_name END) AS n26,
 MAX(CASE WHEN seq=26 THEN admission_condition END) AS g26,
 MAX(CASE WHEN seq=26 THEN discharge_condition END) AS d26,
 MAX(CASE WHEN seq=27 THEN dx_code END) AS c27,
 MAX(CASE WHEN seq=27 THEN dx_name END) AS n27,
 MAX(CASE WHEN seq=27 THEN admission_condition END) AS g27,
 MAX(CASE WHEN seq=27 THEN discharge_condition END) AS d27,
 MAX(CASE WHEN seq=28 THEN dx_code END) AS c28,
 MAX(CASE WHEN seq=28 THEN dx_name END) AS n28,
 MAX(CASE WHEN seq=28 THEN admission_condition END) AS g28,
 MAX(CASE WHEN seq=28 THEN discharge_condition END) AS d28,
 MAX(CASE WHEN seq=29 THEN dx_code END) AS c29,
 MAX(CASE WHEN seq=29 THEN dx_name END) AS n29,
 MAX(CASE WHEN seq=29 THEN admission_condition END) AS g29,
 MAX(CASE WHEN seq=29 THEN discharge_condition END) AS d29,
 MAX(CASE WHEN seq=30 THEN dx_code END) AS c30,
 MAX(CASE WHEN seq=30 THEN dx_name END) AS n30,
 MAX(CASE WHEN seq=30 THEN admission_condition END) AS g30,
 MAX(CASE WHEN seq=30 THEN discharge_condition END) AS d30,
 MAX(CASE WHEN seq=31 THEN dx_code END) AS c31,
 MAX(CASE WHEN seq=31 THEN dx_name END) AS n31,
 MAX(CASE WHEN seq=31 THEN admission_condition END) AS g31,
 MAX(CASE WHEN seq=31 THEN discharge_condition END) AS d31,
 MAX(CASE WHEN seq=32 THEN dx_code END) AS c32,
 MAX(CASE WHEN seq=32 THEN dx_name END) AS n32,
 MAX(CASE WHEN seq=32 THEN admission_condition END) AS g32,
 MAX(CASE WHEN seq=32 THEN discharge_condition END) AS d32,
 MAX(CASE WHEN seq=33 THEN dx_code END) AS c33,
 MAX(CASE WHEN seq=33 THEN dx_name END) AS n33,
 MAX(CASE WHEN seq=33 THEN admission_condition END) AS g33,
 MAX(CASE WHEN seq=33 THEN discharge_condition END) AS d33,
 MAX(CASE WHEN seq=34 THEN dx_code END) AS c34,
 MAX(CASE WHEN seq=34 THEN dx_name END) AS n34,
 MAX(CASE WHEN seq=34 THEN admission_condition END) AS g34,
 MAX(CASE WHEN seq=34 THEN discharge_condition END) AS d34,
 MAX(CASE WHEN seq=35 THEN dx_code END) AS c35,
 MAX(CASE WHEN seq=35 THEN dx_name END) AS n35,
 MAX(CASE WHEN seq=35 THEN admission_condition END) AS g35,
 MAX(CASE WHEN seq=35 THEN discharge_condition END) AS d35,
 MAX(CASE WHEN seq=36 THEN dx_code END) AS c36,
 MAX(CASE WHEN seq=36 THEN dx_name END) AS n36,
 MAX(CASE WHEN seq=36 THEN admission_condition END) AS g36,
 MAX(CASE WHEN seq=36 THEN discharge_condition END) AS d36,
 MAX(CASE WHEN seq=37 THEN dx_code END) AS c37,
 MAX(CASE WHEN seq=37 THEN dx_name END) AS n37,
 MAX(CASE WHEN seq=37 THEN admission_condition END) AS g37,
 MAX(CASE WHEN seq=37 THEN discharge_condition END) AS d37,
 MAX(CASE WHEN seq=38 THEN dx_code END) AS c38,
 MAX(CASE WHEN seq=38 THEN dx_name END) AS n38,
 MAX(CASE WHEN seq=38 THEN admission_condition END) AS g38,
 MAX(CASE WHEN seq=38 THEN discharge_condition END) AS d38,
 MAX(CASE WHEN seq=39 THEN dx_code END) AS c39,
 MAX(CASE WHEN seq=39 THEN dx_name END) AS n39,
 MAX(CASE WHEN seq=39 THEN admission_condition END) AS g39,
 MAX(CASE WHEN seq=39 THEN discharge_condition END) AS d39,
 MAX(CASE WHEN seq=40 THEN dx_code END) AS c40,
 MAX(CASE WHEN seq=40 THEN dx_name END) AS n40,
 MAX(CASE WHEN seq=40 THEN admission_condition END) AS g40,
 MAX(CASE WHEN seq=40 THEN discharge_condition END) AS d40
 FROM drg.t_drg_diag WHERE diag_type=2 AND COALESCE(is_deleted,0)=0
 GROUP BY mr_id
) dx ON dx.mr_id = mr.id
LEFT JOIN (
 SELECT mr_id,
 oper_code,
 oper_name,
 oper_date,
 oper_level,
 duration_min,
 surgeon,
 assistant1,
 assistant2,
 incision_healing,
 anesthesia,
 anesthesia_grade,
 anesthetist
 FROM drg.t_drg_oper WHERE oper_type=1 AND COALESCE(is_deleted,0)=0 AND seq=1
) om ON om.mr_id = mr.id
LEFT JOIN (
 SELECT mr_id,
 MAX(CASE WHEN seq=1 THEN oper_code END) AS x1_oper_code,
 MAX(CASE WHEN seq=1 THEN oper_name END) AS x1_oper_name,
 MAX(CASE WHEN seq=1 THEN oper_date END) AS x1_oper_date,
 MAX(CASE WHEN seq=1 THEN oper_level END) AS x1_oper_level,
 MAX(CASE WHEN seq=1 THEN duration_min END) AS x1_duration_min,
 MAX(CASE WHEN seq=1 THEN surgeon END) AS x1_surgeon,
 MAX(CASE WHEN seq=1 THEN assistant1 END) AS x1_assistant1,
 MAX(CASE WHEN seq=1 THEN assistant2 END) AS x1_assistant2,
 MAX(CASE WHEN seq=1 THEN incision_healing END) AS x1_incision_healing,
 MAX(CASE WHEN seq=1 THEN anesthesia END) AS x1_anesthesia,
 MAX(CASE WHEN seq=1 THEN anesthesia_grade END) AS x1_anesthesia_grade,
 MAX(CASE WHEN seq=1 THEN anesthetist END) AS x1_anesthetist,
 MAX(CASE WHEN seq=2 THEN oper_code END) AS x2_oper_code,
 MAX(CASE WHEN seq=2 THEN oper_name END) AS x2_oper_name,
 MAX(CASE WHEN seq=2 THEN oper_date END) AS x2_oper_date,
 MAX(CASE WHEN seq=2 THEN oper_level END) AS x2_oper_level,
 MAX(CASE WHEN seq=2 THEN duration_min END) AS x2_duration_min,
 MAX(CASE WHEN seq=2 THEN surgeon END) AS x2_surgeon,
 MAX(CASE WHEN seq=2 THEN assistant1 END) AS x2_assistant1,
 MAX(CASE WHEN seq=2 THEN assistant2 END) AS x2_assistant2,
 MAX(CASE WHEN seq=2 THEN incision_healing END) AS x2_incision_healing,
 MAX(CASE WHEN seq=2 THEN anesthesia END) AS x2_anesthesia,
 MAX(CASE WHEN seq=2 THEN anesthesia_grade END) AS x2_anesthesia_grade,
 MAX(CASE WHEN seq=2 THEN anesthetist END) AS x2_anesthetist,
 MAX(CASE WHEN seq=3 THEN oper_code END) AS x3_oper_code,
 MAX(CASE WHEN seq=3 THEN oper_name END) AS x3_oper_name,
 MAX(CASE WHEN seq=3 THEN oper_date END) AS x3_oper_date,
 MAX(CASE WHEN seq=3 THEN oper_level END) AS x3_oper_level,
 MAX(CASE WHEN seq=3 THEN duration_min END) AS x3_duration_min,
 MAX(CASE WHEN seq=3 THEN surgeon END) AS x3_surgeon,
 MAX(CASE WHEN seq=3 THEN assistant1 END) AS x3_assistant1,
 MAX(CASE WHEN seq=3 THEN assistant2 END) AS x3_assistant2,
 MAX(CASE WHEN seq=3 THEN incision_healing END) AS x3_incision_healing,
 MAX(CASE WHEN seq=3 THEN anesthesia END) AS x3_anesthesia,
 MAX(CASE WHEN seq=3 THEN anesthesia_grade END) AS x3_anesthesia_grade,
 MAX(CASE WHEN seq=3 THEN anesthetist END) AS x3_anesthetist,
 MAX(CASE WHEN seq=4 THEN oper_code END) AS x4_oper_code,
 MAX(CASE WHEN seq=4 THEN oper_name END) AS x4_oper_name,
 MAX(CASE WHEN seq=4 THEN oper_date END) AS x4_oper_date,
 MAX(CASE WHEN seq=4 THEN oper_level END) AS x4_oper_level,
 MAX(CASE WHEN seq=4 THEN duration_min END) AS x4_duration_min,
 MAX(CASE WHEN seq=4 THEN surgeon END) AS x4_surgeon,
 MAX(CASE WHEN seq=4 THEN assistant1 END) AS x4_assistant1,
 MAX(CASE WHEN seq=4 THEN assistant2 END) AS x4_assistant2,
 MAX(CASE WHEN seq=4 THEN incision_healing END) AS x4_incision_healing,
 MAX(CASE WHEN seq=4 THEN anesthesia END) AS x4_anesthesia,
 MAX(CASE WHEN seq=4 THEN anesthesia_grade END) AS x4_anesthesia_grade,
 MAX(CASE WHEN seq=4 THEN anesthetist END) AS x4_anesthetist,
 MAX(CASE WHEN seq=5 THEN oper_code END) AS x5_oper_code,
 MAX(CASE WHEN seq=5 THEN oper_name END) AS x5_oper_name,
 MAX(CASE WHEN seq=5 THEN oper_date END) AS x5_oper_date,
 MAX(CASE WHEN seq=5 THEN oper_level END) AS x5_oper_level,
 MAX(CASE WHEN seq=5 THEN duration_min END) AS x5_duration_min,
 MAX(CASE WHEN seq=5 THEN surgeon END) AS x5_surgeon,
 MAX(CASE WHEN seq=5 THEN assistant1 END) AS x5_assistant1,
 MAX(CASE WHEN seq=5 THEN assistant2 END) AS x5_assistant2,
 MAX(CASE WHEN seq=5 THEN incision_healing END) AS x5_incision_healing,
 MAX(CASE WHEN seq=5 THEN anesthesia END) AS x5_anesthesia,
 MAX(CASE WHEN seq=5 THEN anesthesia_grade END) AS x5_anesthesia_grade,
 MAX(CASE WHEN seq=5 THEN anesthetist END) AS x5_anesthetist,
 MAX(CASE WHEN seq=6 THEN oper_code END) AS x6_oper_code,
 MAX(CASE WHEN seq=6 THEN oper_name END) AS x6_oper_name,
 MAX(CASE WHEN seq=6 THEN oper_date END) AS x6_oper_date,
 MAX(CASE WHEN seq=6 THEN oper_level END) AS x6_oper_level,
 MAX(CASE WHEN seq=6 THEN duration_min END) AS x6_duration_min,
 MAX(CASE WHEN seq=6 THEN surgeon END) AS x6_surgeon,
 MAX(CASE WHEN seq=6 THEN assistant1 END) AS x6_assistant1,
 MAX(CASE WHEN seq=6 THEN assistant2 END) AS x6_assistant2,
 MAX(CASE WHEN seq=6 THEN incision_healing END) AS x6_incision_healing,
 MAX(CASE WHEN seq=6 THEN anesthesia END) AS x6_anesthesia,
 MAX(CASE WHEN seq=6 THEN anesthesia_grade END) AS x6_anesthesia_grade,
 MAX(CASE WHEN seq=6 THEN anesthetist END) AS x6_anesthetist,
 MAX(CASE WHEN seq=7 THEN oper_code END) AS x7_oper_code,
 MAX(CASE WHEN seq=7 THEN oper_name END) AS x7_oper_name,
 MAX(CASE WHEN seq=7 THEN oper_date END) AS x7_oper_date,
 MAX(CASE WHEN seq=7 THEN oper_level END) AS x7_oper_level,
 MAX(CASE WHEN seq=7 THEN duration_min END) AS x7_duration_min,
 MAX(CASE WHEN seq=7 THEN surgeon END) AS x7_surgeon,
 MAX(CASE WHEN seq=7 THEN assistant1 END) AS x7_assistant1,
 MAX(CASE WHEN seq=7 THEN assistant2 END) AS x7_assistant2,
 MAX(CASE WHEN seq=7 THEN incision_healing END) AS x7_incision_healing,
 MAX(CASE WHEN seq=7 THEN anesthesia END) AS x7_anesthesia,
 MAX(CASE WHEN seq=7 THEN anesthesia_grade END) AS x7_anesthesia_grade,
 MAX(CASE WHEN seq=7 THEN anesthetist END) AS x7_anesthetist,
 MAX(CASE WHEN seq=8 THEN oper_code END) AS x8_oper_code,
 MAX(CASE WHEN seq=8 THEN oper_name END) AS x8_oper_name,
 MAX(CASE WHEN seq=8 THEN oper_date END) AS x8_oper_date,
 MAX(CASE WHEN seq=8 THEN oper_level END) AS x8_oper_level,
 MAX(CASE WHEN seq=8 THEN duration_min END) AS x8_duration_min,
 MAX(CASE WHEN seq=8 THEN surgeon END) AS x8_surgeon,
 MAX(CASE WHEN seq=8 THEN assistant1 END) AS x8_assistant1,
 MAX(CASE WHEN seq=8 THEN assistant2 END) AS x8_assistant2,
 MAX(CASE WHEN seq=8 THEN incision_healing END) AS x8_incision_healing,
 MAX(CASE WHEN seq=8 THEN anesthesia END) AS x8_anesthesia,
 MAX(CASE WHEN seq=8 THEN anesthesia_grade END) AS x8_anesthesia_grade,
 MAX(CASE WHEN seq=8 THEN anesthetist END) AS x8_anesthetist,
 MAX(CASE WHEN seq=9 THEN oper_code END) AS x9_oper_code,
 MAX(CASE WHEN seq=9 THEN oper_name END) AS x9_oper_name,
 MAX(CASE WHEN seq=9 THEN oper_date END) AS x9_oper_date,
 MAX(CASE WHEN seq=9 THEN oper_level END) AS x9_oper_level,
 MAX(CASE WHEN seq=9 THEN duration_min END) AS x9_duration_min,
 MAX(CASE WHEN seq=9 THEN surgeon END) AS x9_surgeon,
 MAX(CASE WHEN seq=9 THEN assistant1 END) AS x9_assistant1,
 MAX(CASE WHEN seq=9 THEN assistant2 END) AS x9_assistant2,
 MAX(CASE WHEN seq=9 THEN incision_healing END) AS x9_incision_healing,
 MAX(CASE WHEN seq=9 THEN anesthesia END) AS x9_anesthesia,
 MAX(CASE WHEN seq=9 THEN anesthesia_grade END) AS x9_anesthesia_grade,
 MAX(CASE WHEN seq=9 THEN anesthetist END) AS x9_anesthetist,
 MAX(CASE WHEN seq=10 THEN oper_code END) AS x10_oper_code,
 MAX(CASE WHEN seq=10 THEN oper_name END) AS x10_oper_name,
 MAX(CASE WHEN seq=10 THEN oper_date END) AS x10_oper_date,
 MAX(CASE WHEN seq=10 THEN oper_level END) AS x10_oper_level,
 MAX(CASE WHEN seq=10 THEN duration_min END) AS x10_duration_min,
 MAX(CASE WHEN seq=10 THEN surgeon END) AS x10_surgeon,
 MAX(CASE WHEN seq=10 THEN assistant1 END) AS x10_assistant1,
 MAX(CASE WHEN seq=10 THEN assistant2 END) AS x10_assistant2,
 MAX(CASE WHEN seq=10 THEN incision_healing END) AS x10_incision_healing,
 MAX(CASE WHEN seq=10 THEN anesthesia END) AS x10_anesthesia,
 MAX(CASE WHEN seq=10 THEN anesthesia_grade END) AS x10_anesthesia_grade,
 MAX(CASE WHEN seq=10 THEN anesthetist END) AS x10_anesthetist,
 MAX(CASE WHEN seq=11 THEN oper_code END) AS x11_oper_code,
 MAX(CASE WHEN seq=11 THEN oper_name END) AS x11_oper_name,
 MAX(CASE WHEN seq=11 THEN oper_date END) AS x11_oper_date,
 MAX(CASE WHEN seq=11 THEN oper_level END) AS x11_oper_level,
 MAX(CASE WHEN seq=11 THEN duration_min END) AS x11_duration_min,
 MAX(CASE WHEN seq=11 THEN surgeon END) AS x11_surgeon,
 MAX(CASE WHEN seq=11 THEN assistant1 END) AS x11_assistant1,
 MAX(CASE WHEN seq=11 THEN assistant2 END) AS x11_assistant2,
 MAX(CASE WHEN seq=11 THEN incision_healing END) AS x11_incision_healing,
 MAX(CASE WHEN seq=11 THEN anesthesia END) AS x11_anesthesia,
 MAX(CASE WHEN seq=11 THEN anesthesia_grade END) AS x11_anesthesia_grade,
 MAX(CASE WHEN seq=11 THEN anesthetist END) AS x11_anesthetist,
 MAX(CASE WHEN seq=12 THEN oper_code END) AS x12_oper_code,
 MAX(CASE WHEN seq=12 THEN oper_name END) AS x12_oper_name,
 MAX(CASE WHEN seq=12 THEN oper_date END) AS x12_oper_date,
 MAX(CASE WHEN seq=12 THEN oper_level END) AS x12_oper_level,
 MAX(CASE WHEN seq=12 THEN duration_min END) AS x12_duration_min,
 MAX(CASE WHEN seq=12 THEN surgeon END) AS x12_surgeon,
 MAX(CASE WHEN seq=12 THEN assistant1 END) AS x12_assistant1,
 MAX(CASE WHEN seq=12 THEN assistant2 END) AS x12_assistant2,
 MAX(CASE WHEN seq=12 THEN incision_healing END) AS x12_incision_healing,
 MAX(CASE WHEN seq=12 THEN anesthesia END) AS x12_anesthesia,
 MAX(CASE WHEN seq=12 THEN anesthesia_grade END) AS x12_anesthesia_grade,
 MAX(CASE WHEN seq=12 THEN anesthetist END) AS x12_anesthetist,
 MAX(CASE WHEN seq=13 THEN oper_code END) AS x13_oper_code,
 MAX(CASE WHEN seq=13 THEN oper_name END) AS x13_oper_name,
 MAX(CASE WHEN seq=13 THEN oper_date END) AS x13_oper_date,
 MAX(CASE WHEN seq=13 THEN oper_level END) AS x13_oper_level,
 MAX(CASE WHEN seq=13 THEN duration_min END) AS x13_duration_min,
 MAX(CASE WHEN seq=13 THEN surgeon END) AS x13_surgeon,
 MAX(CASE WHEN seq=13 THEN assistant1 END) AS x13_assistant1,
 MAX(CASE WHEN seq=13 THEN assistant2 END) AS x13_assistant2,
 MAX(CASE WHEN seq=13 THEN incision_healing END) AS x13_incision_healing,
 MAX(CASE WHEN seq=13 THEN anesthesia END) AS x13_anesthesia,
 MAX(CASE WHEN seq=13 THEN anesthesia_grade END) AS x13_anesthesia_grade,
 MAX(CASE WHEN seq=13 THEN anesthetist END) AS x13_anesthetist,
 MAX(CASE WHEN seq=14 THEN oper_code END) AS x14_oper_code,
 MAX(CASE WHEN seq=14 THEN oper_name END) AS x14_oper_name,
 MAX(CASE WHEN seq=14 THEN oper_date END) AS x14_oper_date,
 MAX(CASE WHEN seq=14 THEN oper_level END) AS x14_oper_level,
 MAX(CASE WHEN seq=14 THEN duration_min END) AS x14_duration_min,
 MAX(CASE WHEN seq=14 THEN surgeon END) AS x14_surgeon,
 MAX(CASE WHEN seq=14 THEN assistant1 END) AS x14_assistant1,
 MAX(CASE WHEN seq=14 THEN assistant2 END) AS x14_assistant2,
 MAX(CASE WHEN seq=14 THEN incision_healing END) AS x14_incision_healing,
 MAX(CASE WHEN seq=14 THEN anesthesia END) AS x14_anesthesia,
 MAX(CASE WHEN seq=14 THEN anesthesia_grade END) AS x14_anesthesia_grade,
 MAX(CASE WHEN seq=14 THEN anesthetist END) AS x14_anesthetist,
 MAX(CASE WHEN seq=15 THEN oper_code END) AS x15_oper_code,
 MAX(CASE WHEN seq=15 THEN oper_name END) AS x15_oper_name,
 MAX(CASE WHEN seq=15 THEN oper_date END) AS x15_oper_date,
 MAX(CASE WHEN seq=15 THEN oper_level END) AS x15_oper_level,
 MAX(CASE WHEN seq=15 THEN duration_min END) AS x15_duration_min,
 MAX(CASE WHEN seq=15 THEN surgeon END) AS x15_surgeon,
 MAX(CASE WHEN seq=15 THEN assistant1 END) AS x15_assistant1,
 MAX(CASE WHEN seq=15 THEN assistant2 END) AS x15_assistant2,
 MAX(CASE WHEN seq=15 THEN incision_healing END) AS x15_incision_healing,
 MAX(CASE WHEN seq=15 THEN anesthesia END) AS x15_anesthesia,
 MAX(CASE WHEN seq=15 THEN anesthesia_grade END) AS x15_anesthesia_grade,
 MAX(CASE WHEN seq=15 THEN anesthetist END) AS x15_anesthetist,
 MAX(CASE WHEN seq=16 THEN oper_code END) AS x16_oper_code,
 MAX(CASE WHEN seq=16 THEN oper_name END) AS x16_oper_name,
 MAX(CASE WHEN seq=16 THEN oper_date END) AS x16_oper_date,
 MAX(CASE WHEN seq=16 THEN oper_level END) AS x16_oper_level,
 MAX(CASE WHEN seq=16 THEN duration_min END) AS x16_duration_min,
 MAX(CASE WHEN seq=16 THEN surgeon END) AS x16_surgeon,
 MAX(CASE WHEN seq=16 THEN assistant1 END) AS x16_assistant1,
 MAX(CASE WHEN seq=16 THEN assistant2 END) AS x16_assistant2,
 MAX(CASE WHEN seq=16 THEN incision_healing END) AS x16_incision_healing,
 MAX(CASE WHEN seq=16 THEN anesthesia END) AS x16_anesthesia,
 MAX(CASE WHEN seq=16 THEN anesthesia_grade END) AS x16_anesthesia_grade,
 MAX(CASE WHEN seq=16 THEN anesthetist END) AS x16_anesthetist,
 MAX(CASE WHEN seq=17 THEN oper_code END) AS x17_oper_code,
 MAX(CASE WHEN seq=17 THEN oper_name END) AS x17_oper_name,
 MAX(CASE WHEN seq=17 THEN oper_date END) AS x17_oper_date,
 MAX(CASE WHEN seq=17 THEN oper_level END) AS x17_oper_level,
 MAX(CASE WHEN seq=17 THEN duration_min END) AS x17_duration_min,
 MAX(CASE WHEN seq=17 THEN surgeon END) AS x17_surgeon,
 MAX(CASE WHEN seq=17 THEN assistant1 END) AS x17_assistant1,
 MAX(CASE WHEN seq=17 THEN assistant2 END) AS x17_assistant2,
 MAX(CASE WHEN seq=17 THEN incision_healing END) AS x17_incision_healing,
 MAX(CASE WHEN seq=17 THEN anesthesia END) AS x17_anesthesia,
 MAX(CASE WHEN seq=17 THEN anesthesia_grade END) AS x17_anesthesia_grade,
 MAX(CASE WHEN seq=17 THEN anesthetist END) AS x17_anesthetist,
 MAX(CASE WHEN seq=18 THEN oper_code END) AS x18_oper_code,
 MAX(CASE WHEN seq=18 THEN oper_name END) AS x18_oper_name,
 MAX(CASE WHEN seq=18 THEN oper_date END) AS x18_oper_date,
 MAX(CASE WHEN seq=18 THEN oper_level END) AS x18_oper_level,
 MAX(CASE WHEN seq=18 THEN duration_min END) AS x18_duration_min,
 MAX(CASE WHEN seq=18 THEN surgeon END) AS x18_surgeon,
 MAX(CASE WHEN seq=18 THEN assistant1 END) AS x18_assistant1,
 MAX(CASE WHEN seq=18 THEN assistant2 END) AS x18_assistant2,
 MAX(CASE WHEN seq=18 THEN incision_healing END) AS x18_incision_healing,
 MAX(CASE WHEN seq=18 THEN anesthesia END) AS x18_anesthesia,
 MAX(CASE WHEN seq=18 THEN anesthesia_grade END) AS x18_anesthesia_grade,
 MAX(CASE WHEN seq=18 THEN anesthetist END) AS x18_anesthetist,
 MAX(CASE WHEN seq=19 THEN oper_code END) AS x19_oper_code,
 MAX(CASE WHEN seq=19 THEN oper_name END) AS x19_oper_name,
 MAX(CASE WHEN seq=19 THEN oper_date END) AS x19_oper_date,
 MAX(CASE WHEN seq=19 THEN oper_level END) AS x19_oper_level,
 MAX(CASE WHEN seq=19 THEN duration_min END) AS x19_duration_min,
 MAX(CASE WHEN seq=19 THEN surgeon END) AS x19_surgeon,
 MAX(CASE WHEN seq=19 THEN assistant1 END) AS x19_assistant1,
 MAX(CASE WHEN seq=19 THEN assistant2 END) AS x19_assistant2,
 MAX(CASE WHEN seq=19 THEN incision_healing END) AS x19_incision_healing,
 MAX(CASE WHEN seq=19 THEN anesthesia END) AS x19_anesthesia,
 MAX(CASE WHEN seq=19 THEN anesthesia_grade END) AS x19_anesthesia_grade,
 MAX(CASE WHEN seq=19 THEN anesthetist END) AS x19_anesthetist,
 MAX(CASE WHEN seq=20 THEN oper_code END) AS x20_oper_code,
 MAX(CASE WHEN seq=20 THEN oper_name END) AS x20_oper_name,
 MAX(CASE WHEN seq=20 THEN oper_date END) AS x20_oper_date,
 MAX(CASE WHEN seq=20 THEN oper_level END) AS x20_oper_level,
 MAX(CASE WHEN seq=20 THEN duration_min END) AS x20_duration_min,
 MAX(CASE WHEN seq=20 THEN surgeon END) AS x20_surgeon,
 MAX(CASE WHEN seq=20 THEN assistant1 END) AS x20_assistant1,
 MAX(CASE WHEN seq=20 THEN assistant2 END) AS x20_assistant2,
 MAX(CASE WHEN seq=20 THEN incision_healing END) AS x20_incision_healing,
 MAX(CASE WHEN seq=20 THEN anesthesia END) AS x20_anesthesia,
 MAX(CASE WHEN seq=20 THEN anesthesia_grade END) AS x20_anesthesia_grade,
 MAX(CASE WHEN seq=20 THEN anesthetist END) AS x20_anesthetist,
 MAX(CASE WHEN seq=21 THEN oper_code END) AS x21_oper_code,
 MAX(CASE WHEN seq=21 THEN oper_name END) AS x21_oper_name,
 MAX(CASE WHEN seq=21 THEN oper_date END) AS x21_oper_date,
 MAX(CASE WHEN seq=21 THEN oper_level END) AS x21_oper_level,
 MAX(CASE WHEN seq=21 THEN duration_min END) AS x21_duration_min,
 MAX(CASE WHEN seq=21 THEN surgeon END) AS x21_surgeon,
 MAX(CASE WHEN seq=21 THEN assistant1 END) AS x21_assistant1,
 MAX(CASE WHEN seq=21 THEN assistant2 END) AS x21_assistant2,
 MAX(CASE WHEN seq=21 THEN incision_healing END) AS x21_incision_healing,
 MAX(CASE WHEN seq=21 THEN anesthesia END) AS x21_anesthesia,
 MAX(CASE WHEN seq=21 THEN anesthesia_grade END) AS x21_anesthesia_grade,
 MAX(CASE WHEN seq=21 THEN anesthetist END) AS x21_anesthetist,
 MAX(CASE WHEN seq=22 THEN oper_code END) AS x22_oper_code,
 MAX(CASE WHEN seq=22 THEN oper_name END) AS x22_oper_name,
 MAX(CASE WHEN seq=22 THEN oper_date END) AS x22_oper_date,
 MAX(CASE WHEN seq=22 THEN oper_level END) AS x22_oper_level,
 MAX(CASE WHEN seq=22 THEN duration_min END) AS x22_duration_min,
 MAX(CASE WHEN seq=22 THEN surgeon END) AS x22_surgeon,
 MAX(CASE WHEN seq=22 THEN assistant1 END) AS x22_assistant1,
 MAX(CASE WHEN seq=22 THEN assistant2 END) AS x22_assistant2,
 MAX(CASE WHEN seq=22 THEN incision_healing END) AS x22_incision_healing,
 MAX(CASE WHEN seq=22 THEN anesthesia END) AS x22_anesthesia,
 MAX(CASE WHEN seq=22 THEN anesthesia_grade END) AS x22_anesthesia_grade,
 MAX(CASE WHEN seq=22 THEN anesthetist END) AS x22_anesthetist,
 MAX(CASE WHEN seq=23 THEN oper_code END) AS x23_oper_code,
 MAX(CASE WHEN seq=23 THEN oper_name END) AS x23_oper_name,
 MAX(CASE WHEN seq=23 THEN oper_date END) AS x23_oper_date,
 MAX(CASE WHEN seq=23 THEN oper_level END) AS x23_oper_level,
 MAX(CASE WHEN seq=23 THEN duration_min END) AS x23_duration_min,
 MAX(CASE WHEN seq=23 THEN surgeon END) AS x23_surgeon,
 MAX(CASE WHEN seq=23 THEN assistant1 END) AS x23_assistant1,
 MAX(CASE WHEN seq=23 THEN assistant2 END) AS x23_assistant2,
 MAX(CASE WHEN seq=23 THEN incision_healing END) AS x23_incision_healing,
 MAX(CASE WHEN seq=23 THEN anesthesia END) AS x23_anesthesia,
 MAX(CASE WHEN seq=23 THEN anesthesia_grade END) AS x23_anesthesia_grade,
 MAX(CASE WHEN seq=23 THEN anesthetist END) AS x23_anesthetist,
 MAX(CASE WHEN seq=24 THEN oper_code END) AS x24_oper_code,
 MAX(CASE WHEN seq=24 THEN oper_name END) AS x24_oper_name,
 MAX(CASE WHEN seq=24 THEN oper_date END) AS x24_oper_date,
 MAX(CASE WHEN seq=24 THEN oper_level END) AS x24_oper_level,
 MAX(CASE WHEN seq=24 THEN duration_min END) AS x24_duration_min,
 MAX(CASE WHEN seq=24 THEN surgeon END) AS x24_surgeon,
 MAX(CASE WHEN seq=24 THEN assistant1 END) AS x24_assistant1,
 MAX(CASE WHEN seq=24 THEN assistant2 END) AS x24_assistant2,
 MAX(CASE WHEN seq=24 THEN incision_healing END) AS x24_incision_healing,
 MAX(CASE WHEN seq=24 THEN anesthesia END) AS x24_anesthesia,
 MAX(CASE WHEN seq=24 THEN anesthesia_grade END) AS x24_anesthesia_grade,
 MAX(CASE WHEN seq=24 THEN anesthetist END) AS x24_anesthetist,
 MAX(CASE WHEN seq=25 THEN oper_code END) AS x25_oper_code,
 MAX(CASE WHEN seq=25 THEN oper_name END) AS x25_oper_name,
 MAX(CASE WHEN seq=25 THEN oper_date END) AS x25_oper_date,
 MAX(CASE WHEN seq=25 THEN oper_level END) AS x25_oper_level,
 MAX(CASE WHEN seq=25 THEN duration_min END) AS x25_duration_min,
 MAX(CASE WHEN seq=25 THEN surgeon END) AS x25_surgeon,
 MAX(CASE WHEN seq=25 THEN assistant1 END) AS x25_assistant1,
 MAX(CASE WHEN seq=25 THEN assistant2 END) AS x25_assistant2,
 MAX(CASE WHEN seq=25 THEN incision_healing END) AS x25_incision_healing,
 MAX(CASE WHEN seq=25 THEN anesthesia END) AS x25_anesthesia,
 MAX(CASE WHEN seq=25 THEN anesthesia_grade END) AS x25_anesthesia_grade,
 MAX(CASE WHEN seq=25 THEN anesthetist END) AS x25_anesthetist,
 MAX(CASE WHEN seq=26 THEN oper_code END) AS x26_oper_code,
 MAX(CASE WHEN seq=26 THEN oper_name END) AS x26_oper_name,
 MAX(CASE WHEN seq=26 THEN oper_date END) AS x26_oper_date,
 MAX(CASE WHEN seq=26 THEN oper_level END) AS x26_oper_level,
 MAX(CASE WHEN seq=26 THEN duration_min END) AS x26_duration_min,
 MAX(CASE WHEN seq=26 THEN surgeon END) AS x26_surgeon,
 MAX(CASE WHEN seq=26 THEN assistant1 END) AS x26_assistant1,
 MAX(CASE WHEN seq=26 THEN assistant2 END) AS x26_assistant2,
 MAX(CASE WHEN seq=26 THEN incision_healing END) AS x26_incision_healing,
 MAX(CASE WHEN seq=26 THEN anesthesia END) AS x26_anesthesia,
 MAX(CASE WHEN seq=26 THEN anesthesia_grade END) AS x26_anesthesia_grade,
 MAX(CASE WHEN seq=26 THEN anesthetist END) AS x26_anesthetist,
 MAX(CASE WHEN seq=27 THEN oper_code END) AS x27_oper_code,
 MAX(CASE WHEN seq=27 THEN oper_name END) AS x27_oper_name,
 MAX(CASE WHEN seq=27 THEN oper_date END) AS x27_oper_date,
 MAX(CASE WHEN seq=27 THEN oper_level END) AS x27_oper_level,
 MAX(CASE WHEN seq=27 THEN duration_min END) AS x27_duration_min,
 MAX(CASE WHEN seq=27 THEN surgeon END) AS x27_surgeon,
 MAX(CASE WHEN seq=27 THEN assistant1 END) AS x27_assistant1,
 MAX(CASE WHEN seq=27 THEN assistant2 END) AS x27_assistant2,
 MAX(CASE WHEN seq=27 THEN incision_healing END) AS x27_incision_healing,
 MAX(CASE WHEN seq=27 THEN anesthesia END) AS x27_anesthesia,
 MAX(CASE WHEN seq=27 THEN anesthesia_grade END) AS x27_anesthesia_grade,
 MAX(CASE WHEN seq=27 THEN anesthetist END) AS x27_anesthetist,
 MAX(CASE WHEN seq=28 THEN oper_code END) AS x28_oper_code,
 MAX(CASE WHEN seq=28 THEN oper_name END) AS x28_oper_name,
 MAX(CASE WHEN seq=28 THEN oper_date END) AS x28_oper_date,
 MAX(CASE WHEN seq=28 THEN oper_level END) AS x28_oper_level,
 MAX(CASE WHEN seq=28 THEN duration_min END) AS x28_duration_min,
 MAX(CASE WHEN seq=28 THEN surgeon END) AS x28_surgeon,
 MAX(CASE WHEN seq=28 THEN assistant1 END) AS x28_assistant1,
 MAX(CASE WHEN seq=28 THEN assistant2 END) AS x28_assistant2,
 MAX(CASE WHEN seq=28 THEN incision_healing END) AS x28_incision_healing,
 MAX(CASE WHEN seq=28 THEN anesthesia END) AS x28_anesthesia,
 MAX(CASE WHEN seq=28 THEN anesthesia_grade END) AS x28_anesthesia_grade,
 MAX(CASE WHEN seq=28 THEN anesthetist END) AS x28_anesthetist,
 MAX(CASE WHEN seq=29 THEN oper_code END) AS x29_oper_code,
 MAX(CASE WHEN seq=29 THEN oper_name END) AS x29_oper_name,
 MAX(CASE WHEN seq=29 THEN oper_date END) AS x29_oper_date,
 MAX(CASE WHEN seq=29 THEN oper_level END) AS x29_oper_level,
 MAX(CASE WHEN seq=29 THEN duration_min END) AS x29_duration_min,
 MAX(CASE WHEN seq=29 THEN surgeon END) AS x29_surgeon,
 MAX(CASE WHEN seq=29 THEN assistant1 END) AS x29_assistant1,
 MAX(CASE WHEN seq=29 THEN assistant2 END) AS x29_assistant2,
 MAX(CASE WHEN seq=29 THEN incision_healing END) AS x29_incision_healing,
 MAX(CASE WHEN seq=29 THEN anesthesia END) AS x29_anesthesia,
 MAX(CASE WHEN seq=29 THEN anesthesia_grade END) AS x29_anesthesia_grade,
 MAX(CASE WHEN seq=29 THEN anesthetist END) AS x29_anesthetist,
 MAX(CASE WHEN seq=30 THEN oper_code END) AS x30_oper_code,
 MAX(CASE WHEN seq=30 THEN oper_name END) AS x30_oper_name,
 MAX(CASE WHEN seq=30 THEN oper_date END) AS x30_oper_date,
 MAX(CASE WHEN seq=30 THEN oper_level END) AS x30_oper_level,
 MAX(CASE WHEN seq=30 THEN duration_min END) AS x30_duration_min,
 MAX(CASE WHEN seq=30 THEN surgeon END) AS x30_surgeon,
 MAX(CASE WHEN seq=30 THEN assistant1 END) AS x30_assistant1,
 MAX(CASE WHEN seq=30 THEN assistant2 END) AS x30_assistant2,
 MAX(CASE WHEN seq=30 THEN incision_healing END) AS x30_incision_healing,
 MAX(CASE WHEN seq=30 THEN anesthesia END) AS x30_anesthesia,
 MAX(CASE WHEN seq=30 THEN anesthesia_grade END) AS x30_anesthesia_grade,
 MAX(CASE WHEN seq=30 THEN anesthetist END) AS x30_anesthetist,
 MAX(CASE WHEN seq=31 THEN oper_code END) AS x31_oper_code,
 MAX(CASE WHEN seq=31 THEN oper_name END) AS x31_oper_name,
 MAX(CASE WHEN seq=31 THEN oper_date END) AS x31_oper_date,
 MAX(CASE WHEN seq=31 THEN oper_level END) AS x31_oper_level,
 MAX(CASE WHEN seq=31 THEN duration_min END) AS x31_duration_min,
 MAX(CASE WHEN seq=31 THEN surgeon END) AS x31_surgeon,
 MAX(CASE WHEN seq=31 THEN assistant1 END) AS x31_assistant1,
 MAX(CASE WHEN seq=31 THEN assistant2 END) AS x31_assistant2,
 MAX(CASE WHEN seq=31 THEN incision_healing END) AS x31_incision_healing,
 MAX(CASE WHEN seq=31 THEN anesthesia END) AS x31_anesthesia,
 MAX(CASE WHEN seq=31 THEN anesthesia_grade END) AS x31_anesthesia_grade,
 MAX(CASE WHEN seq=31 THEN anesthetist END) AS x31_anesthetist,
 MAX(CASE WHEN seq=32 THEN oper_code END) AS x32_oper_code,
 MAX(CASE WHEN seq=32 THEN oper_name END) AS x32_oper_name,
 MAX(CASE WHEN seq=32 THEN oper_date END) AS x32_oper_date,
 MAX(CASE WHEN seq=32 THEN oper_level END) AS x32_oper_level,
 MAX(CASE WHEN seq=32 THEN duration_min END) AS x32_duration_min,
 MAX(CASE WHEN seq=32 THEN surgeon END) AS x32_surgeon,
 MAX(CASE WHEN seq=32 THEN assistant1 END) AS x32_assistant1,
 MAX(CASE WHEN seq=32 THEN assistant2 END) AS x32_assistant2,
 MAX(CASE WHEN seq=32 THEN incision_healing END) AS x32_incision_healing,
 MAX(CASE WHEN seq=32 THEN anesthesia END) AS x32_anesthesia,
 MAX(CASE WHEN seq=32 THEN anesthesia_grade END) AS x32_anesthesia_grade,
 MAX(CASE WHEN seq=32 THEN anesthetist END) AS x32_anesthetist,
 MAX(CASE WHEN seq=33 THEN oper_code END) AS x33_oper_code,
 MAX(CASE WHEN seq=33 THEN oper_name END) AS x33_oper_name,
 MAX(CASE WHEN seq=33 THEN oper_date END) AS x33_oper_date,
 MAX(CASE WHEN seq=33 THEN oper_level END) AS x33_oper_level,
 MAX(CASE WHEN seq=33 THEN duration_min END) AS x33_duration_min,
 MAX(CASE WHEN seq=33 THEN surgeon END) AS x33_surgeon,
 MAX(CASE WHEN seq=33 THEN assistant1 END) AS x33_assistant1,
 MAX(CASE WHEN seq=33 THEN assistant2 END) AS x33_assistant2,
 MAX(CASE WHEN seq=33 THEN incision_healing END) AS x33_incision_healing,
 MAX(CASE WHEN seq=33 THEN anesthesia END) AS x33_anesthesia,
 MAX(CASE WHEN seq=33 THEN anesthesia_grade END) AS x33_anesthesia_grade,
 MAX(CASE WHEN seq=33 THEN anesthetist END) AS x33_anesthetist,
 MAX(CASE WHEN seq=34 THEN oper_code END) AS x34_oper_code,
 MAX(CASE WHEN seq=34 THEN oper_name END) AS x34_oper_name,
 MAX(CASE WHEN seq=34 THEN oper_date END) AS x34_oper_date,
 MAX(CASE WHEN seq=34 THEN oper_level END) AS x34_oper_level,
 MAX(CASE WHEN seq=34 THEN duration_min END) AS x34_duration_min,
 MAX(CASE WHEN seq=34 THEN surgeon END) AS x34_surgeon,
 MAX(CASE WHEN seq=34 THEN assistant1 END) AS x34_assistant1,
 MAX(CASE WHEN seq=34 THEN assistant2 END) AS x34_assistant2,
 MAX(CASE WHEN seq=34 THEN incision_healing END) AS x34_incision_healing,
 MAX(CASE WHEN seq=34 THEN anesthesia END) AS x34_anesthesia,
 MAX(CASE WHEN seq=34 THEN anesthesia_grade END) AS x34_anesthesia_grade,
 MAX(CASE WHEN seq=34 THEN anesthetist END) AS x34_anesthetist,
 MAX(CASE WHEN seq=35 THEN oper_code END) AS x35_oper_code,
 MAX(CASE WHEN seq=35 THEN oper_name END) AS x35_oper_name,
 MAX(CASE WHEN seq=35 THEN oper_date END) AS x35_oper_date,
 MAX(CASE WHEN seq=35 THEN oper_level END) AS x35_oper_level,
 MAX(CASE WHEN seq=35 THEN duration_min END) AS x35_duration_min,
 MAX(CASE WHEN seq=35 THEN surgeon END) AS x35_surgeon,
 MAX(CASE WHEN seq=35 THEN assistant1 END) AS x35_assistant1,
 MAX(CASE WHEN seq=35 THEN assistant2 END) AS x35_assistant2,
 MAX(CASE WHEN seq=35 THEN incision_healing END) AS x35_incision_healing,
 MAX(CASE WHEN seq=35 THEN anesthesia END) AS x35_anesthesia,
 MAX(CASE WHEN seq=35 THEN anesthesia_grade END) AS x35_anesthesia_grade,
 MAX(CASE WHEN seq=35 THEN anesthetist END) AS x35_anesthetist,
 MAX(CASE WHEN seq=36 THEN oper_code END) AS x36_oper_code,
 MAX(CASE WHEN seq=36 THEN oper_name END) AS x36_oper_name,
 MAX(CASE WHEN seq=36 THEN oper_date END) AS x36_oper_date,
 MAX(CASE WHEN seq=36 THEN oper_level END) AS x36_oper_level,
 MAX(CASE WHEN seq=36 THEN duration_min END) AS x36_duration_min,
 MAX(CASE WHEN seq=36 THEN surgeon END) AS x36_surgeon,
 MAX(CASE WHEN seq=36 THEN assistant1 END) AS x36_assistant1,
 MAX(CASE WHEN seq=36 THEN assistant2 END) AS x36_assistant2,
 MAX(CASE WHEN seq=36 THEN incision_healing END) AS x36_incision_healing,
 MAX(CASE WHEN seq=36 THEN anesthesia END) AS x36_anesthesia,
 MAX(CASE WHEN seq=36 THEN anesthesia_grade END) AS x36_anesthesia_grade,
 MAX(CASE WHEN seq=36 THEN anesthetist END) AS x36_anesthetist,
 MAX(CASE WHEN seq=37 THEN oper_code END) AS x37_oper_code,
 MAX(CASE WHEN seq=37 THEN oper_name END) AS x37_oper_name,
 MAX(CASE WHEN seq=37 THEN oper_date END) AS x37_oper_date,
 MAX(CASE WHEN seq=37 THEN oper_level END) AS x37_oper_level,
 MAX(CASE WHEN seq=37 THEN duration_min END) AS x37_duration_min,
 MAX(CASE WHEN seq=37 THEN surgeon END) AS x37_surgeon,
 MAX(CASE WHEN seq=37 THEN assistant1 END) AS x37_assistant1,
 MAX(CASE WHEN seq=37 THEN assistant2 END) AS x37_assistant2,
 MAX(CASE WHEN seq=37 THEN incision_healing END) AS x37_incision_healing,
 MAX(CASE WHEN seq=37 THEN anesthesia END) AS x37_anesthesia,
 MAX(CASE WHEN seq=37 THEN anesthesia_grade END) AS x37_anesthesia_grade,
 MAX(CASE WHEN seq=37 THEN anesthetist END) AS x37_anesthetist,
 MAX(CASE WHEN seq=38 THEN oper_code END) AS x38_oper_code,
 MAX(CASE WHEN seq=38 THEN oper_name END) AS x38_oper_name,
 MAX(CASE WHEN seq=38 THEN oper_date END) AS x38_oper_date,
 MAX(CASE WHEN seq=38 THEN oper_level END) AS x38_oper_level,
 MAX(CASE WHEN seq=38 THEN duration_min END) AS x38_duration_min,
 MAX(CASE WHEN seq=38 THEN surgeon END) AS x38_surgeon,
 MAX(CASE WHEN seq=38 THEN assistant1 END) AS x38_assistant1,
 MAX(CASE WHEN seq=38 THEN assistant2 END) AS x38_assistant2,
 MAX(CASE WHEN seq=38 THEN incision_healing END) AS x38_incision_healing,
 MAX(CASE WHEN seq=38 THEN anesthesia END) AS x38_anesthesia,
 MAX(CASE WHEN seq=38 THEN anesthesia_grade END) AS x38_anesthesia_grade,
 MAX(CASE WHEN seq=38 THEN anesthetist END) AS x38_anesthetist,
 MAX(CASE WHEN seq=39 THEN oper_code END) AS x39_oper_code,
 MAX(CASE WHEN seq=39 THEN oper_name END) AS x39_oper_name,
 MAX(CASE WHEN seq=39 THEN oper_date END) AS x39_oper_date,
 MAX(CASE WHEN seq=39 THEN oper_level END) AS x39_oper_level,
 MAX(CASE WHEN seq=39 THEN duration_min END) AS x39_duration_min,
 MAX(CASE WHEN seq=39 THEN surgeon END) AS x39_surgeon,
 MAX(CASE WHEN seq=39 THEN assistant1 END) AS x39_assistant1,
 MAX(CASE WHEN seq=39 THEN assistant2 END) AS x39_assistant2,
 MAX(CASE WHEN seq=39 THEN incision_healing END) AS x39_incision_healing,
 MAX(CASE WHEN seq=39 THEN anesthesia END) AS x39_anesthesia,
 MAX(CASE WHEN seq=39 THEN anesthesia_grade END) AS x39_anesthesia_grade,
 MAX(CASE WHEN seq=39 THEN anesthetist END) AS x39_anesthetist,
 MAX(CASE WHEN seq=40 THEN oper_code END) AS x40_oper_code,
 MAX(CASE WHEN seq=40 THEN oper_name END) AS x40_oper_name,
 MAX(CASE WHEN seq=40 THEN oper_date END) AS x40_oper_date,
 MAX(CASE WHEN seq=40 THEN oper_level END) AS x40_oper_level,
 MAX(CASE WHEN seq=40 THEN duration_min END) AS x40_duration_min,
 MAX(CASE WHEN seq=40 THEN surgeon END) AS x40_surgeon,
 MAX(CASE WHEN seq=40 THEN assistant1 END) AS x40_assistant1,
 MAX(CASE WHEN seq=40 THEN assistant2 END) AS x40_assistant2,
 MAX(CASE WHEN seq=40 THEN incision_healing END) AS x40_incision_healing,
 MAX(CASE WHEN seq=40 THEN anesthesia END) AS x40_anesthesia,
 MAX(CASE WHEN seq=40 THEN anesthesia_grade END) AS x40_anesthesia_grade,
 MAX(CASE WHEN seq=40 THEN anesthetist END) AS x40_anesthetist
 FROM drg.t_drg_oper WHERE oper_type=2 AND COALESCE(is_deleted,0)=0
 GROUP BY mr_id
) oo ON oo.mr_id = mr.id
LEFT JOIN (
 SELECT mr_id,
 MAX(CASE WHEN fee_code='01' THEN amount END) AS f_01,
 MAX(CASE WHEN fee_code='02' THEN amount END) AS f_02,
 MAX(CASE WHEN fee_code='03' THEN amount END) AS f_03,
 MAX(CASE WHEN fee_code='04' THEN amount END) AS f_04,
 MAX(CASE WHEN fee_code='05' THEN amount END) AS f_05,
 MAX(CASE WHEN fee_code='06' THEN amount END) AS f_06,
 MAX(CASE WHEN fee_code='07' THEN amount END) AS f_07,
 MAX(CASE WHEN fee_code='08' THEN amount END) AS f_08,
 MAX(CASE WHEN fee_code='09' THEN amount END) AS f_09,
 MAX(CASE WHEN fee_code='09a' THEN amount END) AS f_09a,
 MAX(CASE WHEN fee_code='10' THEN amount END) AS f_10,
 MAX(CASE WHEN fee_code='10a' THEN amount END) AS f_10a,
 MAX(CASE WHEN fee_code='10b' THEN amount END) AS f_10b,
 MAX(CASE WHEN fee_code='11' THEN amount END) AS f_11,
 MAX(CASE WHEN fee_code='12' THEN amount END) AS f_12,
 MAX(CASE WHEN fee_code='13' THEN amount END) AS f_13,
 MAX(CASE WHEN fee_code='13a' THEN amount END) AS f_13a,
 MAX(CASE WHEN fee_code='14' THEN amount END) AS f_14,
 MAX(CASE WHEN fee_code='15' THEN amount END) AS f_15,
 MAX(CASE WHEN fee_code='16' THEN amount END) AS f_16,
 MAX(CASE WHEN fee_code='17' THEN amount END) AS f_17,
 MAX(CASE WHEN fee_code='18' THEN amount END) AS f_18,
 MAX(CASE WHEN fee_code='19' THEN amount END) AS f_19,
 MAX(CASE WHEN fee_code='20' THEN amount END) AS f_20,
 MAX(CASE WHEN fee_code='21' THEN amount END) AS f_21,
 MAX(CASE WHEN fee_code='22' THEN amount END) AS f_22,
 MAX(CASE WHEN fee_code='23' THEN amount END) AS f_23,
 MAX(CASE WHEN fee_code='24' THEN amount END) AS f_24
 FROM drg.t_drg_fee WHERE COALESCE(is_deleted,0)=0
 GROUP BY mr_id
) f ON f.mr_id = mr.id;

-- ==================== drg.medical_record_fact ====================
CREATE OR REPLACE VIEW drg.medical_record_fact AS
 SELECT v.id,
 v.`出院科别` AS dept_code,
 COALESCE(d.dept_name, ('科室' || v.`出院科别`)) AS dept_name,
 STR_TO_DATE(v.`出院时间`, '%Y/%m/%d') AS discharge_date,
 DATE_FORMAT(STR_TO_DATE(v.`出院时间`, '%Y/%m/%d'), '%Y-%m') AS month_key,
 CASE
 WHEN v.`实际住院（天）` REGEXP '^[0-9]+(\\.[0-9]+)?$' THEN CAST(v.`实际住院（天）` AS DECIMAL(20,6))
 ELSE CAST(NULL AS DECIMAL(20,6))
 END AS los_days,
 CASE
 WHEN v.`住院总费用` REGEXP '^[0-9]+(\\.[0-9]+)?$' THEN CAST(v.`住院总费用` AS DECIMAL(20,6))
 ELSE CAST(NULL AS DECIMAL(20,6))
 END AS total_cost,
 CASE
 WHEN v.`住院总费用其中自付金额` REGEXP '^[0-9]+(\\.[0-9]+)?$' THEN CAST(v.`住院总费用其中自付金额` AS DECIMAL(20,6))
 ELSE CAST(NULL AS DECIMAL(20,6))
 END AS self_pay,
 v.`离院方式` AS discharge_way,
 v.`离院方式` = '5' AS is_death,
 v.`离院方式` = '4' AS is_noncompliant,
 NULLIF(v.`出院主要诊断编码`, '') AS dx_code,
 NULLIF(v.`出院主要诊断名称`, '') AS dx_name,
 NULLIF(v.`主要手术操作名称`, '') AS surgery_name,
 NULLIF(v.`主要手术操作编码`, '') AS surgery_code,
 NULLIF(v.`主要手术操作级别`, '-') AS surgery_level,
 COALESCE(v.`主要手术操作级别`, '-') <> '-' AS has_surgery,
 NULLIF(v.`医疗付费方式`, '') AS pay_way,
 NULLIF(v.`入院途径`, '') AS admission_way,
 NULLIF(v.`年龄（岁）`, '') AS age,
 NULLIF(v.`性别`, '') AS gender,
 NULLIF(v.`病案质量`, '') AS record_quality,
 NULLIF(v.`是否为日间手术`, '') AS day_surgery
 FROM drg.v_drg_mr_wide v
 LEFT JOIN drg.t_drg_dept_dict d ON d.dept_code = v.`出院科别` AND d.is_deleted = 0
 WHERE v.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_anomaly' AND index_name='idx_drg_anomaly_record') > 0, 'SELECT 1', 'CREATE INDEX `idx_drg_anomaly_record` ON `drg`.`t_drg_anomaly` (`record_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_anomaly' AND index_name='idx_drg_anomaly_severity') > 0, 'SELECT 1', 'CREATE INDEX `idx_drg_anomaly_severity` ON `drg`.`t_drg_anomaly` (`severity`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_anomaly' AND index_name='idx_drg_anomaly_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_drg_anomaly_type` ON `drg`.`t_drg_anomaly` (`anomaly_type`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_cn_catalog' AND index_name='idx_cn_drg_adrg') > 0, 'SELECT 1', 'CREATE INDEX `idx_cn_drg_adrg` ON `drg`.`t_drg_cn_catalog` (`adrg_code`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_cn_catalog' AND index_name='idx_cn_drg_drg') > 0, 'SELECT 1', 'CREATE INDEX `idx_cn_drg_drg` ON `drg`.`t_drg_cn_catalog` (`drg_code`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_cn_catalog' AND index_name='idx_cn_drg_mdc') > 0, 'SELECT 1', 'CREATE INDEX `idx_cn_drg_mdc` ON `drg`.`t_drg_cn_catalog` (`mdc_code`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_group' AND index_name='idx_drg_analysis_drg') > 0, 'SELECT 1', 'CREATE INDEX `idx_drg_analysis_drg` ON `drg`.`t_drg_group` (`drg_code`, `analysis_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_group' AND index_name='idx_drg_analysis_mdc') > 0, 'SELECT 1', 'CREATE INDEX `idx_drg_analysis_mdc` ON `drg`.`t_drg_group` (`mdc_code`, `analysis_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_group' AND index_name='idx_drg_analysis_period') > 0, 'SELECT 1', 'CREATE INDEX `idx_drg_analysis_period` ON `drg`.`t_drg_group` (`analysis_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_main' AND index_name='idx_t_drg_main_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_main_code` ON `drg`.`t_drg_main` (`drg_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_main' AND index_name='idx_t_drg_main_record') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_main_record` ON `drg`.`t_drg_main` (`record_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_mr' AND index_name='idx_medical_record_dept_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_medical_record_dept_code` ON `drg`.`t_drg_mr` (`出院科别`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_mr' AND index_name='idx_medical_record_discharge_time_pattern') > 0, 'SELECT 1', 'CREATE INDEX `idx_medical_record_discharge_time_pattern` ON `drg`.`t_drg_mr` (`出院时间`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_mr' AND index_name='idx_medical_record_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_medical_record_org` ON `drg`.`t_drg_mr` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_mr' AND index_name='idx_medical_record_patient') > 0, 'SELECT 1', 'CREATE INDEX `idx_medical_record_patient` ON `drg`.`t_drg_mr` (`组织机构代码`(191), `病案号`(191), `住院次数`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_perf_ind' AND index_name='idx_perf_indicator_sort') > 0, 'SELECT 1', 'CREATE INDEX `idx_perf_indicator_sort` ON `drg`.`t_drg_perf_ind` (`sort_order`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_perf_ind' AND index_name='idx_perf_indicator_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_perf_indicator_type` ON `drg`.`t_drg_perf_ind` (`indicator_type`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_perf_ind_ext' AND index_name='idx_perf_ext_indicator') > 0, 'SELECT 1', 'CREATE INDEX `idx_perf_ext_indicator` ON `drg`.`t_drg_perf_ind_ext` (`indicator_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_surgery_catalog' AND index_name='idx_surg_catalog_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_surg_catalog_code` ON `drg`.`t_drg_surgery_catalog` (`procedure_code`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_surgery_catalog' AND index_name='idx_surg_catalog_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_surg_catalog_type` ON `drg`.`t_drg_surgery_catalog` (`catalog_type`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_diag' AND index_name='idx_t_drg_diag_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_diag_code` ON `drg`.`t_drg_diag` (`dx_code`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_oper' AND index_name='idx_t_drg_oper_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_oper_code` ON `drg`.`t_drg_oper` (`oper_code`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_drg_oper' AND index_name='idx_t_drg_oper_level') > 0, 'SELECT 1', 'CREATE INDEX `idx_t_drg_oper_level` ON `drg`.`t_drg_oper` (`oper_level`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='t_drg_diag' AND constraint_name='t_drg_diag_mr_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `drg`.`t_drg_diag` ADD CONSTRAINT `t_drg_diag_mr_id_fkey` FOREIGN KEY (`mr_id`) REFERENCES `drg`.`t_drg_mr` (`id`) ON DELETE CASCADE');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='t_drg_oper' AND constraint_name='t_drg_oper_mr_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `drg`.`t_drg_oper` ADD CONSTRAINT `t_drg_oper_mr_id_fkey` FOREIGN KEY (`mr_id`) REFERENCES `drg`.`t_drg_mr` (`id`) ON DELETE CASCADE');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND table_name='t_drg_fee' AND constraint_name='t_drg_fee_mr_id_fkey') > 0, 'SELECT 1', 'ALTER TABLE `drg`.`t_drg_fee` ADD CONSTRAINT `t_drg_fee_mr_id_fkey` FOREIGN KEY (`mr_id`) REFERENCES `drg`.`t_drg_mr` (`id`) ON DELETE CASCADE');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

INSERT INTO drg.t_drg_hqms_single_disease (disease_code, disease_name, icd_dx, icd_oper, exclude_dx, age_from, age_to)
VALUES
    ('HQMS-01', '急性心肌梗死',       'I21',     NULL, NULL, NULL, NULL),
    ('HQMS-02', '心力衰竭',           'I11.0,I13.0,I13.2,I50', NULL, NULL, NULL, NULL),
    ('HQMS-03', '肺炎（住院、成人）', 'J13,J14,J15,J18', NULL, NULL, NULL, NULL),
    ('HQMS-04', '肺炎（住院、儿童）', 'J13,J14,J15,J18', NULL, NULL, NULL, NULL),
    ('HQMS-05', '脑梗死',             'I63',     NULL, 'I63.301,I63.302,I63.401,I63.801,I63.802', NULL, NULL),
    ('HQMS-06', '髋关节置换术',       NULL,      '81.5100,81.5200', NULL, NULL, NULL),
    ('HQMS-07', '膝关节置换术',       NULL,      '81.54',          NULL, NULL, NULL),
    ('HQMS-08', '冠状动脉旁路移植术', NULL,      '36.1',           NULL, NULL, NULL),
    ('HQMS-09', '剖宫产',             NULL,      '74.0,74.1,74.2', NULL, NULL, NULL),
    ('HQMS-10', '慢性阻塞性肺疾病',   'J44.0,J44.1,J44.9', NULL, NULL, NULL, NULL)
ON DUPLICATE KEY UPDATE
    disease_name = VALUES(disease_name),
    icd_dx       = VALUES(icd_dx),
    icd_oper     = VALUES(icd_oper),
    exclude_dx   = VALUES(exclude_dx),
    age_from     = VALUES(age_from),
    age_to       = VALUES(age_to),
    updated_at   = now();

INSERT INTO drg.t_drg_clinical_path_single_disease (disease_code, disease_name, icd_dx, icd_oper, exclude_dx, age_from, age_to)
VALUES
    ('SD-01',  '慢性阻塞性肺疾病急性发作（住院）', 'J44.0,J44.1,J44.9', NULL, NULL, 18, NULL),
    ('SD-02',  '哮喘（成人，急性发作，住院）',     'J45,J46',           NULL, NULL, 18, NULL),
    ('SD-03',  '社区获得性肺炎（儿童，首次住院）', 'J13,J16,J18',       NULL, NULL, 2,  17),
    ('SD-04',  '社区获得性肺炎（成人，首次住院）', 'J13,J16,J18',       NULL, NULL, 18, NULL),
    ('SD-05',  '急性肺血栓栓塞症',                 'I26.9',             NULL, NULL, NULL, NULL),
    ('SD-06',  '哮喘（儿童，住院）',               'J45,J46',           NULL, NULL, 2,  17),
    ('SD-07',  '口腔种植术',                       NULL,                '23.5,23.6,76.09,76.91,76.92,22.79', NULL, NULL, NULL),
    ('SD-08',  '腮腺肿瘤（手术治疗）',             'D11.0,D33.2,D10.5,C07,C71.9,C10.2', '26.2,26.3,04.42,04.03,04.04,40.30', NULL, NULL, NULL),
    ('SD-09',  '舌鳞状细胞癌（手术治疗）',         'C01,C02',           '25.1,25.4,40.5', NULL, NULL, NULL),
    ('SD-10',  '终末期肾病血液透析',               'N18.0',             '38.95,39.27,39.42,39.95', NULL, NULL, NULL),
    ('SD-11',  '糖尿病肾病',                       'E10,E14',           '55.23', NULL, NULL, NULL),
    ('SD-12',  '终末期肾病腹膜透析',               'N18.0',             '54.99', NULL, NULL, NULL),
    ('SD-13',  '脑梗死（首次住院）',               'I63.0,I63.9',       NULL, NULL, NULL, NULL),
    ('SD-14',  '惊厥性癫痫持续状态',               'G41.0,G41.8,G41.9', NULL, NULL, NULL, NULL),
    ('SD-15',  '帕金森病',                         'G20.',              NULL, NULL, NULL, NULL),
    ('SD-16',  '脑出血',                           'I61.0,I61.9',       NULL, NULL, NULL, NULL),
    ('SD-17',  '短暂性脑缺血发作',                 'G45.0,G45.4,G45.8,G45.9', NULL, NULL, NULL, NULL),
    ('SD-18',  '急性动脉瘤性蛛网膜下腔出血（初发，手术治疗）', 'I60.0,I60.9', '01.3,02.2,02.3,38.3,38.4,38.6,39.5', NULL, NULL, NULL),
    ('SD-19',  '胶质瘤（初发，手术治疗）',         'C71',               '01.52,01.53,01.59', NULL, NULL, NULL),
    ('SD-20',  '脑膜瘤（初发手术治疗）',           'C70.0,C70.9,D32.0,D32.9,D42.9', '01.51,01.59', NULL, NULL, NULL),
    ('SD-21',  '垂体腺瘤（初发，手术治疗）',       'D35.2,C75.1,D44.3,E22.0,E23.6', '07.61,07.69,07.71,07.72,07.79,01.59', NULL, NULL, NULL),
    ('SD-22',  '剖宫产',                           NULL,                '74.0,74.1,74.2,74.4,74.99', NULL, NULL, NULL),
    ('SD-23',  '异位妊娠（手术治疗）',             'O00',               '65.01,66.01,66.02,66.62,66.95,74.3', NULL, NULL, NULL),
    ('SD-24',  '子宫肌瘤（手术治疗）',             'D25',               '68.3,68.5,68.29,68.9', NULL, NULL, NULL),
    ('SD-25',  '房颤',                             'I48',               NULL, NULL, NULL, NULL),
    ('SD-26',  '急性心肌梗死（ST段抬高型，首次住院）', 'I21.0,I21.3',    NULL, NULL, NULL, NULL),
    ('SD-27',  '心力衰竭',                         'I05,I09,I11,I13,I20,I21,I40,I41,I42,I43,I50', NULL, NULL, NULL, NULL),
    ('SD-28',  '房间隔缺损手术',                   NULL,                '35.51,35.52,35.61,35.71', NULL, NULL, NULL),
    ('SD-29',  '主动脉瓣置换术',                   NULL,                '35.0,35.2', NULL, NULL, NULL),
    ('SD-30',  '冠状动脉旁路移植术',               NULL,                '36.1', NULL, NULL, NULL),
    ('SD-31',  '二尖瓣置换术',                     NULL,                '35.02,35.12,35.23,35.24', NULL, NULL, NULL),
    ('SD-32',  '室间隔缺损手术',                   NULL,                '35.53,35.55,35.62,35.72', NULL, NULL, NULL),
    ('SD-33',  '主动脉腔内修复术',                 NULL,                '39.73,39.78,39.71', NULL, NULL, NULL),
    ('SD-34',  '原发性急性闭角型青光眼（手术治疗）', 'H26.2,H40.0,H40.2,H40.9', '12.71,12.73,10.1,10.49,10.6,10.91,10.99,12.11,12.12,12.64,12.66,12.67,12.79,12.83,12.85,12.87,12.91,12.92,12.99,13.19,13.3,13.41,13.59,13.70,13.71,13.90,14.73,14.74,14.79', NULL, NULL, NULL),
    ('SD-35',  '复杂性视网膜脱离（手术治疗）',     'H33.0,H33.5,E10.3,E11.3,E14.3,H59.8', '13.19,13.3,13.41,13.42,13.43,13.59,13.64,13.65,13.69,13.70,13.71,13.72,13.8,13.90,14.29,14.31,14.49,14.51,14.52,14.53,14.54,14.59,14.71,14.72,14.73,14.74,14.75,14.9', NULL, NULL, NULL),
    ('SD-36',  '髋关节置换术',                     NULL,                '81.51,81.53,00.7', NULL, NULL, NULL),
    ('SD-37',  '膝关节置换术',                     NULL,                '00.80,00.84,81.54,81.55', NULL, NULL, NULL),
    ('SD-38',  '发育性髋关节发育不良',             'Q65.0,Q65.6,Q65.8,Q65.9', '79.85,77.25,77.29', NULL, NULL, NULL),
    ('SD-39',  '乳腺癌（手术治疗）',               'C50',               '85.2,85.4', NULL, NULL, NULL),
    ('SD-40',  '甲状腺癌（手术治疗）',             'C73',               '06.2,06.5', NULL, NULL, NULL),
    ('SD-41',  '结肠癌（手术治疗）',               'C18',               '17.31,17.36,45.73,45.79,17.39,45.4,45.8', NULL, NULL, NULL),
    ('SD-42',  '胃癌（手术治疗）',                 'C16',               '43.4,43.9', NULL, NULL, NULL),
    ('SD-43',  '肺癌（手术治疗）',                 'C34',               '32.2,32.6,32.9', NULL, NULL, NULL),
    ('SD-44',  '宫颈癌（手术治疗）',               'C53',               '67.2,67.4,68.4,68.5,68.6,68.7', NULL, NULL, NULL),
    ('SD-45',  '甲状腺结节（手术治疗）',           'D34,E04.0,E04.1,E04.2,E04.9', '06.2,06.5', NULL, NULL, NULL),
    ('SD-46',  'HBV感染分娩母婴阻断',              'O98.4,Z22.5,Z37',   NULL, NULL, NULL, NULL),
    ('SD-47',  '住院精神疾病',                     'F00,F99',           NULL, NULL, NULL, NULL),
    ('SD-48',  '严重脓毒症和脓毒症休克早期治疗',   'A40.0,A40.9,A41.0,A41.9,A02.1,A22.7,A32.7,A42.70,A54.8,B00.701,B37.700,B49,R57.2,R57.8,T80.2,T81.40,T81.41,T88.0', NULL, NULL, NULL, NULL),
    ('SD-49',  '急性呼吸窘迫综合征',               'J80.,J81.,O99.5,J95.8', NULL, NULL, NULL, NULL),
    ('SD-50',  '急性重症胰腺炎（初始治疗）',       'K85.0,K85.9',       NULL, NULL, NULL, NULL),
    ('SD-51',  '儿童急性淋巴细胞白血病（初始诱导化疗）', 'C91.0', '99.25', NULL, NULL, 17),
    ('SD-52',  '儿童急性早幼粒细胞白血病（初始化疗）', 'C92.4,Z51.2', '99.25,03.92', NULL, NULL, 17),
    ('SD-53',  '围手术期预防深静脉血栓栓塞',       NULL,                '35.00,35.04,35.21,35.28,81.01,81.08,81.31,81.38,81.51,81.53,00.80,00.83,43.6,43.7,43.8,43.9,45.7,48.5,48.6,50.3,55.4,55.5,57.6,57.7,65.2,65.3,65.4,65.5,65.6,68.2,68.3,68.4,68.5,68.6,68.7,68.8,00.7,81.54,81.55,36.1', NULL, NULL, NULL),
    ('SD-54',  '围手术期预防感染',                 NULL,                '06.2,06.5,13.0,13.9,17.11,17.13,17.21,17.24,53.00,53.17,85.2,85.4,80.50,80.59,76.72,76.79,79.30,79.39,78.5,78.6,65.2,65.6,83.11,83.14,62.0,62.9,64.0,64.4,81.51,81.53,00.80,00.83,80.6,38.1,81.1,01.24,03.53,21.72,76.94,79.8,64.9,35.62,35.61,00.7,81.54,81.55,36.1,74.0,74.1,74.2,74.4,74.99', NULL, NULL, NULL),
    ('SD-55',  '中高危风险患者预防静脉血栓栓塞症', 'C00,C97',           NULL, NULL, NULL, NULL)
ON DUPLICATE KEY UPDATE
    disease_name = VALUES(disease_name),
    icd_dx       = VALUES(icd_dx),
    icd_oper     = VALUES(icd_oper),
    exclude_dx   = VALUES(exclude_dx),
    age_from     = VALUES(age_from),
    age_to       = VALUES(age_to),
    updated_at   = now();

UPDATE drg.t_drg_hqms_single_disease
SET age_from = 18, age_to = NULL, updated_at = now()
WHERE disease_code = 'HQMS-03';

UPDATE drg.t_drg_hqms_single_disease
SET age_from = NULL, age_to = 17, updated_at = now()
WHERE disease_code = 'HQMS-04';
