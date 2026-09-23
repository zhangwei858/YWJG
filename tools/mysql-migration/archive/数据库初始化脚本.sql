-- =====================================================
-- 医疗监管系统 数据库初始化脚本【已废弃 — 仅作 PG 时代结构留档】
-- 数据库: medical_supervision (PostgreSQL 16)
-- 生成日期: 2026-08-16
-- 用法: psql -U med_admin -d medical_supervision -f db_init.sql
-- 前提: 已创建用户 med_admin 和数据库 medical_supervision
--
-- ⚠️ 2026-09-22 起本脚本不再参与任何部署：项目数据库已整体切换到 MySQL 8.0，
--    建库建表由 6 个服务各自的 `services/<svc>/backend/db/migration/V1__mysql_baseline.sql`
--    + `V2__mysql_routines.sql` 负责（启动期 Runner 自动执行），本地/CI 一次性落地用
--    `tools/mysql-migration/apply_baselines.py`，结构核对用 `verify_baselines.py`。
--    本文件的 PG 方言（BIGSERIAL / TIMESTAMPTZ / jsonb / search_path / 物化视图）在
--    MySQL 上不可执行，请勿再挂载到 docker-entrypoint-initdb.d。
-- =====================================================

BEGIN;

-- =============================================
-- 第一步：创建 Schema
-- =============================================
CREATE SCHEMA IF NOT EXISTS admin AUTHORIZATION med_admin;
CREATE SCHEMA IF NOT EXISTS drg AUTHORIZATION med_admin;
CREATE SCHEMA IF NOT EXISTS quota AUTHORIZATION med_admin;

-- 补建序列（2026-08-17）：原 dump 引用 nextval 但缺失 CREATE SEQUENCE 的全部序列，
-- 空库首次执行必需；无前缀序列统一建在 public（与引用处 search_path 解析一致）
CREATE SEQUENCE IF NOT EXISTS admin.committee_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.committee_meeting_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.complaint_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.complaint_transfer_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.consultation_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.core_system_config_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.core_system_execution_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.credential_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.credential_type_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.drug_usages_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.incident_investigation_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.incident_report_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.mdt_consultation_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.mdt_consultation_member_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.medical_admin_activities_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.medical_admin_functions_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.medical_admin_modules_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.new_technology_apply_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.notice_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.notice_read_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.physician_assessment_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.physician_education_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.physician_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.physician_title_log_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.policy_doc_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.qc_alerts_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.residency_total_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.risk_alert_record_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.risk_alert_rule_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.rule_definition_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.satisfaction_response_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.satisfaction_survey_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.schedule_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.supervision_plan_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.supervision_record_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.surgery_report_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.training_course_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.training_enrollment_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.training_exam_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.training_question_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.virtue_log_id_seq;
CREATE SEQUENCE IF NOT EXISTS admin.ward_rounds_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.audit_log_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.department_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.dict_item_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.cn_drg_catalog_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.drg_anomaly_record_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.drg_group_analysis_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.hqms_field_mapping_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.medical_dept_dict_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.medical_record_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.performance_indicator_ext_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.performance_indicator_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.single_disease_catalog_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.surgery_level_catalog_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.t_drg_main_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.institution_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_chapters_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_indicators_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_scores_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_sections_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.homepage_qc_records_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_indicators_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_scores_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.quality_data_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.quality_indicator_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.quality_metric_config_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.quality_metric_data_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.quality_metric_target_id_seq;
CREATE SEQUENCE IF NOT EXISTS quota.record_qc_tasks_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.sys_config_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.sys_permission_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.sys_role_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.sys_role_permission_id_seq;
CREATE SEQUENCE IF NOT EXISTS public.sys_user_id_seq;


-- =============================================
-- 第二步：创建表
-- =============================================

--                                     -- 委员会信息表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_committee" (
  id bigint NOT NULL DEFAULT nextval('admin.committee_id_seq'::regclass),
  committee_code character varying(32) NOT NULL,
  committee_name character varying(128) NOT NULL,
  committee_type character varying(64) NOT NULL DEFAULT '学术'::character varying,
  description text NULL,
  chair_id bigint NULL,
  members jsonb NULL DEFAULT '[]'::jsonb,
  meeting_cycle character varying(32) NOT NULL DEFAULT 'quarterly'::character varying,
  quorum_count integer NOT NULL DEFAULT 3,
  status smallint NOT NULL DEFAULT 1,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT committee_committee_code_key UNIQUE (committee_code)
);
COMMENT ON TABLE "admin"."t_admin_committee" IS '委员会信息表';

COMMENT ON COLUMN "admin"."t_admin_committee"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_committee"."committee_code" IS 'committee编码';
COMMENT ON COLUMN "admin"."t_admin_committee"."committee_name" IS 'committee名称';
COMMENT ON COLUMN "admin"."t_admin_committee"."committee_type" IS 'committee_type';
COMMENT ON COLUMN "admin"."t_admin_committee"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_committee"."chair_id" IS 'chairID';
COMMENT ON COLUMN "admin"."t_admin_committee"."members" IS 'members';
COMMENT ON COLUMN "admin"."t_admin_committee"."meeting_cycle" IS 'meeting_cycle';
COMMENT ON COLUMN "admin"."t_admin_committee"."quorum_count" IS 'quorum数量';
COMMENT ON COLUMN "admin"."t_admin_committee"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_committee"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_committee"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_committee"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_committee"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_committee"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 委员会会议记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_committee_meet" (
  id bigint NOT NULL DEFAULT nextval('admin.committee_meeting_id_seq'::regclass),
  committee_id bigint NOT NULL,
  meeting_no character varying(32) NOT NULL,
  meeting_date date NOT NULL,
  meeting_type character varying(32) NOT NULL DEFAULT 'regular'::character varying,
  agenda text NULL,
  attendees jsonb NULL DEFAULT '[]'::jsonb,
  decisions text NULL,
  vote_result jsonb NULL,
  minutes_url character varying(512) NULL,
  status smallint NOT NULL DEFAULT 0,
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  title character varying(256) NULL,
  location character varying(128) NULL,
  minutes text NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_committee_meet" IS '委员会会议记录表';

COMMENT ON COLUMN "admin"."t_admin_committee_meet"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."committee_id" IS 'committeeID';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."meeting_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."meeting_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."meeting_type" IS 'meeting_type';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."agenda" IS 'agenda';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."attendees" IS 'attendees';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."decisions" IS 'decisions';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."vote_result" IS 'vote_result';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."minutes_url" IS 'URL地址';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."location" IS 'location';
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."minutes" IS 'minutes';

--                                     -- 医疗纠纷投诉主表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_complaint" (
  id bigint NOT NULL DEFAULT nextval('admin.complaint_id_seq'::regclass),
  complaint_no character varying(32) NOT NULL,
  title character varying(256) NOT NULL,
  complainant_name character varying(64) NULL,
  complainant_phone_encrypted character varying(256) NULL,
  patient_name character varying(64) NULL,
  patient_id_card_encrypted character varying(256) NULL,
  dept_id bigint NULL,
  involved_physician_id bigint NULL,
  complaint_type character varying(32) NOT NULL,
  severity_level smallint NOT NULL DEFAULT 2,
  description text NULL,
  status smallint NOT NULL DEFAULT 0,
  handler_id bigint NULL,
  assigned_at timestamp with time zone NULL,
  resolved_at timestamp with time zone NULL,
  result_summary text NULL,
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT complaint_complaint_no_key UNIQUE (complaint_no)
);
COMMENT ON TABLE "admin"."t_admin_complaint" IS '医疗纠纷投诉主表';

COMMENT ON COLUMN "admin"."t_admin_complaint"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_complaint"."complaint_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_complaint"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_complaint"."complainant_name" IS 'complainant名称';
COMMENT ON COLUMN "admin"."t_admin_complaint"."complainant_phone_encrypted" IS 'complainant_phone_encrypted';
COMMENT ON COLUMN "admin"."t_admin_complaint"."patient_name" IS 'patient名称';
COMMENT ON COLUMN "admin"."t_admin_complaint"."patient_id_card_encrypted" IS 'patient_id_card_encrypted';
COMMENT ON COLUMN "admin"."t_admin_complaint"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_complaint"."involved_physician_id" IS 'involved_physicianID';
COMMENT ON COLUMN "admin"."t_admin_complaint"."complaint_type" IS 'complaint_type';
COMMENT ON COLUMN "admin"."t_admin_complaint"."severity_level" IS 'severity_level';
COMMENT ON COLUMN "admin"."t_admin_complaint"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_complaint"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_complaint"."handler_id" IS 'handlerID';
COMMENT ON COLUMN "admin"."t_admin_complaint"."assigned_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_complaint"."resolved_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_complaint"."result_summary" IS 'result_summary';
COMMENT ON COLUMN "admin"."t_admin_complaint"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_complaint"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_complaint"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_complaint"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_complaint"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 投诉转办记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_complaint_xfer" (
  id bigint NOT NULL DEFAULT nextval('admin.complaint_transfer_id_seq'::regclass),
  complaint_id bigint NOT NULL,
  from_dept_id bigint NULL,
  to_dept_id bigint NOT NULL,
  to_handler_id bigint NULL,
  reason text NULL,
  transferred_by bigint NOT NULL,
  transferred_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NOT NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_complaint_xfer" IS '投诉转办记录表';

COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."complaint_id" IS 'complaintID';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."from_dept_id" IS 'from_deptID';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."to_dept_id" IS 'to_deptID';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."to_handler_id" IS 'to_handlerID';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."reason" IS 'reason';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."transferred_by" IS 'transferred_by';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."transferred_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 会诊管理表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_consult" (
  id bigint NOT NULL DEFAULT nextval('admin.consultation_id_seq'::regclass),
  consult_no character varying(32) NOT NULL,
  type character varying(32) NOT NULL,
  apply_dept_id bigint NOT NULL,
  applicant_id bigint NOT NULL,
  target_dept_id bigint NULL,
  target_physician_id bigint NULL,
  consult_reason text NOT NULL,
  consult_type character varying(64) NULL,
  required_time timestamp with time zone NULL,
  status smallint NOT NULL DEFAULT 0,
  approve_comment text NULL,
  consulted_at timestamp with time zone NULL,
  consult_opinion text NULL,
  sms_notified smallint NULL DEFAULT 0,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT consultation_consult_no_key UNIQUE (consult_no)
);
COMMENT ON TABLE "admin"."t_admin_consult" IS '会诊管理表';

COMMENT ON COLUMN "admin"."t_admin_consult"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_consult"."type" IS '类型';
COMMENT ON COLUMN "admin"."t_admin_consult"."apply_dept_id" IS 'apply_deptID';
COMMENT ON COLUMN "admin"."t_admin_consult"."applicant_id" IS 'applicantID';
COMMENT ON COLUMN "admin"."t_admin_consult"."target_dept_id" IS 'target_deptID';
COMMENT ON COLUMN "admin"."t_admin_consult"."target_physician_id" IS 'target_physicianID';
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_reason" IS 'consult_reason';
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_type" IS 'consult_type';
COMMENT ON COLUMN "admin"."t_admin_consult"."required_time" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_consult"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_consult"."approve_comment" IS 'approve_comment';
COMMENT ON COLUMN "admin"."t_admin_consult"."consulted_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_opinion" IS 'consult_opinion';
COMMENT ON COLUMN "admin"."t_admin_consult"."sms_notified" IS 'sms_notified';
COMMENT ON COLUMN "admin"."t_admin_consult"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_consult"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_consult"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_consult"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_consult"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_consult"."org_id" IS '所属机构ID';

--                                     -- 核心制度配置表（18项）
CREATE TABLE IF NOT EXISTS "admin"."t_admin_core_cfg" (
  id bigint NOT NULL DEFAULT nextval('admin.core_system_config_id_seq'::regclass),
  system_code character varying(16) NOT NULL,
  system_name character varying(128) NOT NULL,
  category character varying(64) NOT NULL DEFAULT '医疗核心制度'::character varying,
  description text NULL,
  check_items jsonb NULL DEFAULT '[]'::jsonb,
  required_fields character varying(512) NULL DEFAULT '[]'::character varying,
  sort_order integer NOT NULL DEFAULT 0,
  is_active smallint NOT NULL DEFAULT 1,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT core_system_config_system_code_key UNIQUE (system_code)
);
COMMENT ON TABLE "admin"."t_admin_core_cfg" IS '核心制度配置表（18项）';

COMMENT ON COLUMN "admin"."t_admin_core_cfg"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."system_code" IS 'system编码';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."system_name" IS 'system名称';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."category" IS '分类';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."check_items" IS 'check_items';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."required_fields" IS 'required_fields';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."sort_order" IS '排序序号';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."is_active" IS '是否启用';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 核心制度执行记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_core_exec" (
  id bigint NOT NULL DEFAULT nextval('admin.core_system_execution_id_seq'::regclass),
  system_config_id bigint NOT NULL,
  exec_dept_id bigint NOT NULL,
  exec_physician_id bigint NULL,
  exec_date date NOT NULL,
  exec_content text NOT NULL,
  related_case_no character varying(64) NULL,
  check_result smallint NOT NULL DEFAULT 1,
  checker_id bigint NULL,
  check_comment text NULL,
  check_date date NULL,
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_core_exec" IS '核心制度执行记录表';

COMMENT ON COLUMN "admin"."t_admin_core_exec"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."system_config_id" IS 'system_configID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_dept_id" IS 'exec_deptID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_physician_id" IS 'exec_physicianID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_content" IS 'exec_content';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."related_case_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."check_result" IS 'check_result';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."checker_id" IS 'checkerID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."check_comment" IS 'check_comment';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."check_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_core_exec"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 资质类型配置表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_cred_type" (
  id bigint NOT NULL DEFAULT nextval('admin.credential_type_id_seq'::regclass),
  type_code character varying(32) NOT NULL,
  type_name character varying(64) NOT NULL,
  parent_code character varying(32) NULL,
  required_title character varying(16) NULL,
  need_training smallint NOT NULL DEFAULT 0,
  training_doc character varying(256) NULL,
  validity_years integer NOT NULL DEFAULT 2,
  auto_expire smallint NOT NULL DEFAULT 1,
  sort_order integer NOT NULL DEFAULT 0,
  is_active smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT credential_type_type_code_key UNIQUE (type_code)
);
COMMENT ON TABLE "admin"."t_admin_cred_type" IS '资质类型配置表';

COMMENT ON COLUMN "admin"."t_admin_cred_type"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."type_code" IS 'type编码';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."type_name" IS 'type名称';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."parent_code" IS 'parent编码';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."required_title" IS 'required_title';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."need_training" IS 'need_training';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."training_doc" IS 'training_doc';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."validity_years" IS 'validity_years';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."auto_expire" IS 'auto_expire';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."sort_order" IS '排序序号';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."is_active" IS '是否启用';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_cred_type"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 资质授权记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_credential" (
  id bigint NOT NULL DEFAULT nextval('admin.credential_id_seq'::regclass),
  apply_no character varying(32) NULL,
  physician_id bigint NOT NULL,
  credential_type character varying(32) NOT NULL,
  credential_subtype character varying(64) NULL,
  scope character varying(256) NULL,
  status smallint NOT NULL DEFAULT 0,
  apply_date timestamp with time zone NOT NULL DEFAULT now(),
  effective_date date NULL,
  expiry_date date NULL,
  approved_by bigint NULL,
  approved_at timestamp with time zone NULL,
  approve_comment text NULL,
  revoked_reason character varying(256) NULL,
  revoked_at timestamp with time zone NULL,
  certificate_file character varying(128) NULL,
  workflow_instance_id character varying(64) NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT credential_apply_no_key UNIQUE (apply_no)
);
COMMENT ON TABLE "admin"."t_admin_credential" IS '资质授权记录表';

COMMENT ON COLUMN "admin"."t_admin_credential"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_credential"."apply_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_credential"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_credential"."credential_type" IS 'credential_type';
COMMENT ON COLUMN "admin"."t_admin_credential"."credential_subtype" IS 'credential_subtype';
COMMENT ON COLUMN "admin"."t_admin_credential"."scope" IS 'scope';
COMMENT ON COLUMN "admin"."t_admin_credential"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_credential"."apply_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."effective_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."expiry_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."approved_by" IS 'approved_by';
COMMENT ON COLUMN "admin"."t_admin_credential"."approved_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."approve_comment" IS 'approve_comment';
COMMENT ON COLUMN "admin"."t_admin_credential"."revoked_reason" IS 'revoked_reason';
COMMENT ON COLUMN "admin"."t_admin_credential"."revoked_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."certificate_file" IS 'certificate_file';
COMMENT ON COLUMN "admin"."t_admin_credential"."workflow_instance_id" IS 'workflow_instanceID';
COMMENT ON COLUMN "admin"."t_admin_credential"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_credential"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_credential"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_credential"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_credential"."org_id" IS '所属机构ID';

--                                     -- 合理用药统计表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_drug_usage" (
  id bigint NOT NULL DEFAULT nextval('admin.drug_usages_id_seq'::regclass),
  department_id bigint NOT NULL,
  drug_category character varying(64) NOT NULL,
  usage_rate real NULL DEFAULT 0,
  ddd_value real NULL DEFAULT 0,
  audit_count integer NULL DEFAULT 0,
  unreasonable_count integer NULL DEFAULT 0,
  record_month character varying(7) NOT NULL,
  status character varying(16) NOT NULL DEFAULT '正常'::character varying,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_drug_usage" IS '合理用药统计表';

COMMENT ON COLUMN "admin"."t_admin_drug_usage"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."department_id" IS 'departmentID';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."drug_category" IS 'drug_category';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."usage_rate" IS 'usage比例';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."ddd_value" IS 'ddd_value';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."audit_count" IS 'audit数量';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."unreasonable_count" IS 'unreasonable数量';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."record_month" IS 'record_month';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."org_id" IS '所属机构ID';

--                                     -- 不良事件上报表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_incident" (
  id bigint NOT NULL DEFAULT nextval('admin.incident_report_id_seq'::regclass),
  report_no character varying(32) NOT NULL,
  reporter_id bigint NOT NULL,
  physician_id bigint NULL,
  dept_id bigint NOT NULL,
  incident_type character varying(32) NOT NULL,
  incident_level smallint NOT NULL,
  occur_time timestamp with time zone NOT NULL,
  description text NOT NULL,
  patient_influence text NULL,
  immediate_measure text NULL,
  status smallint NOT NULL DEFAULT 0,
  investigator_id bigint NULL,
  investigation_result text NULL,
  root_cause text NULL,
  rectification_plan text NULL,
  rectified_at timestamp with time zone NULL,
  is_anonymous smallint NULL DEFAULT 0,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT incident_report_report_no_key UNIQUE (report_no)
);
COMMENT ON TABLE "admin"."t_admin_incident" IS '不良事件上报表';

COMMENT ON COLUMN "admin"."t_admin_incident"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_incident"."report_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_incident"."reporter_id" IS 'reporterID';
COMMENT ON COLUMN "admin"."t_admin_incident"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_incident"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_incident"."incident_type" IS 'incident_type';
COMMENT ON COLUMN "admin"."t_admin_incident"."incident_level" IS 'incident_level';
COMMENT ON COLUMN "admin"."t_admin_incident"."occur_time" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_incident"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_incident"."patient_influence" IS 'patient_influence';
COMMENT ON COLUMN "admin"."t_admin_incident"."immediate_measure" IS 'immediate_measure';
COMMENT ON COLUMN "admin"."t_admin_incident"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_incident"."investigator_id" IS 'investigatorID';
COMMENT ON COLUMN "admin"."t_admin_incident"."investigation_result" IS 'investigation_result';
COMMENT ON COLUMN "admin"."t_admin_incident"."root_cause" IS 'root_cause';
COMMENT ON COLUMN "admin"."t_admin_incident"."rectification_plan" IS 'rectification_plan';
COMMENT ON COLUMN "admin"."t_admin_incident"."rectified_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_incident"."is_anonymous" IS 'is_anonymous';
COMMENT ON COLUMN "admin"."t_admin_incident"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_incident"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_incident"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_incident"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_incident"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_incident"."org_id" IS '所属机构ID';

--                                     -- 不良事件调查表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_incident_inv" (
  id bigint NOT NULL DEFAULT nextval('admin.incident_investigation_id_seq'::regclass),
  report_id bigint NOT NULL,
  investigator_id bigint NULL,
  investigation_date timestamp with time zone NULL,
  investigation_result text NULL,
  root_cause_analysis text NULL,
  rectification_plan text NULL,
  rectification_deadline date NULL,
  status smallint NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_incident_inv" IS '不良事件调查表';

COMMENT ON COLUMN "admin"."t_admin_incident_inv"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."report_id" IS 'reportID';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."investigator_id" IS 'investigatorID';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."investigation_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."investigation_result" IS 'investigation_result';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."root_cause_analysis" IS 'root_cause_analysis';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."rectification_plan" IS 'rectification_plan';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."rectification_deadline" IS 'rectification_deadline';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."org_id" IS '所属机构ID';

--                                     -- MDT会诊主表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_mdt" (
  id bigint NOT NULL DEFAULT nextval('admin.mdt_consultation_id_seq'::regclass),
  mdt_no character varying(32) NOT NULL,
  title character varying(256) NOT NULL,
  apply_dept_id bigint NOT NULL,
  applicant_id bigint NOT NULL,
  disease_diag character varying(512) NULL,
  chief_complaint text NULL,
  consult_purpose text NULL,
  required_departments jsonb NULL,
  scheduled_time timestamp with time zone NULL,
  actual_time timestamp with time zone NULL,
  location character varying(128) NULL,
  status smallint NOT NULL DEFAULT 0,
  conclusion text NULL,
  follow_up_plan text NULL,
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT mdt_consultation_mdt_no_key UNIQUE (mdt_no)
);
COMMENT ON TABLE "admin"."t_admin_mdt" IS 'MDT会诊主表';

COMMENT ON COLUMN "admin"."t_admin_mdt"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_mdt"."mdt_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_mdt"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_mdt"."apply_dept_id" IS 'apply_deptID';
COMMENT ON COLUMN "admin"."t_admin_mdt"."applicant_id" IS 'applicantID';
COMMENT ON COLUMN "admin"."t_admin_mdt"."disease_diag" IS 'disease_diag';
COMMENT ON COLUMN "admin"."t_admin_mdt"."chief_complaint" IS 'chief_complaint';
COMMENT ON COLUMN "admin"."t_admin_mdt"."consult_purpose" IS 'consult_purpose';
COMMENT ON COLUMN "admin"."t_admin_mdt"."required_departments" IS 'required_departments';
COMMENT ON COLUMN "admin"."t_admin_mdt"."scheduled_time" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_mdt"."actual_time" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_mdt"."location" IS 'location';
COMMENT ON COLUMN "admin"."t_admin_mdt"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_mdt"."conclusion" IS 'conclusion';
COMMENT ON COLUMN "admin"."t_admin_mdt"."follow_up_plan" IS 'follow_up_plan';
COMMENT ON COLUMN "admin"."t_admin_mdt"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_mdt"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_mdt"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_mdt"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_mdt"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- MDT参与人员表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_mdt_member" (
  id bigint NOT NULL DEFAULT nextval('admin.mdt_consultation_member_id_seq'::regclass),
  mdt_consultation_id bigint NOT NULL,
  physician_id bigint NOT NULL,
  dept_id bigint NOT NULL,
  role character varying(32) NOT NULL DEFAULT 'participant'::character varying,
  opinions text NULL,
  confirmed_at timestamp with time zone NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_mdt_member" IS 'MDT参与人员表';

