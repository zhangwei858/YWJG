-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：
--   D:/代码库/YWJG/services/quota/backend/db/migration_pg/V1__baseline.sql
--   D:/代码库/YWJG/services/quota/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql
--   D:/代码库/YWJG/services/quota/backend/db/migration_pg/V3__consume_state.sql
-- 人工覆写：D:/代码库/YWJG/tools/mysql-migration/manual/quota.manual.sql
-- 生成命令：D:/代码库/YWJG/tools/mysql-migration/ddl_convert.py D:/代码库/YWJG/services/quota/backend/db/migration_pg/V1__baseline.sql D:/代码库/YWJG/services/quota/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql D:/代码库/YWJG/services/quota/backend/db/migration_pg/V3__consume_state.sql --out D:/代码库/YWJG/services/quota/backend/db/migration --strict --manual D:/代码库/YWJG/tools/mysql-migration/manual/quota.manual.sql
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

-- ==================== public.mv_quality_trend_monthly ====================
CREATE TABLE IF NOT EXISTS `public`.`mv_quality_trend_monthly` (
  `indicator_code` VARCHAR(32) NOT NULL COMMENT 'indicator编码',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `month` DATE NOT NULL COMMENT '统计月份（当月 1 号）',
  `avg_value` DECIMAL(20,6) NULL COMMENT '月度均值',
  `max_value` DECIMAL(20,6) NULL COMMENT '月度最大值',
  `min_value` DECIMAL(20,6) NULL COMMENT '月度最小值',
  -- 对应 PG 的 idx_mv_quality_trend_unique：物化视图无主键，唯一键即行标识
  UNIQUE KEY `idx_mv_quality_trend_unique` (`indicator_code`, `dept_id`, `month`)
) ENGINE=InnoDB COMMENT='物化视图替代：质量指标月度趋势（预聚合 quota.t_quota_qc_data）';

-- ==================== public.sp_refresh_mv_quality_trend_monthly ====================
DROP PROCEDURE IF EXISTS `public`.`sp_refresh_mv_quality_trend_monthly`;
DELIMITER //
CREATE PROCEDURE `public`.`sp_refresh_mv_quality_trend_monthly`()
BEGIN
    -- 月截断：PG 用 date_trunc('month', x)。MySQL 的 MAKEDATE(y, n) 里 n 是"年第几天"，
    -- 用它做月截断会得到 1 月 9 号这类错值，必须走 DATE_FORMAT + CAST。
    DROP TABLE IF EXISTS `public`.`mv_quality_trend_monthly_new`;
    CREATE TABLE `public`.`mv_quality_trend_monthly_new` LIKE `public`.`mv_quality_trend_monthly`;
    INSERT INTO `public`.`mv_quality_trend_monthly_new`
        (`indicator_code`, `dept_id`, `month`, `avg_value`, `max_value`, `min_value`)
    SELECT qd.`indicator_code`,
           qd.`dept_id`,
           CAST(DATE_FORMAT(qd.`period_start`, '%Y-%m-01') AS DATE) AS `month`,
           AVG(qd.`value`), MAX(qd.`value`), MIN(qd.`value`)
      FROM `quota`.`t_quota_qc_data` qd
     WHERE COALESCE(qd.`is_deleted`, 0) = 0
     GROUP BY qd.`indicator_code`, qd.`dept_id`,
              CAST(DATE_FORMAT(qd.`period_start`, '%Y-%m-01') AS DATE);
    DROP TABLE IF EXISTS `public`.`mv_quality_trend_monthly_old`;
    RENAME TABLE `public`.`mv_quality_trend_monthly` TO `public`.`mv_quality_trend_monthly_old`,
                 `public`.`mv_quality_trend_monthly_new` TO `public`.`mv_quality_trend_monthly`;
    DROP TABLE IF EXISTS `public`.`mv_quality_trend_monthly_old`;
END //
DELIMITER ;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='mv_quality_trend_monthly' AND index_name='idx_mv_quality_trend_unique') > 0, 'SELECT 1', 'CREATE UNIQUE INDEX `idx_mv_quality_trend_unique` ON `public`.`mv_quality_trend_monthly` (`indicator_code`, `dept_id`, `month`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;


USE `quota`;
SET time_zone = '+08:00';

