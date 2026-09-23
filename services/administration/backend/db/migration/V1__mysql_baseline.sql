-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：
--   D:/代码库/YWJG/services/administration/backend/db/migration_pg/V1__baseline.sql
--   D:/代码库/YWJG/services/administration/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql
--   D:/代码库/YWJG/services/administration/backend/db/migration_pg/V3__consume_state.sql
-- 生成命令：D:/代码库/YWJG/tools/mysql-migration/ddl_convert.py D:/代码库/YWJG/services/administration/backend/db/migration_pg/V1__baseline.sql D:/代码库/YWJG/services/administration/backend/db/migration_pg/V2__fn_generate_survey_code_seq_qualified.sql D:/代码库/YWJG/services/administration/backend/db/migration_pg/V3__consume_state.sql --out D:/代码库/YWJG/services/administration/backend/db/migration --strict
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

INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('admin.satisfaction_survey_id_seq', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_consultation_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_credential_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_incident_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_mdt_no', 0, 1);
INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`) VALUES ('public.seq_surgery_report_no', 0, 1);

-- ==================== public.department -- 科室表（树形结构，parent_id自关联） ====================
CREATE TABLE IF NOT EXISTS `department` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `dept_code` VARCHAR(32) NOT NULL COMMENT 'dept编码',
  `dept_name` VARCHAR(128) NOT NULL COMMENT 'dept名称',
  `parent_id` BIGINT NULL COMMENT 'parentID',
  `category` VARCHAR(32) NOT NULL DEFAULT 'clinical' COMMENT '分类',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `contact_phone` VARCHAR(32) NULL COMMENT 'contact_phone',
  `contact_person` VARCHAR(64) NULL COMMENT 'contact_person',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `department_dept_code_key` (`dept_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '科室表（树形结构，parent_id自关联）';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='department' AND index_name='idx_department_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_department_org` ON `public`.`department` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='department' AND index_name='idx_dept_category') > 0, 'SELECT 1', 'CREATE INDEX `idx_dept_category` ON `public`.`department` (`category`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='department' AND index_name='idx_dept_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_dept_code` ON `public`.`department` (`dept_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='department' AND index_name='idx_dept_parent') > 0, 'SELECT 1', 'CREATE INDEX `idx_dept_parent` ON `public`.`department` (`parent_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;


USE `admin`;
SET time_zone = '+08:00';

-- ==================== admin.t_admin_committee -- 委员会信息表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_committee` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `committee_code` VARCHAR(32) NOT NULL COMMENT 'committee编码',
  `committee_name` VARCHAR(128) NOT NULL COMMENT 'committee名称',
  `committee_type` VARCHAR(64) NOT NULL DEFAULT '学术' COMMENT 'committee_type',
  `description` TEXT NULL COMMENT '描述',
  `chair_id` BIGINT NULL COMMENT 'chairID',
  `members` JSON NULL DEFAULT ('[]') COMMENT 'members',
  `meeting_cycle` VARCHAR(32) NOT NULL DEFAULT 'quarterly' COMMENT 'meeting_cycle',
  `quorum_count` INT NOT NULL DEFAULT 3 COMMENT 'quorum数量',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `committee_committee_code_key` (`committee_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '委员会信息表';

-- ==================== admin.t_admin_committee_meet -- 委员会会议记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_committee_meet` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `committee_id` BIGINT NOT NULL COMMENT 'committeeID',
  `meeting_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `meeting_date` DATE NOT NULL COMMENT '时间',
  `meeting_type` VARCHAR(32) NOT NULL DEFAULT 'regular' COMMENT 'meeting_type',
  `agenda` TEXT NULL COMMENT 'agenda',
  `attendees` JSON NULL DEFAULT ('[]') COMMENT 'attendees',
  `decisions` TEXT NULL COMMENT 'decisions',
  `vote_result` JSON NULL COMMENT 'vote_result',
  `minutes_url` VARCHAR(512) NULL COMMENT 'URL地址',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `title` VARCHAR(256) NULL COMMENT 'title',
  `location` VARCHAR(128) NULL COMMENT 'location',
  `minutes` TEXT NULL COMMENT 'minutes',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '委员会会议记录表';

-- ==================== admin.t_admin_complaint -- 医疗纠纷投诉主表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_complaint` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `complaint_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `complainant_name` VARCHAR(64) NULL COMMENT 'complainant名称',
  `complainant_phone_encrypted` VARCHAR(256) NULL COMMENT 'complainant_phone_encrypted',
  `patient_name` VARCHAR(64) NULL COMMENT 'patient名称',
  `patient_id_card_encrypted` VARCHAR(256) NULL COMMENT 'patient_id_card_encrypted',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `involved_physician_id` BIGINT NULL COMMENT 'involved_physicianID',
  `complaint_type` VARCHAR(32) NOT NULL COMMENT 'complaint_type',
  `severity_level` SMALLINT NOT NULL DEFAULT 2 COMMENT 'severity_level',
  `description` TEXT NULL COMMENT '描述',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `handler_id` BIGINT NULL COMMENT 'handlerID',
  `assigned_at` DATETIME(3) NULL COMMENT '时间',
  `resolved_at` DATETIME(3) NULL COMMENT '时间',
  `result_summary` TEXT NULL COMMENT 'result_summary',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `complaint_complaint_no_key` (`complaint_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医疗纠纷投诉主表';

-- ==================== admin.t_admin_complaint_xfer -- 投诉转办记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_complaint_xfer` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `complaint_id` BIGINT NOT NULL COMMENT 'complaintID',
  `from_dept_id` BIGINT NULL COMMENT 'from_deptID',
  `to_dept_id` BIGINT NOT NULL COMMENT 'to_deptID',
  `to_handler_id` BIGINT NULL COMMENT 'to_handlerID',
  `reason` TEXT NULL COMMENT 'reason',
  `transferred_by` BIGINT NOT NULL COMMENT 'transferred_by',
  `transferred_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '投诉转办记录表';

-- ==================== admin.t_admin_consult -- 会诊管理表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_consult` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `consult_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `type` VARCHAR(32) NOT NULL COMMENT '类型',
  `apply_dept_id` BIGINT NOT NULL COMMENT 'apply_deptID',
  `applicant_id` BIGINT NOT NULL COMMENT 'applicantID',
  `target_dept_id` BIGINT NULL COMMENT 'target_deptID',
  `target_physician_id` BIGINT NULL COMMENT 'target_physicianID',
  `consult_reason` TEXT NOT NULL COMMENT 'consult_reason',
  `consult_type` VARCHAR(64) NULL COMMENT 'consult_type',
  `required_time` DATETIME(3) NULL COMMENT '时间',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `approve_comment` TEXT NULL COMMENT 'approve_comment',
  `consulted_at` DATETIME(3) NULL COMMENT '时间',
  `consult_opinion` TEXT NULL COMMENT 'consult_opinion',
  `sms_notified` SMALLINT NULL DEFAULT 0 COMMENT 'sms_notified',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `consultation_consult_no_key` (`consult_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '会诊管理表';

-- ==================== admin.t_admin_core_cfg -- 核心制度配置表（18项） ====================
CREATE TABLE IF NOT EXISTS `t_admin_core_cfg` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `system_code` VARCHAR(16) NOT NULL COMMENT 'system编码',
  `system_name` VARCHAR(128) NOT NULL COMMENT 'system名称',
  `category` VARCHAR(64) NOT NULL DEFAULT '医疗核心制度' COMMENT '分类',
  `description` TEXT NULL COMMENT '描述',
  `check_items` JSON NULL DEFAULT ('[]') COMMENT 'check_items',
  `required_fields` VARCHAR(512) NULL DEFAULT '[]' COMMENT 'required_fields',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `core_system_config_system_code_key` (`system_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '核心制度配置表（18项）';

-- ==================== admin.t_admin_core_exec -- 核心制度执行记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_core_exec` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `system_config_id` BIGINT NOT NULL COMMENT 'system_configID',
  `exec_dept_id` BIGINT NOT NULL COMMENT 'exec_deptID',
  `exec_physician_id` BIGINT NULL COMMENT 'exec_physicianID',
  `exec_date` DATE NOT NULL COMMENT '时间',
  `exec_content` TEXT NOT NULL COMMENT 'exec_content',
  `related_case_no` VARCHAR(64) NULL COMMENT '编码',
  `check_result` SMALLINT NOT NULL DEFAULT 1 COMMENT 'check_result',
  `checker_id` BIGINT NULL COMMENT 'checkerID',
  `check_comment` TEXT NULL COMMENT 'check_comment',
  `check_date` DATE NULL COMMENT '时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '核心制度执行记录表';

-- ==================== admin.t_admin_cred_type -- 资质类型配置表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_cred_type` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `type_code` VARCHAR(32) NOT NULL COMMENT 'type编码',
  `type_name` VARCHAR(64) NOT NULL COMMENT 'type名称',
  `parent_code` VARCHAR(32) NULL COMMENT 'parent编码',
  `required_title` VARCHAR(16) NULL COMMENT 'required_title',
  `need_training` SMALLINT NOT NULL DEFAULT 0 COMMENT 'need_training',
  `training_doc` VARCHAR(256) NULL COMMENT 'training_doc',
  `validity_years` INT NOT NULL DEFAULT 2 COMMENT 'validity_years',
  `auto_expire` SMALLINT NOT NULL DEFAULT 1 COMMENT 'auto_expire',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `credential_type_type_code_key` (`type_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '资质类型配置表';

-- ==================== admin.t_admin_credential -- 资质授权记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_credential` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `apply_no` VARCHAR(32) NULL COMMENT '编码',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `credential_type` VARCHAR(32) NOT NULL COMMENT 'credential_type',
  `credential_subtype` VARCHAR(64) NULL COMMENT 'credential_subtype',
  `scope` VARCHAR(256) NULL COMMENT 'scope',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `apply_date` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '时间',
  `effective_date` DATE NULL COMMENT '时间',
  `expiry_date` DATE NULL COMMENT '时间',
  `approved_by` BIGINT NULL COMMENT 'approved_by',
  `approved_at` DATETIME(3) NULL COMMENT '时间',
  `approve_comment` TEXT NULL COMMENT 'approve_comment',
  `revoked_reason` VARCHAR(256) NULL COMMENT 'revoked_reason',
  `revoked_at` DATETIME(3) NULL COMMENT '时间',
  `certificate_file` VARCHAR(128) NULL COMMENT 'certificate_file',
  `workflow_instance_id` VARCHAR(64) NULL COMMENT 'workflow_instanceID',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `credential_apply_no_key` (`apply_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '资质授权记录表';

-- ==================== admin.t_admin_drug_usage -- 合理用药统计表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_drug_usage` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `department_id` BIGINT NOT NULL COMMENT 'departmentID',
  `drug_category` VARCHAR(64) NOT NULL COMMENT 'drug_category',
  `usage_rate` FLOAT NULL DEFAULT 0 COMMENT 'usage比例',
  `ddd_value` FLOAT NULL DEFAULT 0 COMMENT 'ddd_value',
  `audit_count` INT NULL DEFAULT 0 COMMENT 'audit数量',
  `unreasonable_count` INT NULL DEFAULT 0 COMMENT 'unreasonable数量',
  `record_month` VARCHAR(7) NOT NULL COMMENT 'record_month',
  `status` VARCHAR(16) NOT NULL DEFAULT '正常' COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '合理用药统计表';

-- ==================== admin.t_admin_incident -- 不良事件上报表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_incident` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `report_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `reporter_id` BIGINT NOT NULL COMMENT 'reporterID',
  `physician_id` BIGINT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NOT NULL COMMENT 'deptID',
  `incident_type` VARCHAR(32) NOT NULL COMMENT 'incident_type',
  `incident_level` SMALLINT NOT NULL COMMENT 'incident_level',
  `occur_time` DATETIME(3) NOT NULL COMMENT '时间',
  `description` TEXT NOT NULL COMMENT '描述',
  `patient_influence` TEXT NULL COMMENT 'patient_influence',
  `immediate_measure` TEXT NULL COMMENT 'immediate_measure',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `investigator_id` BIGINT NULL COMMENT 'investigatorID',
  `investigation_result` TEXT NULL COMMENT 'investigation_result',
  `root_cause` TEXT NULL COMMENT 'root_cause',
  `rectification_plan` TEXT NULL COMMENT 'rectification_plan',
  `rectified_at` DATETIME(3) NULL COMMENT '时间',
  `is_anonymous` SMALLINT NULL DEFAULT 0 COMMENT 'is_anonymous',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `incident_report_report_no_key` (`report_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '不良事件上报表';

-- ==================== admin.t_admin_incident_inv -- 不良事件调查表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_incident_inv` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `report_id` BIGINT NOT NULL COMMENT 'reportID',
  `investigator_id` BIGINT NULL COMMENT 'investigatorID',
  `investigation_date` DATETIME(3) NULL COMMENT '时间',
  `investigation_result` TEXT NULL COMMENT 'investigation_result',
  `root_cause_analysis` TEXT NULL COMMENT 'root_cause_analysis',
  `rectification_plan` TEXT NULL COMMENT 'rectification_plan',
  `rectification_deadline` DATE NULL COMMENT 'rectification_deadline',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '不良事件调查表';

-- ==================== admin.t_admin_mdt -- MDT会诊主表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_mdt` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `mdt_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `apply_dept_id` BIGINT NOT NULL COMMENT 'apply_deptID',
  `applicant_id` BIGINT NOT NULL COMMENT 'applicantID',
  `disease_diag` VARCHAR(512) NULL COMMENT 'disease_diag',
  `chief_complaint` TEXT NULL COMMENT 'chief_complaint',
  `consult_purpose` TEXT NULL COMMENT 'consult_purpose',
  `required_departments` JSON NULL COMMENT 'required_departments',
  `scheduled_time` DATETIME(3) NULL COMMENT '时间',
  `actual_time` DATETIME(3) NULL COMMENT '时间',
  `location` VARCHAR(128) NULL COMMENT 'location',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `conclusion` TEXT NULL COMMENT 'conclusion',
  `follow_up_plan` TEXT NULL COMMENT 'follow_up_plan',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `mdt_consultation_mdt_no_key` (`mdt_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'MDT会诊主表';

-- ==================== admin.t_admin_mdt_member -- MDT参与人员表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_mdt_member` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `mdt_consultation_id` BIGINT NOT NULL COMMENT 'mdt_consultationID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NOT NULL COMMENT 'deptID',
  `role` VARCHAR(32) NOT NULL DEFAULT 'participant' COMMENT 'role',
  `opinions` TEXT NULL COMMENT 'opinions',
  `confirmed_at` DATETIME(3) NULL COMMENT '时间',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'MDT参与人员表';

-- ==================== admin.t_admin_mod_activities -- 医务管理活动记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_mod_activities` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `module_id` BIGINT NOT NULL COMMENT 'moduleID',
  `department_id` BIGINT NULL COMMENT 'departmentID',
  `activity_type` VARCHAR(64) NOT NULL COMMENT 'activity_type',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `description` TEXT NULL COMMENT '描述',
  `status` VARCHAR(32) NOT NULL DEFAULT '进行中' COMMENT '状态',
  `priority` VARCHAR(8) NOT NULL DEFAULT '普通' COMMENT 'priority',
  `responsible_person` VARCHAR(64) NULL COMMENT 'responsible_person',
  `created_date` DATE NOT NULL COMMENT '时间',
  `due_date` DATE NULL COMMENT '时间',
  `completed_date` DATE NULL COMMENT '时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医务管理活动记录表';

-- ==================== admin.t_admin_mod_functions -- 医务管理功能子项表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_mod_functions` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `module_id` BIGINT NOT NULL COMMENT 'moduleID',
  `function_name` VARCHAR(64) NOT NULL COMMENT 'function名称',
  `sub_function_name` VARCHAR(128) NOT NULL COMMENT 'sub_function名称',
  `quote` FLOAT NULL DEFAULT 0 COMMENT 'quote',
  `is_yunnan_first` SMALLINT NULL DEFAULT 0 COMMENT 'is_yunnan_first',
  `is_required` SMALLINT NULL DEFAULT 0 COMMENT '是否必须',
  `sort_order` INT NULL DEFAULT 0 COMMENT '排序序号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医务管理功能子项表';

-- ==================== admin.t_admin_mod_modules -- 医务管理模块清单表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_mod_modules` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `version` VARCHAR(16) NOT NULL COMMENT 'version',
  `module_index` INT NOT NULL COMMENT 'module_index',
  `module_name` VARCHAR(128) NOT NULL COMMENT 'module名称',
  `module_quote` FLOAT NULL DEFAULT 0 COMMENT 'module_quote',
  `is_required` SMALLINT NULL DEFAULT 0 COMMENT '是否必须',
  `sort_order` INT NULL DEFAULT 0 COMMENT '排序序号',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医务管理模块清单表';

-- ==================== admin.t_admin_new_tech -- 新技术准入申请表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_new_tech` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `apply_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `apply_physician_id` BIGINT NOT NULL COMMENT 'apply_physicianID',
  `dept_id` BIGINT NOT NULL COMMENT 'deptID',
  `tech_category` VARCHAR(64) NOT NULL COMMENT 'tech_category',
  `tech_description` TEXT NOT NULL COMMENT 'tech_description',
  `literature_ref` TEXT NULL COMMENT 'literature_ref',
  `risk_assessment` TEXT NULL COMMENT 'risk_assessment',
  `expected_benefit` TEXT NULL COMMENT 'expected_benefit',
  `committee_opinion` TEXT NULL COMMENT 'committee_opinion',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `reject_reason` TEXT NULL COMMENT 'reject_reason',
  `approved_by` BIGINT NULL COMMENT 'approved_by',
  `approved_at` DATETIME(3) NULL COMMENT '时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `new_technology_apply_apply_no_key` (`apply_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '新技术准入申请表';

-- ==================== admin.t_admin_notice -- 通知公告表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_notice` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `content` TEXT NOT NULL COMMENT '内容',
  `notice_type` VARCHAR(32) NOT NULL DEFAULT 'general' COMMENT 'notice_type',
  `target_scope` VARCHAR(32) NOT NULL DEFAULT 'all' COMMENT 'target_scope',
  `target_dept_ids` JSON NULL COMMENT 'target_dept_ids',
  `target_role_codes` JSON NULL COMMENT 'target_role_codes',
  `publisher_id` BIGINT NULL COMMENT 'publisherID',
  `published_at` DATETIME(3) NULL COMMENT '时间',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `expire_date` DATE NULL COMMENT '时间',
  `read_count` INT NOT NULL DEFAULT 0 COMMENT 'read数量',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '通知公告表';

-- ==================== admin.t_admin_notice_read -- 通知已阅记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_notice_read` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `notice_id` BIGINT NOT NULL COMMENT 'noticeID',
  `user_id` BIGINT NOT NULL COMMENT 'userID',
  `read_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `notice_read_notice_id_user_id_key` (`notice_id`, `user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '通知已阅记录表';

-- ==================== admin.t_admin_phys_assess -- 医师考核记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_phys_assess` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `assessment_period` VARCHAR(16) NOT NULL COMMENT 'assessment_period',
  `assessment_type` VARCHAR(32) NOT NULL DEFAULT 'annual' COMMENT 'assessment_type',
  `clinical_skills` SMALLINT NULL COMMENT 'clinical_skills',
  `medical_quality` SMALLINT NULL COMMENT 'medical_quality',
  `teaching_score` SMALLINT NULL COMMENT 'teaching_score',
  `research_score` SMALLINT NULL COMMENT 'research_score',
  `ethics_score` SMALLINT NULL COMMENT 'ethics_score',
  `overall_score` SMALLINT NULL COMMENT 'overall_score',
  `assessment_result` VARCHAR(16) NOT NULL DEFAULT '合格' COMMENT 'assessment_result',
  `comment` TEXT NULL COMMENT 'comment',
  `assessor_id` BIGINT NULL COMMENT 'assessorID',
  `assessed_at` DATETIME(3) NULL COMMENT '时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医师考核记录表';

-- ==================== admin.t_admin_phys_edu -- 医师教育经历表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_phys_edu` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `education_level` VARCHAR(32) NOT NULL COMMENT 'education_level',
  `school` VARCHAR(128) NOT NULL COMMENT 'school',
  `major` VARCHAR(128) NULL COMMENT 'major',
  `degree` VARCHAR(32) NULL COMMENT 'degree',
  `start_date` DATE NULL COMMENT '时间',
  `graduate_date` DATE NULL COMMENT '时间',
  `is_primary` SMALLINT NOT NULL DEFAULT 0 COMMENT '是否主记录',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医师教育经历表';

-- ==================== admin.t_admin_phys_title_log -- 医师职称变更记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_phys_title_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `old_title_code` VARCHAR(16) NULL COMMENT 'old_title编码',
  `old_title_name` VARCHAR(64) NULL COMMENT 'old_title名称',
  `new_title_code` VARCHAR(16) NOT NULL COMMENT 'new_title编码',
  `new_title_name` VARCHAR(64) NOT NULL COMMENT 'new_title名称',
  `change_reason` VARCHAR(256) NULL COMMENT 'change_reason',
  `approved_by` BIGINT NULL COMMENT 'approved_by',
  `approved_at` DATETIME(3) NULL COMMENT '时间',
  `workflow_instance_id` VARCHAR(64) NULL COMMENT 'workflow_instanceID',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医师职称变更记录表';

-- ==================== admin.t_admin_physician -- 医师档案表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_physician` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_code` VARCHAR(32) NOT NULL COMMENT 'physician编码',
  `practitioner_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `name` VARCHAR(64) NOT NULL COMMENT 'name',
  `gender` SMALLINT NOT NULL COMMENT 'gender',
  `birth_date` DATE NULL COMMENT '时间',
  `id_card_encrypted` VARCHAR(256) NULL COMMENT '身份证号(AES加密)',
  `phone_encrypted` VARCHAR(256) NULL COMMENT '手机号(AES加密)',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `title_code` VARCHAR(16) NULL COMMENT 'title编码',
  `title_name` VARCHAR(64) NULL COMMENT 'title名称',
  `practice_category` VARCHAR(16) NULL COMMENT 'practice_category',
  `practice_scope` VARCHAR(256) NULL COMMENT 'practice_scope',
  `practice_location` VARCHAR(128) NULL COMMENT 'practice_location',
  `photo_url` VARCHAR(256) NULL COMMENT 'URL地址',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `hire_date` DATE NOT NULL COMMENT '时间',
  `leave_date` DATE NULL COMMENT '时间',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `physician_physician_code_key` (`physician_code`),
  UNIQUE KEY `physician_practitioner_no_key` (`practitioner_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医师档案表';

-- ==================== admin.t_admin_policy -- 制度文档管理表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_policy` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `doc_code` VARCHAR(32) NOT NULL COMMENT 'doc编码',
  `category` VARCHAR(32) NOT NULL COMMENT '分类',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `version` VARCHAR(16) NOT NULL DEFAULT '1.0' COMMENT 'version',
  `content` TEXT NULL COMMENT '内容',
  `file_path` VARCHAR(256) NULL COMMENT 'file_path',
  `publish_date` DATE NULL COMMENT '时间',
  `expire_date` DATE NULL COMMENT '时间',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `publisher_id` BIGINT NULL COMMENT 'publisherID',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `policy_doc_doc_code_key` (`doc_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '制度文档管理表';

-- ==================== admin.t_admin_qc_alert -- 质控预警表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_qc_alert` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `department_id` BIGINT NULL COMMENT 'departmentID',
  `indicator_id` BIGINT NULL COMMENT 'indicatorID',
  `level` VARCHAR(8) NOT NULL DEFAULT '黄色' COMMENT '级别',
  `title` VARCHAR(256) NOT NULL COMMENT 'title',
  `message` TEXT NULL COMMENT 'message',
  `status` VARCHAR(16) NOT NULL DEFAULT '未处理' COMMENT '状态',
  `handler` VARCHAR(64) NULL COMMENT 'handler',
  `handled_at` DATETIME(3) NULL COMMENT '时间',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '质控预警表';

-- ==================== admin.t_admin_residency -- 住院总医师申请表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_residency` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `start_date` DATE NOT NULL COMMENT '时间',
  `end_date` DATE NOT NULL COMMENT '时间',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `approve_comment` TEXT NULL COMMENT 'approve_comment',
  `approved_by` BIGINT NULL COMMENT 'approved_by',
  `approved_at` DATETIME(3) NULL COMMENT '时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '住院总医师申请表';

-- ==================== admin.t_admin_risk_alert -- 风险预警记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_risk_alert` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `rule_id` BIGINT NOT NULL COMMENT 'ruleID',
  `triggered_by` BIGINT NULL COMMENT 'triggered_by',
  `entity_type` VARCHAR(32) NOT NULL COMMENT 'entity_type',
  `entity_id` BIGINT NOT NULL COMMENT 'entityID',
  `alert_level` SMALLINT NOT NULL COMMENT 'alert_level',
  `alert_message` TEXT NOT NULL COMMENT 'alert_message',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `handled_by` BIGINT NULL COMMENT 'handled_by',
  `handled_at` DATETIME(3) NULL COMMENT '时间',
  `handle_note` TEXT NULL COMMENT 'handle_note',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '风险预警记录表';

-- ==================== admin.t_admin_risk_rule -- 风险预警规则表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_risk_rule` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `rule_code` VARCHAR(32) NOT NULL COMMENT 'rule编码',
  `rule_name` VARCHAR(128) NOT NULL COMMENT 'rule名称',
  `rule_category` VARCHAR(32) NOT NULL DEFAULT 'quality' COMMENT 'rule_category',
  `trigger_condition` JSON NOT NULL COMMENT 'trigger_condition',
  `alert_level` SMALLINT NOT NULL DEFAULT 1 COMMENT 'alert_level',
  `notify_roles` VARCHAR(256) NOT NULL DEFAULT '["admin"]' COMMENT 'notify_roles',
  `is_active` SMALLINT NOT NULL DEFAULT 1 COMMENT '是否启用',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `risk_alert_rule_rule_code_key` (`rule_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '风险预警规则表';

-- ==================== admin.t_admin_rule_def -- 规则引擎定义表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_rule_def` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `rule_id` VARCHAR(32) NOT NULL COMMENT 'ruleID',
  `rule_name` VARCHAR(128) NOT NULL COMMENT 'rule名称',
  `rule_group` VARCHAR(32) NOT NULL COMMENT 'rule_group',
  `description` TEXT NULL COMMENT '描述',
  `priority` INT NOT NULL DEFAULT 0 COMMENT 'priority',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `rule_config` JSON NOT NULL COMMENT 'rule_config',
  `version` VARCHAR(16) NOT NULL DEFAULT '1.0.0' COMMENT 'version',
  `effective_date` DATE NULL COMMENT '时间',
  `expiry_date` DATE NULL COMMENT '时间',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `rule_definition_rule_id_key` (`rule_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '规则引擎定义表';

-- ==================== admin.t_admin_schedule -- 医师排班表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_schedule` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `schedule_date` DATE NOT NULL COMMENT '时间',
  `shift_type` VARCHAR(32) NOT NULL COMMENT 'shift_type',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `substitute_id` BIGINT NULL COMMENT 'substituteID',
  `remark` VARCHAR(256) NULL COMMENT '备注',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `schedule_physician_id_schedule_date_shift_type_key` (`physician_id`, `schedule_date`, `shift_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医师排班表';

-- ==================== admin.t_admin_superv_plan -- 督导计划表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_superv_plan` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `plan_name` VARCHAR(128) NOT NULL COMMENT 'plan名称',
  `check_type` VARCHAR(32) NOT NULL COMMENT 'check_type',
  `frequency` VARCHAR(16) NOT NULL DEFAULT 'weekly' COMMENT 'frequency',
  `start_date` DATE NOT NULL COMMENT '时间',
  `end_date` DATE NULL COMMENT '时间',
  `target_dept_ids` JSON NULL COMMENT 'target_dept_ids',
  `inspector_ids` JSON NULL COMMENT 'inspector_ids',
  `status` SMALLINT NOT NULL DEFAULT 1 COMMENT '状态',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '督导计划表';

-- ==================== admin.t_admin_superv_rec -- 督导检查记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_superv_rec` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `plan_id` BIGINT NULL COMMENT 'planID',
  `physician_id` BIGINT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `check_type` VARCHAR(32) NOT NULL COMMENT 'check_type',
  `check_date` DATE NOT NULL COMMENT '时间',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `result` SMALLINT NULL COMMENT 'result',
  `issue_desc` TEXT NULL COMMENT '描述',
  `rectification_deadline` DATE NULL COMMENT 'rectification_deadline',
  `rectification_result` TEXT NULL COMMENT 'rectification_result',
  `rectification_file` VARCHAR(128) NULL COMMENT 'rectification_file',
  `rectified_at` DATETIME(3) NULL COMMENT '时间',
  `inspector_id` BIGINT NULL COMMENT 'inspectorID',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '督导检查记录表';

-- ==================== admin.t_admin_surg_rep -- 重大手术报告表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_surg_rep` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `report_no` VARCHAR(32) NOT NULL COMMENT '编码',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `surgery_name` VARCHAR(128) NOT NULL COMMENT 'surgery名称',
  `surgery_level` SMALLINT NOT NULL COMMENT 'surgery_level',
  `surgery_date` DATE NOT NULL COMMENT '时间',
  `anesthesiologist_id` BIGINT NULL COMMENT 'anesthesiologistID',
  `assistant_ids` JSON NULL COMMENT 'assistant_ids',
  `report_reason` TEXT NULL COMMENT 'report_reason',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `approve_comment` TEXT NULL COMMENT 'approve_comment',
  `approved_by` BIGINT NULL COMMENT 'approved_by',
  `approved_at` DATETIME(3) NULL COMMENT '时间',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `surgery_report_report_no_key` (`report_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '重大手术报告表';

-- ==================== admin.t_admin_survey -- 满意度问卷表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_survey` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `survey_code` VARCHAR(32) NOT NULL COMMENT 'survey编码',
  `survey_name` VARCHAR(128) NOT NULL COMMENT 'survey名称',
  `survey_type` VARCHAR(32) NOT NULL DEFAULT 'department' COMMENT 'survey_type',
  `target_dept_id` BIGINT NULL COMMENT 'target_deptID',
  `target_physician_id` BIGINT NULL COMMENT 'target_physicianID',
  `question_json` JSON NOT NULL COMMENT 'question_json',
  `start_date` DATE NOT NULL COMMENT '时间',
  `end_date` DATE NOT NULL COMMENT '时间',
  `anonymity` SMALLINT NOT NULL DEFAULT 1 COMMENT 'anonymity',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `response_count` INT NOT NULL DEFAULT 0 COMMENT 'response数量',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `description` TEXT NULL COMMENT '描述',
  PRIMARY KEY (`id`),
  UNIQUE KEY `satisfaction_survey_survey_code_key` (`survey_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '满意度问卷表';

-- ==================== admin.t_admin_survey_resp -- 满意度答卷表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_survey_resp` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `survey_id` BIGINT NOT NULL COMMENT 'surveyID',
  `respondent_name` VARCHAR(64) NULL COMMENT 'respondent名称',
  `respondent_dept_id` BIGINT NULL COMMENT 'respondent_deptID',
  `respondent_physician_id` BIGINT NULL COMMENT 'respondent_physicianID',
  `answers` JSON NOT NULL COMMENT 'answers',
  `overall_rating` SMALLINT NULL COMMENT 'overall_rating',
  `comment` TEXT NULL COMMENT 'comment',
  `submitted_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '时间',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '满意度答卷表';

-- ==================== admin.t_admin_train_course -- 培训课程表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_train_course` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `course_code` VARCHAR(32) NOT NULL COMMENT 'course编码',
  `course_name` VARCHAR(256) NOT NULL COMMENT 'course名称',
  `course_type` VARCHAR(32) NOT NULL DEFAULT '在线' COMMENT 'course_type',
  `description` TEXT NULL COMMENT '描述',
  `cover_image_url` VARCHAR(512) NULL COMMENT 'URL地址',
  `duration_minutes` INT NOT NULL DEFAULT 60 COMMENT 'duration_minutes',
  `difficulty_level` SMALLINT NOT NULL DEFAULT 1 COMMENT 'difficulty_level',
  `max_enrollment` INT NOT NULL DEFAULT 200 COMMENT 'max_enrollment',
  `start_date` DATE NULL COMMENT '时间',
  `end_date` DATE NULL COMMENT '时间',
  `pass_score` SMALLINT NOT NULL DEFAULT 60 COMMENT 'pass_score',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `created_by` BIGINT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `training_course_course_code_key` (`course_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '培训课程表';

-- ==================== admin.t_admin_train_enroll -- 学员报名/成绩表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_train_enroll` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `course_id` BIGINT NOT NULL COMMENT 'courseID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `enrolled_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '时间',
  `learn_progress` SMALLINT NOT NULL DEFAULT 0 COMMENT 'learn_progress',
  `status` SMALLINT NOT NULL DEFAULT 0 COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `training_enrollment_course_id_physician_id_key` (`course_id`, `physician_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '学员报名/成绩表';

-- ==================== admin.t_admin_train_exam -- 考试记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_train_exam` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `enrollment_id` BIGINT NOT NULL COMMENT 'enrollmentID',
  `exam_score` SMALLINT NULL COMMENT 'exam_score',
  `passed` SMALLINT NULL DEFAULT 0 COMMENT 'passed',
  `submit_time` DATETIME(3) NULL COMMENT '时间',
  `duration_seconds` INT NULL COMMENT 'duration_seconds',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '考试记录表';

-- ==================== admin.t_admin_train_q -- 题库表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_train_q` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `course_id` BIGINT NOT NULL COMMENT 'courseID',
  `question_text` TEXT NOT NULL COMMENT 'question_text',
  `question_type` SMALLINT NOT NULL DEFAULT 1 COMMENT 'question_type',
  `option_a` VARCHAR(512) NULL COMMENT 'option_a',
  `option_b` VARCHAR(512) NULL COMMENT 'option_b',
  `option_c` VARCHAR(512) NULL COMMENT 'option_c',
  `option_d` VARCHAR(512) NULL COMMENT 'option_d',
  `correct_answer` VARCHAR(256) NOT NULL COMMENT 'correct_answer',
  `explanation` TEXT NULL COMMENT 'explanation',
  `difficulty` SMALLINT NOT NULL DEFAULT 1 COMMENT 'difficulty',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '排序序号',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '题库表';

-- ==================== admin.t_admin_virtue -- 医德医风登记表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_virtue` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `physician_id` BIGINT NOT NULL COMMENT 'physicianID',
  `dept_id` BIGINT NULL COMMENT 'deptID',
  `event_type` VARCHAR(32) NOT NULL COMMENT 'event_type',
  `event_date` DATE NOT NULL COMMENT '时间',
  `description` TEXT NULL COMMENT '描述',
  `file_path` VARCHAR(128) NULL COMMENT 'file_path',
  `reported_by` BIGINT NULL COMMENT 'reported_by',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '医德医风登记表';

-- ==================== admin.t_admin_ward_round -- 三级查房记录表 ====================
CREATE TABLE IF NOT EXISTS `t_admin_ward_round` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `department_id` BIGINT NOT NULL COMMENT 'departmentID',
  `round_level` VARCHAR(32) NOT NULL COMMENT 'round_level',
  `doctor_name` VARCHAR(64) NOT NULL COMMENT 'doctor名称',
  `patient_count` INT NULL DEFAULT 0 COMMENT 'patient数量',
  `round_date` DATE NOT NULL COMMENT '时间',
  `record_quality` FLOAT NULL DEFAULT 100 COMMENT 'record_quality',
  `issues` TEXT NULL COMMENT 'issues',
  `status` VARCHAR(16) NOT NULL DEFAULT '已完成' COMMENT '状态',
  `created_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  `updated_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  `created_by` BIGINT NOT NULL COMMENT '创建人ID',
  `updated_by` BIGINT NULL COMMENT '最后更新人ID',
  `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT '软删除：0正常 1删除',
  `org_id` BIGINT NULL COMMENT '所属机构ID',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT '三级查房记录表';

-- ==================== admin.t_admin_consume_state -- administration 消费任务运行状态（水位/累计行数） ====================
CREATE TABLE IF NOT EXISTS `t_admin_consume_state` (
  `task_code` VARCHAR(64) NOT NULL,
  `watermark_value` TEXT NULL,
  `rows_processed` BIGINT NOT NULL DEFAULT 0,
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`task_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci ROW_FORMAT=DYNAMIC COMMENT 'administration 消费任务运行状态（水位/累计行数）';

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_committee' AND index_name='idx_committee_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_committee_code` ON `admin`.`t_admin_committee` (`committee_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_committee' AND index_name='idx_committee_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_committee_type` ON `admin`.`t_admin_committee` (`committee_type`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_committee_meet' AND index_name='idx_committee_meeting_committee') > 0, 'SELECT 1', 'CREATE INDEX `idx_committee_meeting_committee` ON `admin`.`t_admin_committee_meet` (`committee_id`, `meeting_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_committee_meet' AND index_name='idx_committee_meeting_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_committee_meeting_date` ON `admin`.`t_admin_committee_meet` (`meeting_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_complaint' AND index_name='idx_complaint_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_complaint_dept` ON `admin`.`t_admin_complaint` (`dept_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_complaint' AND index_name='idx_complaint_no') > 0, 'SELECT 1', 'CREATE INDEX `idx_complaint_no` ON `admin`.`t_admin_complaint` (`complaint_no`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_complaint' AND index_name='idx_complaint_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_complaint_physician` ON `admin`.`t_admin_complaint` (`involved_physician_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_complaint' AND index_name='idx_complaint_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_complaint_status` ON `admin`.`t_admin_complaint` (`status`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_complaint_xfer' AND index_name='idx_transfer_complaint') > 0, 'SELECT 1', 'CREATE INDEX `idx_transfer_complaint` ON `admin`.`t_admin_complaint_xfer` (`complaint_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_consult' AND index_name='idx_consult_applicant') > 0, 'SELECT 1', 'CREATE INDEX `idx_consult_applicant` ON `admin`.`t_admin_consult` (`applicant_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_consult' AND index_name='idx_consult_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_consult_status` ON `admin`.`t_admin_consult` (`status`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_consult' AND index_name='idx_consult_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_consult_type` ON `admin`.`t_admin_consult` (`type`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_consult' AND index_name='idx_consultation_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_consultation_org` ON `admin`.`t_admin_consult` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_core_cfg' AND index_name='idx_core_system_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_core_system_code` ON `admin`.`t_admin_core_cfg` (`system_code`, `is_deleted`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_core_exec' AND index_name='idx_core_exec_config') > 0, 'SELECT 1', 'CREATE INDEX `idx_core_exec_config` ON `admin`.`t_admin_core_exec` (`system_config_id`, `is_deleted`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_core_exec' AND index_name='idx_core_exec_dept_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_core_exec_dept_date` ON `admin`.`t_admin_core_exec` (`exec_dept_id`, `exec_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_core_exec' AND index_name='idx_core_exec_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_core_exec_physician` ON `admin`.`t_admin_core_exec` (`exec_physician_id`, `exec_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_cred_type' AND index_name='idx_cred_type_parent') > 0, 'SELECT 1', 'CREATE INDEX `idx_cred_type_parent` ON `admin`.`t_admin_cred_type` (`parent_code`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_credential' AND index_name='idx_credential_apply_no') > 0, 'SELECT 1', 'CREATE INDEX `idx_credential_apply_no` ON `admin`.`t_admin_credential` (`apply_no`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_credential' AND index_name='idx_credential_expiry') > 0, 'SELECT 1', 'CREATE INDEX `idx_credential_expiry` ON `admin`.`t_admin_credential` (`expiry_date`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_credential' AND index_name='idx_credential_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_credential_org` ON `admin`.`t_admin_credential` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_credential' AND index_name='idx_credential_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_credential_physician` ON `admin`.`t_admin_credential` (`physician_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_credential' AND index_name='idx_credential_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_credential_type` ON `admin`.`t_admin_credential` (`credential_type`, `credential_subtype`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_drug_usage' AND index_name='idx_drug_usage_category') > 0, 'SELECT 1', 'CREATE INDEX `idx_drug_usage_category` ON `admin`.`t_admin_drug_usage` (`drug_category`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_drug_usage' AND index_name='idx_drug_usage_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_drug_usage_dept` ON `admin`.`t_admin_drug_usage` (`department_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_drug_usage' AND index_name='idx_drug_usage_month') > 0, 'SELECT 1', 'CREATE INDEX `idx_drug_usage_month` ON `admin`.`t_admin_drug_usage` (`record_month`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_drug_usage' AND index_name='idx_drug_usages_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_drug_usages_org` ON `admin`.`t_admin_drug_usage` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_incident' AND index_name='idx_incident_dept_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_incident_dept_type` ON `admin`.`t_admin_incident` (`dept_id`, `incident_type`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_incident' AND index_name='idx_incident_level_time') > 0, 'SELECT 1', 'CREATE INDEX `idx_incident_level_time` ON `admin`.`t_admin_incident` (`incident_level`, `occur_time`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_incident' AND index_name='idx_incident_report_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_incident_report_org` ON `admin`.`t_admin_incident` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_incident' AND index_name='idx_incident_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_incident_status` ON `admin`.`t_admin_incident` (`status`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_incident_inv' AND index_name='idx_incident_invest_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_incident_invest_org` ON `admin`.`t_admin_incident_inv` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_incident_inv' AND index_name='idx_investigation_report') > 0, 'SELECT 1', 'CREATE INDEX `idx_investigation_report` ON `admin`.`t_admin_incident_inv` (`report_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mdt' AND index_name='idx_mdt_applicant') > 0, 'SELECT 1', 'CREATE INDEX `idx_mdt_applicant` ON `admin`.`t_admin_mdt` (`applicant_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mdt' AND index_name='idx_mdt_apply_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_mdt_apply_dept` ON `admin`.`t_admin_mdt` (`apply_dept_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mdt' AND index_name='idx_mdt_no') > 0, 'SELECT 1', 'CREATE INDEX `idx_mdt_no` ON `admin`.`t_admin_mdt` (`mdt_no`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mdt' AND index_name='idx_mdt_status_time') > 0, 'SELECT 1', 'CREATE INDEX `idx_mdt_status_time` ON `admin`.`t_admin_mdt` (`status`, `scheduled_time`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mdt_member' AND index_name='idx_mdt_member_consultation') > 0, 'SELECT 1', 'CREATE INDEX `idx_mdt_member_consultation` ON `admin`.`t_admin_mdt_member` (`mdt_consultation_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mdt_member' AND index_name='idx_mdt_member_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_mdt_member_physician` ON `admin`.`t_admin_mdt_member` (`physician_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mod_activities' AND index_name='idx_medadmin_act') > 0, 'SELECT 1', 'CREATE INDEX `idx_medadmin_act` ON `admin`.`t_admin_mod_activities` (`module_id`, `department_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mod_functions' AND index_name='idx_medadmin_func') > 0, 'SELECT 1', 'CREATE INDEX `idx_medadmin_func` ON `admin`.`t_admin_mod_functions` (`module_id`, `sort_order`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_mod_modules' AND index_name='idx_medadmin_module') > 0, 'SELECT 1', 'CREATE INDEX `idx_medadmin_module` ON `admin`.`t_admin_mod_modules` (`version`, `module_index`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_new_tech' AND index_name='idx_tech_apply_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_tech_apply_dept` ON `admin`.`t_admin_new_tech` (`dept_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_new_tech' AND index_name='idx_tech_apply_no') > 0, 'SELECT 1', 'CREATE INDEX `idx_tech_apply_no` ON `admin`.`t_admin_new_tech` (`apply_no`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_new_tech' AND index_name='idx_tech_apply_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_tech_apply_physician` ON `admin`.`t_admin_new_tech` (`apply_physician_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_notice' AND index_name='idx_notice_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_notice_org` ON `admin`.`t_admin_notice` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_notice' AND index_name='idx_notice_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_notice_status` ON `admin`.`t_admin_notice` (`status`, `published_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_notice' AND index_name='idx_notice_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_notice_type` ON `admin`.`t_admin_notice` (`notice_type`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_notice_read' AND index_name='idx_notice_read_user') > 0, 'SELECT 1', 'CREATE INDEX `idx_notice_read_user` ON `admin`.`t_admin_notice_read` (`user_id`, `notice_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_phys_assess' AND index_name='idx_assess_period') > 0, 'SELECT 1', 'CREATE INDEX `idx_assess_period` ON `admin`.`t_admin_phys_assess` (`assessment_period`, `assessment_result`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_phys_assess' AND index_name='idx_assess_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_assess_physician` ON `admin`.`t_admin_phys_assess` (`physician_id`, `assessment_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_phys_assess' AND index_name='idx_assess_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_assess_type` ON `admin`.`t_admin_phys_assess` (`assessment_type`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_phys_edu' AND index_name='idx_edu_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_edu_physician` ON `admin`.`t_admin_phys_edu` (`physician_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_phys_title_log' AND index_name='idx_title_log_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_title_log_physician` ON `admin`.`t_admin_phys_title_log` (`physician_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_phys_title_log' AND index_name='idx_title_log_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_title_log_status` ON `admin`.`t_admin_phys_title_log` (`status`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_physician' AND index_name='idx_physician_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_physician_code` ON `admin`.`t_admin_physician` (`physician_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_physician' AND index_name='idx_physician_dept_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_physician_dept_status` ON `admin`.`t_admin_physician` (`dept_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_physician' AND index_name='idx_physician_name') > 0, 'SELECT 1', 'CREATE INDEX `idx_physician_name` ON `admin`.`t_admin_physician` (`name`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_physician' AND index_name='idx_physician_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_physician_org` ON `admin`.`t_admin_physician` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_physician' AND index_name='idx_physician_practitioner') > 0, 'SELECT 1', 'CREATE INDEX `idx_physician_practitioner` ON `admin`.`t_admin_physician` (`practitioner_no`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_policy' AND index_name='idx_policy_category') > 0, 'SELECT 1', 'CREATE INDEX `idx_policy_category` ON `admin`.`t_admin_policy` (`category`, `is_active`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_policy' AND index_name='idx_policy_doc_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_policy_doc_org` ON `admin`.`t_admin_policy` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_policy' AND index_name='idx_policy_title') > 0, 'SELECT 1', 'CREATE INDEX `idx_policy_title` ON `admin`.`t_admin_policy` (`title`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_qc_alert' AND index_name='idx_qc_alerts_created') > 0, 'SELECT 1', 'CREATE INDEX `idx_qc_alerts_created` ON `admin`.`t_admin_qc_alert` (`created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_qc_alert' AND index_name='idx_qc_alerts_level') > 0, 'SELECT 1', 'CREATE INDEX `idx_qc_alerts_level` ON `admin`.`t_admin_qc_alert` (`level`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_qc_alert' AND index_name='idx_qc_alerts_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_qc_alerts_org` ON `admin`.`t_admin_qc_alert` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_qc_alert' AND index_name='idx_qc_alerts_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_qc_alerts_status` ON `admin`.`t_admin_qc_alert` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_residency' AND index_name='idx_residency_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_residency_org` ON `admin`.`t_admin_residency` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_residency' AND index_name='idx_residency_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_residency_physician` ON `admin`.`t_admin_residency` (`physician_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_risk_alert' AND index_name='idx_risk_record_entity') > 0, 'SELECT 1', 'CREATE INDEX `idx_risk_record_entity` ON `admin`.`t_admin_risk_alert` (`entity_type`, `entity_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_risk_alert' AND index_name='idx_risk_record_level') > 0, 'SELECT 1', 'CREATE INDEX `idx_risk_record_level` ON `admin`.`t_admin_risk_alert` (`alert_level`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_risk_alert' AND index_name='idx_risk_record_rule') > 0, 'SELECT 1', 'CREATE INDEX `idx_risk_record_rule` ON `admin`.`t_admin_risk_alert` (`rule_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_risk_alert' AND index_name='idx_risk_record_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_risk_record_status` ON `admin`.`t_admin_risk_alert` (`status`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_risk_rule' AND index_name='idx_risk_rule_active') > 0, 'SELECT 1', 'CREATE INDEX `idx_risk_rule_active` ON `admin`.`t_admin_risk_rule` (`is_active`, `rule_category`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_risk_rule' AND index_name='idx_risk_rule_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_risk_rule_code` ON `admin`.`t_admin_risk_rule` (`rule_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_rule_def' AND index_name='idx_rule_group') > 0, 'SELECT 1', 'CREATE INDEX `idx_rule_group` ON `admin`.`t_admin_rule_def` (`rule_group`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_rule_def' AND index_name='idx_rule_id') > 0, 'SELECT 1', 'CREATE INDEX `idx_rule_id` ON `admin`.`t_admin_rule_def` (`rule_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_schedule' AND index_name='idx_schedule_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_schedule_date` ON `admin`.`t_admin_schedule` (`schedule_date`, `dept_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_schedule' AND index_name='idx_schedule_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_schedule_org` ON `admin`.`t_admin_schedule` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_schedule' AND index_name='idx_schedule_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_schedule_physician` ON `admin`.`t_admin_schedule` (`physician_id`, `schedule_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_plan' AND index_name='idx_supervision_plan_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_supervision_plan_org` ON `admin`.`t_admin_superv_plan` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_plan' AND index_name='idx_supervision_plan_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_supervision_plan_type` ON `admin`.`t_admin_superv_plan` (`check_type`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_rec' AND index_name='idx_super_dept_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_super_dept_date` ON `admin`.`t_admin_superv_rec` (`dept_id`, `check_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_rec' AND index_name='idx_super_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_super_physician` ON `admin`.`t_admin_superv_rec` (`physician_id`, `check_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_rec' AND index_name='idx_super_plan') > 0, 'SELECT 1', 'CREATE INDEX `idx_super_plan` ON `admin`.`t_admin_superv_rec` (`plan_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_rec' AND index_name='idx_super_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_super_status` ON `admin`.`t_admin_superv_rec` (`status`, `rectification_deadline`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_superv_rec' AND index_name='idx_supervision_record_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_supervision_record_org` ON `admin`.`t_admin_superv_rec` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_surg_rep' AND index_name='idx_surgery_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_surgery_date` ON `admin`.`t_admin_surg_rep` (`surgery_date`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_surg_rep' AND index_name='idx_surgery_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_surgery_physician` ON `admin`.`t_admin_surg_rep` (`physician_id`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_surg_rep' AND index_name='idx_surgery_report_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_surgery_report_org` ON `admin`.`t_admin_surg_rep` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey' AND index_name='idx_survey_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_survey_code` ON `admin`.`t_admin_survey` (`survey_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey' AND index_name='idx_survey_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_survey_status` ON `admin`.`t_admin_survey` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey' AND index_name='idx_survey_type_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_survey_type_date` ON `admin`.`t_admin_survey` (`survey_type`, `start_date`, `end_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey_resp' AND index_name='idx_response_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_response_dept` ON `admin`.`t_admin_survey_resp` (`respondent_dept_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey_resp' AND index_name='idx_response_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_response_physician` ON `admin`.`t_admin_survey_resp` (`respondent_physician_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey_resp' AND index_name='idx_response_survey') > 0, 'SELECT 1', 'CREATE INDEX `idx_response_survey` ON `admin`.`t_admin_survey_resp` (`survey_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_survey_resp' AND index_name='idx_response_time') > 0, 'SELECT 1', 'CREATE INDEX `idx_response_time` ON `admin`.`t_admin_survey_resp` (`submitted_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_course' AND index_name='idx_training_course_code') > 0, 'SELECT 1', 'CREATE INDEX `idx_training_course_code` ON `admin`.`t_admin_train_course` (`course_code`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_course' AND index_name='idx_training_course_dates') > 0, 'SELECT 1', 'CREATE INDEX `idx_training_course_dates` ON `admin`.`t_admin_train_course` (`start_date`, `end_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_course' AND index_name='idx_training_course_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_training_course_type` ON `admin`.`t_admin_train_course` (`course_type`, `status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_enroll' AND index_name='idx_enrollment_course') > 0, 'SELECT 1', 'CREATE INDEX `idx_enrollment_course` ON `admin`.`t_admin_train_enroll` (`course_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_enroll' AND index_name='idx_enrollment_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_enrollment_physician` ON `admin`.`t_admin_train_enroll` (`physician_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_enroll' AND index_name='idx_enrollment_status') > 0, 'SELECT 1', 'CREATE INDEX `idx_enrollment_status` ON `admin`.`t_admin_train_enroll` (`status`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_exam' AND index_name='idx_exam_enrollment') > 0, 'SELECT 1', 'CREATE INDEX `idx_exam_enrollment` ON `admin`.`t_admin_train_exam` (`enrollment_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_exam' AND index_name='idx_exam_passed') > 0, 'SELECT 1', 'CREATE INDEX `idx_exam_passed` ON `admin`.`t_admin_train_exam` (`passed`, `created_at`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_q' AND index_name='idx_question_course') > 0, 'SELECT 1', 'CREATE INDEX `idx_question_course` ON `admin`.`t_admin_train_q` (`course_id`, `is_deleted`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_train_q' AND index_name='idx_question_type') > 0, 'SELECT 1', 'CREATE INDEX `idx_question_type` ON `admin`.`t_admin_train_q` (`question_type`, `difficulty`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_virtue' AND index_name='idx_virtue_dept_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_virtue_dept_date` ON `admin`.`t_admin_virtue` (`dept_id`, `event_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_virtue' AND index_name='idx_virtue_log_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_virtue_log_org` ON `admin`.`t_admin_virtue` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_virtue' AND index_name='idx_virtue_physician') > 0, 'SELECT 1', 'CREATE INDEX `idx_virtue_physician` ON `admin`.`t_admin_virtue` (`physician_id`, `event_type`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_ward_round' AND index_name='idx_ward_rounds_date') > 0, 'SELECT 1', 'CREATE INDEX `idx_ward_rounds_date` ON `admin`.`t_admin_ward_round` (`round_date`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_ward_round' AND index_name='idx_ward_rounds_dept') > 0, 'SELECT 1', 'CREATE INDEX `idx_ward_rounds_dept` ON `admin`.`t_admin_ward_round` (`department_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_ward_round' AND index_name='idx_ward_rounds_level') > 0, 'SELECT 1', 'CREATE INDEX `idx_ward_rounds_level` ON `admin`.`t_admin_ward_round` (`round_level`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF((SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE() AND table_name='t_admin_ward_round' AND index_name='idx_ward_rounds_org') > 0, 'SELECT 1', 'CREATE INDEX `idx_ward_rounds_org` ON `admin`.`t_admin_ward_round` (`org_id`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