COMMENT ON COLUMN "admin"."t_admin_mdt_member"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."mdt_consultation_id" IS 'mdt_consultationID';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."role" IS 'role';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."opinions" IS 'opinions';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."confirmed_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医务管理活动记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_mod_activities" (
  id bigint NOT NULL DEFAULT nextval('admin.medical_admin_activities_id_seq'::regclass),
  module_id bigint NOT NULL,
  department_id bigint NULL,
  activity_type character varying(64) NOT NULL,
  title character varying(256) NOT NULL,
  description text NULL,
  status character varying(32) NOT NULL DEFAULT '进行中'::character varying,
  priority character varying(8) NOT NULL DEFAULT '普通'::character varying,
  responsible_person character varying(64) NULL,
  created_date date NOT NULL,
  due_date date NULL,
  completed_date date NULL,
  created_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_mod_activities" IS '医务管理活动记录表';

COMMENT ON COLUMN "admin"."t_admin_mod_activities"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."module_id" IS 'moduleID';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."department_id" IS 'departmentID';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."activity_type" IS 'activity_type';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."priority" IS 'priority';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."responsible_person" IS 'responsible_person';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."created_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."due_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."completed_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医务管理功能子项表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_mod_functions" (
  id bigint NOT NULL DEFAULT nextval('admin.medical_admin_functions_id_seq'::regclass),
  module_id bigint NOT NULL,
  function_name character varying(64) NOT NULL,
  sub_function_name character varying(128) NOT NULL,
  quote real NULL DEFAULT 0,
  is_yunnan_first smallint NULL DEFAULT 0,
  is_required smallint NULL DEFAULT 0,
  sort_order integer NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_mod_functions" IS '医务管理功能子项表';

COMMENT ON COLUMN "admin"."t_admin_mod_functions"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."module_id" IS 'moduleID';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."function_name" IS 'function名称';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."sub_function_name" IS 'sub_function名称';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."quote" IS 'quote';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."is_yunnan_first" IS 'is_yunnan_first';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."is_required" IS '是否必须';
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."sort_order" IS '排序序号';

--                                     -- 医务管理模块清单表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_mod_modules" (
  id bigint NOT NULL DEFAULT nextval('admin.medical_admin_modules_id_seq'::regclass),
  version character varying(16) NOT NULL,
  module_index integer NOT NULL,
  module_name character varying(128) NOT NULL,
  module_quote real NULL DEFAULT 0,
  is_required smallint NULL DEFAULT 0,
  sort_order integer NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_mod_modules" IS '医务管理模块清单表';

COMMENT ON COLUMN "admin"."t_admin_mod_modules"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."version" IS 'version';
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."module_index" IS 'module_index';
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."module_name" IS 'module名称';
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."module_quote" IS 'module_quote';
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."is_required" IS '是否必须';
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."sort_order" IS '排序序号';

--                                     -- 新技术准入申请表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_new_tech" (
  id bigint NOT NULL DEFAULT nextval('admin.new_technology_apply_id_seq'::regclass),
  apply_no character varying(32) NOT NULL,
  title character varying(256) NOT NULL,
  apply_physician_id bigint NOT NULL,
  dept_id bigint NOT NULL,
  tech_category character varying(64) NOT NULL,
  tech_description text NOT NULL,
  literature_ref text NULL,
  risk_assessment text NULL,
  expected_benefit text NULL,
  committee_opinion text NULL,
  status smallint NOT NULL DEFAULT 0,
  reject_reason text NULL,
  approved_by bigint NULL,
  approved_at timestamp with time zone NULL,
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT new_technology_apply_apply_no_key UNIQUE (apply_no)
);
COMMENT ON TABLE "admin"."t_admin_new_tech" IS '新技术准入申请表';

COMMENT ON COLUMN "admin"."t_admin_new_tech"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."apply_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."apply_physician_id" IS 'apply_physicianID';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."tech_category" IS 'tech_category';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."tech_description" IS 'tech_description';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."literature_ref" IS 'literature_ref';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."risk_assessment" IS 'risk_assessment';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."expected_benefit" IS 'expected_benefit';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."committee_opinion" IS 'committee_opinion';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."reject_reason" IS 'reject_reason';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."approved_by" IS 'approved_by';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."approved_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_new_tech"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 通知公告表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_notice" (
  id bigint NOT NULL DEFAULT nextval('admin.notice_id_seq'::regclass),
  title character varying(256) NOT NULL,
  content text NOT NULL,
  notice_type character varying(32) NOT NULL DEFAULT 'general'::character varying,
  target_scope character varying(32) NOT NULL DEFAULT 'all'::character varying,
  target_dept_ids jsonb NULL,
  target_role_codes jsonb NULL,
  publisher_id bigint NULL,
  published_at timestamp with time zone NULL,
  status smallint NOT NULL DEFAULT 1,
  expire_date date NULL,
  read_count integer NOT NULL DEFAULT 0,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_notice" IS '通知公告表';

COMMENT ON COLUMN "admin"."t_admin_notice"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_notice"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_notice"."content" IS '内容';
COMMENT ON COLUMN "admin"."t_admin_notice"."notice_type" IS 'notice_type';
COMMENT ON COLUMN "admin"."t_admin_notice"."target_scope" IS 'target_scope';
COMMENT ON COLUMN "admin"."t_admin_notice"."target_dept_ids" IS 'target_dept_ids';
COMMENT ON COLUMN "admin"."t_admin_notice"."target_role_codes" IS 'target_role_codes';
COMMENT ON COLUMN "admin"."t_admin_notice"."publisher_id" IS 'publisherID';
COMMENT ON COLUMN "admin"."t_admin_notice"."published_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_notice"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_notice"."expire_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_notice"."read_count" IS 'read数量';
COMMENT ON COLUMN "admin"."t_admin_notice"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_notice"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_notice"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_notice"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_notice"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_notice"."org_id" IS '所属机构ID';

--                                     -- 通知已阅记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_notice_read" (
  id bigint NOT NULL DEFAULT nextval('admin.notice_read_id_seq'::regclass),
  notice_id bigint NOT NULL,
  user_id bigint NOT NULL,
  read_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT notice_read_notice_id_user_id_key UNIQUE (notice_id, user_id)
);
COMMENT ON TABLE "admin"."t_admin_notice_read" IS '通知已阅记录表';

COMMENT ON COLUMN "admin"."t_admin_notice_read"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_notice_read"."notice_id" IS 'noticeID';
COMMENT ON COLUMN "admin"."t_admin_notice_read"."user_id" IS 'userID';
COMMENT ON COLUMN "admin"."t_admin_notice_read"."read_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_notice_read"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医师考核记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_phys_assess" (
  id bigint NOT NULL DEFAULT nextval('admin.physician_assessment_id_seq'::regclass),
  physician_id bigint NOT NULL,
  assessment_period character varying(16) NOT NULL,
  assessment_type character varying(32) NOT NULL DEFAULT 'annual'::character varying,
  clinical_skills smallint NULL,
  medical_quality smallint NULL,
  teaching_score smallint NULL,
  research_score smallint NULL,
  ethics_score smallint NULL,
  overall_score smallint NULL,
  assessment_result character varying(16) NOT NULL DEFAULT '合格'::character varying,
  comment text NULL,
  assessor_id bigint NULL,
  assessed_at timestamp with time zone NULL,
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_phys_assess" IS '医师考核记录表';

COMMENT ON COLUMN "admin"."t_admin_phys_assess"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessment_period" IS 'assessment_period';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessment_type" IS 'assessment_type';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."clinical_skills" IS 'clinical_skills';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."medical_quality" IS 'medical_quality';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."teaching_score" IS 'teaching_score';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."research_score" IS 'research_score';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."ethics_score" IS 'ethics_score';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."overall_score" IS 'overall_score';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessment_result" IS 'assessment_result';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."comment" IS 'comment';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessor_id" IS 'assessorID';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessed_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医师教育经历表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_phys_edu" (
  id bigint NOT NULL DEFAULT nextval('admin.physician_education_id_seq'::regclass),
  physician_id bigint NOT NULL,
  education_level character varying(32) NOT NULL,
  school character varying(128) NOT NULL,
  major character varying(128) NULL,
  degree character varying(32) NULL,
  start_date date NULL,
  graduate_date date NULL,
  is_primary smallint NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_phys_edu" IS '医师教育经历表';

COMMENT ON COLUMN "admin"."t_admin_phys_edu"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."education_level" IS 'education_level';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."school" IS 'school';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."major" IS 'major';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."degree" IS 'degree';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."start_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."graduate_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."is_primary" IS '是否主记录';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医师职称变更记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_phys_title_log" (
  id bigint NOT NULL DEFAULT nextval('admin.physician_title_log_id_seq'::regclass),
  physician_id bigint NOT NULL,
  old_title_code character varying(16) NULL,
  old_title_name character varying(64) NULL,
  new_title_code character varying(16) NOT NULL,
  new_title_name character varying(64) NOT NULL,
  change_reason character varying(256) NULL,
  approved_by bigint NULL,
  approved_at timestamp with time zone NULL,
  workflow_instance_id character varying(64) NULL,
  status smallint NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_phys_title_log" IS '医师职称变更记录表';

COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."old_title_code" IS 'old_title编码';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."old_title_name" IS 'old_title名称';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."new_title_code" IS 'new_title编码';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."new_title_name" IS 'new_title名称';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."change_reason" IS 'change_reason';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."approved_by" IS 'approved_by';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."approved_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."workflow_instance_id" IS 'workflow_instanceID';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医师档案表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_physician" (
  id bigint NOT NULL DEFAULT nextval('admin.physician_id_seq'::regclass),
  physician_code character varying(32) NOT NULL,
  practitioner_no character varying(32) NOT NULL,
  name character varying(64) NOT NULL,
  gender smallint NOT NULL,
  birth_date date NULL,
  id_card_encrypted character varying(256) NULL,
  phone_encrypted character varying(256) NULL,
  dept_id bigint NULL,
  title_code character varying(16) NULL,
  title_name character varying(64) NULL,
  practice_category character varying(16) NULL,
  practice_scope character varying(256) NULL,
  practice_location character varying(128) NULL,
  photo_url character varying(256) NULL,
  status smallint NOT NULL DEFAULT 1,
  hire_date date NOT NULL,
  leave_date date NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT physician_physician_code_key UNIQUE (physician_code),
  CONSTRAINT physician_practitioner_no_key UNIQUE (practitioner_no)
);
COMMENT ON TABLE "admin"."t_admin_physician" IS '医师档案表';

COMMENT ON COLUMN "admin"."t_admin_physician"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_physician"."physician_code" IS 'physician编码';
COMMENT ON COLUMN "admin"."t_admin_physician"."practitioner_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_physician"."name" IS 'name';
COMMENT ON COLUMN "admin"."t_admin_physician"."gender" IS 'gender';
COMMENT ON COLUMN "admin"."t_admin_physician"."birth_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_physician"."id_card_encrypted" IS '身份证号(AES加密)';
COMMENT ON COLUMN "admin"."t_admin_physician"."phone_encrypted" IS '手机号(AES加密)';
COMMENT ON COLUMN "admin"."t_admin_physician"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_physician"."title_code" IS 'title编码';
COMMENT ON COLUMN "admin"."t_admin_physician"."title_name" IS 'title名称';
COMMENT ON COLUMN "admin"."t_admin_physician"."practice_category" IS 'practice_category';
COMMENT ON COLUMN "admin"."t_admin_physician"."practice_scope" IS 'practice_scope';
COMMENT ON COLUMN "admin"."t_admin_physician"."practice_location" IS 'practice_location';
COMMENT ON COLUMN "admin"."t_admin_physician"."photo_url" IS 'URL地址';
COMMENT ON COLUMN "admin"."t_admin_physician"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_physician"."hire_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_physician"."leave_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_physician"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_physician"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_physician"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_physician"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_physician"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_physician"."org_id" IS '所属机构ID';

--                                     -- 制度文档管理表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_policy" (
  id bigint NOT NULL DEFAULT nextval('admin.policy_doc_id_seq'::regclass),
  doc_code character varying(32) NOT NULL,
  category character varying(32) NOT NULL,
  title character varying(256) NOT NULL,
  version character varying(16) NOT NULL DEFAULT '1.0'::character varying,
  content text NULL,
  file_path character varying(256) NULL,
  publish_date date NULL,
  expire_date date NULL,
  is_active smallint NOT NULL DEFAULT 1,
  publisher_id bigint NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT policy_doc_doc_code_key UNIQUE (doc_code)
);
COMMENT ON TABLE "admin"."t_admin_policy" IS '制度文档管理表';

COMMENT ON COLUMN "admin"."t_admin_policy"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_policy"."doc_code" IS 'doc编码';
COMMENT ON COLUMN "admin"."t_admin_policy"."category" IS '分类';
COMMENT ON COLUMN "admin"."t_admin_policy"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_policy"."version" IS 'version';
COMMENT ON COLUMN "admin"."t_admin_policy"."content" IS '内容';
COMMENT ON COLUMN "admin"."t_admin_policy"."file_path" IS 'file_path';
COMMENT ON COLUMN "admin"."t_admin_policy"."publish_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_policy"."expire_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_policy"."is_active" IS '是否启用';
COMMENT ON COLUMN "admin"."t_admin_policy"."publisher_id" IS 'publisherID';
COMMENT ON COLUMN "admin"."t_admin_policy"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_policy"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_policy"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_policy"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_policy"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_policy"."org_id" IS '所属机构ID';

--                                     -- 质控预警表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_qc_alert" (
  id bigint NOT NULL DEFAULT nextval('admin.qc_alerts_id_seq'::regclass),
  department_id bigint NULL,
  indicator_id bigint NULL,
  level character varying(8) NOT NULL DEFAULT '黄色'::character varying,
  title character varying(256) NOT NULL,
  message text NULL,
  status character varying(16) NOT NULL DEFAULT '未处理'::character varying,
  handler character varying(64) NULL,
  handled_at timestamp with time zone NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_qc_alert" IS '质控预警表';

COMMENT ON COLUMN "admin"."t_admin_qc_alert"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."department_id" IS 'departmentID';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."indicator_id" IS 'indicatorID';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."level" IS '级别';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."title" IS 'title';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."message" IS 'message';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."handler" IS 'handler';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."handled_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."org_id" IS '所属机构ID';

--                                     -- 住院总医师申请表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_residency" (
  id bigint NOT NULL DEFAULT nextval('admin.residency_total_id_seq'::regclass),
  physician_id bigint NOT NULL,
  dept_id bigint NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  status smallint NOT NULL DEFAULT 0,
  approve_comment text NULL,
  approved_by bigint NULL,
  approved_at timestamp with time zone NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_residency" IS '住院总医师申请表';

COMMENT ON COLUMN "admin"."t_admin_residency"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_residency"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_residency"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_residency"."start_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_residency"."end_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_residency"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_residency"."approve_comment" IS 'approve_comment';
COMMENT ON COLUMN "admin"."t_admin_residency"."approved_by" IS 'approved_by';
COMMENT ON COLUMN "admin"."t_admin_residency"."approved_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_residency"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_residency"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_residency"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_residency"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_residency"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_residency"."org_id" IS '所属机构ID';

--                                     -- 风险预警记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_risk_alert" (
  id bigint NOT NULL DEFAULT nextval('admin.risk_alert_record_id_seq'::regclass),
  rule_id bigint NOT NULL,
  triggered_by bigint NULL,
  entity_type character varying(32) NOT NULL,
  entity_id bigint NOT NULL,
  alert_level smallint NOT NULL,
  alert_message text NOT NULL,
  status smallint NOT NULL DEFAULT 0,
  handled_by bigint NULL,
  handled_at timestamp with time zone NULL,
  handle_note text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_risk_alert" IS '风险预警记录表';

COMMENT ON COLUMN "admin"."t_admin_risk_alert"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."rule_id" IS 'ruleID';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."triggered_by" IS 'triggered_by';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."entity_type" IS 'entity_type';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."entity_id" IS 'entityID';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."alert_level" IS 'alert_level';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."alert_message" IS 'alert_message';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."handled_by" IS 'handled_by';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."handled_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."handle_note" IS 'handle_note';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 风险预警规则表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_risk_rule" (
  id bigint NOT NULL DEFAULT nextval('admin.risk_alert_rule_id_seq'::regclass),
  rule_code character varying(32) NOT NULL,
  rule_name character varying(128) NOT NULL,
  rule_category character varying(32) NOT NULL DEFAULT 'quality'::character varying,
  trigger_condition jsonb NOT NULL,
  alert_level smallint NOT NULL DEFAULT 1,
  notify_roles character varying(256) NOT NULL DEFAULT '["admin"]'::character varying,
  is_active smallint NOT NULL DEFAULT 1,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT risk_alert_rule_rule_code_key UNIQUE (rule_code)
);
COMMENT ON TABLE "admin"."t_admin_risk_rule" IS '风险预警规则表';

COMMENT ON COLUMN "admin"."t_admin_risk_rule"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."rule_code" IS 'rule编码';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."rule_name" IS 'rule名称';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."rule_category" IS 'rule_category';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."trigger_condition" IS 'trigger_condition';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."alert_level" IS 'alert_level';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."notify_roles" IS 'notify_roles';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."is_active" IS '是否启用';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 规则引擎定义表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_rule_def" (
  id bigint NOT NULL DEFAULT nextval('admin.rule_definition_id_seq'::regclass),
  rule_id character varying(32) NOT NULL,
  rule_name character varying(128) NOT NULL,
  rule_group character varying(32) NOT NULL,
  description text NULL,
  priority integer NOT NULL DEFAULT 0,
  status smallint NOT NULL DEFAULT 1,
  rule_config jsonb NOT NULL,
  version character varying(16) NOT NULL DEFAULT '1.0.0'::character varying,
  effective_date date NULL,
  expiry_date date NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT rule_definition_rule_id_key UNIQUE (rule_id)
);
COMMENT ON TABLE "admin"."t_admin_rule_def" IS '规则引擎定义表';

COMMENT ON COLUMN "admin"."t_admin_rule_def"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_id" IS 'ruleID';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_name" IS 'rule名称';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_group" IS 'rule_group';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."priority" IS 'priority';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_config" IS 'rule_config';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."version" IS 'version';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."effective_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."expiry_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_rule_def"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医师排班表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_schedule" (
  id bigint NOT NULL DEFAULT nextval('admin.schedule_id_seq'::regclass),
  physician_id bigint NOT NULL,
  dept_id bigint NULL,
  schedule_date date NOT NULL,
  shift_type character varying(32) NOT NULL,
  status smallint NOT NULL DEFAULT 1,
  substitute_id bigint NULL,
  remark character varying(256) NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT schedule_physician_id_schedule_date_shift_type_key UNIQUE (physician_id, schedule_date, shift_type)
);
COMMENT ON TABLE "admin"."t_admin_schedule" IS '医师排班表';

COMMENT ON COLUMN "admin"."t_admin_schedule"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_schedule"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_schedule"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_schedule"."schedule_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_schedule"."shift_type" IS 'shift_type';
COMMENT ON COLUMN "admin"."t_admin_schedule"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_schedule"."substitute_id" IS 'substituteID';
COMMENT ON COLUMN "admin"."t_admin_schedule"."remark" IS '备注';
COMMENT ON COLUMN "admin"."t_admin_schedule"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_schedule"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_schedule"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_schedule"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_schedule"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_schedule"."org_id" IS '所属机构ID';

--                                     -- 督导计划表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_superv_plan" (
  id bigint NOT NULL DEFAULT nextval('admin.supervision_plan_id_seq'::regclass),
  plan_name character varying(128) NOT NULL,
  check_type character varying(32) NOT NULL,
  frequency character varying(16) NOT NULL DEFAULT 'weekly'::character varying,
  start_date date NOT NULL,
  end_date date NULL,
  target_dept_ids jsonb NULL,
  inspector_ids jsonb NULL,
  status smallint NOT NULL DEFAULT 1,
  created_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_superv_plan" IS '督导计划表';

COMMENT ON COLUMN "admin"."t_admin_superv_plan"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."plan_name" IS 'plan名称';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."check_type" IS 'check_type';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."frequency" IS 'frequency';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."start_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."end_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."target_dept_ids" IS 'target_dept_ids';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."inspector_ids" IS 'inspector_ids';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."org_id" IS '所属机构ID';

--                                     -- 督导检查记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_superv_rec" (
  id bigint NOT NULL DEFAULT nextval('admin.supervision_record_id_seq'::regclass),
  plan_id bigint NULL,
  physician_id bigint NULL,
  dept_id bigint NULL,
  check_type character varying(32) NOT NULL,
  check_date date NOT NULL,
  status smallint NOT NULL DEFAULT 0,
  result smallint NULL,
  issue_desc text NULL,
  rectification_deadline date NULL,
  rectification_result text NULL,
  rectification_file character varying(128) NULL,
  rectified_at timestamp with time zone NULL,
  inspector_id bigint NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_superv_rec" IS '督导检查记录表';

COMMENT ON COLUMN "admin"."t_admin_superv_rec"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."plan_id" IS 'planID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."check_type" IS 'check_type';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."check_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."result" IS 'result';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."issue_desc" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectification_deadline" IS 'rectification_deadline';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectification_result" IS 'rectification_result';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectification_file" IS 'rectification_file';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectified_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."inspector_id" IS 'inspectorID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."org_id" IS '所属机构ID';

--                                     -- 重大手术报告表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_surg_rep" (
  id bigint NOT NULL DEFAULT nextval('admin.surgery_report_id_seq'::regclass),
  report_no character varying(32) NOT NULL,
  physician_id bigint NOT NULL,
  dept_id bigint NULL,
  surgery_name character varying(128) NOT NULL,
  surgery_level smallint NOT NULL,
  surgery_date date NOT NULL,
  anesthesiologist_id bigint NULL,
  assistant_ids jsonb NULL,
  report_reason text NULL,
  status smallint NOT NULL DEFAULT 0,
  approve_comment text NULL,
  approved_by bigint NULL,
  approved_at timestamp with time zone NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT surgery_report_report_no_key UNIQUE (report_no)
);
COMMENT ON TABLE "admin"."t_admin_surg_rep" IS '重大手术报告表';

COMMENT ON COLUMN "admin"."t_admin_surg_rep"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."report_no" IS '编码';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."surgery_name" IS 'surgery名称';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."surgery_level" IS 'surgery_level';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."surgery_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."anesthesiologist_id" IS 'anesthesiologistID';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."assistant_ids" IS 'assistant_ids';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."report_reason" IS 'report_reason';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."approve_comment" IS 'approve_comment';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."approved_by" IS 'approved_by';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."approved_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."org_id" IS '所属机构ID';

--                                     -- 满意度问卷表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_survey" (
  id bigint NOT NULL DEFAULT nextval('admin.satisfaction_survey_id_seq'::regclass),
  survey_code character varying(32) NOT NULL,
  survey_name character varying(128) NOT NULL,
  survey_type character varying(32) NOT NULL DEFAULT 'department'::character varying,
  target_dept_id bigint NULL,
  target_physician_id bigint NULL,
  question_json jsonb NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  anonymity smallint NOT NULL DEFAULT 1,
  status smallint NOT NULL DEFAULT 0,
  response_count integer NOT NULL DEFAULT 0,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  description text NULL,
  PRIMARY KEY (id),
  CONSTRAINT satisfaction_survey_survey_code_key UNIQUE (survey_code)
);
COMMENT ON TABLE "admin"."t_admin_survey" IS '满意度问卷表';

COMMENT ON COLUMN "admin"."t_admin_survey"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_survey"."survey_code" IS 'survey编码';
COMMENT ON COLUMN "admin"."t_admin_survey"."survey_name" IS 'survey名称';
COMMENT ON COLUMN "admin"."t_admin_survey"."survey_type" IS 'survey_type';
COMMENT ON COLUMN "admin"."t_admin_survey"."target_dept_id" IS 'target_deptID';
COMMENT ON COLUMN "admin"."t_admin_survey"."target_physician_id" IS 'target_physicianID';
COMMENT ON COLUMN "admin"."t_admin_survey"."question_json" IS 'question_json';
COMMENT ON COLUMN "admin"."t_admin_survey"."start_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_survey"."end_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_survey"."anonymity" IS 'anonymity';
COMMENT ON COLUMN "admin"."t_admin_survey"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_survey"."response_count" IS 'response数量';
COMMENT ON COLUMN "admin"."t_admin_survey"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_survey"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_survey"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_survey"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_survey"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_survey"."description" IS '描述';

--                                     -- 满意度答卷表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_survey_resp" (
  id bigint NOT NULL DEFAULT nextval('admin.satisfaction_response_id_seq'::regclass),
  survey_id bigint NOT NULL,
  respondent_name character varying(64) NULL,
  respondent_dept_id bigint NULL,
  respondent_physician_id bigint NULL,
  answers jsonb NOT NULL,
  overall_rating smallint NULL,
  comment text NULL,
  submitted_at timestamp with time zone NULL DEFAULT now(),
  created_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_survey_resp" IS '满意度答卷表';

COMMENT ON COLUMN "admin"."t_admin_survey_resp"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."survey_id" IS 'surveyID';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."respondent_name" IS 'respondent名称';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."respondent_dept_id" IS 'respondent_deptID';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."respondent_physician_id" IS 'respondent_physicianID';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."answers" IS 'answers';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."overall_rating" IS 'overall_rating';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."comment" IS 'comment';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."submitted_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 培训课程表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_train_course" (
  id bigint NOT NULL DEFAULT nextval('admin.training_course_id_seq'::regclass),
  course_code character varying(32) NOT NULL,
  course_name character varying(256) NOT NULL,
  course_type character varying(32) NOT NULL DEFAULT '在线'::character varying,
  description text NULL,
  cover_image_url character varying(512) NULL,
  duration_minutes integer NOT NULL DEFAULT 60,
  difficulty_level smallint NOT NULL DEFAULT 1,
  max_enrollment integer NOT NULL DEFAULT 200,
  start_date date NULL,
  end_date date NULL,
  pass_score smallint NOT NULL DEFAULT 60,
  status smallint NOT NULL DEFAULT 0,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT training_course_course_code_key UNIQUE (course_code)
);
COMMENT ON TABLE "admin"."t_admin_train_course" IS '培训课程表';

COMMENT ON COLUMN "admin"."t_admin_train_course"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_train_course"."course_code" IS 'course编码';
COMMENT ON COLUMN "admin"."t_admin_train_course"."course_name" IS 'course名称';
COMMENT ON COLUMN "admin"."t_admin_train_course"."course_type" IS 'course_type';
COMMENT ON COLUMN "admin"."t_admin_train_course"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_train_course"."cover_image_url" IS 'URL地址';
COMMENT ON COLUMN "admin"."t_admin_train_course"."duration_minutes" IS 'duration_minutes';
COMMENT ON COLUMN "admin"."t_admin_train_course"."difficulty_level" IS 'difficulty_level';
COMMENT ON COLUMN "admin"."t_admin_train_course"."max_enrollment" IS 'max_enrollment';
COMMENT ON COLUMN "admin"."t_admin_train_course"."start_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_train_course"."end_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_train_course"."pass_score" IS 'pass_score';
COMMENT ON COLUMN "admin"."t_admin_train_course"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_train_course"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_train_course"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_train_course"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_train_course"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_train_course"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 学员报名/成绩表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_train_enroll" (
  id bigint NOT NULL DEFAULT nextval('admin.training_enrollment_id_seq'::regclass),
  course_id bigint NOT NULL,
  physician_id bigint NOT NULL,
  enrolled_at timestamp with time zone NULL DEFAULT now(),
  learn_progress smallint NOT NULL DEFAULT 0,
  status smallint NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT training_enrollment_course_id_physician_id_key UNIQUE (course_id, physician_id)
);
COMMENT ON TABLE "admin"."t_admin_train_enroll" IS '学员报名/成绩表';

COMMENT ON COLUMN "admin"."t_admin_train_enroll"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."course_id" IS 'courseID';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."enrolled_at" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."learn_progress" IS 'learn_progress';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 考试记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_train_exam" (
  id bigint NOT NULL DEFAULT nextval('admin.training_exam_id_seq'::regclass),
  enrollment_id bigint NOT NULL,
  exam_score smallint NULL,
  passed smallint NULL DEFAULT 0,
  submit_time timestamp with time zone NULL,
  duration_seconds integer NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_train_exam" IS '考试记录表';