-- ==================== quota.ph_assessment_indicators ====================
CREATE TABLE IF NOT EXISTS `ph_assessment_indicators` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `dimension` TEXT NOT NULL,
  `indicator_code` TEXT NOT NULL,
  `indicator_name` TEXT NOT NULL,
  `unit` TEXT NULL,
  `target_value` TEXT NULL,
  `direction` TEXT NULL,
  `is_national_monitor` INT NULL DEFAULT 0,
  `weight` FLOAT NULL DEFAULT 1,
  `sort_order` INT NULL DEFAULT 0,
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== quota.ph_assessment_scores ====================
CREATE TABLE IF NOT EXISTS `ph_assessment_scores` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `indicator_id` INT NOT NULL,
  `current_value` FLOAT NULL DEFAULT 0,
  `score` FLOAT NULL DEFAULT 0,
  `max_score` FLOAT NULL DEFAULT 100,
  `national_avg` FLOAT NULL DEFAULT 0,
  `province_avg` FLOAT NULL DEFAULT 0,
  `rank_national` INT NULL DEFAULT 0,
  `rank_province` INT NULL DEFAULT 0,
  `trend` TEXT NULL DEFAULT ('持平'),
  `status` TEXT NULL DEFAULT ('达标'),
  `eval_period` TEXT NULL,
  `data_source` TEXT NULL,
  `remark` TEXT NULL,
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC;

-- ==================== quota.t_quota_acc_chap -- 等级评审章节表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_acc_chap` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `part` INT NOT NULL COMMENT 'part',
  `chapter_number` VARCHAR(16) NOT NULL COMMENT 'chapter_number',
  `chapter_name` VARCHAR(128) NOT NULL COMMENT 'chapter名称',
  `description` TEXT NULL COMMENT '描述',
  `sort_order` INT NULL DEFAULT 0 COMMENT '排序序号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '等级评审章节表';

-- ==================== quota.t_quota_acc_ind -- 等级评审指标表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_acc_ind` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `section_id` BIGINT NOT NULL COMMENT 'sectionID',
  `indicator_code` VARCHAR(32) NOT NULL COMMENT 'indicator编码',
  `indicator_name` VARCHAR(256) NOT NULL COMMENT 'indicator名称',
  `category` VARCHAR(64) NULL COMMENT '分类',
  `requirement` TEXT NULL COMMENT 'requirement',
  `target_value` TEXT NULL COMMENT 'target_value',
  `unit` VARCHAR(16) NULL COMMENT 'unit',
  `is_key` SMALLINT NULL DEFAULT 0 COMMENT 'is_key',
  `sort_order` INT NULL DEFAULT 0 COMMENT '排序序号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '等级评审指标表';

-- ==================== quota.t_quota_acc_score -- 等级评审得分表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_acc_score` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `department_id` BIGINT NULL COMMENT 'departmentID',
  `indicator_id` BIGINT NOT NULL COMMENT 'indicatorID',
  `score` FLOAT NULL DEFAULT 0 COMMENT 'score',
  `max_score` FLOAT NULL DEFAULT 100 COMMENT 'max_score',
  `compliance_rate` FLOAT NULL DEFAULT 0 COMMENT 'compliance比例',
  `status` VARCHAR(16) NOT NULL DEFAULT '符合' COMMENT '状态',
  `evaluator` VARCHAR(64) NULL COMMENT 'evaluator',
  `eval_date` DATE NULL COMMENT '时间',
  `evidence` TEXT NULL COMMENT 'evidence',
  `issues` TEXT NULL COMMENT 'issues',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '等级评审得分表';

-- ==================== quota.t_quota_acc_sec -- 等级评审节表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_acc_sec` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `chapter_id` BIGINT NOT NULL COMMENT 'chapterID',
  `section_number` VARCHAR(16) NOT NULL COMMENT 'section_number',
  `section_name` VARCHAR(128) NOT NULL COMMENT 'section名称',
  `description` TEXT NULL COMMENT '描述',
  `item_count` INT NULL DEFAULT 0 COMMENT 'item数量',
  `sort_order` INT NULL DEFAULT 0 COMMENT '排序序号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '等级评审节表';