COMMENT ON COLUMN "admin"."t_admin_train_exam"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."enrollment_id" IS 'enrollmentID';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."exam_score" IS 'exam_score';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."passed" IS 'passed';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."submit_time" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."duration_seconds" IS 'duration_seconds';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_train_exam"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 题库表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_train_q" (
  id bigint NOT NULL DEFAULT nextval('admin.training_question_id_seq'::regclass),
  course_id bigint NOT NULL,
  question_text text NOT NULL,
  question_type smallint NOT NULL DEFAULT 1,
  option_a character varying(512) NULL,
  option_b character varying(512) NULL,
  option_c character varying(512) NULL,
  option_d character varying(512) NULL,
  correct_answer character varying(256) NOT NULL,
  explanation text NULL,
  difficulty smallint NOT NULL DEFAULT 1,
  sort_order integer NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_train_q" IS '题库表';

COMMENT ON COLUMN "admin"."t_admin_train_q"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_train_q"."course_id" IS 'courseID';
COMMENT ON COLUMN "admin"."t_admin_train_q"."question_text" IS 'question_text';
COMMENT ON COLUMN "admin"."t_admin_train_q"."question_type" IS 'question_type';
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_a" IS 'option_a';
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_b" IS 'option_b';
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_c" IS 'option_c';
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_d" IS 'option_d';
COMMENT ON COLUMN "admin"."t_admin_train_q"."correct_answer" IS 'correct_answer';
COMMENT ON COLUMN "admin"."t_admin_train_q"."explanation" IS 'explanation';
COMMENT ON COLUMN "admin"."t_admin_train_q"."difficulty" IS 'difficulty';
COMMENT ON COLUMN "admin"."t_admin_train_q"."sort_order" IS '排序序号';
COMMENT ON COLUMN "admin"."t_admin_train_q"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_train_q"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_train_q"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医德医风登记表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_virtue" (
  id bigint NOT NULL DEFAULT nextval('admin.virtue_log_id_seq'::regclass),
  physician_id bigint NOT NULL,
  dept_id bigint NULL,
  event_type character varying(32) NOT NULL,
  event_date date NOT NULL,
  description text NULL,
  file_path character varying(128) NULL,
  reported_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_virtue" IS '医德医风登记表';

COMMENT ON COLUMN "admin"."t_admin_virtue"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_virtue"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "admin"."t_admin_virtue"."dept_id" IS 'deptID';
COMMENT ON COLUMN "admin"."t_admin_virtue"."event_type" IS 'event_type';
COMMENT ON COLUMN "admin"."t_admin_virtue"."event_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_virtue"."description" IS '描述';
COMMENT ON COLUMN "admin"."t_admin_virtue"."file_path" IS 'file_path';
COMMENT ON COLUMN "admin"."t_admin_virtue"."reported_by" IS 'reported_by';
COMMENT ON COLUMN "admin"."t_admin_virtue"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_virtue"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_virtue"."org_id" IS '所属机构ID';

--                                     -- 三级查房记录表
CREATE TABLE IF NOT EXISTS "admin"."t_admin_ward_round" (
  id bigint NOT NULL DEFAULT nextval('admin.ward_rounds_id_seq'::regclass),
  department_id bigint NOT NULL,
  round_level character varying(32) NOT NULL,
  doctor_name character varying(64) NOT NULL,
  patient_count integer NULL DEFAULT 0,
  round_date date NOT NULL,
  record_quality real NULL DEFAULT 100,
  issues text NULL,
  status character varying(16) NOT NULL DEFAULT '已完成'::character varying,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "admin"."t_admin_ward_round" IS '三级查房记录表';

COMMENT ON COLUMN "admin"."t_admin_ward_round"."id" IS '主键ID';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."department_id" IS 'departmentID';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."round_level" IS 'round_level';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."doctor_name" IS 'doctor名称';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."patient_count" IS 'patient数量';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."round_date" IS '时间';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."record_quality" IS 'record_quality';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."issues" IS 'issues';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."status" IS '状态';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."created_at" IS '创建时间';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."updated_at" IS '更新时间';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."created_by" IS '创建人ID';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "admin"."t_admin_ward_round"."org_id" IS '所属机构ID';

--                                     -- DRG入组异常记录表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_anomaly" (
  id bigint NOT NULL DEFAULT nextval('drg.drg_anomaly_record_id_seq'::regclass),
  record_id bigint NOT NULL,
  drg_code character varying(16) NOT NULL,
  drg_name character varying(256) NULL,
  anomaly_type character varying(32) NOT NULL,
  anomaly_detail text NULL,
  severity smallint NOT NULL DEFAULT 1,
  status smallint NOT NULL DEFAULT 0,
  reviewer_id bigint NULL,
  reviewed_at timestamp with time zone NULL,
  review_comment text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "drg"."t_drg_anomaly" IS 'DRG入组异常记录表';

COMMENT ON COLUMN "drg"."t_drg_anomaly"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."record_id" IS 'recordID';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."drg_code" IS 'drg编码';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."drg_name" IS 'drg名称';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."anomaly_type" IS 'anomaly_type';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."anomaly_detail" IS 'anomaly_detail';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."severity" IS 'severity';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."status" IS '状态';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."reviewer_id" IS 'reviewerID';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."reviewed_at" IS '时间';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."review_comment" IS 'review_comment';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_anomaly"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- CN-DRG分组目录表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_cn_catalog" (
  id bigint NOT NULL DEFAULT nextval('drg.cn_drg_catalog_id_seq'::regclass),
  mdc_code character varying(8) NOT NULL,
  mdc_name character varying(128) NOT NULL,
  adrg_code character varying(8) NOT NULL,
  adrg_name character varying(256) NULL,
  drg_code character varying(8) NOT NULL,
  drg_name character varying(512) NOT NULL,
  specialty character varying(256) NULL,
  manual_version character varying(16) NOT NULL DEFAULT '2025'::character varying,
  is_active smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT cn_drg_catalog_mdc_code_adrg_code_drg_code_manual_version_key UNIQUE (mdc_code, adrg_code, drg_code, manual_version)
);
COMMENT ON TABLE "drg"."t_drg_cn_catalog" IS 'CN-DRG分组目录表';

COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."mdc_code" IS 'mdc编码';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."mdc_name" IS 'mdc名称';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."adrg_code" IS 'adrg编码';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."adrg_name" IS 'adrg名称';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."drg_code" IS 'drg编码';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."drg_name" IS 'drg名称';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."specialty" IS 'specialty';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."manual_version" IS 'manual_version';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."is_active" IS '是否启用';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医疗科室标准字典表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_dept_dict" (
  id bigint NOT NULL DEFAULT nextval('drg.medical_dept_dict_id_seq'::regclass),
  dept_code character varying(16) NOT NULL,
  dept_name character varying(64) NOT NULL,
  dept_category character varying(32) NULL DEFAULT '临床'::character varying,
  source_note text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT medical_dept_dict_dept_code_key UNIQUE (dept_code)
);
COMMENT ON TABLE "drg"."t_drg_dept_dict" IS '医疗科室标准字典表';

COMMENT ON COLUMN "drg"."t_drg_dept_dict"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."dept_code" IS 'dept编码';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."dept_name" IS 'dept名称';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."dept_category" IS 'dept_category';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."source_note" IS 'source_note';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 病组深度分析表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_group" (
  id bigint NOT NULL DEFAULT nextval('drg.drg_group_analysis_id_seq'::regclass),
  drg_code character varying(16) NOT NULL,
  drg_name character varying(256) NULL,
  mdc_code character varying(8) NULL,
  analysis_period character varying(8) NOT NULL,
  case_count integer NOT NULL DEFAULT 0,
  avg_length_of_stay numeric NULL,
  avg_cost numeric NULL,
  cost_range_low numeric NULL,
  cost_range_high numeric NULL,
  mortality_count integer NOT NULL DEFAULT 0,
  readmission_count integer NOT NULL DEFAULT 0,
  complication_count integer NOT NULL DEFAULT 0,
  weight_total numeric NULL,
  points_total numeric NULL,
  risk_level smallint NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "drg"."t_drg_group" IS '病组深度分析表';

COMMENT ON COLUMN "drg"."t_drg_group"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_group"."drg_code" IS 'drg编码';
COMMENT ON COLUMN "drg"."t_drg_group"."drg_name" IS 'drg名称';
COMMENT ON COLUMN "drg"."t_drg_group"."mdc_code" IS 'mdc编码';
COMMENT ON COLUMN "drg"."t_drg_group"."analysis_period" IS 'analysis_period';
COMMENT ON COLUMN "drg"."t_drg_group"."case_count" IS 'case数量';
COMMENT ON COLUMN "drg"."t_drg_group"."avg_length_of_stay" IS 'avg_length_of_stay';
COMMENT ON COLUMN "drg"."t_drg_group"."avg_cost" IS 'avg_cost';
COMMENT ON COLUMN "drg"."t_drg_group"."cost_range_low" IS 'cost_range_low';
COMMENT ON COLUMN "drg"."t_drg_group"."cost_range_high" IS 'cost_range_high';
COMMENT ON COLUMN "drg"."t_drg_group"."mortality_count" IS 'mortality数量';
COMMENT ON COLUMN "drg"."t_drg_group"."readmission_count" IS 'readmission数量';
COMMENT ON COLUMN "drg"."t_drg_group"."complication_count" IS 'complication数量';
COMMENT ON COLUMN "drg"."t_drg_group"."weight_total" IS 'weight_total';
COMMENT ON COLUMN "drg"."t_drg_group"."points_total" IS 'points_total';
COMMENT ON COLUMN "drg"."t_drg_group"."risk_level" IS 'risk_level';
COMMENT ON COLUMN "drg"."t_drg_group"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_group"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_group"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 病案首页字段映射表（HQMS=西医卫通=中医卫通）
CREATE TABLE IF NOT EXISTS "drg"."t_drg_hqms_map" (
  id bigint NOT NULL DEFAULT nextval('drg.hqms_field_mapping_id_seq'::regclass),
  field_name character varying(128) NOT NULL,
  hqms_code character varying(32) NOT NULL,
  xiyi_wt_code character varying(64) NULL,
  zhongyi_wt_code character varying(64) NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT hqms_field_mapping_hqms_code_key UNIQUE (hqms_code)
);
COMMENT ON TABLE "drg"."t_drg_hqms_map" IS '病案首页字段映射表（HQMS=西医卫通=中医卫通）';

COMMENT ON COLUMN "drg"."t_drg_hqms_map"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."field_name" IS 'field名称';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."hqms_code" IS 'hqms编码';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."xiyi_wt_code" IS 'xiyi_wt编码';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."zhongyi_wt_code" IS 'zhongyi_wt编码';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- DRG分组主表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_main" (
  id bigint NOT NULL DEFAULT nextval('drg.t_drg_main_id_seq'::regclass),
  record_id bigint NOT NULL,
  drg_code character varying(16) NOT NULL,
  drg_name character varying(256) NULL,
  mdc_code character varying(8) NULL,
  mdc_name character varying(128) NULL,
  weight numeric(6,4) NULL,
  cmi numeric(6,4) NULL,
  avg_cost numeric(12,2) NULL,
  length_of_stay numeric(6,2) NULL,
  status smallint NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  PRIMARY KEY (id)
);
COMMENT ON TABLE "drg"."t_drg_main" IS 'DRG分组主表';


--                                     -- 病案首页原始数据宽表（外部ETL导入，只读）
CREATE TABLE IF NOT EXISTS "drg"."t_drg_mr" (
  id bigint NOT NULL DEFAULT nextval('drg.medical_record_id_seq'::regclass),
  "组织机构代码" text NULL,
  "医疗机构名称" text NULL,
  "病案号" text NULL,
  "住院次数" text NULL,
  "入院时间" text NULL,
  "出院时间" text NULL,
  "健康卡号" text NULL,
  "医疗付费方式" text NULL,
  "姓名" text NULL,
  "性别" text NULL,
  "出生日期" text NULL,
  "年龄（岁）" text NULL,
  "国籍" text NULL,
  "婚姻" text NULL,
  "职业" text NULL,
  "民族" text NULL,
  "证件类别" text NULL,
  "籍贯省（自治区、直辖市）" text NULL,
  "户口地址" text NULL,
  "户口地址邮政编码" text NULL,
  "现住址" text NULL,
  "现住址电话" text NULL,
  "现住址邮政编码" text NULL,
  "工作单位及地址" text NULL,
  "工作单位电话" text NULL,
  "工作单位邮政编码" text NULL,
  "联系人姓名" text NULL,
  "联系人关系" text NULL,
  "联系人地址" text NULL,
  "联系人电话" text NULL,
  "是否为日间手术" text NULL,
  "入院途径" text NULL,
  "入院科别" text NULL,
  "入院病房" text NULL,
  "转科科别" text NULL,
  "出院科别" text NULL,
  "出院病房" text NULL,
  "实际住院（天）" text NULL,
  "门（急）诊诊断编码" text NULL,
  "门（急）诊诊断名称" text NULL,
  "入院时情况" text NULL,
  "入院诊断编码" text NULL,
  "入院诊断名称" text NULL,
  "入院后确诊日期" text NULL,
  "出院主要诊断编码" text NULL,
  "出院主要诊断名称" text NULL,
  "出院主要诊断入院病情" text NULL,
  "主要诊断出院情况" text NULL,
  "出院其他诊断编码1" text NULL,
  "出院其他诊断名称1" text NULL,
  "出院其他诊断入院病情1" text NULL,
  "其他诊断出院情况1" text NULL,
  "出院其他诊断编码2" text NULL,
  "出院其他诊断名称2" text NULL,
  "出院其他诊断入院病情2" text NULL,
  "其他诊断出院情况2" text NULL,
  "出院其他诊断编码3" text NULL,
  "出院其他诊断名称3" text NULL,
  "出院其他诊断入院病情3" text NULL,
  "其他诊断出院情况3" text NULL,
  "出院其他诊断编码4" text NULL,
  "出院其他诊断名称4" text NULL,
  "出院其他诊断入院病情4" text NULL,
  "其他诊断出院情况4" text NULL,
  "出院其他诊断编码5" text NULL,
  "出院其他诊断名称5" text NULL,
  "出院其他诊断入院病情5" text NULL,
  "其他诊断出院情况5" text NULL,
  "出院其他诊断编码6" text NULL,
  "出院其他诊断名称6" text NULL,
  "出院其他诊断入院病情6" text NULL,
  "其他诊断出院情况6" text NULL,
  "出院其他诊断编码7" text NULL,
  "出院其他诊断名称7" text NULL,
  "出院其他诊断入院病情7" text NULL,
  "其他诊断出院情况7" text NULL,
  "出院其他诊断编码8" text NULL,
  "出院其他诊断名称8" text NULL,
  "出院其他诊断入院病情8" text NULL,
  "其他诊断出院情况8" text NULL,
  "出院其他诊断编码9" text NULL,
  "出院其他诊断名称9" text NULL,
  "出院其他诊断入院病情9" text NULL,
  "其他诊断出院情况9" text NULL,
  "出院其他诊断编码10" text NULL,
  "出院其他诊断名称10" text NULL,
  "出院其他诊断入院病情10" text NULL,
  "其他诊断出院情况10" text NULL,
  "出院其他诊断编码11" text NULL,
  "出院其他诊断名称11" text NULL,
  "出院其他诊断入院病情11" text NULL,
  "其他诊断出院情况11" text NULL,
  "出院其他诊断编码12" text NULL,
  "出院其他诊断名称12" text NULL,
  "出院其他诊断入院病情12" text NULL,
  "其他诊断出院情况12" text NULL,
  "出院其他诊断编码13" text NULL,
  "出院其他诊断名称13" text NULL,
  "出院其他诊断入院病情13" text NULL,
  "其他诊断出院情况13" text NULL,
  "出院其他诊断编码14" text NULL,
  "出院其他诊断名称14" text NULL,
  "出院其他诊断入院病情14" text NULL,
  "其他诊断出院情况14" text NULL,
  "出院其他诊断编码15" text NULL,
  "出院其他诊断名称15" text NULL,
  "出院其他诊断入院病情15" text NULL,
  "其他诊断出院情况15" text NULL,
  "出院其他诊断编码16" text NULL,
  "出院其他诊断名称16" text NULL,
  "出院其他诊断入院病情16" text NULL,
  "其他诊断出院情况16" text NULL,
  "出院其他诊断编码17" text NULL,
  "出院其他诊断名称17" text NULL,
  "出院其他诊断入院病情17" text NULL,
  "其他诊断出院情况17" text NULL,
  "出院其他诊断编码18" text NULL,
  "出院其他诊断名称18" text NULL,
  "出院其他诊断入院病情18" text NULL,
  "其他诊断出院情况18" text NULL,
  "出院其他诊断编码19" text NULL,
  "出院其他诊断名称19" text NULL,
  "出院其他诊断入院病情19" text NULL,
  "其他诊断出院情况19" text NULL,
  "出院其他诊断编码20" text NULL,
  "出院其他诊断名称20" text NULL,
  "出院其他诊断入院病情20" text NULL,
  "其他诊断出院情况20" text NULL,
  "出院其他诊断编码21" text NULL,
  "出院其他诊断名称21" text NULL,
  "出院其他诊断入院病情21" text NULL,
  "其他诊断出院情况21" text NULL,
  "出院其他诊断编码22" text NULL,
  "出院其他诊断名称22" text NULL,
  "出院其他诊断入院病情22" text NULL,
  "其他诊断出院情况22" text NULL,
  "出院其他诊断编码23" text NULL,
  "出院其他诊断名称23" text NULL,
  "出院其他诊断入院病情23" text NULL,
  "其他诊断出院情况23" text NULL,
  "出院其他诊断编码24" text NULL,
  "出院其他诊断名称24" text NULL,
  "出院其他诊断入院病情24" text NULL,
  "其他诊断出院情况24" text NULL,
  "出院其他诊断编码25" text NULL,
  "出院其他诊断名称25" text NULL,
  "出院其他诊断入院病情25" text NULL,
  "其他诊断出院情况25" text NULL,
  "出院其他诊断编码26" text NULL,
  "出院其他诊断名称26" text NULL,
  "出院其他诊断入院病情26" text NULL,
  "其他诊断出院情况26" text NULL,
  "出院其他诊断编码27" text NULL,
  "出院其他诊断名称27" text NULL,
  "出院其他诊断入院病情27" text NULL,
  "其他诊断出院情况27" text NULL,
  "出院其他诊断编码28" text NULL,
  "出院其他诊断名称28" text NULL,
  "出院其他诊断入院病情28" text NULL,
  "其他诊断出院情况28" text NULL,
  "出院其他诊断编码29" text NULL,
  "出院其他诊断名称29" text NULL,
  "出院其他诊断入院病情29" text NULL,
  "其他诊断出院情况29" text NULL,
  "出院其他诊断编码30" text NULL,
  "出院其他诊断名称30" text NULL,
  "出院其他诊断入院病情30" text NULL,
  "其他诊断出院情况30" text NULL,
  "出院其他诊断编码31" text NULL,
  "出院其他诊断名称31" text NULL,
  "出院其他诊断入院病情31" text NULL,
  "其他诊断出院情况31" text NULL,
  "出院其他诊断编码32" text NULL,
  "出院其他诊断名称32" text NULL,
  "出院其他诊断入院病情32" text NULL,
  "其他诊断出院情况32" text NULL,
  "出院其他诊断编码33" text NULL,
  "出院其他诊断名称33" text NULL,
  "出院其他诊断入院病情33" text NULL,
  "其他诊断出院情况33" text NULL,
  "出院其他诊断编码34" text NULL,
  "出院其他诊断名称34" text NULL,
  "出院其他诊断入院病情34" text NULL,
  "其他诊断出院情况34" text NULL,
  "出院其他诊断编码35" text NULL,
  "出院其他诊断名称35" text NULL,
  "出院其他诊断入院病情35" text NULL,
  "其他诊断出院情况35" text NULL,
  "出院其他诊断编码36" text NULL,
  "出院其他诊断名称36" text NULL,
  "出院其他诊断入院病情36" text NULL,
  "其他诊断出院情况36" text NULL,
  "出院其他诊断编码37" text NULL,
  "出院其他诊断名称37" text NULL,
  "出院其他诊断入院病情37" text NULL,
  "其他诊断出院情况37" text NULL,
  "出院其他诊断编码38" text NULL,
  "出院其他诊断名称38" text NULL,
  "出院其他诊断入院病情38" text NULL,
  "其他诊断出院情况38" text NULL,
  "出院其他诊断编码39" text NULL,
  "出院其他诊断名称39" text NULL,
  "出院其他诊断入院病情39" text NULL,
  "其他诊断出院情况39" text NULL,
  "出院其他诊断编码40" text NULL,
  "出院其他诊断名称40" text NULL,
  "出院其他诊断入院病情40" text NULL,
  "其他诊断出院情况40" text NULL,
  "病理诊断编码" text NULL,
  "病理诊断名称" text NULL,
  "病理号" text NULL,
  "病理诊断编码1" text NULL,
  "病理诊断名称1" text NULL,
  "病理号1" text NULL,
  "病理诊断编码2" text NULL,
  "病理诊断名称2" text NULL,
  "病理号2" text NULL,
  "损伤、中毒外部原因编码" text NULL,
  "损伤、中毒外部原因名称" text NULL,
  "有无药物过敏" text NULL,
  "过敏药物名称" text NULL,
  "HBsAg" text NULL,
  "HCV-Ab" text NULL,
  "HIV-Ab" text NULL,
  "科主任编码" text NULL,
  "科主任" text NULL,
  "主（副主）任医师编码" text NULL,
  "主（副主）任医师" text NULL,
  "主治医师编码" text NULL,
  "主治医师" text NULL,
  "住院医师编码" text NULL,
  "住院医师" text NULL,
  "责任护士编码" text NULL,
  "责任护士" text NULL,
  "进修医师" text NULL,
  "实习医师" text NULL,
  "编码员" text NULL,
  "病案质量" text NULL,
  "质控医师" text NULL,
  "质控护师" text NULL,
  "质控日期" text NULL,
  "死亡患者尸检" text NULL,
  "ABO血型" text NULL,
  "Rh血型" text NULL,
  "主要手术操作编码" text NULL,
  "主要手术操作名称" text NULL,
  "主要手术操作日期" text NULL,
  "主要手术操作级别" text NULL,
  "主要手术持续时间" text NULL,
  "主要手术操作术者" text NULL,
  "主要手术操作Ⅰ助" text NULL,
  "主要手术操作Ⅱ助" text NULL,
  "主要手术操作切口愈合等级" text NULL,
  "主要手术操作麻醉方式" text NULL,
  "主要手术麻醉分级" text NULL,
  "主要手术操作麻醉医师" text NULL,
  "其他手术操作编码1" text NULL,
  "其他手术操作名称1" text NULL,
  "其他手术操作日期1" text NULL,
  "其他手术操作级别1" text NULL,
  "其他手术持续时间1" text NULL,
  "其他手术操作术者1" text NULL,
  "其他手术操作Ⅰ助1" text NULL,
  "其他手术操作Ⅱ助1" text NULL,
  "其他手术操作切口愈合等级1" text NULL,
  "其他手术操作麻醉方式1" text NULL,
  "其他手术麻醉分级1" text NULL,
  "其他手术操作麻醉医师1" text NULL,
  "其他手术操作编码2" text NULL,
  "其他手术操作名称2" text NULL,
  "其他手术操作日期2" text NULL,
  "其他手术操作级别2" text NULL,
  "其他手术持续时间2" text NULL,
  "其他手术操作术者2" text NULL,
  "其他手术操作Ⅰ助2" text NULL,
  "其他手术操作Ⅱ助2" text NULL,
  "其他手术操作切口愈合等级2" text NULL,
  "其他手术操作麻醉方式2" text NULL,
  "其他手术麻醉分级2" text NULL,
  "其他手术操作麻醉医师2" text NULL,
  "其他手术操作编码3" text NULL,
  "其他手术操作名称3" text NULL,
  "其他手术操作日期3" text NULL,
  "其他手术操作级别3" text NULL,
  "其他手术持续时间3" text NULL,
  "其他手术操作术者3" text NULL,
  "其他手术操作Ⅰ助3" text NULL,
  "其他手术操作Ⅱ助3" text NULL,
  "其他手术操作切口愈合等级3" text NULL,
  "其他手术操作麻醉方式3" text NULL,
  "其他手术麻醉分级3" text NULL,
  "其他手术操作麻醉医师3" text NULL,
  "其他手术操作编码4" text NULL,
  "其他手术操作名称4" text NULL,
  "其他手术操作日期4" text NULL,
  "其他手术操作级别4" text NULL,
  "其他手术持续时间4" text NULL,
  "其他手术操作术者4" text NULL,
  "其他手术操作Ⅰ助4" text NULL,
  "其他手术操作Ⅱ助4" text NULL,
  "其他手术操作切口愈合等级4" text NULL,
  "其他手术操作麻醉方式4" text NULL,
  "其他手术麻醉分级4" text NULL,
  "其他手术操作麻醉医师4" text NULL,
  "其他手术操作编码5" text NULL,
  "其他手术操作名称5" text NULL,
  "其他手术操作日期5" text NULL,
  "其他手术操作级别5" text NULL,
  "其他手术持续时间5" text NULL,
  "其他手术操作术者5" text NULL,
  "其他手术操作Ⅰ助5" text NULL,
  "其他手术操作Ⅱ助5" text NULL,
  "其他手术操作切口愈合等级5" text NULL,
  "其他手术操作麻醉方式5" text NULL,
  "其他手术麻醉分级5" text NULL,
  "其他手术操作麻醉医师5" text NULL,
  "其他手术操作编码6" text NULL,
  "其他手术操作名称6" text NULL,
  "其他手术操作日期6" text NULL,
  "其他手术操作级别6" text NULL,
  "其他手术持续时间6" text NULL,
  "其他手术操作术者6" text NULL,
  "其他手术操作Ⅰ助6" text NULL,
  "其他手术操作Ⅱ助6" text NULL,
  "其他手术操作切口愈合等级6" text NULL,
  "其他手术操作麻醉方式6" text NULL,
  "其他手术麻醉分级6" text NULL,
  "其他手术操作麻醉医师6" text NULL,
  "其他手术操作编码7" text NULL,
  "其他手术操作名称7" text NULL,
  "其他手术操作日期7" text NULL,
  "其他手术操作级别7" text NULL,
  "其他手术持续时间7" text NULL,
  "其他手术操作术者7" text NULL,
  "其他手术操作Ⅰ助7" text NULL,
  "其他手术操作Ⅱ助7" text NULL,
  "其他手术操作切口愈合等级7" text NULL,
  "其他手术操作麻醉方式7" text NULL,
  "其他手术麻醉分级7" text NULL,
  "其他手术操作麻醉医师7" text NULL,
  "其他手术操作编码8" text NULL,
  "其他手术操作名称8" text NULL,
  "其他手术操作日期8" text NULL,
  "其他手术操作级别8" text NULL,
  "其他手术持续时间8" text NULL,
  "其他手术操作术者8" text NULL,
  "其他手术操作Ⅰ助8" text NULL,
  "其他手术操作Ⅱ助8" text NULL,
  "其他手术操作切口愈合等级8" text NULL,
  "其他手术操作麻醉方式8" text NULL,
  "其他手术麻醉分级8" text NULL,
  "其他手术操作麻醉医师8" text NULL,
  "其他手术操作编码9" text NULL,
  "其他手术操作名称9" text NULL,
  "其他手术操作日期9" text NULL,
  "其他手术操作级别9" text NULL,
  "其他手术持续时间9" text NULL,
  "其他手术操作术者9" text NULL,
  "其他手术操作Ⅰ助9" text NULL,
  "其他手术操作Ⅱ助9" text NULL,
  "其他手术操作切口愈合等级9" text NULL,
  "其他手术操作麻醉方式9" text NULL,
  "其他手术麻醉分级9" text NULL,
  "其他手术操作麻醉医师9" text NULL,
  "其他手术操作编码10" text NULL,
  "其他手术操作名称10" text NULL,
  "其他手术操作日期10" text NULL,
  "其他手术操作级别10" text NULL,
  "其他手术持续时间10" text NULL,
  "其他手术操作术者10" text NULL,
  "其他手术操作Ⅰ助10" text NULL,
  "其他手术操作Ⅱ助10" text NULL,
  "其他手术操作切口愈合等级10" text NULL,
  "其他手术操作麻醉方式10" text NULL,
  "其他手术麻醉分级10" text NULL,
  "其他手术操作麻醉医师10" text NULL,
  "其他手术操作编码11" text NULL,
  "其他手术操作名称11" text NULL,
  "其他手术操作日期11" text NULL,
  "其他手术操作级别11" text NULL,
  "其他手术持续时间11" text NULL,
  "其他手术操作术者11" text NULL,
  "其他手术操作Ⅰ助11" text NULL,
  "其他手术操作Ⅱ助11" text NULL,
  "其他手术操作切口愈合等级11" text NULL,
  "其他手术操作麻醉方式11" text NULL,
  "其他手术麻醉分级11" text NULL,
  "其他手术操作麻醉医师11" text NULL,
  "其他手术操作编码12" text NULL,
  "其他手术操作名称12" text NULL,
  "其他手术操作日期12" text NULL,
  "其他手术操作级别12" text NULL,
  "其他手术持续时间12" text NULL,
  "其他手术操作术者12" text NULL,
  "其他手术操作Ⅰ助12" text NULL,
  "其他手术操作Ⅱ助12" text NULL,
  "其他手术操作切口愈合等级12" text NULL,
  "其他手术操作麻醉方式12" text NULL,
  "其他手术麻醉分级12" text NULL,
  "其他手术操作麻醉医师12" text NULL,
  "其他手术操作编码13" text NULL,
  "其他手术操作名称13" text NULL,
  "其他手术操作日期13" text NULL,
  "其他手术操作级别13" text NULL,
  "其他手术持续时间13" text NULL,
  "其他手术操作术者13" text NULL,
  "其他手术操作Ⅰ助13" text NULL,
  "其他手术操作Ⅱ助13" text NULL,
  "其他手术操作切口愈合等级13" text NULL,
  "其他手术操作麻醉方式13" text NULL,
  "其他手术麻醉分级13" text NULL,
  "其他手术操作麻醉医师13" text NULL,
  "其他手术操作编码14" text NULL,
  "其他手术操作名称14" text NULL,
  "其他手术操作日期14" text NULL,
  "其他手术操作级别14" text NULL,
  "其他手术持续时间14" text NULL,
  "其他手术操作术者14" text NULL,
  "其他手术操作Ⅰ助14" text NULL,
  "其他手术操作Ⅱ助14" text NULL,
  "其他手术操作切口愈合等级14" text NULL,
  "其他手术操作麻醉方式14" text NULL,
  "其他手术麻醉分级14" text NULL,
  "其他手术操作麻醉医师14" text NULL,
  "其他手术操作编码15" text NULL,
  "其他手术操作名称15" text NULL,
  "其他手术操作日期15" text NULL,
  "其他手术操作级别15" text NULL,
  "其他手术持续时间15" text NULL,
  "其他手术操作术者15" text NULL,
  "其他手术操作Ⅰ助15" text NULL,
  "其他手术操作Ⅱ助15" text NULL,
  "其他手术操作切口愈合等级15" text NULL,
  "其他手术操作麻醉方式15" text NULL,
  "其他手术麻醉分级15" text NULL,
  "其他手术操作麻醉医师15" text NULL,
  "其他手术操作编码16" text NULL,
  "其他手术操作名称16" text NULL,
  "其他手术操作日期16" text NULL,
  "其他手术操作级别16" text NULL,
  "其他手术持续时间16" text NULL,
  "其他手术操作术者16" text NULL,
  "其他手术操作Ⅰ助16" text NULL,
  "其他手术操作Ⅱ助16" text NULL,
  "其他手术操作切口愈合等级16" text NULL,
  "其他手术操作麻醉方式16" text NULL,
  "其他手术麻醉分级16" text NULL,
  "其他手术操作麻醉医师16" text NULL,
  "其他手术操作编码17" text NULL,
  "其他手术操作名称17" text NULL,
  "其他手术操作日期17" text NULL,
  "其他手术操作级别17" text NULL,
  "其他手术持续时间17" text NULL,
  "其他手术操作术者17" text NULL,
  "其他手术操作Ⅰ助17" text NULL,
  "其他手术操作Ⅱ助17" text NULL,
  "其他手术操作切口愈合等级17" text NULL,
  "其他手术操作麻醉方式17" text NULL,
  "其他手术麻醉分级17" text NULL,
  "其他手术操作麻醉医师17" text NULL,
  "其他手术操作编码18" text NULL,
  "其他手术操作名称18" text NULL,
  "其他手术操作日期18" text NULL,
  "其他手术操作级别18" text NULL,
  "其他手术持续时间18" text NULL,
  "其他手术操作术者18" text NULL,
  "其他手术操作Ⅰ助18" text NULL,
  "其他手术操作Ⅱ助18" text NULL,
  "其他手术操作切口愈合等级18" text NULL,
  "其他手术操作麻醉方式18" text NULL,
  "其他手术麻醉分级18" text NULL,
  "其他手术操作麻醉医师18" text NULL,
  "其他手术操作编码19" text NULL,
  "其他手术操作名称19" text NULL,
  "其他手术操作日期19" text NULL,
  "其他手术操作级别19" text NULL,
  "其他手术持续时间19" text NULL,
  "其他手术操作术者19" text NULL,
  "其他手术操作Ⅰ助19" text NULL,
  "其他手术操作Ⅱ助19" text NULL,
  "其他手术操作切口愈合等级19" text NULL,
  "其他手术操作麻醉方式19" text NULL,
  "其他手术麻醉分级19" text NULL,
  "其他手术操作麻醉医师19" text NULL,
  "其他手术操作编码20" text NULL,
  "其他手术操作名称20" text NULL,
  "其他手术操作日期20" text NULL,
  "其他手术操作级别20" text NULL,
  "其他手术持续时间20" text NULL,
  "其他手术操作术者20" text NULL,
  "其他手术操作Ⅰ助20" text NULL,
  "其他手术操作Ⅱ助20" text NULL,
  "其他手术操作切口愈合等级20" text NULL,
  "其他手术操作麻醉方式20" text NULL,
  "其他手术麻醉分级20" text NULL,
  "其他手术操作麻醉医师20" text NULL,
  "其他手术操作编码21" text NULL,
  "其他手术操作名称21" text NULL,
  "其他手术操作日期21" text NULL,
  "其他手术操作级别21" text NULL,
  "其他手术持续时间21" text NULL,
  "其他手术操作术者21" text NULL,
  "其他手术操作Ⅰ助21" text NULL,
  "其他手术操作Ⅱ助21" text NULL,
  "其他手术操作切口愈合等级21" text NULL,
  "其他手术操作麻醉方式21" text NULL,
  "其他手术麻醉分级21" text NULL,
  "其他手术操作麻醉医师21" text NULL,
  "其他手术操作编码22" text NULL,
  "其他手术操作名称22" text NULL,
  "其他手术操作日期22" text NULL,
  "其他手术操作级别22" text NULL,
  "其他手术持续时间22" text NULL,
  "其他手术操作术者22" text NULL,
  "其他手术操作Ⅰ助22" text NULL,
  "其他手术操作Ⅱ助22" text NULL,
  "其他手术操作切口愈合等级22" text NULL,
  "其他手术操作麻醉方式22" text NULL,
  "其他手术麻醉分级22" text NULL,
  "其他手术操作麻醉医师22" text NULL,
  "其他手术操作编码23" text NULL,
  "其他手术操作名称23" text NULL,
  "其他手术操作日期23" text NULL,
  "其他手术操作级别23" text NULL,
  "其他手术持续时间23" text NULL,
  "其他手术操作术者23" text NULL,
  "其他手术操作Ⅰ助23" text NULL,
  "其他手术操作Ⅱ助23" text NULL,
  "其他手术操作切口愈合等级23" text NULL,
  "其他手术操作麻醉方式23" text NULL,
  "其他手术麻醉分级23" text NULL,
  "其他手术操作麻醉医师23" text NULL,
  "其他手术操作编码24" text NULL,
  "其他手术操作名称24" text NULL,
  "其他手术操作日期24" text NULL,
  "其他手术操作级别24" text NULL,
  "其他手术持续时间24" text NULL,
  "其他手术操作术者24" text NULL,
  "其他手术操作Ⅰ助24" text NULL,
  "其他手术操作Ⅱ助24" text NULL,
  "其他手术操作切口愈合等级24" text NULL,
  "其他手术操作麻醉方式24" text NULL,
  "其他手术麻醉分级24" text NULL,
  "其他手术操作麻醉医师24" text NULL,
  "其他手术操作编码25" text NULL,
  "其他手术操作名称25" text NULL,
  "其他手术操作日期25" text NULL,
  "其他手术操作级别25" text NULL,
  "其他手术持续时间25" text NULL,
  "其他手术操作术者25" text NULL,
  "其他手术操作Ⅰ助25" text NULL,
  "其他手术操作Ⅱ助25" text NULL,
  "其他手术操作切口愈合等级25" text NULL,
  "其他手术操作麻醉方式25" text NULL,
  "其他手术麻醉分级25" text NULL,
  "其他手术操作麻醉医师25" text NULL,
  "其他手术操作编码26" text NULL,
  "其他手术操作名称26" text NULL,
  "其他手术操作日期26" text NULL,
  "其他手术操作级别26" text NULL,
  "其他手术持续时间26" text NULL,
  "其他手术操作术者26" text NULL,
  "其他手术操作Ⅰ助26" text NULL,
  "其他手术操作Ⅱ助26" text NULL,
  "其他手术操作切口愈合等级26" text NULL,
  "其他手术操作麻醉方式26" text NULL,
  "其他手术麻醉分级26" text NULL,
  "其他手术操作麻醉医师26" text NULL,
  "其他手术操作编码27" text NULL,
  "其他手术操作名称27" text NULL,
  "其他手术操作日期27" text NULL,
  "其他手术操作级别27" text NULL,
  "其他手术持续时间27" text NULL,
  "其他手术操作术者27" text NULL,
  "其他手术操作Ⅰ助27" text NULL,
  "其他手术操作Ⅱ助27" text NULL,
  "其他手术操作切口愈合等级27" text NULL,
  "其他手术操作麻醉方式27" text NULL,
  "其他手术麻醉分级27" text NULL,
  "其他手术操作麻醉医师27" text NULL,
  "其他手术操作编码28" text NULL,
  "其他手术操作名称28" text NULL,
  "其他手术操作日期28" text NULL,
  "其他手术操作级别28" text NULL,
  "其他手术持续时间28" text NULL,
  "其他手术操作术者28" text NULL,
  "其他手术操作Ⅰ助28" text NULL,
  "其他手术操作Ⅱ助28" text NULL,
  "其他手术操作切口愈合等级28" text NULL,
  "其他手术操作麻醉方式28" text NULL,
  "其他手术麻醉分级28" text NULL,
  "其他手术操作麻醉医师28" text NULL,
  "其他手术操作编码29" text NULL,
  "其他手术操作名称29" text NULL,
  "其他手术操作日期29" text NULL,
  "其他手术操作级别29" text NULL,
  "其他手术持续时间29" text NULL,
  "其他手术操作术者29" text NULL,
  "其他手术操作Ⅰ助29" text NULL,
  "其他手术操作Ⅱ助29" text NULL,
  "其他手术操作切口愈合等级29" text NULL,
  "其他手术操作麻醉方式29" text NULL,
  "其他手术麻醉分级29" text NULL,
  "其他手术操作麻醉医师29" text NULL,
  "其他手术操作编码30" text NULL,
  "其他手术操作名称30" text NULL,
  "其他手术操作日期30" text NULL,
  "其他手术操作级别30" text NULL,
  "其他手术持续时间30" text NULL,
  "其他手术操作术者30" text NULL,
  "其他手术操作Ⅰ助30" text NULL,
  "其他手术操作Ⅱ助30" text NULL,
  "其他手术操作切口愈合等级30" text NULL,
  "其他手术操作麻醉方式30" text NULL,
  "其他手术麻醉分级30" text NULL,
  "其他手术操作麻醉医师30" text NULL,
  "其他手术操作编码31" text NULL,
  "其他手术操作名称31" text NULL,
  "其他手术操作日期31" text NULL,
  "其他手术操作级别31" text NULL,
  "其他手术持续时间31" text NULL,
  "其他手术操作术者31" text NULL,
  "其他手术操作Ⅰ助31" text NULL,
  "其他手术操作Ⅱ助31" text NULL,
  "其他手术操作切口愈合等级31" text NULL,
  "其他手术操作麻醉方式31" text NULL,
  "其他手术麻醉分级31" text NULL,
  "其他手术操作麻醉医师31" text NULL,
  "其他手术操作编码32" text NULL,
  "其他手术操作名称32" text NULL,
  "其他手术操作日期32" text NULL,
  "其他手术操作级别32" text NULL,
  "其他手术持续时间32" text NULL,
  "其他手术操作术者32" text NULL,
  "其他手术操作Ⅰ助32" text NULL,
  "其他手术操作Ⅱ助32" text NULL,
  "其他手术操作切口愈合等级32" text NULL,
  "其他手术操作麻醉方式32" text NULL,
  "其他手术麻醉分级32" text NULL,
  "其他手术操作麻醉医师32" text NULL,
  "其他手术操作编码33" text NULL,
  "其他手术操作名称33" text NULL,
  "其他手术操作日期33" text NULL,
  "其他手术操作级别33" text NULL,
  "其他手术持续时间33" text NULL,
  "其他手术操作术者33" text NULL,
  "其他手术操作Ⅰ助33" text NULL,
  "其他手术操作Ⅱ助33" text NULL,
  "其他手术操作切口愈合等级33" text NULL,
  "其他手术操作麻醉方式33" text NULL,
  "其他手术麻醉分级33" text NULL,
  "其他手术操作麻醉医师33" text NULL,
  "其他手术操作编码34" text NULL,
  "其他手术操作名称34" text NULL,
  "其他手术操作日期34" text NULL,
  "其他手术操作级别34" text NULL,
  "其他手术持续时间34" text NULL,
  "其他手术操作术者34" text NULL,
  "其他手术操作Ⅰ助34" text NULL,
  "其他手术操作Ⅱ助34" text NULL,
  "其他手术操作切口愈合等级34" text NULL,
  "其他手术操作麻醉方式34" text NULL,
  "其他手术麻醉分级34" text NULL,
  "其他手术操作麻醉医师34" text NULL,
  "其他手术操作编码35" text NULL,
  "其他手术操作名称35" text NULL,
  "其他手术操作日期35" text NULL,
  "其他手术操作级别35" text NULL,
  "其他手术持续时间35" text NULL,
  "其他手术操作术者35" text NULL,
  "其他手术操作Ⅰ助35" text NULL,
  "其他手术操作Ⅱ助35" text NULL,
  "其他手术操作切口愈合等级35" text NULL,
  "其他手术操作麻醉方式35" text NULL,
  "其他手术麻醉分级35" text NULL,
  "其他手术操作麻醉医师35" text NULL,
  "其他手术操作编码36" text NULL,
  "其他手术操作名称36" text NULL,
  "其他手术操作日期36" text NULL,
  "其他手术操作级别36" text NULL,
  "其他手术持续时间36" text NULL,
  "其他手术操作术者36" text NULL,
  "其他手术操作Ⅰ助36" text NULL,
  "其他手术操作Ⅱ助36" text NULL,
  "其他手术操作切口愈合等级36" text NULL,
  "其他手术操作麻醉方式36" text NULL,
  "其他手术麻醉分级36" text NULL,
  "其他手术操作麻醉医师36" text NULL,
  "其他手术操作编码37" text NULL,
  "其他手术操作名称37" text NULL,
  "其他手术操作日期37" text NULL,
  "其他手术操作级别37" text NULL,
  "其他手术持续时间37" text NULL,
  "其他手术操作术者37" text NULL,
  "其他手术操作Ⅰ助37" text NULL,
  "其他手术操作Ⅱ助37" text NULL,
  "其他手术操作切口愈合等级37" text NULL,
  "其他手术操作麻醉方式37" text NULL,
  "其他手术麻醉分级37" text NULL,
  "其他手术操作麻醉医师37" text NULL,
  "其他手术操作编码38" text NULL,
  "其他手术操作名称38" text NULL,
  "其他手术操作日期38" text NULL,
  "其他手术操作级别38" text NULL,
  "其他手术持续时间38" text NULL,
  "其他手术操作术者38" text NULL,
  "其他手术操作Ⅰ助38" text NULL,
  "其他手术操作Ⅱ助38" text NULL,
  "其他手术操作切口愈合等级38" text NULL,
  "其他手术操作麻醉方式38" text NULL,
  "其他手术麻醉分级38" text NULL,
  "其他手术作麻醉医师38" text NULL,
  "其他手术操作编码39" text NULL,
  "其他手术操作名称39" text NULL,
  "其他手术操作日期39" text NULL,
  "其他手术操作级别39" text NULL,
  "其他手术持续时间39" text NULL,
  "其他手术操作术者39" text NULL,
  "其他手术操作Ⅰ助39" text NULL,
  "其他手术操作Ⅱ助39" text NULL,
  "其他手术操作切口愈合等级39" text NULL,
  "其他手术操作麻醉方式39" text NULL,
  "其他手术麻醉分级39" text NULL,
  "其他手术操作麻醉医师39" text NULL,
  "其他手术操作编码40" text NULL,
  "其他手术操作名称40" text NULL,
  "其他手术操作日期40" text NULL,
  "其他手术操作级别40" text NULL,
  "其他手术持续时间40" text NULL,
  "其他手术操作术者40" text NULL,
  "其他手术操作Ⅰ助40" text NULL,
  "其他手术操作Ⅱ助40" text NULL,
  "其他手术操作切口愈合等级40" text NULL,
  "其他手术操作麻醉方式40" text NULL,
  "其他手术麻醉分级40" text NULL,
  "其他手术操作麻醉医师40" text NULL,
  "特级护理天数" text NULL,
  "一级护理天数" text NULL,
  "二级护理天数" text NULL,
  "三级护理天数" text NULL,
  "输血反应" text NULL,
  "红细胞" text NULL,
  "血小板" text NULL,
  "血浆" text NULL,
  "全血" text NULL,
  "自体血回输" text NULL,
  "年龄不足1周岁的年龄（天）" text NULL,
  "新生儿出生体重（克）" text NULL,
  "新生儿出生体重（克）2" text NULL,
  "新生儿出生体重（克）3" text NULL,
  "新生儿出生体重（克）4" text NULL,
  "新生儿出生体重（克）5" text NULL,
  "新生儿入院体重（克）" text NULL,
  "颅脑损伤患者入院前昏迷时间（天）" text NULL,
  "颅脑损伤患者入院前昏迷时间（小时）" text NULL,
  "颅脑损伤患者入院前昏迷时间（分钟）" text NULL,
  "颅脑损伤患者入院后昏迷时间（天）" text NULL,
  "颅脑损伤患者入院后昏迷时间（小时）" text NULL,
  "颅脑损伤患者入院后昏迷时间（分钟）" text NULL,
  "有创呼吸机使用时间" text NULL,
  "重症监护室名称1" text NULL,
  "进入时间1" text NULL,
  "退出时间1" text NULL,
  "重症监护室名称2" text NULL,
  "进入时间2" text NULL,
  "退出时间2" text NULL,
  "重症监护室名称3" text NULL,
  "进入时间3" text NULL,
  "退出时间3" text NULL,
  "重症监护室名称4" text NULL,
  "进入时间4" text NULL,
  "退出时间4" text NULL,
  "重症监护室名称5" text NULL,
  "进入时间5" text NULL,
  "退出时间5" text NULL,
  "是否有出院31日内再住院计划" text NULL,
  "出院31天再住院计划目的" text NULL,
  "离院方式" text NULL,
  "医嘱转院社区或乡镇卫生院名称" text NULL,
  "住院总费用" text NULL,
  "住院总费用其中自付金额" text NULL,
  "1.一般医疗服务费" text NULL,
  "2.一般治疗操作费" text NULL,
  "3.护理费" text NULL,
  "4.综合医疗服务类其他费用" text NULL,
  "5.病理诊断费" text NULL,
  "6.实验室诊断费" text NULL,
  "7.影像学诊断费" text NULL,
  "8.临床诊断项目费" text NULL,
  "9.非手术治疗项目费" text NULL,
  "其中：临床物理治疗费" text NULL,
  "10.手术治疗费" text NULL,
  "其中：麻醉费" text NULL,
  "其中：手术费" text NULL,
  "11.康复费" text NULL,
  "12.中医治疗费" text NULL,
  "13.西药费" text NULL,
  "其中：抗菌药物费" text NULL,
  "14.中成药费" text NULL,
  "15.中草药费" text NULL,
  "16.血费" text NULL,
  "17.白蛋白类制品费" text NULL,
  "18.球蛋白类制品费" text NULL,
  "19.凝血因子类制品费" text NULL,
  "20.细胞因子类制品费" text NULL,
  "21.检查用一次性医用材料费" text NULL,
  "22.治疗用一次性医用材料费" text NULL,
  "23.手术用一次性医用材料费" text NULL,
  "24.其他费：" text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY ("id")
);
COMMENT ON TABLE "drg"."t_drg_mr" IS '病案首页原始数据宽表（外部ETL导入，只读）';