-- ==================== quota.t_quota_home_qc -- 病案首页质控记录表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_home_qc` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `department_id` BIGINT NOT NULL COMMENT 'departmentID',
  `patient_name` VARCHAR(64) NULL COMMENT 'patient名称',
  `record_id` VARCHAR(32) NULL COMMENT 'recordID',
  `score` FLOAT NULL DEFAULT 100 COMMENT 'score',
  `defect_count` INT NULL DEFAULT 0 COMMENT 'defect数量',
  `defects` TEXT NULL COMMENT 'defects',
  `qc_type` VARCHAR(32) NOT NULL COMMENT 'qc_type',
  `checker_id` BIGINT NULL COMMENT 'checkerID',
  `check_date` DATE NOT NULL COMMENT '时间',
  `status` VARCHAR(8) NOT NULL DEFAULT '甲级' COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '病案首页质控记录表';

-- ==================== quota.t_quota_metric -- 质量指标配置表（16项） ====================
CREATE TABLE IF NOT EXISTS `t_quota_metric` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `metric_code` VARCHAR(32) NOT NULL COMMENT 'metric编码',
  `metric_name` VARCHAR(128) NOT NULL COMMENT 'metric名称',
  `metric_group` VARCHAR(64) NOT NULL DEFAULT '住院质量' COMMENT 'metric_group',
  `definition` TEXT NULL COMMENT 'definition',
  `calculation_formula` TEXT NULL COMMENT 'calculation_formula',
  `data_source` VARCHAR(128) NULL DEFAULT 'hqms' COMMENT 'data_source',
  `unit` VARCHAR(16) NOT NULL DEFAULT '%' COMMENT 'unit',
  `target_value` DECIMAL(20,6) NULL COMMENT 'target_value',
  `warning_low` DECIMAL(20,6) NULL COMMENT 'warning_low',
  `warning_high` DECIMAL(20,6) NULL COMMENT 'warning_high',
  `weight` DECIMAL(20,6) NOT NULL DEFAULT 1.00 COMMENT 'weight',
  `refresh_cycle` VARCHAR(16) NOT NULL DEFAULT 'monthly' COMMENT 'refresh_cycle',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `quality_metric_config_metric_code_key` (`metric_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '质量指标配置表（16项）';