COMMENT ON COLUMN "drg"."t_drg_mr"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_mr"."组织机构代码" IS '组织机构代码';
COMMENT ON COLUMN "drg"."t_drg_mr"."医疗机构名称" IS '医疗机构名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."病案号" IS '病案号';
COMMENT ON COLUMN "drg"."t_drg_mr"."住院次数" IS '住院次数';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院时间" IS '入院时间';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院时间" IS '出院时间';
COMMENT ON COLUMN "drg"."t_drg_mr"."健康卡号" IS '健康卡号';
COMMENT ON COLUMN "drg"."t_drg_mr"."医疗付费方式" IS '医疗付费方式';
COMMENT ON COLUMN "drg"."t_drg_mr"."姓名" IS '姓名';
COMMENT ON COLUMN "drg"."t_drg_mr"."性别" IS '性别';
COMMENT ON COLUMN "drg"."t_drg_mr"."出生日期" IS '出生日期';
COMMENT ON COLUMN "drg"."t_drg_mr"."年龄（岁）" IS '年龄（岁）';
COMMENT ON COLUMN "drg"."t_drg_mr"."国籍" IS '国籍';
COMMENT ON COLUMN "drg"."t_drg_mr"."婚姻" IS '婚姻';
COMMENT ON COLUMN "drg"."t_drg_mr"."职业" IS '职业';
COMMENT ON COLUMN "drg"."t_drg_mr"."民族" IS '民族';
COMMENT ON COLUMN "drg"."t_drg_mr"."证件类别" IS '证件类别';
COMMENT ON COLUMN "drg"."t_drg_mr"."籍贯省（自治区、直辖市）" IS '籍贯省（自治区、直辖市）';
COMMENT ON COLUMN "drg"."t_drg_mr"."户口地址" IS '户口地址';
COMMENT ON COLUMN "drg"."t_drg_mr"."户口地址邮政编码" IS '户口地址邮政编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."现住址" IS '现住址';
COMMENT ON COLUMN "drg"."t_drg_mr"."现住址电话" IS '现住址电话';
COMMENT ON COLUMN "drg"."t_drg_mr"."现住址邮政编码" IS '现住址邮政编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."工作单位及地址" IS '工作单位及地址';
COMMENT ON COLUMN "drg"."t_drg_mr"."工作单位电话" IS '工作单位电话';
COMMENT ON COLUMN "drg"."t_drg_mr"."工作单位邮政编码" IS '工作单位邮政编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人姓名" IS '联系人姓名';
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人关系" IS '联系人关系';
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人地址" IS '联系人地址';
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人电话" IS '联系人电话';
COMMENT ON COLUMN "drg"."t_drg_mr"."是否为日间手术" IS '是否为日间手术';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院途径" IS '入院途径';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院科别" IS '入院科别';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院病房" IS '入院病房';
COMMENT ON COLUMN "drg"."t_drg_mr"."转科科别" IS '转科科别';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院科别" IS '出院科别';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院病房" IS '出院病房';
COMMENT ON COLUMN "drg"."t_drg_mr"."实际住院（天）" IS '实际住院（天）';
COMMENT ON COLUMN "drg"."t_drg_mr"."门（急）诊诊断编码" IS '门（急）诊诊断编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."门（急）诊诊断名称" IS '门（急）诊诊断名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院时情况" IS '入院时情况';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院诊断编码" IS '入院诊断编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院诊断名称" IS '入院诊断名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."入院后确诊日期" IS '入院后确诊日期';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院主要诊断编码" IS '出院主要诊断编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院主要诊断名称" IS '出院主要诊断名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院主要诊断入院病情" IS '出院主要诊断入院病情';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要诊断出院情况" IS '主要诊断出院情况';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码1" IS '出院其他诊断编码1';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称1" IS '出院其他诊断名称1';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情1" IS '出院其他诊断入院病情1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况1" IS '其他诊断出院情况1';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码2" IS '出院其他诊断编码2';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称2" IS '出院其他诊断名称2';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情2" IS '出院其他诊断入院病情2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况2" IS '其他诊断出院情况2';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码3" IS '出院其他诊断编码3';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称3" IS '出院其他诊断名称3';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情3" IS '出院其他诊断入院病情3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况3" IS '其他诊断出院情况3';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码4" IS '出院其他诊断编码4';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称4" IS '出院其他诊断名称4';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情4" IS '出院其他诊断入院病情4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况4" IS '其他诊断出院情况4';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码5" IS '出院其他诊断编码5';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称5" IS '出院其他诊断名称5';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情5" IS '出院其他诊断入院病情5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况5" IS '其他诊断出院情况5';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码6" IS '出院其他诊断编码6';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称6" IS '出院其他诊断名称6';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情6" IS '出院其他诊断入院病情6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况6" IS '其他诊断出院情况6';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码7" IS '出院其他诊断编码7';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称7" IS '出院其他诊断名称7';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情7" IS '出院其他诊断入院病情7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况7" IS '其他诊断出院情况7';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码8" IS '出院其他诊断编码8';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称8" IS '出院其他诊断名称8';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情8" IS '出院其他诊断入院病情8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况8" IS '其他诊断出院情况8';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码9" IS '出院其他诊断编码9';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称9" IS '出院其他诊断名称9';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情9" IS '出院其他诊断入院病情9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况9" IS '其他诊断出院情况9';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码10" IS '出院其他诊断编码10';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称10" IS '出院其他诊断名称10';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情10" IS '出院其他诊断入院病情10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况10" IS '其他诊断出院情况10';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码11" IS '出院其他诊断编码11';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称11" IS '出院其他诊断名称11';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情11" IS '出院其他诊断入院病情11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况11" IS '其他诊断出院情况11';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码12" IS '出院其他诊断编码12';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称12" IS '出院其他诊断名称12';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情12" IS '出院其他诊断入院病情12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况12" IS '其他诊断出院情况12';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码13" IS '出院其他诊断编码13';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称13" IS '出院其他诊断名称13';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情13" IS '出院其他诊断入院病情13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况13" IS '其他诊断出院情况13';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码14" IS '出院其他诊断编码14';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称14" IS '出院其他诊断名称14';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情14" IS '出院其他诊断入院病情14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况14" IS '其他诊断出院情况14';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码15" IS '出院其他诊断编码15';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称15" IS '出院其他诊断名称15';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情15" IS '出院其他诊断入院病情15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况15" IS '其他诊断出院情况15';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码16" IS '出院其他诊断编码16';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称16" IS '出院其他诊断名称16';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情16" IS '出院其他诊断入院病情16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况16" IS '其他诊断出院情况16';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码17" IS '出院其他诊断编码17';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称17" IS '出院其他诊断名称17';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情17" IS '出院其他诊断入院病情17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况17" IS '其他诊断出院情况17';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码18" IS '出院其他诊断编码18';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称18" IS '出院其他诊断名称18';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情18" IS '出院其他诊断入院病情18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况18" IS '其他诊断出院情况18';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码19" IS '出院其他诊断编码19';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称19" IS '出院其他诊断名称19';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情19" IS '出院其他诊断入院病情19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况19" IS '其他诊断出院情况19';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码20" IS '出院其他诊断编码20';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称20" IS '出院其他诊断名称20';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情20" IS '出院其他诊断入院病情20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况20" IS '其他诊断出院情况20';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码21" IS '出院其他诊断编码21';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称21" IS '出院其他诊断名称21';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情21" IS '出院其他诊断入院病情21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况21" IS '其他诊断出院情况21';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码22" IS '出院其他诊断编码22';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称22" IS '出院其他诊断名称22';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情22" IS '出院其他诊断入院病情22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况22" IS '其他诊断出院情况22';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码23" IS '出院其他诊断编码23';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称23" IS '出院其他诊断名称23';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情23" IS '出院其他诊断入院病情23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况23" IS '其他诊断出院情况23';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码24" IS '出院其他诊断编码24';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称24" IS '出院其他诊断名称24';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情24" IS '出院其他诊断入院病情24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况24" IS '其他诊断出院情况24';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码25" IS '出院其他诊断编码25';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称25" IS '出院其他诊断名称25';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情25" IS '出院其他诊断入院病情25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况25" IS '其他诊断出院情况25';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码26" IS '出院其他诊断编码26';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称26" IS '出院其他诊断名称26';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情26" IS '出院其他诊断入院病情26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况26" IS '其他诊断出院情况26';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码27" IS '出院其他诊断编码27';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称27" IS '出院其他诊断名称27';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情27" IS '出院其他诊断入院病情27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况27" IS '其他诊断出院情况27';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码28" IS '出院其他诊断编码28';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称28" IS '出院其他诊断名称28';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情28" IS '出院其他诊断入院病情28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况28" IS '其他诊断出院情况28';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码29" IS '出院其他诊断编码29';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称29" IS '出院其他诊断名称29';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情29" IS '出院其他诊断入院病情29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况29" IS '其他诊断出院情况29';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码30" IS '出院其他诊断编码30';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称30" IS '出院其他诊断名称30';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情30" IS '出院其他诊断入院病情30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况30" IS '其他诊断出院情况30';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码31" IS '出院其他诊断编码31';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称31" IS '出院其他诊断名称31';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情31" IS '出院其他诊断入院病情31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况31" IS '其他诊断出院情况31';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码32" IS '出院其他诊断编码32';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称32" IS '出院其他诊断名称32';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情32" IS '出院其他诊断入院病情32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况32" IS '其他诊断出院情况32';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码33" IS '出院其他诊断编码33';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称33" IS '出院其他诊断名称33';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情33" IS '出院其他诊断入院病情33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况33" IS '其他诊断出院情况33';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码34" IS '出院其他诊断编码34';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称34" IS '出院其他诊断名称34';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情34" IS '出院其他诊断入院病情34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况34" IS '其他诊断出院情况34';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码35" IS '出院其他诊断编码35';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称35" IS '出院其他诊断名称35';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情35" IS '出院其他诊断入院病情35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况35" IS '其他诊断出院情况35';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码36" IS '出院其他诊断编码36';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称36" IS '出院其他诊断名称36';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情36" IS '出院其他诊断入院病情36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况36" IS '其他诊断出院情况36';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码37" IS '出院其他诊断编码37';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称37" IS '出院其他诊断名称37';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情37" IS '出院其他诊断入院病情37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况37" IS '其他诊断出院情况37';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码38" IS '出院其他诊断编码38';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称38" IS '出院其他诊断名称38';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情38" IS '出院其他诊断入院病情38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况38" IS '其他诊断出院情况38';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码39" IS '出院其他诊断编码39';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称39" IS '出院其他诊断名称39';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情39" IS '出院其他诊断入院病情39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况39" IS '其他诊断出院情况39';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码40" IS '出院其他诊断编码40';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称40" IS '出院其他诊断名称40';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情40" IS '出院其他诊断入院病情40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况40" IS '其他诊断出院情况40';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断编码" IS '病理诊断编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断名称" IS '病理诊断名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理号" IS '病理号';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断编码1" IS '病理诊断编码1';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断名称1" IS '病理诊断名称1';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理号1" IS '病理号1';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断编码2" IS '病理诊断编码2';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断名称2" IS '病理诊断名称2';
COMMENT ON COLUMN "drg"."t_drg_mr"."病理号2" IS '病理号2';
COMMENT ON COLUMN "drg"."t_drg_mr"."损伤、中毒外部原因编码" IS '损伤、中毒外部原因编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."损伤、中毒外部原因名称" IS '损伤、中毒外部原因名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."有无药物过敏" IS '有无药物过敏';
COMMENT ON COLUMN "drg"."t_drg_mr"."过敏药物名称" IS '过敏药物名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."HBsAg" IS 'HQMS: F10 / 西医卫通: RYH_XS / 中医卫通: ZFJE';
COMMENT ON COLUMN "drg"."t_drg_mr"."HCV-Ab" IS 'HQMS: F11 / 西医卫通: ZFY / 中医卫通: YLFWF';
COMMENT ON COLUMN "drg"."t_drg_mr"."HIV-Ab" IS 'HQMS: F12 / 西医卫通: ZFJE / 中医卫通: BZLZF';
COMMENT ON COLUMN "drg"."t_drg_mr"."科主任编码" IS '科主任编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."科主任" IS '科主任';
COMMENT ON COLUMN "drg"."t_drg_mr"."主（副主）任医师编码" IS '主（副主）任医师编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."主（副主）任医师" IS '主（副主）任医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."主治医师编码" IS '主治医师编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."主治医师" IS '主治医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."住院医师编码" IS '住院医师编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."住院医师" IS '住院医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."责任护士编码" IS '责任护士编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."责任护士" IS '责任护士';
COMMENT ON COLUMN "drg"."t_drg_mr"."进修医师" IS '进修医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."实习医师" IS '实习医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."编码员" IS '编码员';
COMMENT ON COLUMN "drg"."t_drg_mr"."病案质量" IS '病案质量';
COMMENT ON COLUMN "drg"."t_drg_mr"."质控医师" IS '质控医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."质控护师" IS '质控护师';
COMMENT ON COLUMN "drg"."t_drg_mr"."质控日期" IS '质控日期';
COMMENT ON COLUMN "drg"."t_drg_mr"."死亡患者尸检" IS '死亡患者尸检';
COMMENT ON COLUMN "drg"."t_drg_mr"."ABO血型" IS 'HQMS: C26C / 西医卫通: ZCYF1 / 中医卫通: ZCYJF';
COMMENT ON COLUMN "drg"."t_drg_mr"."Rh血型" IS 'HQMS: C27C / 西医卫通: XF / 中医卫通: ZYTNZL';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作编码" IS '主要手术操作编码';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作名称" IS '主要手术操作名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作日期" IS '主要手术操作日期';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作级别" IS '主要手术操作级别';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术持续时间" IS '主要手术持续时间';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作术者" IS '主要手术操作术者';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作Ⅰ助" IS '主要手术操作Ⅰ助';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作Ⅱ助" IS '主要手术操作Ⅱ助';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作切口愈合等级" IS '主要手术操作切口愈合等级';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作麻醉方式" IS '主要手术操作麻醉方式';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术麻醉分级" IS '主要手术麻醉分级';
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作麻醉医师" IS '主要手术操作麻醉医师';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码1" IS '其他手术操作编码1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称1" IS '其他手术操作名称1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期1" IS '其他手术操作日期1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别1" IS '其他手术操作级别1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间1" IS '其他手术持续时间1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者1" IS '其他手术操作术者1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助1" IS '其他手术操作Ⅰ助1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助1" IS '其他手术操作Ⅱ助1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级1" IS '其他手术操作切口愈合等级1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式1" IS '其他手术操作麻醉方式1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级1" IS '其他手术麻醉分级1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师1" IS '其他手术操作麻醉医师1';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码2" IS '其他手术操作编码2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称2" IS '其他手术操作名称2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期2" IS '其他手术操作日期2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别2" IS '其他手术操作级别2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间2" IS '其他手术持续时间2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者2" IS '其他手术操作术者2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助2" IS '其他手术操作Ⅰ助2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助2" IS '其他手术操作Ⅱ助2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级2" IS '其他手术操作切口愈合等级2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式2" IS '其他手术操作麻醉方式2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级2" IS '其他手术麻醉分级2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师2" IS '其他手术操作麻醉医师2';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码3" IS '其他手术操作编码3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称3" IS '其他手术操作名称3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期3" IS '其他手术操作日期3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别3" IS '其他手术操作级别3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间3" IS '其他手术持续时间3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者3" IS '其他手术操作术者3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助3" IS '其他手术操作Ⅰ助3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助3" IS '其他手术操作Ⅱ助3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级3" IS '其他手术操作切口愈合等级3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式3" IS '其他手术操作麻醉方式3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级3" IS '其他手术麻醉分级3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师3" IS '其他手术操作麻醉医师3';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码4" IS '其他手术操作编码4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称4" IS '其他手术操作名称4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期4" IS '其他手术操作日期4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别4" IS '其他手术操作级别4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间4" IS '其他手术持续时间4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者4" IS '其他手术操作术者4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助4" IS '其他手术操作Ⅰ助4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助4" IS '其他手术操作Ⅱ助4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级4" IS '其他手术操作切口愈合等级4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式4" IS '其他手术操作麻醉方式4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级4" IS '其他手术麻醉分级4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师4" IS '其他手术操作麻醉医师4';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码5" IS '其他手术操作编码5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称5" IS '其他手术操作名称5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期5" IS '其他手术操作日期5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别5" IS '其他手术操作级别5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间5" IS '其他手术持续时间5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者5" IS '其他手术操作术者5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助5" IS '其他手术操作Ⅰ助5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助5" IS '其他手术操作Ⅱ助5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级5" IS '其他手术操作切口愈合等级5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式5" IS '其他手术操作麻醉方式5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级5" IS '其他手术麻醉分级5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师5" IS '其他手术操作麻醉医师5';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码6" IS '其他手术操作编码6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称6" IS '其他手术操作名称6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期6" IS '其他手术操作日期6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别6" IS '其他手术操作级别6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间6" IS '其他手术持续时间6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者6" IS '其他手术操作术者6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助6" IS '其他手术操作Ⅰ助6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助6" IS '其他手术操作Ⅱ助6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级6" IS '其他手术操作切口愈合等级6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式6" IS '其他手术操作麻醉方式6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级6" IS '其他手术麻醉分级6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师6" IS '其他手术操作麻醉医师6';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码7" IS '其他手术操作编码7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称7" IS '其他手术操作名称7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期7" IS '其他手术操作日期7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别7" IS '其他手术操作级别7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间7" IS '其他手术持续时间7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者7" IS '其他手术操作术者7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助7" IS '其他手术操作Ⅰ助7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助7" IS '其他手术操作Ⅱ助7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级7" IS '其他手术操作切口愈合等级7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式7" IS '其他手术操作麻醉方式7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级7" IS '其他手术麻醉分级7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师7" IS '其他手术操作麻醉医师7';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码8" IS '其他手术操作编码8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称8" IS '其他手术操作名称8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期8" IS '其他手术操作日期8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别8" IS '其他手术操作级别8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间8" IS '其他手术持续时间8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者8" IS '其他手术操作术者8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助8" IS '其他手术操作Ⅰ助8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助8" IS '其他手术操作Ⅱ助8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级8" IS '其他手术操作切口愈合等级8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式8" IS '其他手术操作麻醉方式8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级8" IS '其他手术麻醉分级8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师8" IS '其他手术操作麻醉医师8';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码9" IS '其他手术操作编码9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称9" IS '其他手术操作名称9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期9" IS '其他手术操作日期9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别9" IS '其他手术操作级别9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间9" IS '其他手术持续时间9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者9" IS '其他手术操作术者9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助9" IS '其他手术操作Ⅰ助9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助9" IS '其他手术操作Ⅱ助9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级9" IS '其他手术操作切口愈合等级9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式9" IS '其他手术操作麻醉方式9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级9" IS '其他手术麻醉分级9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师9" IS '其他手术操作麻醉医师9';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码10" IS '其他手术操作编码10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称10" IS '其他手术操作名称10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期10" IS '其他手术操作日期10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别10" IS '其他手术操作级别10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间10" IS '其他手术持续时间10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者10" IS '其他手术操作术者10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助10" IS '其他手术操作Ⅰ助10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助10" IS '其他手术操作Ⅱ助10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级10" IS '其他手术操作切口愈合等级10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式10" IS '其他手术操作麻醉方式10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级10" IS '其他手术麻醉分级10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师10" IS '其他手术操作麻醉医师10';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码11" IS '其他手术操作编码11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称11" IS '其他手术操作名称11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期11" IS '其他手术操作日期11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别11" IS '其他手术操作级别11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间11" IS '其他手术持续时间11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者11" IS '其他手术操作术者11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助11" IS '其他手术操作Ⅰ助11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助11" IS '其他手术操作Ⅱ助11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级11" IS '其他手术操作切口愈合等级11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式11" IS '其他手术操作麻醉方式11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级11" IS '其他手术麻醉分级11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师11" IS '其他手术操作麻醉医师11';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码12" IS '其他手术操作编码12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称12" IS '其他手术操作名称12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期12" IS '其他手术操作日期12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别12" IS '其他手术操作级别12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间12" IS '其他手术持续时间12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者12" IS '其他手术操作术者12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助12" IS '其他手术操作Ⅰ助12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助12" IS '其他手术操作Ⅱ助12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级12" IS '其他手术操作切口愈合等级12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式12" IS '其他手术操作麻醉方式12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级12" IS '其他手术麻醉分级12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师12" IS '其他手术操作麻醉医师12';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码13" IS '其他手术操作编码13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称13" IS '其他手术操作名称13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期13" IS '其他手术操作日期13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别13" IS '其他手术操作级别13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间13" IS '其他手术持续时间13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者13" IS '其他手术操作术者13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助13" IS '其他手术操作Ⅰ助13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助13" IS '其他手术操作Ⅱ助13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级13" IS '其他手术操作切口愈合等级13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式13" IS '其他手术操作麻醉方式13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级13" IS '其他手术麻醉分级13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师13" IS '其他手术操作麻醉医师13';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码14" IS '其他手术操作编码14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称14" IS '其他手术操作名称14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期14" IS '其他手术操作日期14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别14" IS '其他手术操作级别14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间14" IS '其他手术持续时间14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者14" IS '其他手术操作术者14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助14" IS '其他手术操作Ⅰ助14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助14" IS '其他手术操作Ⅱ助14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级14" IS '其他手术操作切口愈合等级14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式14" IS '其他手术操作麻醉方式14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级14" IS '其他手术麻醉分级14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师14" IS '其他手术操作麻醉医师14';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码15" IS '其他手术操作编码15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称15" IS '其他手术操作名称15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期15" IS '其他手术操作日期15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别15" IS '其他手术操作级别15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间15" IS '其他手术持续时间15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者15" IS '其他手术操作术者15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助15" IS '其他手术操作Ⅰ助15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助15" IS '其他手术操作Ⅱ助15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级15" IS '其他手术操作切口愈合等级15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式15" IS '其他手术操作麻醉方式15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级15" IS '其他手术麻醉分级15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师15" IS '其他手术操作麻醉医师15';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码16" IS '其他手术操作编码16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称16" IS '其他手术操作名称16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期16" IS '其他手术操作日期16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别16" IS '其他手术操作级别16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间16" IS '其他手术持续时间16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者16" IS '其他手术操作术者16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助16" IS '其他手术操作Ⅰ助16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助16" IS '其他手术操作Ⅱ助16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级16" IS '其他手术操作切口愈合等级16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式16" IS '其他手术操作麻醉方式16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级16" IS '其他手术麻醉分级16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师16" IS '其他手术操作麻醉医师16';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码17" IS '其他手术操作编码17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称17" IS '其他手术操作名称17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期17" IS '其他手术操作日期17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别17" IS '其他手术操作级别17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间17" IS '其他手术持续时间17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者17" IS '其他手术操作术者17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助17" IS '其他手术操作Ⅰ助17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助17" IS '其他手术操作Ⅱ助17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级17" IS '其他手术操作切口愈合等级17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式17" IS '其他手术操作麻醉方式17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级17" IS '其他手术麻醉分级17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师17" IS '其他手术操作麻醉医师17';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码18" IS '其他手术操作编码18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称18" IS '其他手术操作名称18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期18" IS '其他手术操作日期18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别18" IS '其他手术操作级别18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间18" IS '其他手术持续时间18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者18" IS '其他手术操作术者18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助18" IS '其他手术操作Ⅰ助18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助18" IS '其他手术操作Ⅱ助18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级18" IS '其他手术操作切口愈合等级18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式18" IS '其他手术操作麻醉方式18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级18" IS '其他手术麻醉分级18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师18" IS '其他手术操作麻醉医师18';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码19" IS '其他手术操作编码19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称19" IS '其他手术操作名称19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期19" IS '其他手术操作日期19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别19" IS '其他手术操作级别19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间19" IS '其他手术持续时间19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者19" IS '其他手术操作术者19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助19" IS '其他手术操作Ⅰ助19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助19" IS '其他手术操作Ⅱ助19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级19" IS '其他手术操作切口愈合等级19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式19" IS '其他手术操作麻醉方式19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级19" IS '其他手术麻醉分级19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师19" IS '其他手术操作麻醉医师19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码20" IS '其他手术操作编码20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称20" IS '其他手术操作名称20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期20" IS '其他手术操作日期20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别20" IS '其他手术操作级别20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间20" IS '其他手术持续时间20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者20" IS '其他手术操作术者20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助20" IS '其他手术操作Ⅰ助20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助20" IS '其他手术操作Ⅱ助20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级20" IS '其他手术操作切口愈合等级20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式20" IS '其他手术操作麻醉方式20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级20" IS '其他手术麻醉分级20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师20" IS '其他手术操作麻醉医师20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码21" IS '其他手术操作编码21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称21" IS '其他手术操作名称21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期21" IS '其他手术操作日期21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别21" IS '其他手术操作级别21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间21" IS '其他手术持续时间21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者21" IS '其他手术操作术者21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助21" IS '其他手术操作Ⅰ助21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助21" IS '其他手术操作Ⅱ助21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级21" IS '其他手术操作切口愈合等级21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式21" IS '其他手术操作麻醉方式21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级21" IS '其他手术麻醉分级21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师21" IS '其他手术操作麻醉医师21';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码22" IS '其他手术操作编码22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称22" IS '其他手术操作名称22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期22" IS '其他手术操作日期22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别22" IS '其他手术操作级别22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间22" IS '其他手术持续时间22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者22" IS '其他手术操作术者22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助22" IS '其他手术操作Ⅰ助22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助22" IS '其他手术操作Ⅱ助22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级22" IS '其他手术操作切口愈合等级22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式22" IS '其他手术操作麻醉方式22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级22" IS '其他手术麻醉分级22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师22" IS '其他手术操作麻醉医师22';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码23" IS '其他手术操作编码23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称23" IS '其他手术操作名称23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期23" IS '其他手术操作日期23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别23" IS '其他手术操作级别23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间23" IS '其他手术持续时间23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者23" IS '其他手术操作术者23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助23" IS '其他手术操作Ⅰ助23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助23" IS '其他手术操作Ⅱ助23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级23" IS '其他手术操作切口愈合等级23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式23" IS '其他手术操作麻醉方式23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级23" IS '其他手术麻醉分级23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师23" IS '其他手术操作麻醉医师23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码24" IS '其他手术操作编码24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称24" IS '其他手术操作名称24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期24" IS '其他手术操作日期24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别24" IS '其他手术操作级别24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间24" IS '其他手术持续时间24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者24" IS '其他手术操作术者24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助24" IS '其他手术操作Ⅰ助24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助24" IS '其他手术操作Ⅱ助24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级24" IS '其他手术操作切口愈合等级24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式24" IS '其他手术操作麻醉方式24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级24" IS '其他手术麻醉分级24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师24" IS '其他手术操作麻醉医师24';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码25" IS '其他手术操作编码25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称25" IS '其他手术操作名称25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期25" IS '其他手术操作日期25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别25" IS '其他手术操作级别25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间25" IS '其他手术持续时间25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者25" IS '其他手术操作术者25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助25" IS '其他手术操作Ⅰ助25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助25" IS '其他手术操作Ⅱ助25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级25" IS '其他手术操作切口愈合等级25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式25" IS '其他手术操作麻醉方式25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级25" IS '其他手术麻醉分级25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师25" IS '其他手术操作麻醉医师25';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码26" IS '其他手术操作编码26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称26" IS '其他手术操作名称26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期26" IS '其他手术操作日期26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别26" IS '其他手术操作级别26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间26" IS '其他手术持续时间26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者26" IS '其他手术操作术者26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助26" IS '其他手术操作Ⅰ助26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助26" IS '其他手术操作Ⅱ助26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级26" IS '其他手术操作切口愈合等级26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式26" IS '其他手术操作麻醉方式26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级26" IS '其他手术麻醉分级26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师26" IS '其他手术操作麻醉医师26';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码27" IS '其他手术操作编码27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称27" IS '其他手术操作名称27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期27" IS '其他手术操作日期27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别27" IS '其他手术操作级别27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间27" IS '其他手术持续时间27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者27" IS '其他手术操作术者27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助27" IS '其他手术操作Ⅰ助27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助27" IS '其他手术操作Ⅱ助27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级27" IS '其他手术操作切口愈合等级27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式27" IS '其他手术操作麻醉方式27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级27" IS '其他手术麻醉分级27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师27" IS '其他手术操作麻醉医师27';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码28" IS '其他手术操作编码28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称28" IS '其他手术操作名称28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期28" IS '其他手术操作日期28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别28" IS '其他手术操作级别28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间28" IS '其他手术持续时间28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者28" IS '其他手术操作术者28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助28" IS '其他手术操作Ⅰ助28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助28" IS '其他手术操作Ⅱ助28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级28" IS '其他手术操作切口愈合等级28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式28" IS '其他手术操作麻醉方式28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级28" IS '其他手术麻醉分级28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师28" IS '其他手术操作麻醉医师28';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码29" IS '其他手术操作编码29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称29" IS '其他手术操作名称29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期29" IS '其他手术操作日期29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别29" IS '其他手术操作级别29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间29" IS '其他手术持续时间29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者29" IS '其他手术操作术者29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助29" IS '其他手术操作Ⅰ助29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助29" IS '其他手术操作Ⅱ助29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级29" IS '其他手术操作切口愈合等级29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式29" IS '其他手术操作麻醉方式29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级29" IS '其他手术麻醉分级29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师29" IS '其他手术操作麻醉医师29';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码30" IS '其他手术操作编码30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称30" IS '其他手术操作名称30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期30" IS '其他手术操作日期30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别30" IS '其他手术操作级别30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间30" IS '其他手术持续时间30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者30" IS '其他手术操作术者30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助30" IS '其他手术操作Ⅰ助30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助30" IS '其他手术操作Ⅱ助30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级30" IS '其他手术操作切口愈合等级30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式30" IS '其他手术操作麻醉方式30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级30" IS '其他手术麻醉分级30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师30" IS '其他手术操作麻醉医师30';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码31" IS '其他手术操作编码31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称31" IS '其他手术操作名称31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期31" IS '其他手术操作日期31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别31" IS '其他手术操作级别31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间31" IS '其他手术持续时间31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者31" IS '其他手术操作术者31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助31" IS '其他手术操作Ⅰ助31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助31" IS '其他手术操作Ⅱ助31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级31" IS '其他手术操作切口愈合等级31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式31" IS '其他手术操作麻醉方式31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级31" IS '其他手术麻醉分级31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师31" IS '其他手术操作麻醉医师31';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码32" IS '其他手术操作编码32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称32" IS '其他手术操作名称32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期32" IS '其他手术操作日期32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别32" IS '其他手术操作级别32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间32" IS '其他手术持续时间32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者32" IS '其他手术操作术者32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助32" IS '其他手术操作Ⅰ助32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助32" IS '其他手术操作Ⅱ助32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级32" IS '其他手术操作切口愈合等级32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式32" IS '其他手术操作麻醉方式32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级32" IS '其他手术麻醉分级32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师32" IS '其他手术操作麻醉医师32';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码33" IS '其他手术操作编码33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称33" IS '其他手术操作名称33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期33" IS '其他手术操作日期33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别33" IS '其他手术操作级别33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间33" IS '其他手术持续时间33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者33" IS '其他手术操作术者33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助33" IS '其他手术操作Ⅰ助33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助33" IS '其他手术操作Ⅱ助33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级33" IS '其他手术操作切口愈合等级33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式33" IS '其他手术操作麻醉方式33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级33" IS '其他手术麻醉分级33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师33" IS '其他手术操作麻醉医师33';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码34" IS '其他手术操作编码34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称34" IS '其他手术操作名称34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期34" IS '其他手术操作日期34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别34" IS '其他手术操作级别34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间34" IS '其他手术持续时间34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者34" IS '其他手术操作术者34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助34" IS '其他手术操作Ⅰ助34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助34" IS '其他手术操作Ⅱ助34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级34" IS '其他手术操作切口愈合等级34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式34" IS '其他手术操作麻醉方式34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级34" IS '其他手术麻醉分级34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师34" IS '其他手术操作麻醉医师34';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码35" IS '其他手术操作编码35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称35" IS '其他手术操作名称35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期35" IS '其他手术操作日期35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别35" IS '其他手术操作级别35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间35" IS '其他手术持续时间35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者35" IS '其他手术操作术者35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助35" IS '其他手术操作Ⅰ助35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助35" IS '其他手术操作Ⅱ助35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级35" IS '其他手术操作切口愈合等级35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式35" IS '其他手术操作麻醉方式35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级35" IS '其他手术麻醉分级35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师35" IS '其他手术操作麻醉医师35';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码36" IS '其他手术操作编码36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称36" IS '其他手术操作名称36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期36" IS '其他手术操作日期36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别36" IS '其他手术操作级别36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间36" IS '其他手术持续时间36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者36" IS '其他手术操作术者36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助36" IS '其他手术操作Ⅰ助36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助36" IS '其他手术操作Ⅱ助36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级36" IS '其他手术操作切口愈合等级36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式36" IS '其他手术操作麻醉方式36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级36" IS '其他手术麻醉分级36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师36" IS '其他手术操作麻醉医师36';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码37" IS '其他手术操作编码37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称37" IS '其他手术操作名称37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期37" IS '其他手术操作日期37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别37" IS '其他手术操作级别37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间37" IS '其他手术持续时间37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者37" IS '其他手术操作术者37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助37" IS '其他手术操作Ⅰ助37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助37" IS '其他手术操作Ⅱ助37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级37" IS '其他手术操作切口愈合等级37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式37" IS '其他手术操作麻醉方式37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级37" IS '其他手术麻醉分级37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师37" IS '其他手术操作麻醉医师37';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码38" IS '其他手术操作编码38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称38" IS '其他手术操作名称38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期38" IS '其他手术操作日期38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别38" IS '其他手术操作级别38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间38" IS '其他手术持续时间38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者38" IS '其他手术操作术者38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助38" IS '其他手术操作Ⅰ助38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助38" IS '其他手术操作Ⅱ助38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级38" IS '其他手术操作切口愈合等级38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式38" IS '其他手术操作麻醉方式38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级38" IS '其他手术麻醉分级38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术作麻醉医师38" IS '其他手术作麻醉医师38';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码39" IS '其他手术操作编码39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称39" IS '其他手术操作名称39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期39" IS '其他手术操作日期39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别39" IS '其他手术操作级别39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间39" IS '其他手术持续时间39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者39" IS '其他手术操作术者39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助39" IS '其他手术操作Ⅰ助39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助39" IS '其他手术操作Ⅱ助39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级39" IS '其他手术操作切口愈合等级39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式39" IS '其他手术操作麻醉方式39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级39" IS '其他手术麻醉分级39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师39" IS '其他手术操作麻醉医师39';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码40" IS '其他手术操作编码40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称40" IS '其他手术操作名称40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期40" IS '其他手术操作日期40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别40" IS '其他手术操作级别40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间40" IS '其他手术持续时间40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者40" IS '其他手术操作术者40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助40" IS '其他手术操作Ⅰ助40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助40" IS '其他手术操作Ⅱ助40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级40" IS '其他手术操作切口愈合等级40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式40" IS '其他手术操作麻醉方式40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级40" IS '其他手术麻醉分级40';
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师40" IS '其他手术操作麻醉医师40';
COMMENT ON COLUMN "drg"."t_drg_mr"."特级护理天数" IS '特级护理天数';
COMMENT ON COLUMN "drg"."t_drg_mr"."一级护理天数" IS '一级护理天数';
COMMENT ON COLUMN "drg"."t_drg_mr"."二级护理天数" IS '二级护理天数';
COMMENT ON COLUMN "drg"."t_drg_mr"."三级护理天数" IS '三级护理天数';
COMMENT ON COLUMN "drg"."t_drg_mr"."输血反应" IS '输血反应';
COMMENT ON COLUMN "drg"."t_drg_mr"."红细胞" IS '红细胞';
COMMENT ON COLUMN "drg"."t_drg_mr"."血小板" IS '血小板';
COMMENT ON COLUMN "drg"."t_drg_mr"."血浆" IS '血浆';
COMMENT ON COLUMN "drg"."t_drg_mr"."全血" IS '全血';
COMMENT ON COLUMN "drg"."t_drg_mr"."自体血回输" IS '自体血回输';
COMMENT ON COLUMN "drg"."t_drg_mr"."年龄不足1周岁的年龄（天）" IS '年龄不足1周岁的年龄（天）';
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）" IS '新生儿出生体重（克）';
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）2" IS '新生儿出生体重（克）2';
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）3" IS '新生儿出生体重（克）3';
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）4" IS '新生儿出生体重（克）4';
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）5" IS '新生儿出生体重（克）5';
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿入院体重（克）" IS '新生儿入院体重（克）';
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院前昏迷时间（天）" IS '颅脑损伤患者入院前昏迷时间（天）';
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院前昏迷时间（小时）" IS '颅脑损伤患者入院前昏迷时间（小时）';
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院前昏迷时间（分钟）" IS '颅脑损伤患者入院前昏迷时间（分钟）';
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院后昏迷时间（天）" IS '颅脑损伤患者入院后昏迷时间（天）';
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院后昏迷时间（小时）" IS '颅脑损伤患者入院后昏迷时间（小时）';
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院后昏迷时间（分钟）" IS '颅脑损伤患者入院后昏迷时间（分钟）';
COMMENT ON COLUMN "drg"."t_drg_mr"."有创呼吸机使用时间" IS '有创呼吸机使用时间';
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称1" IS '重症监护室名称1';
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间1" IS '进入时间1';
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间1" IS '退出时间1';
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称2" IS '重症监护室名称2';
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间2" IS '进入时间2';
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间2" IS '退出时间2';
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称3" IS '重症监护室名称3';
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间3" IS '进入时间3';
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间3" IS '退出时间3';
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称4" IS '重症监护室名称4';
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间4" IS '进入时间4';
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间4" IS '退出时间4';
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称5" IS '重症监护室名称5';
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间5" IS '进入时间5';
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间5" IS '退出时间5';
COMMENT ON COLUMN "drg"."t_drg_mr"."是否有出院31日内再住院计划" IS '是否有出院31日内再住院计划';
COMMENT ON COLUMN "drg"."t_drg_mr"."出院31天再住院计划目的" IS '出院31天再住院计划目的';
COMMENT ON COLUMN "drg"."t_drg_mr"."离院方式" IS '离院方式';
COMMENT ON COLUMN "drg"."t_drg_mr"."医嘱转院社区或乡镇卫生院名称" IS '医嘱转院社区或乡镇卫生院名称';
COMMENT ON COLUMN "drg"."t_drg_mr"."住院总费用" IS '住院总费用';
COMMENT ON COLUMN "drg"."t_drg_mr"."住院总费用其中自付金额" IS '住院总费用其中自付金额';
COMMENT ON COLUMN "drg"."t_drg_mr"."1.一般医疗服务费" IS 'HQMS: D11';
COMMENT ON COLUMN "drg"."t_drg_mr"."2.一般治疗操作费" IS 'HQMS: D12';
COMMENT ON COLUMN "drg"."t_drg_mr"."3.护理费" IS 'HQMS: D13';
COMMENT ON COLUMN "drg"."t_drg_mr"."4.综合医疗服务类其他费用" IS 'HQMS: D14';
COMMENT ON COLUMN "drg"."t_drg_mr"."5.病理诊断费" IS 'HQMS: D15';
COMMENT ON COLUMN "drg"."t_drg_mr"."6.实验室诊断费" IS 'HQMS: D16';
COMMENT ON COLUMN "drg"."t_drg_mr"."7.影像学诊断费" IS 'HQMS: D17';
COMMENT ON COLUMN "drg"."t_drg_mr"."8.临床诊断项目费" IS 'HQMS: D18';
COMMENT ON COLUMN "drg"."t_drg_mr"."9.非手术治疗项目费" IS 'HQMS: D19';
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：临床物理治疗费" IS '其中：临床物理治疗费';
COMMENT ON COLUMN "drg"."t_drg_mr"."10.手术治疗费" IS 'HQMS: D20';
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：麻醉费" IS '其中：麻醉费';
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：手术费" IS '其中：手术费';
COMMENT ON COLUMN "drg"."t_drg_mr"."11.康复费" IS 'HQMS: D21';
COMMENT ON COLUMN "drg"."t_drg_mr"."12.中医治疗费" IS 'HQMS: D22';
COMMENT ON COLUMN "drg"."t_drg_mr"."13.西药费" IS 'HQMS: D23';
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：抗菌药物费" IS '其中：抗菌药物费';
COMMENT ON COLUMN "drg"."t_drg_mr"."14.中成药费" IS 'HQMS: D24';
COMMENT ON COLUMN "drg"."t_drg_mr"."15.中草药费" IS 'HQMS: D25';
COMMENT ON COLUMN "drg"."t_drg_mr"."16.血费" IS 'HQMS: D26';
COMMENT ON COLUMN "drg"."t_drg_mr"."17.白蛋白类制品费" IS 'HQMS: D27';
COMMENT ON COLUMN "drg"."t_drg_mr"."18.球蛋白类制品费" IS 'HQMS: D28';
COMMENT ON COLUMN "drg"."t_drg_mr"."19.凝血因子类制品费" IS 'HQMS: D29';
COMMENT ON COLUMN "drg"."t_drg_mr"."20.细胞因子类制品费" IS 'HQMS: D30';
COMMENT ON COLUMN "drg"."t_drg_mr"."21.检查用一次性医用材料费" IS 'HQMS: D31';
COMMENT ON COLUMN "drg"."t_drg_mr"."22.治疗用一次性医用材料费" IS 'HQMS: D32';
COMMENT ON COLUMN "drg"."t_drg_mr"."23.手术用一次性医用材料费" IS 'HQMS: D33';
COMMENT ON COLUMN "drg"."t_drg_mr"."24.其他费：" IS 'HQMS: D34';
COMMENT ON COLUMN "drg"."t_drg_mr"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_mr"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_mr"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "drg"."t_drg_mr"."org_id" IS '所属机构ID';

--                                     -- 国考绩效监测指标定义表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_perf_ind" (
  id bigint NOT NULL DEFAULT nextval('drg.performance_indicator_id_seq'::regclass),
  indicator_no character varying(16) NOT NULL,
  indicator_code character varying(32) NOT NULL,
  indicator_name character varying(128) NOT NULL,
  is_national smallint NOT NULL DEFAULT 0,
  indicator_type character varying(16) NOT NULL DEFAULT 'quantitative'::character varying,
  unit character varying(32) NULL,
  orientation character varying(32) NULL,
  formula text NOT NULL,
  numerator_desc text NULL,
  denominator_desc text NULL,
  notes text NULL,
  data_source character varying(128) NULL,
  interpreter character varying(128) NULL,
  manual_version character varying(16) NOT NULL DEFAULT '2025'::character varying,
  sort_order integer NOT NULL DEFAULT 0,
  is_active smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT performance_indicator_indicator_code_key UNIQUE (indicator_code),
  CONSTRAINT performance_indicator_indicator_no_key UNIQUE (indicator_no)
);
COMMENT ON TABLE "drg"."t_drg_perf_ind" IS '国考绩效监测指标定义表';

COMMENT ON COLUMN "drg"."t_drg_perf_ind"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_no" IS '编码';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_code" IS 'indicator编码';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_name" IS 'indicator名称';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."is_national" IS '是否国考指标';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_type" IS 'indicator_type';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."unit" IS 'unit';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."orientation" IS 'orientation';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."formula" IS 'formula';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."numerator_desc" IS '描述';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."denominator_desc" IS '描述';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."notes" IS 'notes';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."data_source" IS 'data_source';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."interpreter" IS 'interpreter';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."manual_version" IS 'manual_version';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."sort_order" IS '排序序号';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."is_active" IS '是否启用';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 指标延伸/子项公式表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_perf_ind_ext" (
  id bigint NOT NULL DEFAULT nextval('drg.performance_indicator_ext_id_seq'::regclass),
  indicator_id bigint NOT NULL,
  ext_no character varying(16) NOT NULL,
  ext_name character varying(128) NOT NULL,
  ext_formula text NOT NULL,
  ext_unit character varying(32) NULL,
  ext_orientation character varying(32) NULL,
  ext_notes text NULL,
  sort_order integer NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT performance_indicator_ext_indicator_id_ext_no_key UNIQUE (indicator_id, ext_no)
);
COMMENT ON TABLE "drg"."t_drg_perf_ind_ext" IS '指标延伸/子项公式表';

COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."indicator_id" IS 'indicatorID';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_no" IS '编码';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_name" IS 'ext名称';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_formula" IS 'ext_formula';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_unit" IS 'ext_unit';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_orientation" IS 'ext_orientation';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_notes" IS 'ext_notes';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."sort_order" IS '排序序号';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 单病种目录表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_single_disease" (
  id bigint NOT NULL DEFAULT nextval('drg.single_disease_catalog_id_seq'::regclass),
  disease_code character varying(32) NOT NULL,
  disease_name character varying(128) NOT NULL,
  system_name character varying(64) NULL,
  keywords text NOT NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT single_disease_catalog_disease_code_key UNIQUE (disease_code)
);
COMMENT ON TABLE "drg"."t_drg_single_disease" IS '单病种目录表';

COMMENT ON COLUMN "drg"."t_drg_single_disease"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."disease_code" IS 'disease编码';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."disease_name" IS 'disease名称';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."system_name" IS 'system名称';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."keywords" IS 'keywords';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_single_disease"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 手术级别目录表
CREATE TABLE IF NOT EXISTS "drg"."t_drg_surgery_catalog" (
  id bigint NOT NULL DEFAULT nextval('drg.surgery_level_catalog_id_seq'::regclass),
  catalog_type character varying(32) NOT NULL,
  procedure_code character varying(32) NOT NULL,
  procedure_name character varying(256) NOT NULL,
  category character varying(16) NULL,
  level smallint NULL,
  is_minimally_invasive smallint NOT NULL DEFAULT 0,
  source_version character varying(32) NULL,
  manual_version character varying(16) NOT NULL DEFAULT '2025'::character varying,
  is_active smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT surgery_level_catalog_catalog_type_procedure_code_key UNIQUE (catalog_type, procedure_code)
);
COMMENT ON TABLE "drg"."t_drg_surgery_catalog" IS '手术级别目录表';

COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."id" IS '主键ID';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."catalog_type" IS 'catalog_type';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."procedure_code" IS 'procedure编码';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."procedure_name" IS 'procedure名称';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."category" IS '分类';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."level" IS '级别';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."is_minimally_invasive" IS 'is_minimally_invasive';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."source_version" IS 'source_version';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."manual_version" IS 'manual_version';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."is_active" IS '是否启用';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."created_at" IS '创建时间';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."updated_at" IS '更新时间';
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."is_deleted" IS '软删除：0正常 1删除';

--                                     
-- 补建 audit_log 分区主表（2026-08-17）：原 dump 缺失主表，三个分区被误 dump 为独立表；
-- 以下定义自真实库导出（PARTITION BY RANGE (created_at)）
CREATE TABLE IF NOT EXISTS "public"."audit_log" (
  id bigint NOT NULL DEFAULT nextval('public.audit_log_id_seq'::regclass),
  user_id bigint NOT NULL,
  user_name character varying(64) NOT NULL,
  user_role character varying(32) NULL,
  module character varying(32) NOT NULL,
  action character varying(16) NOT NULL,
  target_type character varying(32) NULL,
  target_id character varying(64) NULL,
  target_name character varying(128) NULL,
  before_data jsonb NULL,
  after_data jsonb NULL,
  request_url character varying(256) NULL,
  request_method character varying(8) NULL,
  request_ip character varying(45) NULL,
  user_agent character varying(256) NULL,
  result smallint NOT NULL,
  error_msg text NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);
CREATE TABLE IF NOT EXISTS "public"."audit_log_p202608" PARTITION OF "public"."audit_log" FOR VALUES FROM (MINVALUE) TO ('2026-09-01 00:00:00+08');

COMMENT ON COLUMN "public"."audit_log_p202608"."id" IS '主键ID';
COMMENT ON COLUMN "public"."audit_log_p202608"."user_id" IS 'userID';
COMMENT ON COLUMN "public"."audit_log_p202608"."user_name" IS 'user名称';
COMMENT ON COLUMN "public"."audit_log_p202608"."user_role" IS 'user_role';
COMMENT ON COLUMN "public"."audit_log_p202608"."module" IS 'module';
COMMENT ON COLUMN "public"."audit_log_p202608"."action" IS 'action';
COMMENT ON COLUMN "public"."audit_log_p202608"."target_type" IS 'target_type';
COMMENT ON COLUMN "public"."audit_log_p202608"."target_id" IS 'targetID';
COMMENT ON COLUMN "public"."audit_log_p202608"."target_name" IS 'target名称';
COMMENT ON COLUMN "public"."audit_log_p202608"."before_data" IS 'before_data';
COMMENT ON COLUMN "public"."audit_log_p202608"."after_data" IS 'after_data';
COMMENT ON COLUMN "public"."audit_log_p202608"."request_url" IS 'URL地址';
COMMENT ON COLUMN "public"."audit_log_p202608"."request_method" IS 'request_method';
COMMENT ON COLUMN "public"."audit_log_p202608"."request_ip" IS 'request_ip';
COMMENT ON COLUMN "public"."audit_log_p202608"."user_agent" IS 'user_agent';
COMMENT ON COLUMN "public"."audit_log_p202608"."result" IS 'result';
COMMENT ON COLUMN "public"."audit_log_p202608"."error_msg" IS 'error_msg';
COMMENT ON COLUMN "public"."audit_log_p202608"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."audit_log_p202608"."is_deleted" IS '软删除：0正常 1删除';

--                                     
CREATE TABLE IF NOT EXISTS "public"."audit_log_p202609" PARTITION OF "public"."audit_log" FOR VALUES FROM ('2026-09-01 00:00:00+08') TO ('2026-10-01 00:00:00+08');

COMMENT ON COLUMN "public"."audit_log_p202609"."id" IS '主键ID';
COMMENT ON COLUMN "public"."audit_log_p202609"."user_id" IS 'userID';
COMMENT ON COLUMN "public"."audit_log_p202609"."user_name" IS 'user名称';
COMMENT ON COLUMN "public"."audit_log_p202609"."user_role" IS 'user_role';
COMMENT ON COLUMN "public"."audit_log_p202609"."module" IS 'module';
COMMENT ON COLUMN "public"."audit_log_p202609"."action" IS 'action';
COMMENT ON COLUMN "public"."audit_log_p202609"."target_type" IS 'target_type';
COMMENT ON COLUMN "public"."audit_log_p202609"."target_id" IS 'targetID';
COMMENT ON COLUMN "public"."audit_log_p202609"."target_name" IS 'target名称';
COMMENT ON COLUMN "public"."audit_log_p202609"."before_data" IS 'before_data';
COMMENT ON COLUMN "public"."audit_log_p202609"."after_data" IS 'after_data';
COMMENT ON COLUMN "public"."audit_log_p202609"."request_url" IS 'URL地址';
COMMENT ON COLUMN "public"."audit_log_p202609"."request_method" IS 'request_method';
COMMENT ON COLUMN "public"."audit_log_p202609"."request_ip" IS 'request_ip';
COMMENT ON COLUMN "public"."audit_log_p202609"."user_agent" IS 'user_agent';
COMMENT ON COLUMN "public"."audit_log_p202609"."result" IS 'result';
COMMENT ON COLUMN "public"."audit_log_p202609"."error_msg" IS 'error_msg';
COMMENT ON COLUMN "public"."audit_log_p202609"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."audit_log_p202609"."is_deleted" IS '软删除：0正常 1删除';

--                                     
CREATE TABLE IF NOT EXISTS "public"."audit_log_pmax" PARTITION OF "public"."audit_log" DEFAULT;

COMMENT ON COLUMN "public"."audit_log_pmax"."id" IS '主键ID';
COMMENT ON COLUMN "public"."audit_log_pmax"."user_id" IS 'userID';
COMMENT ON COLUMN "public"."audit_log_pmax"."user_name" IS 'user名称';
COMMENT ON COLUMN "public"."audit_log_pmax"."user_role" IS 'user_role';
COMMENT ON COLUMN "public"."audit_log_pmax"."module" IS 'module';
COMMENT ON COLUMN "public"."audit_log_pmax"."action" IS 'action';
COMMENT ON COLUMN "public"."audit_log_pmax"."target_type" IS 'target_type';
COMMENT ON COLUMN "public"."audit_log_pmax"."target_id" IS 'targetID';
COMMENT ON COLUMN "public"."audit_log_pmax"."target_name" IS 'target名称';
COMMENT ON COLUMN "public"."audit_log_pmax"."before_data" IS 'before_data';
COMMENT ON COLUMN "public"."audit_log_pmax"."after_data" IS 'after_data';
COMMENT ON COLUMN "public"."audit_log_pmax"."request_url" IS 'URL地址';
COMMENT ON COLUMN "public"."audit_log_pmax"."request_method" IS 'request_method';
COMMENT ON COLUMN "public"."audit_log_pmax"."request_ip" IS 'request_ip';
COMMENT ON COLUMN "public"."audit_log_pmax"."user_agent" IS 'user_agent';
COMMENT ON COLUMN "public"."audit_log_pmax"."result" IS 'result';
COMMENT ON COLUMN "public"."audit_log_pmax"."error_msg" IS 'error_msg';
COMMENT ON COLUMN "public"."audit_log_pmax"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."audit_log_pmax"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 科室表（树形结构，parent_id自关联）
CREATE TABLE IF NOT EXISTS "public"."department" (
  id bigint NOT NULL DEFAULT nextval('department_id_seq'::regclass),
  dept_code character varying(32) NOT NULL,
  dept_name character varying(128) NOT NULL,
  parent_id bigint NULL,
  category character varying(32) NOT NULL DEFAULT 'clinical'::character varying,
  sort_order integer NOT NULL DEFAULT 0,
  contact_phone character varying(32) NULL,
  contact_person character varying(64) NULL,
  status smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT department_dept_code_key UNIQUE (dept_code)
);
COMMENT ON TABLE "public"."department" IS '科室表（树形结构，parent_id自关联）';

COMMENT ON COLUMN "public"."department"."id" IS '主键ID';
COMMENT ON COLUMN "public"."department"."dept_code" IS 'dept编码';
COMMENT ON COLUMN "public"."department"."dept_name" IS 'dept名称';
COMMENT ON COLUMN "public"."department"."parent_id" IS 'parentID';
COMMENT ON COLUMN "public"."department"."category" IS '分类';
COMMENT ON COLUMN "public"."department"."sort_order" IS '排序序号';
COMMENT ON COLUMN "public"."department"."contact_phone" IS 'contact_phone';
COMMENT ON COLUMN "public"."department"."contact_person" IS 'contact_person';
COMMENT ON COLUMN "public"."department"."status" IS '状态';
COMMENT ON COLUMN "public"."department"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."department"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."department"."created_by" IS '创建人ID';
COMMENT ON COLUMN "public"."department"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "public"."department"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "public"."department"."org_id" IS '所属机构ID';

--                                     
CREATE TABLE IF NOT EXISTS "public"."dict_item" (
  id bigint NOT NULL DEFAULT nextval('dict_item_id_seq'::regclass),
  dict_code character varying(64) NOT NULL,
  dict_value character varying(64) NOT NULL,
  dict_label character varying(128) NOT NULL,
  parent_code character varying(64) NULL,
  sort_order integer NOT NULL DEFAULT 0,
  is_active smallint NOT NULL DEFAULT 1,
  remark character varying(256) NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT dict_item_dict_code_dict_value_key UNIQUE (dict_code, dict_value)
);

COMMENT ON COLUMN "public"."dict_item"."id" IS '主键ID';
COMMENT ON COLUMN "public"."dict_item"."dict_code" IS 'dict编码';
COMMENT ON COLUMN "public"."dict_item"."dict_value" IS 'dict_value';
COMMENT ON COLUMN "public"."dict_item"."dict_label" IS 'dict_label';
COMMENT ON COLUMN "public"."dict_item"."parent_code" IS 'parent编码';
COMMENT ON COLUMN "public"."dict_item"."sort_order" IS '排序序号';
COMMENT ON COLUMN "public"."dict_item"."is_active" IS '是否启用';
COMMENT ON COLUMN "public"."dict_item"."remark" IS '备注';
COMMENT ON COLUMN "public"."dict_item"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."dict_item"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."dict_item"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 医疗机构表
CREATE TABLE IF NOT EXISTS "public"."institution" (
  id bigint NOT NULL DEFAULT nextval('institution_id_seq'::regclass),
  org_code character varying(32) NOT NULL,
  org_name character varying(128) NOT NULL,
  org_level character varying(32) NULL,
  org_type character varying(32) NOT NULL DEFAULT 'hospital'::character varying,
  bed_count integer NULL DEFAULT 0,
  contact_phone character varying(32) NULL,
  address character varying(256) NULL,
  logo_url character varying(256) NULL,
  status smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT institution_org_code_key UNIQUE (org_code)
);
COMMENT ON TABLE "public"."institution" IS '医疗机构表';

COMMENT ON COLUMN "public"."institution"."id" IS '主键ID';
COMMENT ON COLUMN "public"."institution"."org_code" IS 'org编码';
COMMENT ON COLUMN "public"."institution"."org_name" IS 'org名称';
COMMENT ON COLUMN "public"."institution"."org_level" IS 'org_level';
COMMENT ON COLUMN "public"."institution"."org_type" IS 'org_type';
COMMENT ON COLUMN "public"."institution"."bed_count" IS 'bed数量';
COMMENT ON COLUMN "public"."institution"."contact_phone" IS 'contact_phone';
COMMENT ON COLUMN "public"."institution"."address" IS 'address';
COMMENT ON COLUMN "public"."institution"."logo_url" IS 'URL地址';
COMMENT ON COLUMN "public"."institution"."status" IS '状态';
COMMENT ON COLUMN "public"."institution"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."institution"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."institution"."created_by" IS '创建人ID';
COMMENT ON COLUMN "public"."institution"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "public"."institution"."is_deleted" IS '软删除：0正常 1删除';

--                                     
CREATE TABLE IF NOT EXISTS "public"."sys_config" (
  id bigint NOT NULL DEFAULT nextval('sys_config_id_seq'::regclass),
  config_key character varying(64) NOT NULL,
  config_value text NOT NULL,
  category character varying(32) NOT NULL,
  description character varying(256) NULL,
  updated_by bigint NULL,
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT sys_config_config_key_key UNIQUE (config_key)
);

COMMENT ON COLUMN "public"."sys_config"."id" IS '主键ID';
COMMENT ON COLUMN "public"."sys_config"."config_key" IS 'config_key';
COMMENT ON COLUMN "public"."sys_config"."config_value" IS 'config_value';
COMMENT ON COLUMN "public"."sys_config"."category" IS '分类';
COMMENT ON COLUMN "public"."sys_config"."description" IS '描述';
COMMENT ON COLUMN "public"."sys_config"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "public"."sys_config"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."sys_config"."is_deleted" IS '软删除：0正常 1删除';

--                                     
CREATE TABLE IF NOT EXISTS "public"."sys_permission" (
  id bigint NOT NULL DEFAULT nextval('sys_permission_id_seq'::regclass),
  perm_code character varying(128) NOT NULL,
  perm_name character varying(128) NOT NULL,
  module character varying(32) NOT NULL,
  parent_id bigint NULL,
  sort_order integer NOT NULL DEFAULT 0,
  is_system smallint NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT sys_permission_perm_code_key UNIQUE (perm_code)
);

COMMENT ON COLUMN "public"."sys_permission"."id" IS '主键ID';
COMMENT ON COLUMN "public"."sys_permission"."perm_code" IS 'perm编码';
COMMENT ON COLUMN "public"."sys_permission"."perm_name" IS 'perm名称';
COMMENT ON COLUMN "public"."sys_permission"."module" IS 'module';
COMMENT ON COLUMN "public"."sys_permission"."parent_id" IS 'parentID';
COMMENT ON COLUMN "public"."sys_permission"."sort_order" IS '排序序号';
COMMENT ON COLUMN "public"."sys_permission"."is_system" IS '是否系统内置';
COMMENT ON COLUMN "public"."sys_permission"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."sys_permission"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."sys_permission"."is_deleted" IS '软删除：0正常 1删除';

--                                     
CREATE TABLE IF NOT EXISTS "public"."sys_role" (
  id bigint NOT NULL DEFAULT nextval('sys_role_id_seq'::regclass),
  role_code character varying(32) NOT NULL,
  role_name character varying(64) NOT NULL,
  description character varying(256) NULL,
  is_system smallint NOT NULL DEFAULT 0,
  level integer NOT NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT sys_role_role_code_key UNIQUE (role_code)
);

COMMENT ON COLUMN "public"."sys_role"."id" IS '主键ID';
COMMENT ON COLUMN "public"."sys_role"."role_code" IS 'role编码';
COMMENT ON COLUMN "public"."sys_role"."role_name" IS 'role名称';
COMMENT ON COLUMN "public"."sys_role"."description" IS '描述';
COMMENT ON COLUMN "public"."sys_role"."is_system" IS '是否系统内置';
COMMENT ON COLUMN "public"."sys_role"."level" IS '级别';
COMMENT ON COLUMN "public"."sys_role"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."sys_role"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."sys_role"."is_deleted" IS '软删除：0正常 1删除';

--                                     
CREATE TABLE IF NOT EXISTS "public"."sys_role_permission" (
  id bigint NOT NULL DEFAULT nextval('sys_role_permission_id_seq'::regclass),
  role_id bigint NOT NULL,
  perm_id bigint NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT sys_role_permission_role_id_perm_id_key UNIQUE (role_id, perm_id)
);

COMMENT ON COLUMN "public"."sys_role_permission"."id" IS '主键ID';
COMMENT ON COLUMN "public"."sys_role_permission"."role_id" IS 'roleID';
COMMENT ON COLUMN "public"."sys_role_permission"."perm_id" IS 'permID';