-- ==================== quota.t_quota_metric_data -- 指标实际值表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_metric_data` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `metric_id` BIGINT NOT NULL COMMENT 'metricID',
  `report_dept_id` BIGINT NULL COMMENT 'report_deptID',
  `report_period` VARCHAR(8) NOT NULL COMMENT 'report_period',
  `actual_value` DECIMAL(20,6) NULL COMMENT 'actual_value',
  `baseline_value` DECIMAL(20,6) NULL COMMENT 'baseline_value',
  `compare_result` SMALLINT NULL DEFAULT 0 COMMENT 'compare_result',
  `data_source` VARCHAR(64) NULL COMMENT 'data_source',
  `remark` TEXT NULL COMMENT '备注',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '指标实际值表';

-- ==================== quota.t_quota_metric_tgt -- 指标目标值与达标阈值表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_metric_tgt` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `metric_id` BIGINT NOT NULL COMMENT 'metricID',
  `report_dept_id` BIGINT NOT NULL COMMENT 'report_deptID',
  `target_year` SMALLINT NOT NULL COMMENT 'target_year',
  `target_value` DECIMAL(20,6) NOT NULL COMMENT 'target_value',
  `passing_threshold` DECIMAL(20,6) NULL COMMENT 'passing_threshold',
  `excellent_threshold` DECIMAL(20,6) NULL COMMENT 'excellent_threshold',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `quality_metric_target_metric_id_report_dept_id_target_year_key` (`metric_id`, `report_dept_id`, `target_year`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '指标目标值与达标阈值表';

-- ==================== quota.t_quota_ph_ind -- 国考指标定义表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_ph_ind` (
  `id` INT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `dimension` TEXT NOT NULL COMMENT 'dimension',
  `indicator_code` TEXT NOT NULL COMMENT 'indicator编码',
  `indicator_name` TEXT NOT NULL COMMENT 'indicator名称',
  `unit` TEXT NULL COMMENT 'unit',
  `target_value` TEXT NULL COMMENT 'target_value',
  `direction` TEXT NULL COMMENT 'direction',
  `is_national_monitor` INT NULL DEFAULT 0 COMMENT 'is_national_monitor',
  `weight` FLOAT NULL DEFAULT 1 COMMENT 'weight',
  `sort_order` INT NULL DEFAULT 0 COMMENT '排序序号',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '国考指标定义表';

-- ==================== quota.t_quota_ph_score -- 国考得分表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_ph_score` (
  `id` INT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `indicator_id` INT NOT NULL COMMENT 'indicatorID',
  `current_value` FLOAT NULL DEFAULT 0 COMMENT 'current_value',
  `score` FLOAT NULL DEFAULT 0 COMMENT 'score',
  `max_score` FLOAT NULL DEFAULT 100 COMMENT 'max_score',
  `national_avg` FLOAT NULL DEFAULT 0 COMMENT 'national_avg',
  `province_avg` FLOAT NULL DEFAULT 0 COMMENT 'province_avg',
  `rank_national` INT NULL DEFAULT 0 COMMENT 'rank_national',
  `rank_province` INT NULL DEFAULT 0 COMMENT 'rank_province',
  `trend` TEXT NULL DEFAULT ('持平') COMMENT 'trend',
  `status` TEXT NULL DEFAULT ('达标') COMMENT '状态',
  `eval_period` TEXT NULL COMMENT 'eval_period',
  `data_source` TEXT NULL COMMENT 'data_source',
  `remark` TEXT NULL COMMENT '备注',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '国考得分表';

-- ==================== quota.t_quota_qc_data -- 质量指标数据表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_qc_data` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `indicator_code` VARCHAR(32) NOT NULL COMMENT 'indicator编码',
  `dept_id` BIGINT NOT NULL DEFAULT 0 COMMENT 'deptID；0=全院（唯一键含此列，NULL 不参与去重故用哨兵值）',
  `period_start` DATE NOT NULL COMMENT 'period_start',
  `period_end` DATE NOT NULL COMMENT 'period_end',
  `value` DECIMAL(20,6) NOT NULL COMMENT 'value',
  `unit` VARCHAR(16) NULL COMMENT 'unit',
  `source_note` TEXT NULL COMMENT 'source_note',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `quality_data_indicator_code_dept_id_period_start_key` (`indicator_code`, `dept_id`, `period_start`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '质量指标数据表';

-- ==================== quota.t_quota_qc_ind -- 质量指标定义表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_qc_ind` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `indicator_code` VARCHAR(32) NOT NULL COMMENT 'indicator编码',
  `indicator_name` VARCHAR(128) NOT NULL COMMENT 'indicator名称',
  `category` VARCHAR(32) NOT NULL COMMENT '分类',
  `formula` TEXT NOT NULL COMMENT 'formula',
  `data_source` VARCHAR(64) NULL COMMENT 'data_source',
  `target_value` DECIMAL(20,6) NULL COMMENT 'target_value',
  `threshold_low` DECIMAL(20,6) NULL COMMENT 'threshold_low',
  `threshold_high` DECIMAL(20,6) NULL COMMENT 'threshold_high',
  `unit` VARCHAR(16) NULL COMMENT 'unit',
  `refresh_cycle` VARCHAR(16) NOT NULL DEFAULT 'monthly' COMMENT 'refresh_cycle',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `quality_indicator_indicator_code_key` (`indicator_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '质量指标定义表';

-- ==================== quota.t_quota_rec_qc -- 病历内涵质控任务表 ====================
CREATE TABLE IF NOT EXISTS `t_quota_rec_qc` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `department_id` BIGINT NOT NULL COMMENT 'departmentID',
  `patient_name` VARCHAR(64) NULL COMMENT 'patient名称',
  `record_type` VARCHAR(32) NOT NULL COMMENT 'record_type',
  `qc_type` VARCHAR(32) NOT NULL COMMENT 'qc_type',
  `score` FLOAT NULL DEFAULT 100 COMMENT 'score',
  `diagnosis_logic` FLOAT NULL DEFAULT 100 COMMENT 'diagnosis_logic',
  `treatment_rationality` FLOAT NULL DEFAULT 100 COMMENT 'treatment_rationality',
  `record_timeliness` FLOAT NULL DEFAULT 100 COMMENT 'record_timeliness',
  `logic_consistency` FLOAT NULL DEFAULT 100 COMMENT 'logic_consistency',
  `defect_count` INT NULL DEFAULT 0 COMMENT 'defect数量',
  `defects` TEXT NULL COMMENT 'defects',
  `qc_person_id` BIGINT NULL COMMENT 'qc_personID',
  `qc_date` DATE NOT NULL COMMENT '时间',
  `status` VARCHAR(16) NOT NULL DEFAULT '已完成' COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '病历内涵质控任务表';

-- ==================== quota.t_quota_consume_state -- quota 消费任务运行状态（水位/累计行数） ====================
CREATE TABLE IF NOT EXISTS `t_quota_consume_state` (
  `task_code` VARCHAR(64) NOT NULL,
  `watermark_value` TEXT NULL,
  `rows_processed` BIGINT NOT NULL DEFAULT 0,
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`task_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'quota 消费任务运行状态（水位/累计行数）';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ph_assessment_indicators' AND index_name='ph_assessment_indicators_pkey1') > 0, 'SELECT 1', 'CREATE UNIQUE INDEX `ph_assessment_indicators_pkey1` ON `quota`.`ph_assessment_indicators` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='ph_assessment_scores' AND index_name='ph_assessment_scores_pkey1') > 0, 'SELECT 1', 'CREATE UNIQUE INDEX `ph_assessment_scores_pkey1` ON `quota`.`ph_assessment_scores` (`id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_acc_chap' AND index_name='idx_accred_chapter') > 0, 'SELECT 1', 'CREATE INDEX `idx_accred_chapter` ON `quota`.`t_quota_acc_chap` (`part`, `sort_order`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_acc_ind' AND index_name='idx_accred_indicator') > 0, 'SELECT 1', 'CREATE INDEX `idx_accred_indicator` ON `quota`.`t_quota_acc_ind` (`section_id`, `is_key`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_acc_score' AND index_name='idx_accred_score') > 0, 'SELECT 1', 'CREATE INDEX `idx_accred_score` ON `quota`.`t_quota_acc_score` (`indicator_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_acc_sec' AND index_name='idx_accred_section') > 0, 'SELECT 1', 'CREATE INDEX `idx_accred_section` ON `quota`.`t_quota_acc_sec` (`chapter_id`, `sort_order`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_home_qc' AND index_name='idx_homepage_qc_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_homepage_qc_date` ON `quota`.`t_quota_home_qc` (`check_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_home_qc' AND index_name='idx_homepage_qc_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_homepage_qc_dept` ON `quota`.`t_quota_home_qc` (`department_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_home_qc' AND index_name='idx_homepage_qc_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_homepage_qc_org` ON `quota`.`t_quota_home_qc` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_home_qc' AND index_name='idx_homepage_qc_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_homepage_qc_status` ON `quota`.`t_quota_home_qc` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric' AND index_name='idx_metric_config_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_config_code` ON `quota`.`t_quota_metric` (`metric_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric' AND index_name='idx_metric_config_group') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_config_group` ON `quota`.`t_quota_metric` (`metric_group`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric' AND index_name='idx_metric_config_sort') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_config_sort` ON `quota`.`t_quota_metric` (`sort_order`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric_data' AND index_name='idx_metric_data_dept_period') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_data_dept_period` ON `quota`.`t_quota_metric_data` (`report_dept_id`, `report_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric_data' AND index_name='idx_metric_data_metric') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_data_metric` ON `quota`.`t_quota_metric_data` (`metric_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric_data' AND index_name='idx_metric_data_period') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_data_period` ON `quota`.`t_quota_metric_data` (`report_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric_tgt' AND index_name='idx_metric_target_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_target_dept` ON `quota`.`t_quota_metric_tgt` (`report_dept_id`, `target_year`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_metric_tgt' AND index_name='idx_metric_target_metric') > 0, 'SELECT 1', 'CREATE INDEX `idx_metric_target_metric` ON `quota`.`t_quota_metric_tgt` (`metric_id`, `target_year`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_ph_ind' AND index_name='idx_ph_assessment_indicators_dim') > 0, 'SELECT 1', 'CREATE INDEX `idx_ph_assessment_indicators_dim` ON `quota`.`t_quota_ph_ind` (`dimension`(191))');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_ph_score' AND index_name='idx_ph_assessment_scores_indicator') > 0, 'SELECT 1', 'CREATE INDEX `idx_ph_assessment_scores_indicator` ON `quota`.`t_quota_ph_score` (`indicator_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_qc_data' AND index_name='idx_quality_data_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_quality_data_dept` ON `quota`.`t_quota_qc_data` (`dept_id`, `indicator_code`, `period_start`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_qc_data' AND index_name='idx_quality_data_indicator') > 0, 'SELECT 1', 'CREATE INDEX `idx_quality_data_indicator` ON `quota`.`t_quota_qc_data` (`indicator_code`, `period_start`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_qc_data' AND index_name='idx_quality_data_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_quality_data_org` ON `quota`.`t_quota_qc_data` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_qc_ind' AND index_name='idx_quality_indicator_category') > 0, 'SELECT 1', 'CREATE INDEX `idx_quality_indicator_category` ON `quota`.`t_quota_qc_ind` (`category`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_qc_ind' AND index_name='idx_quality_indicator_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_quality_indicator_org` ON `quota`.`t_quota_qc_ind` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_rec_qc' AND index_name='idx_record_qc_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_record_qc_date` ON `quota`.`t_quota_rec_qc` (`qc_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_rec_qc' AND index_name='idx_record_qc_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_record_qc_dept` ON `quota`.`t_quota_rec_qc` (`department_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_rec_qc' AND index_name='idx_record_qc_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_record_qc_org` ON `quota`.`t_quota_rec_qc` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_rec_qc' AND index_name='idx_record_qc_qctype') > 0, 'SELECT 1', 'CREATE INDEX `idx_record_qc_qctype` ON `quota`.`t_quota_rec_qc` (`qc_type`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_quota_rec_qc' AND index_name='idx_record_qc_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_record_qc_status` ON `quota`.`t_quota_rec_qc` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