--                                     -- 系统登录用户表
CREATE TABLE IF NOT EXISTS "public"."sys_user" (
  id bigint NOT NULL DEFAULT nextval('sys_user_id_seq'::regclass),
  username character varying(64) NOT NULL,
  password_hash character varying(256) NOT NULL,
  real_name character varying(64) NOT NULL,
  phone_encrypted character varying(256) NULL,
  email character varying(128) NULL,
  id_card_encrypted character varying(256) NULL,
  role_id bigint NOT NULL,
  physician_id bigint NULL,
  dept_id bigint NULL,
  status smallint NOT NULL DEFAULT 1,
  last_login_at timestamp with time zone NULL,
  login_fail_count integer NOT NULL DEFAULT 0,
  locked_until timestamp with time zone NULL,
  password_expired_at timestamp with time zone NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  updated_by bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "public"."sys_user" IS '系统登录用户表';

COMMENT ON COLUMN "public"."sys_user"."id" IS '主键ID';
COMMENT ON COLUMN "public"."sys_user"."username" IS 'username';
COMMENT ON COLUMN "public"."sys_user"."password_hash" IS 'password_hash';
COMMENT ON COLUMN "public"."sys_user"."real_name" IS 'real名称';
COMMENT ON COLUMN "public"."sys_user"."phone_encrypted" IS '手机号(AES加密)';
COMMENT ON COLUMN "public"."sys_user"."email" IS 'email';
COMMENT ON COLUMN "public"."sys_user"."id_card_encrypted" IS '身份证号(AES加密)';
COMMENT ON COLUMN "public"."sys_user"."role_id" IS 'roleID';
COMMENT ON COLUMN "public"."sys_user"."physician_id" IS 'physicianID';
COMMENT ON COLUMN "public"."sys_user"."dept_id" IS 'deptID';
COMMENT ON COLUMN "public"."sys_user"."status" IS '状态';
COMMENT ON COLUMN "public"."sys_user"."last_login_at" IS '时间';
COMMENT ON COLUMN "public"."sys_user"."login_fail_count" IS 'login_fail数量';
COMMENT ON COLUMN "public"."sys_user"."locked_until" IS '锁定截止时间';
COMMENT ON COLUMN "public"."sys_user"."password_expired_at" IS '时间';
COMMENT ON COLUMN "public"."sys_user"."created_at" IS '创建时间';
COMMENT ON COLUMN "public"."sys_user"."updated_at" IS '更新时间';
COMMENT ON COLUMN "public"."sys_user"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "public"."sys_user"."org_id" IS '所属机构ID';
COMMENT ON COLUMN "public"."sys_user"."updated_by" IS '最后更新人ID';

--                                     
-- 修复（2026-08-17，migration 接入验证发现）：原 dump 语句引用序列但缺失 CREATE SEQUENCE，
-- 且 real 为非法精度语法；全新库从未成功执行过（旧环境被 IF NOT EXISTS 掩盖）
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_indicators_id_seq1;
CREATE TABLE IF NOT EXISTS "quota"."ph_assessment_indicators" (
  id integer NOT NULL DEFAULT nextval('quota.ph_assessment_indicators_id_seq1'::regclass),
  dimension text NOT NULL,
  indicator_code text NOT NULL,
  indicator_name text NOT NULL,
  unit text NULL,
  target_value text NULL,
  direction text NULL,
  is_national_monitor integer NULL DEFAULT 0,
  weight real NULL DEFAULT 1,
  sort_order integer NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  PRIMARY KEY (id)
);


--                                     
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_scores_id_seq1;
CREATE TABLE IF NOT EXISTS "quota"."ph_assessment_scores" (
  id integer NOT NULL DEFAULT nextval('quota.ph_assessment_scores_id_seq1'::regclass),
  indicator_id integer NOT NULL,
  current_value real NULL DEFAULT 0,
  score real NULL DEFAULT 0,
  max_score real NULL DEFAULT 100,
  national_avg real NULL DEFAULT 0,
  province_avg real NULL DEFAULT 0,
  rank_national integer NULL DEFAULT 0,
  rank_province integer NULL DEFAULT 0,
  trend text NULL DEFAULT '持平'::text,
  status text NULL DEFAULT '达标'::text,
  eval_period text NULL,
  data_source text NULL,
  remark text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  PRIMARY KEY (id)
);


--                                     -- 等级评审章节表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_acc_chap" (
  id bigint NOT NULL DEFAULT nextval('quota.accreditation_chapters_id_seq'::regclass),
  part integer NOT NULL,
  chapter_number character varying(16) NOT NULL,
  chapter_name character varying(128) NOT NULL,
  description text NULL,
  sort_order integer NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_acc_chap" IS '等级评审章节表';

COMMENT ON COLUMN "quota"."t_quota_acc_chap"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."part" IS 'part';
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."chapter_number" IS 'chapter_number';
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."chapter_name" IS 'chapter名称';
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."description" IS '描述';
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."sort_order" IS '排序序号';

--                                     -- 等级评审指标表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_acc_ind" (
  id bigint NOT NULL DEFAULT nextval('quota.accreditation_indicators_id_seq'::regclass),
  section_id bigint NOT NULL,
  indicator_code character varying(32) NOT NULL,
  indicator_name character varying(256) NOT NULL,
  category character varying(64) NULL,
  requirement text NULL,
  target_value text NULL,
  unit character varying(16) NULL,
  is_key smallint NULL DEFAULT 0,
  sort_order integer NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_acc_ind" IS '等级评审指标表';

COMMENT ON COLUMN "quota"."t_quota_acc_ind"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."section_id" IS 'sectionID';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."indicator_code" IS 'indicator编码';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."indicator_name" IS 'indicator名称';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."category" IS '分类';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."requirement" IS 'requirement';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."target_value" IS 'target_value';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."unit" IS 'unit';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."is_key" IS 'is_key';
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."sort_order" IS '排序序号';

--                                     -- 等级评审得分表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_acc_score" (
  id bigint NOT NULL DEFAULT nextval('quota.accreditation_scores_id_seq'::regclass),
  department_id bigint NULL,
  indicator_id bigint NOT NULL,
  score real NULL DEFAULT 0,
  max_score real NULL DEFAULT 100,
  compliance_rate real NULL DEFAULT 0,
  status character varying(16) NOT NULL DEFAULT '符合'::character varying,
  evaluator character varying(64) NULL,
  eval_date date NULL,
  evidence text NULL,
  issues text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  updated_by bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_acc_score" IS '等级评审得分表';

COMMENT ON COLUMN "quota"."t_quota_acc_score"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."department_id" IS 'departmentID';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."indicator_id" IS 'indicatorID';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."score" IS 'score';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."max_score" IS 'max_score';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."compliance_rate" IS 'compliance比例';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."status" IS '状态';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."evaluator" IS 'evaluator';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."eval_date" IS '时间';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."evidence" IS 'evidence';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."issues" IS 'issues';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "quota"."t_quota_acc_score"."updated_by" IS '最后更新人ID';

--                                     -- 等级评审节表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_acc_sec" (
  id bigint NOT NULL DEFAULT nextval('quota.accreditation_sections_id_seq'::regclass),
  chapter_id bigint NOT NULL,
  section_number character varying(16) NOT NULL,
  section_name character varying(128) NOT NULL,
  description text NULL,
  item_count integer NULL DEFAULT 0,
  sort_order integer NULL DEFAULT 0,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_acc_sec" IS '等级评审节表';

COMMENT ON COLUMN "quota"."t_quota_acc_sec"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."chapter_id" IS 'chapterID';
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."section_number" IS 'section_number';
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."section_name" IS 'section名称';
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."description" IS '描述';
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."item_count" IS 'item数量';
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."sort_order" IS '排序序号';

--                                     -- 病案首页质控记录表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_home_qc" (
  id bigint NOT NULL DEFAULT nextval('quota.homepage_qc_records_id_seq'::regclass),
  department_id bigint NOT NULL,
  patient_name character varying(64) NULL,
  record_id character varying(32) NULL,
  score real NULL DEFAULT 100,
  defect_count integer NULL DEFAULT 0,
  defects text NULL,
  qc_type character varying(32) NOT NULL,
  checker_id bigint NULL,
  check_date date NOT NULL,
  status character varying(8) NOT NULL DEFAULT '甲级'::character varying,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_home_qc" IS '病案首页质控记录表';

COMMENT ON COLUMN "quota"."t_quota_home_qc"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."department_id" IS 'departmentID';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."patient_name" IS 'patient名称';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."record_id" IS 'recordID';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."score" IS 'score';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."defect_count" IS 'defect数量';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."defects" IS 'defects';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."qc_type" IS 'qc_type';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."checker_id" IS 'checkerID';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."check_date" IS '时间';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."status" IS '状态';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "quota"."t_quota_home_qc"."org_id" IS '所属机构ID';

--                                     -- 质量指标配置表（16项）
CREATE TABLE IF NOT EXISTS "quota"."t_quota_metric" (
  id bigint NOT NULL DEFAULT nextval('quota.quality_metric_config_id_seq'::regclass),
  metric_code character varying(32) NOT NULL,
  metric_name character varying(128) NOT NULL,
  metric_group character varying(64) NOT NULL DEFAULT '住院质量'::character varying,
  definition text NULL,
  calculation_formula text NULL,
  data_source character varying(128) NULL DEFAULT 'hqms'::character varying,
  unit character varying(16) NOT NULL DEFAULT '%'::character varying,
  target_value numeric NULL,
  warning_low numeric NULL,
  warning_high numeric NULL,
  weight numeric NOT NULL DEFAULT 1.00,
  refresh_cycle character varying(16) NOT NULL DEFAULT 'monthly'::character varying,
  is_active smallint NOT NULL DEFAULT 1,
  sort_order integer NOT NULL DEFAULT 0,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT quality_metric_config_metric_code_key UNIQUE (metric_code)
);
COMMENT ON TABLE "quota"."t_quota_metric" IS '质量指标配置表（16项）';

COMMENT ON COLUMN "quota"."t_quota_metric"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_metric"."metric_code" IS 'metric编码';
COMMENT ON COLUMN "quota"."t_quota_metric"."metric_name" IS 'metric名称';
COMMENT ON COLUMN "quota"."t_quota_metric"."metric_group" IS 'metric_group';
COMMENT ON COLUMN "quota"."t_quota_metric"."definition" IS 'definition';
COMMENT ON COLUMN "quota"."t_quota_metric"."calculation_formula" IS 'calculation_formula';
COMMENT ON COLUMN "quota"."t_quota_metric"."data_source" IS 'data_source';
COMMENT ON COLUMN "quota"."t_quota_metric"."unit" IS 'unit';
COMMENT ON COLUMN "quota"."t_quota_metric"."target_value" IS 'target_value';
COMMENT ON COLUMN "quota"."t_quota_metric"."warning_low" IS 'warning_low';
COMMENT ON COLUMN "quota"."t_quota_metric"."warning_high" IS 'warning_high';
COMMENT ON COLUMN "quota"."t_quota_metric"."weight" IS 'weight';
COMMENT ON COLUMN "quota"."t_quota_metric"."refresh_cycle" IS 'refresh_cycle';
COMMENT ON COLUMN "quota"."t_quota_metric"."is_active" IS '是否启用';
COMMENT ON COLUMN "quota"."t_quota_metric"."sort_order" IS '排序序号';
COMMENT ON COLUMN "quota"."t_quota_metric"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_metric"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "quota"."t_quota_metric"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_metric"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_metric"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 指标实际值表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_metric_data" (
  id bigint NOT NULL DEFAULT nextval('quota.quality_metric_data_id_seq'::regclass),
  metric_id bigint NOT NULL,
  report_dept_id bigint NULL,
  report_period character varying(8) NOT NULL,
  actual_value numeric NULL,
  baseline_value numeric NULL,
  compare_result smallint NULL DEFAULT 0,
  data_source character varying(64) NULL,
  remark text NULL,
  created_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  updated_by bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_metric_data" IS '指标实际值表';

COMMENT ON COLUMN "quota"."t_quota_metric_data"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."metric_id" IS 'metricID';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."report_dept_id" IS 'report_deptID';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."report_period" IS 'report_period';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."actual_value" IS 'actual_value';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."baseline_value" IS 'baseline_value';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."compare_result" IS 'compare_result';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."data_source" IS 'data_source';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."remark" IS '备注';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "quota"."t_quota_metric_data"."updated_by" IS '最后更新人ID';

--                                     -- 指标目标值与达标阈值表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_metric_tgt" (
  id bigint NOT NULL DEFAULT nextval('quota.quality_metric_target_id_seq'::regclass),
  metric_id bigint NOT NULL,
  report_dept_id bigint NOT NULL,
  target_year smallint NOT NULL,
  target_value numeric NOT NULL,
  passing_threshold numeric NULL,
  excellent_threshold numeric NULL,
  created_by bigint NULL,
  updated_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT quality_metric_target_metric_id_report_dept_id_target_year_key UNIQUE (metric_id, report_dept_id, target_year)
);
COMMENT ON TABLE "quota"."t_quota_metric_tgt" IS '指标目标值与达标阈值表';

COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."metric_id" IS 'metricID';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."report_dept_id" IS 'report_deptID';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."target_year" IS 'target_year';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."target_value" IS 'target_value';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."passing_threshold" IS 'passing_threshold';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."excellent_threshold" IS 'excellent_threshold';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."is_deleted" IS '软删除：0正常 1删除';

--                                     -- 国考指标定义表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_ph_ind" (
  id integer NOT NULL DEFAULT nextval('quota.ph_assessment_indicators_id_seq'::regclass),
  dimension text NOT NULL,
  indicator_code text NOT NULL,
  indicator_name text NOT NULL,
  unit text NULL,
  target_value text NULL,
  direction text NULL,
  is_national_monitor integer NULL DEFAULT 0,
  weight real NULL DEFAULT 1,
  sort_order integer NULL DEFAULT 0,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_ph_ind" IS '国考指标定义表';

COMMENT ON COLUMN "quota"."t_quota_ph_ind"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."dimension" IS 'dimension';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."indicator_code" IS 'indicator编码';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."indicator_name" IS 'indicator名称';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."unit" IS 'unit';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."target_value" IS 'target_value';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."direction" IS 'direction';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."is_national_monitor" IS 'is_national_monitor';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."weight" IS 'weight';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."sort_order" IS '排序序号';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."updated_at" IS '更新时间';

--                                     -- 国考得分表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_ph_score" (
  id integer NOT NULL DEFAULT nextval('quota.ph_assessment_scores_id_seq'::regclass),
  indicator_id integer NOT NULL,
  current_value real NULL DEFAULT 0,
  score real NULL DEFAULT 0,
  max_score real NULL DEFAULT 100,
  national_avg real NULL DEFAULT 0,
  province_avg real NULL DEFAULT 0,
  rank_national integer NULL DEFAULT 0,
  rank_province integer NULL DEFAULT 0,
  trend text NULL DEFAULT '持平'::text,
  status text NULL DEFAULT '达标'::text,
  eval_period text NULL,
  data_source text NULL,
  remark text NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_ph_score" IS '国考得分表';

COMMENT ON COLUMN "quota"."t_quota_ph_score"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."indicator_id" IS 'indicatorID';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."current_value" IS 'current_value';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."score" IS 'score';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."max_score" IS 'max_score';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."national_avg" IS 'national_avg';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."province_avg" IS 'province_avg';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."rank_national" IS 'rank_national';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."rank_province" IS 'rank_province';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."trend" IS 'trend';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."status" IS '状态';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."eval_period" IS 'eval_period';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."data_source" IS 'data_source';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."remark" IS '备注';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_ph_score"."updated_at" IS '更新时间';

--                                     -- 质量指标数据表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_qc_data" (
  id bigint NOT NULL DEFAULT nextval('quota.quality_data_id_seq'::regclass),
  indicator_code character varying(32) NOT NULL,
  dept_id bigint NULL,
  period_start date NOT NULL,
  period_end date NOT NULL,
  value numeric NOT NULL,
  unit character varying(16) NULL,
  source_note text NULL,
  created_by bigint NULL,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT quality_data_indicator_code_dept_id_period_start_key UNIQUE (indicator_code, dept_id, period_start)
);
COMMENT ON TABLE "quota"."t_quota_qc_data" IS '质量指标数据表';

COMMENT ON COLUMN "quota"."t_quota_qc_data"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."indicator_code" IS 'indicator编码';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."dept_id" IS 'deptID';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."period_start" IS 'period_start';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."period_end" IS 'period_end';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."value" IS 'value';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."unit" IS 'unit';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."source_note" IS 'source_note';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "quota"."t_quota_qc_data"."org_id" IS '所属机构ID';

--                                     -- 质量指标定义表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_qc_ind" (
  id bigint NOT NULL DEFAULT nextval('quota.quality_indicator_id_seq'::regclass),
  indicator_code character varying(32) NOT NULL,
  indicator_name character varying(128) NOT NULL,
  category character varying(32) NOT NULL,
  formula text NOT NULL,
  data_source character varying(64) NULL,
  target_value numeric NULL,
  threshold_low numeric NULL,
  threshold_high numeric NULL,
  unit character varying(16) NULL,
  refresh_cycle character varying(16) NOT NULL DEFAULT 'monthly'::character varying,
  is_active smallint NOT NULL DEFAULT 1,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id),
  CONSTRAINT quality_indicator_indicator_code_key UNIQUE (indicator_code)
);
COMMENT ON TABLE "quota"."t_quota_qc_ind" IS '质量指标定义表';

COMMENT ON COLUMN "quota"."t_quota_qc_ind"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."indicator_code" IS 'indicator编码';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."indicator_name" IS 'indicator名称';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."category" IS '分类';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."formula" IS 'formula';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."data_source" IS 'data_source';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."target_value" IS 'target_value';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."threshold_low" IS 'threshold_low';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."threshold_high" IS 'threshold_high';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."unit" IS 'unit';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."refresh_cycle" IS 'refresh_cycle';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."is_active" IS '是否启用';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."org_id" IS '所属机构ID';

--                                     -- 病历内涵质控任务表
CREATE TABLE IF NOT EXISTS "quota"."t_quota_rec_qc" (
  id bigint NOT NULL DEFAULT nextval('quota.record_qc_tasks_id_seq'::regclass),
  department_id bigint NOT NULL,
  patient_name character varying(64) NULL,
  record_type character varying(32) NOT NULL,
  qc_type character varying(32) NOT NULL,
  score real NULL DEFAULT 100,
  diagnosis_logic real NULL DEFAULT 100,
  treatment_rationality real NULL DEFAULT 100,
  record_timeliness real NULL DEFAULT 100,
  logic_consistency real NULL DEFAULT 100,
  defect_count integer NULL DEFAULT 0,
  defects text NULL,
  qc_person_id bigint NULL,
  qc_date date NOT NULL,
  status character varying(16) NOT NULL DEFAULT '已完成'::character varying,
  created_at timestamp with time zone NULL DEFAULT now(),
  updated_at timestamp with time zone NULL DEFAULT now(),
  created_by bigint NOT NULL,
  updated_by bigint NULL,
  is_deleted smallint NULL DEFAULT 0,
  org_id bigint NULL,
  PRIMARY KEY (id)
);
COMMENT ON TABLE "quota"."t_quota_rec_qc" IS '病历内涵质控任务表';

COMMENT ON COLUMN "quota"."t_quota_rec_qc"."id" IS '主键ID';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."department_id" IS 'departmentID';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."patient_name" IS 'patient名称';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."record_type" IS 'record_type';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."qc_type" IS 'qc_type';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."score" IS 'score';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."diagnosis_logic" IS 'diagnosis_logic';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."treatment_rationality" IS 'treatment_rationality';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."record_timeliness" IS 'record_timeliness';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."logic_consistency" IS 'logic_consistency';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."defect_count" IS 'defect数量';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."defects" IS 'defects';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."qc_person_id" IS 'qc_personID';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."qc_date" IS '时间';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."status" IS '状态';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."created_at" IS '创建时间';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."updated_at" IS '更新时间';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."created_by" IS '创建人ID';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."updated_by" IS '最后更新人ID';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."is_deleted" IS '软删除：0正常 1删除';
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."org_id" IS '所属机构ID';

-- =============================================
-- =============================================
-- 第二步半：创建视图（依赖各 schema 表，先于索引区执行）
-- =============================================

-- 物化视图：质量指标月度趋势（owner: quota，基于 quota.t_quota_qc_data 预聚合）
-- 定义自真实库导出（2026-08-17）；空库初始化为空结果集
CREATE MATERIALIZED VIEW public.mv_quality_trend_monthly AS
 SELECT indicator_code,
    dept_id,
    date_trunc('month'::text, period_start::timestamp with time zone) AS month,
    avg(value) AS avg_value,
    max(value) AS max_value,
    min(value) AS min_value
   FROM quota.t_quota_qc_data qd
  WHERE is_deleted = 0
  GROUP BY indicator_code, dept_id, (date_trunc('month'::text, period_start::timestamp with time zone))
WITH DATA;

-- 普通视图：DRG 病案事实表（owner: bern-drg，清洗 t_drg_mr 原始字段）
CREATE OR REPLACE VIEW drg.medical_record_fact AS
 SELECT mr.id,
    mr."出院科别" AS dept_code,
    COALESCE(d.dept_name, ('科室'::text || mr."出院科别")::character varying)::character varying(128) AS dept_name,
    to_date(mr."出院时间", 'YYYY/MM/DD'::text) AS discharge_date,
    to_char(to_date(mr."出院时间", 'YYYY/MM/DD'::text)::timestamp with time zone, 'YYYY-MM'::text) AS month_key,
        CASE
            WHEN mr."实际住院（天）" ~ '^[0-9]+(\.[0-9]+)?$'::text THEN mr."实际住院（天）"::numeric
            ELSE NULL::numeric
        END AS los_days,
        CASE
            WHEN mr."住院总费用" ~ '^[0-9]+(\.[0-9]+)?$'::text THEN mr."住院总费用"::numeric
            ELSE NULL::numeric
        END AS total_cost,
        CASE
            WHEN mr."住院总费用其中自付金额" ~ '^[0-9]+(\.[0-9]+)?$'::text THEN mr."住院总费用其中自付金额"::numeric
            ELSE NULL::numeric
        END AS self_pay,
    mr."离院方式" AS discharge_way,
    mr."离院方式" = '5'::text AS is_death,
    mr."离院方式" = '4'::text AS is_noncompliant,
    NULLIF(mr."出院主要诊断编码", ''::text) AS dx_code,
    NULLIF(mr."出院主要诊断名称", ''::text) AS dx_name,
    NULLIF(mr."主要手术操作名称", ''::text) AS surgery_name,
    NULLIF(mr."主要手术操作编码", ''::text) AS surgery_code,
    NULLIF(mr."主要手术操作级别", '-'::text) AS surgery_level,
    COALESCE(mr."主要手术操作级别", '-'::text) <> '-'::text AS has_surgery,
    NULLIF(mr."医疗付费方式", ''::text) AS pay_way,
    NULLIF(mr."入院途径", ''::text) AS admission_way,
    NULLIF(mr."年龄（岁）", ''::text) AS age,
    NULLIF(mr."性别", ''::text) AS gender,
    NULLIF(mr."病案质量", ''::text) AS record_quality,
    NULLIF(mr."是否为日间手术", ''::text) AS day_surgery
   FROM drg.t_drg_mr mr
     LEFT JOIN drg.t_drg_dept_dict d ON d.dept_code::text = mr."出院科别" AND d.is_deleted = 0
  WHERE mr."出院时间" ~ '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'::text;

-- 第三步：创建索引
-- =============================================
CREATE INDEX idx_committee_code ON admin.t_admin_committee USING btree (committee_code);
CREATE INDEX idx_committee_type ON admin.t_admin_committee USING btree (committee_type, status);
CREATE INDEX idx_committee_meeting_committee ON admin.t_admin_committee_meet USING btree (committee_id, meeting_date DESC);
CREATE INDEX idx_committee_meeting_date ON admin.t_admin_committee_meet USING btree (meeting_date DESC);
CREATE INDEX idx_complaint_dept ON admin.t_admin_complaint USING btree (dept_id, status);
CREATE INDEX idx_complaint_no ON admin.t_admin_complaint USING btree (complaint_no);
CREATE INDEX idx_complaint_physician ON admin.t_admin_complaint USING btree (involved_physician_id, status);
CREATE INDEX idx_complaint_status ON admin.t_admin_complaint USING btree (status, created_at);
CREATE INDEX idx_transfer_complaint ON admin.t_admin_complaint_xfer USING btree (complaint_id);
CREATE INDEX idx_consult_applicant ON admin.t_admin_consult USING btree (applicant_id, status);
CREATE INDEX idx_consult_status ON admin.t_admin_consult USING btree (status, created_at);
CREATE INDEX idx_consult_type ON admin.t_admin_consult USING btree (type, status);
CREATE INDEX idx_consultation_org ON admin.t_admin_consult USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_core_system_code ON admin.t_admin_core_cfg USING btree (system_code, is_deleted);
CREATE INDEX idx_core_exec_config ON admin.t_admin_core_exec USING btree (system_config_id, is_deleted);
CREATE INDEX idx_core_exec_dept_date ON admin.t_admin_core_exec USING btree (exec_dept_id, exec_date DESC);
CREATE INDEX idx_core_exec_physician ON admin.t_admin_core_exec USING btree (exec_physician_id, exec_date DESC);
CREATE INDEX idx_cred_type_parent ON admin.t_admin_cred_type USING btree (parent_code, is_active);
CREATE INDEX idx_credential_apply_no ON admin.t_admin_credential USING btree (apply_no);
CREATE INDEX idx_credential_expiry ON admin.t_admin_credential USING btree (expiry_date, status) WHERE (is_deleted = 0);
CREATE INDEX idx_credential_org ON admin.t_admin_credential USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_credential_physician ON admin.t_admin_credential USING btree (physician_id, status);
CREATE INDEX idx_credential_type ON admin.t_admin_credential USING btree (credential_type, credential_subtype, status);
CREATE INDEX idx_drug_usage_category ON admin.t_admin_drug_usage USING btree (drug_category);
CREATE INDEX idx_drug_usage_dept ON admin.t_admin_drug_usage USING btree (department_id);
CREATE INDEX idx_drug_usage_month ON admin.t_admin_drug_usage USING btree (record_month);
CREATE INDEX idx_drug_usages_org ON admin.t_admin_drug_usage USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_incident_dept_type ON admin.t_admin_incident USING btree (dept_id, incident_type);
CREATE INDEX idx_incident_level_time ON admin.t_admin_incident USING btree (incident_level, occur_time);
CREATE INDEX idx_incident_report_org ON admin.t_admin_incident USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_incident_status ON admin.t_admin_incident USING btree (status, created_at);
CREATE INDEX idx_incident_invest_org ON admin.t_admin_incident_inv USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_investigation_report ON admin.t_admin_incident_inv USING btree (report_id);
CREATE INDEX idx_mdt_applicant ON admin.t_admin_mdt USING btree (applicant_id, status);
CREATE INDEX idx_mdt_apply_dept ON admin.t_admin_mdt USING btree (apply_dept_id, status);
CREATE INDEX idx_mdt_no ON admin.t_admin_mdt USING btree (mdt_no);
CREATE INDEX idx_mdt_status_time ON admin.t_admin_mdt USING btree (status, scheduled_time);
CREATE INDEX idx_mdt_member_consultation ON admin.t_admin_mdt_member USING btree (mdt_consultation_id);
CREATE INDEX idx_mdt_member_physician ON admin.t_admin_mdt_member USING btree (physician_id);
CREATE INDEX idx_medadmin_act ON admin.t_admin_mod_activities USING btree (module_id, department_id);
CREATE INDEX idx_medadmin_func ON admin.t_admin_mod_functions USING btree (module_id, sort_order);
CREATE INDEX idx_medadmin_module ON admin.t_admin_mod_modules USING btree (version, module_index);
CREATE INDEX idx_tech_apply_dept ON admin.t_admin_new_tech USING btree (dept_id, status);
CREATE INDEX idx_tech_apply_no ON admin.t_admin_new_tech USING btree (apply_no);
CREATE INDEX idx_tech_apply_physician ON admin.t_admin_new_tech USING btree (apply_physician_id, status);
CREATE INDEX idx_notice_org ON admin.t_admin_notice USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_notice_status ON admin.t_admin_notice USING btree (status, published_at);
CREATE INDEX idx_notice_type ON admin.t_admin_notice USING btree (notice_type, status);
CREATE INDEX idx_notice_read_user ON admin.t_admin_notice_read USING btree (user_id, notice_id);
CREATE INDEX idx_assess_period ON admin.t_admin_phys_assess USING btree (assessment_period, assessment_result);
CREATE INDEX idx_assess_physician ON admin.t_admin_phys_assess USING btree (physician_id, assessment_period);
CREATE INDEX idx_assess_type ON admin.t_admin_phys_assess USING btree (assessment_type);
CREATE INDEX idx_edu_physician ON admin.t_admin_phys_edu USING btree (physician_id);
CREATE INDEX idx_title_log_physician ON admin.t_admin_phys_title_log USING btree (physician_id);
CREATE INDEX idx_title_log_status ON admin.t_admin_phys_title_log USING btree (status, created_at);
CREATE INDEX idx_physician_code ON admin.t_admin_physician USING btree (physician_code);
CREATE INDEX idx_physician_dept_status ON admin.t_admin_physician USING btree (dept_id, status);
CREATE INDEX idx_physician_name ON admin.t_admin_physician USING btree (name);
CREATE INDEX idx_physician_org ON admin.t_admin_physician USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_physician_practitioner ON admin.t_admin_physician USING btree (practitioner_no);
CREATE INDEX idx_policy_category ON admin.t_admin_policy USING btree (category, is_active);
CREATE INDEX idx_policy_doc_org ON admin.t_admin_policy USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_policy_title ON admin.t_admin_policy USING btree (title);
CREATE INDEX idx_qc_alerts_created ON admin.t_admin_qc_alert USING btree (created_at DESC);
CREATE INDEX idx_qc_alerts_level ON admin.t_admin_qc_alert USING btree (level);
CREATE INDEX idx_qc_alerts_org ON admin.t_admin_qc_alert USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_qc_alerts_status ON admin.t_admin_qc_alert USING btree (status);
CREATE INDEX idx_residency_org ON admin.t_admin_residency USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_residency_physician ON admin.t_admin_residency USING btree (physician_id, status);
CREATE INDEX idx_risk_record_entity ON admin.t_admin_risk_alert USING btree (entity_type, entity_id);
CREATE INDEX idx_risk_record_level ON admin.t_admin_risk_alert USING btree (alert_level);
CREATE INDEX idx_risk_record_rule ON admin.t_admin_risk_alert USING btree (rule_id);
CREATE INDEX idx_risk_record_status ON admin.t_admin_risk_alert USING btree (status, created_at);
CREATE INDEX idx_risk_rule_active ON admin.t_admin_risk_rule USING btree (is_active, rule_category);
CREATE INDEX idx_risk_rule_code ON admin.t_admin_risk_rule USING btree (rule_code);
CREATE INDEX idx_rule_group ON admin.t_admin_rule_def USING btree (rule_group, status);
CREATE INDEX idx_rule_id ON admin.t_admin_rule_def USING btree (rule_id);
CREATE INDEX idx_schedule_date ON admin.t_admin_schedule USING btree (schedule_date, dept_id);
CREATE INDEX idx_schedule_org ON admin.t_admin_schedule USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_schedule_physician ON admin.t_admin_schedule USING btree (physician_id, schedule_date);
CREATE INDEX idx_supervision_plan_dept ON admin.t_admin_superv_plan USING gin (target_dept_ids);
CREATE INDEX idx_supervision_plan_org ON admin.t_admin_superv_plan USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_supervision_plan_type ON admin.t_admin_superv_plan USING btree (check_type, status);
CREATE INDEX idx_super_dept_date ON admin.t_admin_superv_rec USING btree (dept_id, check_date);
CREATE INDEX idx_super_physician ON admin.t_admin_superv_rec USING btree (physician_id, check_date);
CREATE INDEX idx_super_plan ON admin.t_admin_superv_rec USING btree (plan_id);
CREATE INDEX idx_super_status ON admin.t_admin_superv_rec USING btree (status, rectification_deadline) WHERE (is_deleted = 0);
CREATE INDEX idx_supervision_record_org ON admin.t_admin_superv_rec USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_surgery_date ON admin.t_admin_surg_rep USING btree (surgery_date, status);
CREATE INDEX idx_surgery_physician ON admin.t_admin_surg_rep USING btree (physician_id, status);
CREATE INDEX idx_surgery_report_org ON admin.t_admin_surg_rep USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_survey_code ON admin.t_admin_survey USING btree (survey_code);
CREATE INDEX idx_survey_status ON admin.t_admin_survey USING btree (status);
CREATE INDEX idx_survey_type_date ON admin.t_admin_survey USING btree (survey_type, start_date, end_date);
CREATE INDEX idx_response_dept ON admin.t_admin_survey_resp USING btree (respondent_dept_id);
CREATE INDEX idx_response_physician ON admin.t_admin_survey_resp USING btree (respondent_physician_id);
CREATE INDEX idx_response_survey ON admin.t_admin_survey_resp USING btree (survey_id);
CREATE INDEX idx_response_time ON admin.t_admin_survey_resp USING btree (submitted_at DESC);
CREATE INDEX idx_training_course_code ON admin.t_admin_train_course USING btree (course_code);
CREATE INDEX idx_training_course_dates ON admin.t_admin_train_course USING btree (start_date, end_date);
CREATE INDEX idx_training_course_type ON admin.t_admin_train_course USING btree (course_type, status);
CREATE INDEX idx_enrollment_course ON admin.t_admin_train_enroll USING btree (course_id);
CREATE INDEX idx_enrollment_physician ON admin.t_admin_train_enroll USING btree (physician_id);
CREATE INDEX idx_enrollment_status ON admin.t_admin_train_enroll USING btree (status);
CREATE INDEX idx_exam_enrollment ON admin.t_admin_train_exam USING btree (enrollment_id);
CREATE INDEX idx_exam_passed ON admin.t_admin_train_exam USING btree (passed, created_at);
CREATE INDEX idx_question_course ON admin.t_admin_train_q USING btree (course_id, is_deleted);
CREATE INDEX idx_question_type ON admin.t_admin_train_q USING btree (question_type, difficulty);
CREATE INDEX idx_virtue_dept_date ON admin.t_admin_virtue USING btree (dept_id, event_date);
CREATE INDEX idx_virtue_log_org ON admin.t_admin_virtue USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_virtue_physician ON admin.t_admin_virtue USING btree (physician_id, event_type);
CREATE INDEX idx_ward_rounds_date ON admin.t_admin_ward_round USING btree (round_date);
CREATE INDEX idx_ward_rounds_dept ON admin.t_admin_ward_round USING btree (department_id);
CREATE INDEX idx_ward_rounds_level ON admin.t_admin_ward_round USING btree (round_level);
CREATE INDEX idx_ward_rounds_org ON admin.t_admin_ward_round USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_drg_anomaly_record ON drg.t_drg_anomaly USING btree (record_id);
CREATE INDEX idx_drg_anomaly_severity ON drg.t_drg_anomaly USING btree (severity, status);
CREATE INDEX idx_drg_anomaly_type ON drg.t_drg_anomaly USING btree (anomaly_type, status);
CREATE INDEX idx_cn_drg_adrg ON drg.t_drg_cn_catalog USING btree (adrg_code, is_active);
CREATE INDEX idx_cn_drg_drg ON drg.t_drg_cn_catalog USING btree (drg_code, is_active);
CREATE INDEX idx_cn_drg_mdc ON drg.t_drg_cn_catalog USING btree (mdc_code, is_active);
CREATE INDEX idx_drg_analysis_drg ON drg.t_drg_group USING btree (drg_code, analysis_period DESC);
CREATE INDEX idx_drg_analysis_mdc ON drg.t_drg_group USING btree (mdc_code, analysis_period DESC);
CREATE INDEX idx_drg_analysis_period ON drg.t_drg_group USING btree (analysis_period DESC);
CREATE INDEX idx_t_drg_main_code ON drg.t_drg_main USING btree (drg_code);
CREATE INDEX idx_t_drg_main_record ON drg.t_drg_main USING btree (record_id);
CREATE INDEX idx_medical_record_dept_code ON drg.t_drg_mr USING btree ("出院科别") WHERE ("出院时间" ~ '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'::text);
CREATE INDEX idx_medical_record_discharge_time_pattern ON drg.t_drg_mr USING btree ("出院时间" text_pattern_ops) WHERE ("出院时间" ~ '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'::text);
CREATE INDEX idx_medical_record_org ON drg.t_drg_mr USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_medical_record_patient ON drg.t_drg_mr USING btree ("组织机构代码", "病案号", "住院次数");
CREATE INDEX idx_perf_indicator_sort ON drg.t_drg_perf_ind USING btree (sort_order, is_active);
CREATE INDEX idx_perf_indicator_type ON drg.t_drg_perf_ind USING btree (indicator_type, is_active);
CREATE INDEX idx_perf_ext_indicator ON drg.t_drg_perf_ind_ext USING btree (indicator_id);
CREATE INDEX idx_surg_catalog_code ON drg.t_drg_surgery_catalog USING btree (procedure_code, is_active);
CREATE INDEX idx_surg_catalog_type ON drg.t_drg_surgery_catalog USING btree (catalog_type, is_active);
CREATE INDEX idx_audit_after_gin ON ONLY public.audit_log USING gin (after_data);
CREATE INDEX idx_audit_module_time ON ONLY public.audit_log USING btree (module, created_at);
CREATE INDEX idx_audit_target ON ONLY public.audit_log USING btree (target_type, target_id);
CREATE INDEX idx_audit_user_time ON ONLY public.audit_log USING btree (user_id, created_at);
CREATE INDEX audit_log_p202608_after_data_idx ON public.audit_log_p202608 USING gin (after_data);
CREATE INDEX audit_log_p202608_module_created_at_idx ON public.audit_log_p202608 USING btree (module, created_at);
CREATE INDEX audit_log_p202608_target_type_target_id_idx ON public.audit_log_p202608 USING btree (target_type, target_id);
CREATE INDEX audit_log_p202608_user_id_created_at_idx ON public.audit_log_p202608 USING btree (user_id, created_at);
CREATE INDEX audit_log_p202609_after_data_idx ON public.audit_log_p202609 USING gin (after_data);
CREATE INDEX audit_log_p202609_module_created_at_idx ON public.audit_log_p202609 USING btree (module, created_at);
CREATE INDEX audit_log_p202609_target_type_target_id_idx ON public.audit_log_p202609 USING btree (target_type, target_id);
CREATE INDEX audit_log_p202609_user_id_created_at_idx ON public.audit_log_p202609 USING btree (user_id, created_at);
CREATE INDEX audit_log_pmax_after_data_idx ON public.audit_log_pmax USING gin (after_data);
CREATE INDEX audit_log_pmax_module_created_at_idx ON public.audit_log_pmax USING btree (module, created_at);
CREATE INDEX audit_log_pmax_target_type_target_id_idx ON public.audit_log_pmax USING btree (target_type, target_id);
CREATE INDEX audit_log_pmax_user_id_created_at_idx ON public.audit_log_pmax USING btree (user_id, created_at);
CREATE INDEX idx_department_org ON public.department USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_dept_category ON public.department USING btree (category, status);
CREATE INDEX idx_dept_code ON public.department USING btree (dept_code);
CREATE INDEX idx_dept_parent ON public.department USING btree (parent_id);
CREATE INDEX idx_dict_code ON public.dict_item USING btree (dict_code, is_active);
CREATE INDEX idx_institution_code ON public.institution USING btree (org_code);
CREATE INDEX idx_institution_status ON public.institution USING btree (status, is_deleted);
CREATE UNIQUE INDEX idx_mv_quality_trend_unique ON public.mv_quality_trend_monthly USING btree (indicator_code, dept_id, month);
CREATE INDEX idx_sys_perm_code ON public.sys_permission USING btree (perm_code);
CREATE INDEX idx_sys_perm_module ON public.sys_permission USING btree (module);
CREATE INDEX idx_sys_role_code ON public.sys_role USING btree (role_code);
CREATE INDEX idx_role_perm_role ON public.sys_role_permission USING btree (role_id);
CREATE INDEX idx_sys_user_dept ON public.sys_user USING btree (dept_id);
CREATE INDEX idx_sys_user_org ON public.sys_user USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_sys_user_role ON public.sys_user USING btree (role_id);
CREATE INDEX idx_sys_user_status ON public.sys_user USING btree (status);
CREATE INDEX idx_sys_user_username ON public.sys_user USING btree (username);
CREATE UNIQUE INDEX uk_sys_user_username_active ON public.sys_user USING btree (username) WHERE (is_deleted = 0);
CREATE UNIQUE INDEX ph_assessment_indicators_pkey1 ON quota.ph_assessment_indicators USING btree (id);
CREATE UNIQUE INDEX ph_assessment_scores_pkey1 ON quota.ph_assessment_scores USING btree (id);
CREATE INDEX idx_accred_chapter ON quota.t_quota_acc_chap USING btree (part, sort_order);
CREATE INDEX idx_accred_indicator ON quota.t_quota_acc_ind USING btree (section_id, is_key);
CREATE INDEX idx_accred_score ON quota.t_quota_acc_score USING btree (indicator_id, status);
CREATE INDEX idx_accred_section ON quota.t_quota_acc_sec USING btree (chapter_id, sort_order);
CREATE INDEX idx_homepage_qc_date ON quota.t_quota_home_qc USING btree (check_date);
CREATE INDEX idx_homepage_qc_dept ON quota.t_quota_home_qc USING btree (department_id);
CREATE INDEX idx_homepage_qc_org ON quota.t_quota_home_qc USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_homepage_qc_status ON quota.t_quota_home_qc USING btree (status);
CREATE INDEX idx_metric_config_code ON quota.t_quota_metric USING btree (metric_code);
CREATE INDEX idx_metric_config_group ON quota.t_quota_metric USING btree (metric_group, is_active);
CREATE INDEX idx_metric_config_sort ON quota.t_quota_metric USING btree (sort_order);
CREATE INDEX idx_metric_data_dept_period ON quota.t_quota_metric_data USING btree (report_dept_id, report_period DESC);
CREATE INDEX idx_metric_data_metric ON quota.t_quota_metric_data USING btree (metric_id);
CREATE INDEX idx_metric_data_period ON quota.t_quota_metric_data USING btree (report_period DESC);
CREATE INDEX idx_metric_target_dept ON quota.t_quota_metric_tgt USING btree (report_dept_id, target_year DESC);
CREATE INDEX idx_metric_target_metric ON quota.t_quota_metric_tgt USING btree (metric_id, target_year);
CREATE INDEX idx_ph_assessment_indicators_dim ON quota.t_quota_ph_ind USING btree (dimension);
CREATE INDEX idx_ph_assessment_scores_indicator ON quota.t_quota_ph_score USING btree (indicator_id);
CREATE INDEX idx_quality_data_dept ON quota.t_quota_qc_data USING btree (dept_id, indicator_code, period_start);
CREATE INDEX idx_quality_data_indicator ON quota.t_quota_qc_data USING btree (indicator_code, period_start DESC);
CREATE INDEX idx_quality_data_org ON quota.t_quota_qc_data USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_quality_indicator_category ON quota.t_quota_qc_ind USING btree (category, is_active);
CREATE INDEX idx_quality_indicator_org ON quota.t_quota_qc_ind USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_record_qc_date ON quota.t_quota_rec_qc USING btree (qc_date);
CREATE INDEX idx_record_qc_dept ON quota.t_quota_rec_qc USING btree (department_id);
CREATE INDEX idx_record_qc_org ON quota.t_quota_rec_qc USING btree (org_id) WHERE (org_id IS NOT NULL);
CREATE INDEX idx_record_qc_qctype ON quota.t_quota_rec_qc USING btree (qc_type);
CREATE INDEX idx_record_qc_status ON quota.t_quota_rec_qc USING btree (status);

-- =============================================
-- 第四步：创建审计触发器函数
-- =============================================

-- 补齐平台函数（2026-08-17）：fn_auto_updated_at / fn_auto_audit_log 被触发器引用
-- 但定义缺失（仅存在于真实库与设计稿，dump 时遗漏）；以下定义自真实库导出
CREATE OR REPLACE FUNCTION public.fn_auto_updated_at()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_auto_audit_log()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
DECLARE
    v_module VARCHAR(32);
BEGIN
    v_module := COALESCE(TG_ARGV[0], TG_TABLE_NAME);
    INSERT INTO audit_log (
        user_id, user_name, user_role, module,
        action, target_type, target_id, target_name,
        before_data, after_data,
        request_url, request_method, request_ip, user_agent,
        result, error_msg, created_at, is_deleted
    )
    VALUES (
        0, 'system', NULL, v_module,
        CASE WHEN TG_OP = 'INSERT' THEN 'CREATE'
             WHEN TG_OP = 'UPDATE' THEN 'UPDATE'
             WHEN TG_OP = 'DELETE' THEN 'DELETE'
        END,
        TG_TABLE_NAME,
        CASE WHEN TG_OP != 'DELETE' THEN COALESCE(NEW.id::TEXT, '')
             ELSE COALESCE(OLD.id::TEXT, '')
        END,
        NULL,
        CASE WHEN TG_OP != 'DELETE' THEN to_jsonb(NEW) ELSE NULL END,
        CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE NULL END,
        NULL, NULL, NULL, NULL,
        1, NULL, NOW(), 0
    );
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_audit_trigger()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_user_id_str TEXT := current_setting('app.user_id', TRUE);
    v_user_id   BIGINT;
    v_user_name VARCHAR(64) := current_setting('app.user_name', TRUE);
    v_module    VARCHAR(32) := current_setting('app.module', TRUE);
    v_target_name VARCHAR(128);
    v_row JSONB;
BEGIN
    -- 解析用户ID（空字符串或 NULL 时记为 system）
    v_user_id := NULLIF(v_user_id_str, '')::BIGINT;
    IF v_user_id IS NULL THEN
        v_user_id := 0;
        v_user_name := COALESCE(v_user_name, 'system');
    END IF;
    v_module := COALESCE(v_module, TG_TABLE_NAME);

    -- 通过 to_jsonb 取目标名称字段（兼容所有表，避免直接字段访问报错）
    v_row := CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END;
    v_target_name := COALESCE(
        v_row->>'name',
        v_row->>'dept_name',
        v_row->>'real_name',
        v_row->>'role_name',
        v_row->>'username',
        v_row->>'physician_code',
        v_row->>'id'
    );

    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_log (user_id, user_name, user_role, module, action, target_type, target_id,
                               target_name, after_data, result)
        VALUES (v_user_id, v_user_name, NULL, v_module, 'CREATE',
                TG_TABLE_NAME, NEW.id::TEXT, v_target_name,
                to_jsonb(NEW), 1);
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit_log (user_id, user_name, user_role, module, action, target_type, target_id,
                               target_name, before_data, after_data, result)
        VALUES (v_user_id, v_user_name, NULL, v_module, 'UPDATE',
                TG_TABLE_NAME, NEW.id::TEXT, v_target_name,
                to_jsonb(OLD), to_jsonb(NEW), 1);
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (user_id, user_name, user_role, module, action, target_type, target_id,
                               target_name, before_data, result)
        VALUES (v_user_id, v_user_name, NULL, v_module, 'DELETE',
                TG_TABLE_NAME, OLD.id::TEXT, v_target_name,
                to_jsonb(OLD), 1);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$function$;

-- =============================================
-- =============================================
-- 第四步半：业务函数（定义自真实库导出 2026-08-17；编号生成 + 状态变更）
-- =============================================
-- 业务编号序列（fn_generate_* 函数依赖；幂等创建，已有环境不重置）
CREATE SEQUENCE IF NOT EXISTS public.seq_consultation_no START 1;
CREATE SEQUENCE IF NOT EXISTS public.seq_credential_no START 1;
CREATE SEQUENCE IF NOT EXISTS public.seq_incident_no START 1;
CREATE SEQUENCE IF NOT EXISTS public.seq_mdt_no START 1;
CREATE SEQUENCE IF NOT EXISTS public.seq_surgery_report_no START 1;

-- 医师状态变更（带离职校验；owner: administration 域，public 共享）
CREATE OR REPLACE FUNCTION public.fn_change_physician_status(p_physician_id bigint, p_new_status smallint, p_operator_id bigint, p_reason character varying DEFAULT NULL::character varying)
 RETURNS boolean
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_old_status SMALLINT;
BEGIN
    SELECT status INTO v_old_status
    FROM physician
    WHERE id = p_physician_id AND is_deleted = 0 FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION '医师不存在: %', p_physician_id;
    END IF;

    IF v_old_status = 2 AND p_new_status = 1 THEN
        RAISE EXCEPTION '离职医师不可直接变更为在职';
    END IF;

    UPDATE physician
    SET status = p_new_status,
        leave_date = CASE WHEN p_new_status IN (2, 3) THEN CURRENT_DATE ELSE leave_date END,
        updated_at = NOW(),
        updated_by = p_operator_id
    WHERE id = p_physician_id;

    IF p_new_status IN (2, 3, 4) THEN
        RAISE NOTICE '医师 % 状态变更为 %, 需同步撤销资质（第2轮实现）', p_physician_id, p_new_status;
    END IF;

    RETURN TRUE;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_consult_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_consultation_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'CON-' || v_date_str || '-' || v_seq;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_credential_no(p_credential_type character varying)
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_type_prefix VARCHAR(8);
    v_date_str    VARCHAR(8);
    v_seq         VARCHAR(6);
    v_no          VARCHAR(32);
BEGIN
    v_type_prefix := CASE p_credential_type
        WHEN 'prescription'            THEN 'PRS'
        WHEN 'prescription_antibiotic' THEN 'PRA'
        WHEN 'prescription_narcotic'   THEN 'PRN'
        WHEN 'prescription_special'    THEN 'PSP'
        WHEN 'surgery'                 THEN 'SRG'
        WHEN 'surgery_level_1'         THEN 'SR1'
        WHEN 'surgery_level_2'         THEN 'SR2'
        WHEN 'surgery_level_3'         THEN 'SR3'
        WHEN 'surgery_level_4'         THEN 'SR4'
        WHEN 'tech_access'             THEN 'TEC'
        ELSE 'GEN'
    END;
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_credential_no')::TEXT), 6, '0')
    INTO v_seq;
    v_no := 'CRD-' || v_type_prefix || '-' || v_date_str || '-' || v_seq;
    RETURN v_no;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_incident_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
    v_no       VARCHAR(32);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_incident_no')::TEXT), 4, '0') INTO v_seq;
    v_no := 'INC-' || v_date_str || '-' || v_seq;
    RETURN v_no;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_mdt_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_mdt_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'MDT-' || v_date_str || '-' || v_seq;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_physician_code()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_year_str VARCHAR(4);
    v_seq INTEGER;
    v_code VARCHAR(32);
BEGIN
    v_year_str := TO_CHAR(CURRENT_DATE, 'YYYY');
    SELECT COALESCE(MAX(SUBSTRING(physician_code FROM 10)::INTEGER), 0)
    INTO v_seq
    FROM physician
    WHERE physician_code LIKE 'PHY-' || v_year_str || '-%'
      AND is_deleted = 0;
    v_code := 'PHY-' || v_year_str || '-' || LPAD((v_seq + 1)::TEXT, 4, '0');
    RETURN v_code;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_surgery_report_no()
 RETURNS character varying
 LANGUAGE plpgsql
 SECURITY DEFINER
AS $function$
DECLARE
    v_date_str VARCHAR(8);
    v_seq      VARCHAR(4);
BEGIN
    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');
    SELECT LPAD((NEXTVAL('seq_surgery_report_no')::TEXT), 4, '0') INTO v_seq;
    RETURN 'SRG-' || v_date_str || '-' || v_seq;
END;
$function$;

CREATE OR REPLACE FUNCTION public.fn_generate_survey_code()
 RETURNS text
 LANGUAGE plpgsql
AS $function$ BEGIN RETURN 'SAT' || TO_CHAR(NOW(), 'YYYYMMDDHH24MISS') || LPAD((NEXTVAL('satisfaction_survey_id_seq'))::text, 4, '0'); END;$function$;

-- 第五步：附加审计触发器到各业务表
-- =============================================
CREATE TRIGGER trg_audit_consultation AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_consult FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_consultation_updated_at BEFORE UPDATE ON admin.t_admin_consult FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_credential_type AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_cred_type FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_credential_type_updated_at BEFORE UPDATE ON admin.t_admin_cred_type FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_credential AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_credential FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_credential_updated_at BEFORE UPDATE ON admin.t_admin_credential FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_drug_usage AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_drug_usage FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_drug_usage_updated_at BEFORE UPDATE ON admin.t_admin_drug_usage FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_incident_report AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_incident FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_incident_report_updated_at BEFORE UPDATE ON admin.t_admin_incident FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_incident_investigation_updated_at BEFORE UPDATE ON admin.t_admin_incident_inv FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_medadmin AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_mod_activities FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_audit_notice AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_notice FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_notice_updated_at BEFORE UPDATE ON admin.t_admin_notice FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_physician_education AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_phys_edu FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_physician_education_updated_at BEFORE UPDATE ON admin.t_admin_phys_edu FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_physician_title_log AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_phys_title_log FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_physician_title_log_updated_at BEFORE UPDATE ON admin.t_admin_phys_title_log FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_physician AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_physician FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_physician_updated_at BEFORE UPDATE ON admin.t_admin_physician FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_policy_doc AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_policy FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_policy_doc_updated_at BEFORE UPDATE ON admin.t_admin_policy FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_qc_alerts AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_qc_alert FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_audit_residency_total AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_residency FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_residency_total_updated_at BEFORE UPDATE ON admin.t_admin_residency FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_schedule AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_schedule FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_schedule_updated_at BEFORE UPDATE ON admin.t_admin_schedule FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_supervision_plan AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_superv_plan FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_supervision_plan_updated_at BEFORE UPDATE ON admin.t_admin_superv_plan FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_supervision_record AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_superv_rec FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_supervision_record_updated_at BEFORE UPDATE ON admin.t_admin_superv_rec FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_surgery_report AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_surg_rep FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_surgery_report_updated_at BEFORE UPDATE ON admin.t_admin_surg_rep FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_virtue_log AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_virtue FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_audit_ward_rounds AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_ward_round FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_ward_rounds_updated_at BEFORE UPDATE ON admin.t_admin_ward_round FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_cn_drg_catalog AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_cn_catalog FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_cn_drg_catalog_updated_at BEFORE UPDATE ON drg.t_drg_cn_catalog FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_medical_dept_dict AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_dept_dict FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_medical_dept_dict_updated_at BEFORE UPDATE ON drg.t_drg_dept_dict FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_hqms_field_mapping AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_hqms_map FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_hqms_field_mapping_updated_at BEFORE UPDATE ON drg.t_drg_hqms_map FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_medical_record AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_mr FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_medical_record_updated_at BEFORE UPDATE ON drg.t_drg_mr FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_performance_indicator AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_perf_ind FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_performance_indicator_updated_at BEFORE UPDATE ON drg.t_drg_perf_ind FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_performance_indicator_ext AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_perf_ind_ext FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_performance_indicator_ext_updated_at BEFORE UPDATE ON drg.t_drg_perf_ind_ext FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_single_disease_catalog AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_single_disease FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_single_disease_catalog_updated_at BEFORE UPDATE ON drg.t_drg_single_disease FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_surgery_level_catalog AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_surgery_catalog FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_surgery_level_catalog_updated_at BEFORE UPDATE ON drg.t_drg_surgery_catalog FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_department AFTER INSERT OR DELETE OR UPDATE ON public.department FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_department_updated_at BEFORE UPDATE ON public.department FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_dict_item AFTER INSERT OR DELETE OR UPDATE ON public.dict_item FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('dict_item');
CREATE TRIGGER trg_dict_item_updated_at BEFORE UPDATE ON public.dict_item FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_institution AFTER INSERT OR DELETE OR UPDATE ON public.institution FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_institution_updated_at BEFORE UPDATE ON public.institution FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_sys_config AFTER INSERT OR DELETE OR UPDATE ON public.sys_config FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('sys_config');
CREATE TRIGGER trg_sys_config_updated_at BEFORE UPDATE ON public.sys_config FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_sys_permission_updated_at BEFORE UPDATE ON public.sys_permission FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_sys_role AFTER INSERT OR DELETE OR UPDATE ON public.sys_role FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_sys_role_updated_at BEFORE UPDATE ON public.sys_role FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_sys_user AFTER INSERT OR DELETE OR UPDATE ON public.sys_user FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_sys_user_updated_at BEFORE UPDATE ON public.sys_user FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_accred_updated_at BEFORE UPDATE ON quota.t_quota_acc_score FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_accred AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_acc_score FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_audit_homepage_qc AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_home_qc FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_homepage_qc_updated_at BEFORE UPDATE ON quota.t_quota_home_qc FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_quality_data AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_qc_data FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_quality_data_updated_at BEFORE UPDATE ON quota.t_quota_qc_data FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_quality_indicator AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_qc_ind FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_quality_indicator_updated_at BEFORE UPDATE ON quota.t_quota_qc_ind FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
CREATE TRIGGER trg_audit_record_qc AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_rec_qc FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER trg_record_qc_updated_at BEFORE UPDATE ON quota.t_quota_rec_qc FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

COMMIT;

-- 初始化完成