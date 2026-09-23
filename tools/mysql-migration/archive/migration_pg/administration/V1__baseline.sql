-- administration 服务 baseline（V1）
-- 来源：docs/数据库初始化脚本.sql 按归属拆分（约定文档第 2 节）
-- 已部署环境首次接入：使用 migration.run(..., baseline_version=1) 登记，不重复执行

-- schema admin
-- =============================================
-- 第一步：创建 Schema
-- =============================================
CREATE SCHEMA IF NOT EXISTS admin AUTHORIZATION med_admin;

-- sequence admin.committee_id_seq
-- 补建序列（2026-08-17）：原 dump 引用 nextval 但缺失 CREATE SEQUENCE 的全部序列，
-- 空库首次执行必需；无前缀序列统一建在 public（与引用处 search_path 解析一致）
CREATE SEQUENCE IF NOT EXISTS admin.committee_id_seq;

-- sequence admin.committee_meeting_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.committee_meeting_id_seq;

-- sequence admin.complaint_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.complaint_id_seq;

-- sequence admin.complaint_transfer_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.complaint_transfer_id_seq;

-- sequence admin.consultation_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.consultation_id_seq;

-- sequence admin.core_system_config_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.core_system_config_id_seq;

-- sequence admin.core_system_execution_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.core_system_execution_id_seq;

-- sequence admin.credential_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.credential_id_seq;

-- sequence admin.credential_type_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.credential_type_id_seq;

-- sequence admin.drug_usages_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.drug_usages_id_seq;

-- sequence admin.incident_investigation_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.incident_investigation_id_seq;

-- sequence admin.incident_report_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.incident_report_id_seq;

-- sequence admin.mdt_consultation_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.mdt_consultation_id_seq;

-- sequence admin.mdt_consultation_member_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.mdt_consultation_member_id_seq;

-- sequence admin.medical_admin_activities_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.medical_admin_activities_id_seq;

-- sequence admin.medical_admin_functions_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.medical_admin_functions_id_seq;

-- sequence admin.medical_admin_modules_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.medical_admin_modules_id_seq;

-- sequence admin.new_technology_apply_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.new_technology_apply_id_seq;

-- sequence admin.notice_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.notice_id_seq;

-- sequence admin.notice_read_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.notice_read_id_seq;

-- sequence admin.physician_assessment_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.physician_assessment_id_seq;

-- sequence admin.physician_education_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.physician_education_id_seq;

-- sequence admin.physician_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.physician_id_seq;

-- sequence admin.physician_title_log_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.physician_title_log_id_seq;

-- sequence admin.policy_doc_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.policy_doc_id_seq;

-- sequence admin.qc_alerts_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.qc_alerts_id_seq;

-- sequence admin.residency_total_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.residency_total_id_seq;

-- sequence admin.risk_alert_record_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.risk_alert_record_id_seq;

-- sequence admin.risk_alert_rule_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.risk_alert_rule_id_seq;

-- sequence admin.rule_definition_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.rule_definition_id_seq;

-- sequence admin.satisfaction_response_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.satisfaction_response_id_seq;

-- sequence admin.satisfaction_survey_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.satisfaction_survey_id_seq;

-- sequence admin.schedule_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.schedule_id_seq;

-- sequence admin.supervision_plan_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.supervision_plan_id_seq;

-- sequence admin.supervision_record_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.supervision_record_id_seq;

-- sequence admin.surgery_report_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.surgery_report_id_seq;

-- sequence admin.training_course_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.training_course_id_seq;

-- sequence admin.training_enrollment_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.training_enrollment_id_seq;

-- sequence admin.training_exam_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.training_exam_id_seq;

-- sequence admin.training_question_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.training_question_id_seq;

-- sequence admin.virtue_log_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.virtue_log_id_seq;

-- sequence admin.ward_rounds_id_seq
CREATE SEQUENCE IF NOT EXISTS admin.ward_rounds_id_seq;

-- table admin.t_admin_committee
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

-- comment admin.t_admin_committee
COMMENT ON TABLE "admin"."t_admin_committee" IS '委员会信息表';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."id" IS '主键ID';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."committee_code" IS 'committee编码';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."committee_name" IS 'committee名称';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."committee_type" IS 'committee_type';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."description" IS '描述';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."chair_id" IS 'chairID';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."members" IS 'members';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."meeting_cycle" IS 'meeting_cycle';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."quorum_count" IS 'quorum数量';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."status" IS '状态';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."created_by" IS '创建人ID';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."created_at" IS '创建时间';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."updated_at" IS '更新时间';

-- comment admin.t_admin_committee
COMMENT ON COLUMN "admin"."t_admin_committee"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_committee_meet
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

-- comment admin.t_admin_committee_meet
COMMENT ON TABLE "admin"."t_admin_committee_meet" IS '委员会会议记录表';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."id" IS '主键ID';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."committee_id" IS 'committeeID';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."meeting_no" IS '编码';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."meeting_date" IS '时间';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."meeting_type" IS 'meeting_type';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."agenda" IS 'agenda';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."attendees" IS 'attendees';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."decisions" IS 'decisions';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."vote_result" IS 'vote_result';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."minutes_url" IS 'URL地址';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."status" IS '状态';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."created_by" IS '创建人ID';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."created_at" IS '创建时间';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."updated_at" IS '更新时间';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."title" IS 'title';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."location" IS 'location';

-- comment admin.t_admin_committee_meet
COMMENT ON COLUMN "admin"."t_admin_committee_meet"."minutes" IS 'minutes';

-- table admin.t_admin_complaint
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

-- comment admin.t_admin_complaint
COMMENT ON TABLE "admin"."t_admin_complaint" IS '医疗纠纷投诉主表';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."id" IS '主键ID';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."complaint_no" IS '编码';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."title" IS 'title';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."complainant_name" IS 'complainant名称';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."complainant_phone_encrypted" IS 'complainant_phone_encrypted';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."patient_name" IS 'patient名称';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."patient_id_card_encrypted" IS 'patient_id_card_encrypted';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."dept_id" IS 'deptID';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."involved_physician_id" IS 'involved_physicianID';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."complaint_type" IS 'complaint_type';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."severity_level" IS 'severity_level';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."description" IS '描述';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."status" IS '状态';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."handler_id" IS 'handlerID';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."assigned_at" IS '时间';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."resolved_at" IS '时间';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."result_summary" IS 'result_summary';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."created_by" IS '创建人ID';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."created_at" IS '创建时间';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."updated_at" IS '更新时间';

-- comment admin.t_admin_complaint
COMMENT ON COLUMN "admin"."t_admin_complaint"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_complaint_xfer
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

-- comment admin.t_admin_complaint_xfer
COMMENT ON TABLE "admin"."t_admin_complaint_xfer" IS '投诉转办记录表';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."id" IS '主键ID';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."complaint_id" IS 'complaintID';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."from_dept_id" IS 'from_deptID';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."to_dept_id" IS 'to_deptID';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."to_handler_id" IS 'to_handlerID';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."reason" IS 'reason';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."transferred_by" IS 'transferred_by';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."transferred_at" IS '时间';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."created_by" IS '创建人ID';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."created_at" IS '创建时间';

-- comment admin.t_admin_complaint_xfer
COMMENT ON COLUMN "admin"."t_admin_complaint_xfer"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_consult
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

-- comment admin.t_admin_consult
COMMENT ON TABLE "admin"."t_admin_consult" IS '会诊管理表';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."id" IS '主键ID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_no" IS '编码';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."type" IS '类型';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."apply_dept_id" IS 'apply_deptID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."applicant_id" IS 'applicantID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."target_dept_id" IS 'target_deptID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."target_physician_id" IS 'target_physicianID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_reason" IS 'consult_reason';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_type" IS 'consult_type';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."required_time" IS '时间';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."status" IS '状态';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."approve_comment" IS 'approve_comment';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."consulted_at" IS '时间';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."consult_opinion" IS 'consult_opinion';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."sms_notified" IS 'sms_notified';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."created_by" IS '创建人ID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."created_at" IS '创建时间';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."updated_at" IS '更新时间';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_consult
COMMENT ON COLUMN "admin"."t_admin_consult"."org_id" IS '所属机构ID';

-- table admin.t_admin_core_cfg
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

-- comment admin.t_admin_core_cfg
COMMENT ON TABLE "admin"."t_admin_core_cfg" IS '核心制度配置表（18项）';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."id" IS '主键ID';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."system_code" IS 'system编码';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."system_name" IS 'system名称';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."category" IS '分类';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."description" IS '描述';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."check_items" IS 'check_items';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."required_fields" IS 'required_fields';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."sort_order" IS '排序序号';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."is_active" IS '是否启用';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."created_by" IS '创建人ID';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."created_at" IS '创建时间';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."updated_at" IS '更新时间';

-- comment admin.t_admin_core_cfg
COMMENT ON COLUMN "admin"."t_admin_core_cfg"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_core_exec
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

-- comment admin.t_admin_core_exec
COMMENT ON TABLE "admin"."t_admin_core_exec" IS '核心制度执行记录表';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."id" IS '主键ID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."system_config_id" IS 'system_configID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_dept_id" IS 'exec_deptID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_physician_id" IS 'exec_physicianID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_date" IS '时间';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."exec_content" IS 'exec_content';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."related_case_no" IS '编码';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."check_result" IS 'check_result';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."checker_id" IS 'checkerID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."check_comment" IS 'check_comment';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."check_date" IS '时间';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."created_by" IS '创建人ID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."created_at" IS '创建时间';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."updated_at" IS '更新时间';

-- comment admin.t_admin_core_exec
COMMENT ON COLUMN "admin"."t_admin_core_exec"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_cred_type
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

-- comment admin.t_admin_cred_type
COMMENT ON TABLE "admin"."t_admin_cred_type" IS '资质类型配置表';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."id" IS '主键ID';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."type_code" IS 'type编码';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."type_name" IS 'type名称';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."parent_code" IS 'parent编码';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."required_title" IS 'required_title';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."need_training" IS 'need_training';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."training_doc" IS 'training_doc';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."validity_years" IS 'validity_years';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."auto_expire" IS 'auto_expire';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."sort_order" IS '排序序号';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."is_active" IS '是否启用';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."created_at" IS '创建时间';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."updated_at" IS '更新时间';

-- comment admin.t_admin_cred_type
COMMENT ON COLUMN "admin"."t_admin_cred_type"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_credential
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

-- comment admin.t_admin_credential
COMMENT ON TABLE "admin"."t_admin_credential" IS '资质授权记录表';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."id" IS '主键ID';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."apply_no" IS '编码';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."physician_id" IS 'physicianID';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."credential_type" IS 'credential_type';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."credential_subtype" IS 'credential_subtype';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."scope" IS 'scope';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."status" IS '状态';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."apply_date" IS '时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."effective_date" IS '时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."expiry_date" IS '时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."approved_by" IS 'approved_by';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."approved_at" IS '时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."approve_comment" IS 'approve_comment';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."revoked_reason" IS 'revoked_reason';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."revoked_at" IS '时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."certificate_file" IS 'certificate_file';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."workflow_instance_id" IS 'workflow_instanceID';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."created_by" IS '创建人ID';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."created_at" IS '创建时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."updated_at" IS '更新时间';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_credential
COMMENT ON COLUMN "admin"."t_admin_credential"."org_id" IS '所属机构ID';

-- table admin.t_admin_drug_usage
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

-- comment admin.t_admin_drug_usage
COMMENT ON TABLE "admin"."t_admin_drug_usage" IS '合理用药统计表';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."id" IS '主键ID';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."department_id" IS 'departmentID';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."drug_category" IS 'drug_category';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."usage_rate" IS 'usage比例';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."ddd_value" IS 'ddd_value';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."audit_count" IS 'audit数量';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."unreasonable_count" IS 'unreasonable数量';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."record_month" IS 'record_month';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."status" IS '状态';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."created_at" IS '创建时间';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."updated_at" IS '更新时间';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."created_by" IS '创建人ID';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_drug_usage
COMMENT ON COLUMN "admin"."t_admin_drug_usage"."org_id" IS '所属机构ID';

-- table admin.t_admin_incident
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

-- comment admin.t_admin_incident
COMMENT ON TABLE "admin"."t_admin_incident" IS '不良事件上报表';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."id" IS '主键ID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."report_no" IS '编码';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."reporter_id" IS 'reporterID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."physician_id" IS 'physicianID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."dept_id" IS 'deptID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."incident_type" IS 'incident_type';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."incident_level" IS 'incident_level';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."occur_time" IS '时间';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."description" IS '描述';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."patient_influence" IS 'patient_influence';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."immediate_measure" IS 'immediate_measure';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."status" IS '状态';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."investigator_id" IS 'investigatorID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."investigation_result" IS 'investigation_result';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."root_cause" IS 'root_cause';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."rectification_plan" IS 'rectification_plan';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."rectified_at" IS '时间';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."is_anonymous" IS 'is_anonymous';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."created_by" IS '创建人ID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."created_at" IS '创建时间';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."updated_at" IS '更新时间';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_incident
COMMENT ON COLUMN "admin"."t_admin_incident"."org_id" IS '所属机构ID';

-- table admin.t_admin_incident_inv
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

-- comment admin.t_admin_incident_inv
COMMENT ON TABLE "admin"."t_admin_incident_inv" IS '不良事件调查表';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."id" IS '主键ID';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."report_id" IS 'reportID';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."investigator_id" IS 'investigatorID';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."investigation_date" IS '时间';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."investigation_result" IS 'investigation_result';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."root_cause_analysis" IS 'root_cause_analysis';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."rectification_plan" IS 'rectification_plan';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."rectification_deadline" IS 'rectification_deadline';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."status" IS '状态';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."created_at" IS '创建时间';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."updated_at" IS '更新时间';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_incident_inv
COMMENT ON COLUMN "admin"."t_admin_incident_inv"."org_id" IS '所属机构ID';

-- table admin.t_admin_mdt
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

-- comment admin.t_admin_mdt
COMMENT ON TABLE "admin"."t_admin_mdt" IS 'MDT会诊主表';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."id" IS '主键ID';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."mdt_no" IS '编码';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."title" IS 'title';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."apply_dept_id" IS 'apply_deptID';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."applicant_id" IS 'applicantID';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."disease_diag" IS 'disease_diag';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."chief_complaint" IS 'chief_complaint';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."consult_purpose" IS 'consult_purpose';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."required_departments" IS 'required_departments';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."scheduled_time" IS '时间';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."actual_time" IS '时间';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."location" IS 'location';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."status" IS '状态';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."conclusion" IS 'conclusion';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."follow_up_plan" IS 'follow_up_plan';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."created_by" IS '创建人ID';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."created_at" IS '创建时间';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."updated_at" IS '更新时间';

-- comment admin.t_admin_mdt
COMMENT ON COLUMN "admin"."t_admin_mdt"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_mdt_member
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

-- comment admin.t_admin_mdt_member
COMMENT ON TABLE "admin"."t_admin_mdt_member" IS 'MDT参与人员表';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."id" IS '主键ID';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."mdt_consultation_id" IS 'mdt_consultationID';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."physician_id" IS 'physicianID';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."dept_id" IS 'deptID';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."role" IS 'role';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."opinions" IS 'opinions';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."confirmed_at" IS '时间';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."created_at" IS '创建时间';

-- comment admin.t_admin_mdt_member
COMMENT ON COLUMN "admin"."t_admin_mdt_member"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_mod_activities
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

-- comment admin.t_admin_mod_activities
COMMENT ON TABLE "admin"."t_admin_mod_activities" IS '医务管理活动记录表';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."id" IS '主键ID';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."module_id" IS 'moduleID';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."department_id" IS 'departmentID';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."activity_type" IS 'activity_type';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."title" IS 'title';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."description" IS '描述';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."status" IS '状态';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."priority" IS 'priority';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."responsible_person" IS 'responsible_person';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."created_date" IS '时间';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."due_date" IS '时间';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."completed_date" IS '时间';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."created_by" IS '创建人ID';

-- comment admin.t_admin_mod_activities
COMMENT ON COLUMN "admin"."t_admin_mod_activities"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_mod_functions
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

-- comment admin.t_admin_mod_functions
COMMENT ON TABLE "admin"."t_admin_mod_functions" IS '医务管理功能子项表';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."id" IS '主键ID';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."module_id" IS 'moduleID';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."function_name" IS 'function名称';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."sub_function_name" IS 'sub_function名称';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."quote" IS 'quote';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."is_yunnan_first" IS 'is_yunnan_first';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."is_required" IS '是否必须';

-- comment admin.t_admin_mod_functions
COMMENT ON COLUMN "admin"."t_admin_mod_functions"."sort_order" IS '排序序号';

-- table admin.t_admin_mod_modules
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

-- comment admin.t_admin_mod_modules
COMMENT ON TABLE "admin"."t_admin_mod_modules" IS '医务管理模块清单表';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."id" IS '主键ID';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."version" IS 'version';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."module_index" IS 'module_index';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."module_name" IS 'module名称';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."module_quote" IS 'module_quote';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."is_required" IS '是否必须';

-- comment admin.t_admin_mod_modules
COMMENT ON COLUMN "admin"."t_admin_mod_modules"."sort_order" IS '排序序号';

-- table admin.t_admin_new_tech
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

-- comment admin.t_admin_new_tech
COMMENT ON TABLE "admin"."t_admin_new_tech" IS '新技术准入申请表';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."id" IS '主键ID';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."apply_no" IS '编码';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."title" IS 'title';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."apply_physician_id" IS 'apply_physicianID';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."dept_id" IS 'deptID';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."tech_category" IS 'tech_category';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."tech_description" IS 'tech_description';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."literature_ref" IS 'literature_ref';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."risk_assessment" IS 'risk_assessment';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."expected_benefit" IS 'expected_benefit';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."committee_opinion" IS 'committee_opinion';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."status" IS '状态';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."reject_reason" IS 'reject_reason';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."approved_by" IS 'approved_by';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."approved_at" IS '时间';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."created_by" IS '创建人ID';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."created_at" IS '创建时间';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."updated_at" IS '更新时间';

-- comment admin.t_admin_new_tech
COMMENT ON COLUMN "admin"."t_admin_new_tech"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_notice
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

-- comment admin.t_admin_notice
COMMENT ON TABLE "admin"."t_admin_notice" IS '通知公告表';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."id" IS '主键ID';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."title" IS 'title';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."content" IS '内容';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."notice_type" IS 'notice_type';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."target_scope" IS 'target_scope';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."target_dept_ids" IS 'target_dept_ids';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."target_role_codes" IS 'target_role_codes';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."publisher_id" IS 'publisherID';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."published_at" IS '时间';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."status" IS '状态';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."expire_date" IS '时间';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."read_count" IS 'read数量';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."created_by" IS '创建人ID';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."created_at" IS '创建时间';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."updated_at" IS '更新时间';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_notice
COMMENT ON COLUMN "admin"."t_admin_notice"."org_id" IS '所属机构ID';

-- table admin.t_admin_notice_read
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

-- comment admin.t_admin_notice_read
COMMENT ON TABLE "admin"."t_admin_notice_read" IS '通知已阅记录表';

-- comment admin.t_admin_notice_read
COMMENT ON COLUMN "admin"."t_admin_notice_read"."id" IS '主键ID';

-- comment admin.t_admin_notice_read
COMMENT ON COLUMN "admin"."t_admin_notice_read"."notice_id" IS 'noticeID';

-- comment admin.t_admin_notice_read
COMMENT ON COLUMN "admin"."t_admin_notice_read"."user_id" IS 'userID';

-- comment admin.t_admin_notice_read
COMMENT ON COLUMN "admin"."t_admin_notice_read"."read_at" IS '时间';

-- comment admin.t_admin_notice_read
COMMENT ON COLUMN "admin"."t_admin_notice_read"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_phys_assess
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

-- comment admin.t_admin_phys_assess
COMMENT ON TABLE "admin"."t_admin_phys_assess" IS '医师考核记录表';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."id" IS '主键ID';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."physician_id" IS 'physicianID';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessment_period" IS 'assessment_period';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessment_type" IS 'assessment_type';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."clinical_skills" IS 'clinical_skills';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."medical_quality" IS 'medical_quality';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."teaching_score" IS 'teaching_score';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."research_score" IS 'research_score';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."ethics_score" IS 'ethics_score';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."overall_score" IS 'overall_score';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessment_result" IS 'assessment_result';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."comment" IS 'comment';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessor_id" IS 'assessorID';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."assessed_at" IS '时间';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."created_by" IS '创建人ID';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."created_at" IS '创建时间';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."updated_at" IS '更新时间';

-- comment admin.t_admin_phys_assess
COMMENT ON COLUMN "admin"."t_admin_phys_assess"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_phys_edu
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

-- comment admin.t_admin_phys_edu
COMMENT ON TABLE "admin"."t_admin_phys_edu" IS '医师教育经历表';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."id" IS '主键ID';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."physician_id" IS 'physicianID';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."education_level" IS 'education_level';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."school" IS 'school';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."major" IS 'major';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."degree" IS 'degree';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."start_date" IS '时间';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."graduate_date" IS '时间';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."is_primary" IS '是否主记录';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."created_at" IS '创建时间';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."updated_at" IS '更新时间';

-- comment admin.t_admin_phys_edu
COMMENT ON COLUMN "admin"."t_admin_phys_edu"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_phys_title_log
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

-- comment admin.t_admin_phys_title_log
COMMENT ON TABLE "admin"."t_admin_phys_title_log" IS '医师职称变更记录表';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."id" IS '主键ID';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."physician_id" IS 'physicianID';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."old_title_code" IS 'old_title编码';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."old_title_name" IS 'old_title名称';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."new_title_code" IS 'new_title编码';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."new_title_name" IS 'new_title名称';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."change_reason" IS 'change_reason';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."approved_by" IS 'approved_by';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."approved_at" IS '时间';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."workflow_instance_id" IS 'workflow_instanceID';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."status" IS '状态';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."created_at" IS '创建时间';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."updated_at" IS '更新时间';

-- comment admin.t_admin_phys_title_log
COMMENT ON COLUMN "admin"."t_admin_phys_title_log"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_physician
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

-- comment admin.t_admin_physician
COMMENT ON TABLE "admin"."t_admin_physician" IS '医师档案表';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."id" IS '主键ID';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."physician_code" IS 'physician编码';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."practitioner_no" IS '编码';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."name" IS 'name';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."gender" IS 'gender';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."birth_date" IS '时间';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."id_card_encrypted" IS '身份证号(AES加密)';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."phone_encrypted" IS '手机号(AES加密)';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."dept_id" IS 'deptID';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."title_code" IS 'title编码';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."title_name" IS 'title名称';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."practice_category" IS 'practice_category';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."practice_scope" IS 'practice_scope';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."practice_location" IS 'practice_location';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."photo_url" IS 'URL地址';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."status" IS '状态';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."hire_date" IS '时间';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."leave_date" IS '时间';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."created_at" IS '创建时间';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."updated_at" IS '更新时间';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."created_by" IS '创建人ID';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_physician
COMMENT ON COLUMN "admin"."t_admin_physician"."org_id" IS '所属机构ID';

-- table admin.t_admin_policy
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

-- comment admin.t_admin_policy
COMMENT ON TABLE "admin"."t_admin_policy" IS '制度文档管理表';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."id" IS '主键ID';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."doc_code" IS 'doc编码';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."category" IS '分类';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."title" IS 'title';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."version" IS 'version';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."content" IS '内容';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."file_path" IS 'file_path';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."publish_date" IS '时间';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."expire_date" IS '时间';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."is_active" IS '是否启用';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."publisher_id" IS 'publisherID';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."created_by" IS '创建人ID';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."created_at" IS '创建时间';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."updated_at" IS '更新时间';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_policy
COMMENT ON COLUMN "admin"."t_admin_policy"."org_id" IS '所属机构ID';

-- table admin.t_admin_qc_alert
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

-- comment admin.t_admin_qc_alert
COMMENT ON TABLE "admin"."t_admin_qc_alert" IS '质控预警表';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."id" IS '主键ID';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."department_id" IS 'departmentID';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."indicator_id" IS 'indicatorID';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."level" IS '级别';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."title" IS 'title';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."message" IS 'message';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."status" IS '状态';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."handler" IS 'handler';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."handled_at" IS '时间';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."created_at" IS '创建时间';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."created_by" IS '创建人ID';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_qc_alert
COMMENT ON COLUMN "admin"."t_admin_qc_alert"."org_id" IS '所属机构ID';

-- table admin.t_admin_residency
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

-- comment admin.t_admin_residency
COMMENT ON TABLE "admin"."t_admin_residency" IS '住院总医师申请表';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."id" IS '主键ID';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."physician_id" IS 'physicianID';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."dept_id" IS 'deptID';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."start_date" IS '时间';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."end_date" IS '时间';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."status" IS '状态';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."approve_comment" IS 'approve_comment';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."approved_by" IS 'approved_by';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."approved_at" IS '时间';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."created_by" IS '创建人ID';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."created_at" IS '创建时间';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."updated_at" IS '更新时间';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_residency
COMMENT ON COLUMN "admin"."t_admin_residency"."org_id" IS '所属机构ID';

-- table admin.t_admin_risk_alert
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

-- comment admin.t_admin_risk_alert
COMMENT ON TABLE "admin"."t_admin_risk_alert" IS '风险预警记录表';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."id" IS '主键ID';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."rule_id" IS 'ruleID';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."triggered_by" IS 'triggered_by';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."entity_type" IS 'entity_type';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."entity_id" IS 'entityID';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."alert_level" IS 'alert_level';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."alert_message" IS 'alert_message';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."status" IS '状态';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."handled_by" IS 'handled_by';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."handled_at" IS '时间';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."handle_note" IS 'handle_note';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."created_at" IS '创建时间';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."updated_at" IS '更新时间';

-- comment admin.t_admin_risk_alert
COMMENT ON COLUMN "admin"."t_admin_risk_alert"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_risk_rule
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

-- comment admin.t_admin_risk_rule
COMMENT ON TABLE "admin"."t_admin_risk_rule" IS '风险预警规则表';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."id" IS '主键ID';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."rule_code" IS 'rule编码';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."rule_name" IS 'rule名称';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."rule_category" IS 'rule_category';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."trigger_condition" IS 'trigger_condition';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."alert_level" IS 'alert_level';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."notify_roles" IS 'notify_roles';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."is_active" IS '是否启用';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."created_by" IS '创建人ID';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."created_at" IS '创建时间';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."updated_at" IS '更新时间';

-- comment admin.t_admin_risk_rule
COMMENT ON COLUMN "admin"."t_admin_risk_rule"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_rule_def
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

-- comment admin.t_admin_rule_def
COMMENT ON TABLE "admin"."t_admin_rule_def" IS '规则引擎定义表';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."id" IS '主键ID';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_id" IS 'ruleID';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_name" IS 'rule名称';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_group" IS 'rule_group';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."description" IS '描述';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."priority" IS 'priority';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."status" IS '状态';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."rule_config" IS 'rule_config';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."version" IS 'version';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."effective_date" IS '时间';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."expiry_date" IS '时间';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."created_at" IS '创建时间';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."updated_at" IS '更新时间';

-- comment admin.t_admin_rule_def
COMMENT ON COLUMN "admin"."t_admin_rule_def"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_schedule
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

-- comment admin.t_admin_schedule
COMMENT ON TABLE "admin"."t_admin_schedule" IS '医师排班表';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."id" IS '主键ID';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."physician_id" IS 'physicianID';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."dept_id" IS 'deptID';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."schedule_date" IS '时间';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."shift_type" IS 'shift_type';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."status" IS '状态';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."substitute_id" IS 'substituteID';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."remark" IS '备注';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."created_by" IS '创建人ID';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."created_at" IS '创建时间';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."updated_at" IS '更新时间';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_schedule
COMMENT ON COLUMN "admin"."t_admin_schedule"."org_id" IS '所属机构ID';

-- table admin.t_admin_superv_plan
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

-- comment admin.t_admin_superv_plan
COMMENT ON TABLE "admin"."t_admin_superv_plan" IS '督导计划表';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."id" IS '主键ID';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."plan_name" IS 'plan名称';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."check_type" IS 'check_type';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."frequency" IS 'frequency';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."start_date" IS '时间';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."end_date" IS '时间';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."target_dept_ids" IS 'target_dept_ids';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."inspector_ids" IS 'inspector_ids';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."status" IS '状态';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."created_by" IS '创建人ID';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."created_at" IS '创建时间';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."updated_at" IS '更新时间';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_superv_plan
COMMENT ON COLUMN "admin"."t_admin_superv_plan"."org_id" IS '所属机构ID';

-- table admin.t_admin_superv_rec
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

-- comment admin.t_admin_superv_rec
COMMENT ON TABLE "admin"."t_admin_superv_rec" IS '督导检查记录表';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."id" IS '主键ID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."plan_id" IS 'planID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."physician_id" IS 'physicianID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."dept_id" IS 'deptID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."check_type" IS 'check_type';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."check_date" IS '时间';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."status" IS '状态';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."result" IS 'result';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."issue_desc" IS '描述';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectification_deadline" IS 'rectification_deadline';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectification_result" IS 'rectification_result';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectification_file" IS 'rectification_file';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."rectified_at" IS '时间';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."inspector_id" IS 'inspectorID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."created_by" IS '创建人ID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."created_at" IS '创建时间';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."updated_at" IS '更新时间';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_superv_rec
COMMENT ON COLUMN "admin"."t_admin_superv_rec"."org_id" IS '所属机构ID';

-- table admin.t_admin_surg_rep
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

-- comment admin.t_admin_surg_rep
COMMENT ON TABLE "admin"."t_admin_surg_rep" IS '重大手术报告表';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."id" IS '主键ID';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."report_no" IS '编码';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."physician_id" IS 'physicianID';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."dept_id" IS 'deptID';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."surgery_name" IS 'surgery名称';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."surgery_level" IS 'surgery_level';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."surgery_date" IS '时间';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."anesthesiologist_id" IS 'anesthesiologistID';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."assistant_ids" IS 'assistant_ids';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."report_reason" IS 'report_reason';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."status" IS '状态';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."approve_comment" IS 'approve_comment';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."approved_by" IS 'approved_by';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."approved_at" IS '时间';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."created_by" IS '创建人ID';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."created_at" IS '创建时间';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."updated_at" IS '更新时间';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_surg_rep
COMMENT ON COLUMN "admin"."t_admin_surg_rep"."org_id" IS '所属机构ID';

-- table admin.t_admin_survey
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

-- comment admin.t_admin_survey
COMMENT ON TABLE "admin"."t_admin_survey" IS '满意度问卷表';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."id" IS '主键ID';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."survey_code" IS 'survey编码';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."survey_name" IS 'survey名称';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."survey_type" IS 'survey_type';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."target_dept_id" IS 'target_deptID';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."target_physician_id" IS 'target_physicianID';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."question_json" IS 'question_json';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."start_date" IS '时间';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."end_date" IS '时间';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."anonymity" IS 'anonymity';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."status" IS '状态';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."response_count" IS 'response数量';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."created_by" IS '创建人ID';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."created_at" IS '创建时间';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."updated_at" IS '更新时间';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_survey
COMMENT ON COLUMN "admin"."t_admin_survey"."description" IS '描述';

-- table admin.t_admin_survey_resp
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

-- comment admin.t_admin_survey_resp
COMMENT ON TABLE "admin"."t_admin_survey_resp" IS '满意度答卷表';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."id" IS '主键ID';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."survey_id" IS 'surveyID';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."respondent_name" IS 'respondent名称';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."respondent_dept_id" IS 'respondent_deptID';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."respondent_physician_id" IS 'respondent_physicianID';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."answers" IS 'answers';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."overall_rating" IS 'overall_rating';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."comment" IS 'comment';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."submitted_at" IS '时间';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."created_at" IS '创建时间';

-- comment admin.t_admin_survey_resp
COMMENT ON COLUMN "admin"."t_admin_survey_resp"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_train_course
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

-- comment admin.t_admin_train_course
COMMENT ON TABLE "admin"."t_admin_train_course" IS '培训课程表';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."id" IS '主键ID';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."course_code" IS 'course编码';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."course_name" IS 'course名称';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."course_type" IS 'course_type';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."description" IS '描述';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."cover_image_url" IS 'URL地址';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."duration_minutes" IS 'duration_minutes';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."difficulty_level" IS 'difficulty_level';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."max_enrollment" IS 'max_enrollment';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."start_date" IS '时间';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."end_date" IS '时间';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."pass_score" IS 'pass_score';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."status" IS '状态';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."created_by" IS '创建人ID';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."created_at" IS '创建时间';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."updated_at" IS '更新时间';

-- comment admin.t_admin_train_course
COMMENT ON COLUMN "admin"."t_admin_train_course"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_train_enroll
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

-- comment admin.t_admin_train_enroll
COMMENT ON TABLE "admin"."t_admin_train_enroll" IS '学员报名/成绩表';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."id" IS '主键ID';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."course_id" IS 'courseID';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."physician_id" IS 'physicianID';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."enrolled_at" IS '时间';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."learn_progress" IS 'learn_progress';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."status" IS '状态';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."created_at" IS '创建时间';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."updated_at" IS '更新时间';

-- comment admin.t_admin_train_enroll
COMMENT ON COLUMN "admin"."t_admin_train_enroll"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_train_exam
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

-- comment admin.t_admin_train_exam
COMMENT ON TABLE "admin"."t_admin_train_exam" IS '考试记录表';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."id" IS '主键ID';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."enrollment_id" IS 'enrollmentID';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."exam_score" IS 'exam_score';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."passed" IS 'passed';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."submit_time" IS '时间';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."duration_seconds" IS 'duration_seconds';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."created_at" IS '创建时间';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."updated_at" IS '更新时间';

-- comment admin.t_admin_train_exam
COMMENT ON COLUMN "admin"."t_admin_train_exam"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_train_q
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

-- comment admin.t_admin_train_q
COMMENT ON TABLE "admin"."t_admin_train_q" IS '题库表';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."id" IS '主键ID';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."course_id" IS 'courseID';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."question_text" IS 'question_text';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."question_type" IS 'question_type';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_a" IS 'option_a';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_b" IS 'option_b';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_c" IS 'option_c';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."option_d" IS 'option_d';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."correct_answer" IS 'correct_answer';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."explanation" IS 'explanation';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."difficulty" IS 'difficulty';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."sort_order" IS '排序序号';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."created_at" IS '创建时间';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."updated_at" IS '更新时间';

-- comment admin.t_admin_train_q
COMMENT ON COLUMN "admin"."t_admin_train_q"."is_deleted" IS '软删除：0正常 1删除';

-- table admin.t_admin_virtue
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

-- comment admin.t_admin_virtue
COMMENT ON TABLE "admin"."t_admin_virtue" IS '医德医风登记表';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."id" IS '主键ID';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."physician_id" IS 'physicianID';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."dept_id" IS 'deptID';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."event_type" IS 'event_type';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."event_date" IS '时间';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."description" IS '描述';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."file_path" IS 'file_path';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."reported_by" IS 'reported_by';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."created_at" IS '创建时间';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_virtue
COMMENT ON COLUMN "admin"."t_admin_virtue"."org_id" IS '所属机构ID';

-- table admin.t_admin_ward_round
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

-- comment admin.t_admin_ward_round
COMMENT ON TABLE "admin"."t_admin_ward_round" IS '三级查房记录表';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."id" IS '主键ID';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."department_id" IS 'departmentID';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."round_level" IS 'round_level';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."doctor_name" IS 'doctor名称';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."patient_count" IS 'patient数量';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."round_date" IS '时间';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."record_quality" IS 'record_quality';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."issues" IS 'issues';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."status" IS '状态';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."created_at" IS '创建时间';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."updated_at" IS '更新时间';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."created_by" IS '创建人ID';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."updated_by" IS '最后更新人ID';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."is_deleted" IS '软删除：0正常 1删除';

-- comment admin.t_admin_ward_round
COMMENT ON COLUMN "admin"."t_admin_ward_round"."org_id" IS '所属机构ID';

-- sequence public.department_id_seq（department 表 owner 序列；表 DEFAULT 在 DDL 期即需此序列，
-- 乱序启动（本服务先于 uaca-pre）时必须由本基线自建，幂等分发，见约定 5.1）
CREATE SEQUENCE IF NOT EXISTS public.department_id_seq;

-- table public.department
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

-- comment public.department
COMMENT ON TABLE "public"."department" IS '科室表（树形结构，parent_id自关联）';

-- comment public.department
COMMENT ON COLUMN "public"."department"."id" IS '主键ID';

-- comment public.department
COMMENT ON COLUMN "public"."department"."dept_code" IS 'dept编码';

-- comment public.department
COMMENT ON COLUMN "public"."department"."dept_name" IS 'dept名称';

-- comment public.department
COMMENT ON COLUMN "public"."department"."parent_id" IS 'parentID';

-- comment public.department
COMMENT ON COLUMN "public"."department"."category" IS '分类';

-- comment public.department
COMMENT ON COLUMN "public"."department"."sort_order" IS '排序序号';

-- comment public.department
COMMENT ON COLUMN "public"."department"."contact_phone" IS 'contact_phone';

-- comment public.department
COMMENT ON COLUMN "public"."department"."contact_person" IS 'contact_person';

-- comment public.department
COMMENT ON COLUMN "public"."department"."status" IS '状态';

-- comment public.department
COMMENT ON COLUMN "public"."department"."created_at" IS '创建时间';

-- comment public.department
COMMENT ON COLUMN "public"."department"."updated_at" IS '更新时间';

-- comment public.department
COMMENT ON COLUMN "public"."department"."created_by" IS '创建人ID';

-- comment public.department
COMMENT ON COLUMN "public"."department"."updated_by" IS '最后更新人ID';

-- comment public.department
COMMENT ON COLUMN "public"."department"."is_deleted" IS '软删除：0正常 1删除';

-- comment public.department
COMMENT ON COLUMN "public"."department"."org_id" IS '所属机构ID';

-- index admin.t_admin_committee
-- 第三步：创建索引
-- =============================================
CREATE INDEX idx_committee_code ON admin.t_admin_committee USING btree (committee_code);

-- index admin.t_admin_committee
CREATE INDEX idx_committee_type ON admin.t_admin_committee USING btree (committee_type, status);

-- index admin.t_admin_committee_meet
CREATE INDEX idx_committee_meeting_committee ON admin.t_admin_committee_meet USING btree (committee_id, meeting_date DESC);

-- index admin.t_admin_committee_meet
CREATE INDEX idx_committee_meeting_date ON admin.t_admin_committee_meet USING btree (meeting_date DESC);

-- index admin.t_admin_complaint
CREATE INDEX idx_complaint_dept ON admin.t_admin_complaint USING btree (dept_id, status);

-- index admin.t_admin_complaint
CREATE INDEX idx_complaint_no ON admin.t_admin_complaint USING btree (complaint_no);

-- index admin.t_admin_complaint
CREATE INDEX idx_complaint_physician ON admin.t_admin_complaint USING btree (involved_physician_id, status);

-- index admin.t_admin_complaint
CREATE INDEX idx_complaint_status ON admin.t_admin_complaint USING btree (status, created_at);

-- index admin.t_admin_complaint_xfer
CREATE INDEX idx_transfer_complaint ON admin.t_admin_complaint_xfer USING btree (complaint_id);

-- index admin.t_admin_consult
CREATE INDEX idx_consult_applicant ON admin.t_admin_consult USING btree (applicant_id, status);

-- index admin.t_admin_consult
CREATE INDEX idx_consult_status ON admin.t_admin_consult USING btree (status, created_at);

-- index admin.t_admin_consult
CREATE INDEX idx_consult_type ON admin.t_admin_consult USING btree (type, status);

-- index admin.t_admin_consult
CREATE INDEX idx_consultation_org ON admin.t_admin_consult USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_core_cfg
CREATE INDEX idx_core_system_code ON admin.t_admin_core_cfg USING btree (system_code, is_deleted);

-- index admin.t_admin_core_exec
CREATE INDEX idx_core_exec_config ON admin.t_admin_core_exec USING btree (system_config_id, is_deleted);

-- index admin.t_admin_core_exec
CREATE INDEX idx_core_exec_dept_date ON admin.t_admin_core_exec USING btree (exec_dept_id, exec_date DESC);

-- index admin.t_admin_core_exec
CREATE INDEX idx_core_exec_physician ON admin.t_admin_core_exec USING btree (exec_physician_id, exec_date DESC);

-- index admin.t_admin_cred_type
CREATE INDEX idx_cred_type_parent ON admin.t_admin_cred_type USING btree (parent_code, is_active);

-- index admin.t_admin_credential
CREATE INDEX idx_credential_apply_no ON admin.t_admin_credential USING btree (apply_no);

-- index admin.t_admin_credential
CREATE INDEX idx_credential_expiry ON admin.t_admin_credential USING btree (expiry_date, status) WHERE (is_deleted = 0);

-- index admin.t_admin_credential
CREATE INDEX idx_credential_org ON admin.t_admin_credential USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_credential
CREATE INDEX idx_credential_physician ON admin.t_admin_credential USING btree (physician_id, status);

-- index admin.t_admin_credential
CREATE INDEX idx_credential_type ON admin.t_admin_credential USING btree (credential_type, credential_subtype, status);

-- index admin.t_admin_drug_usage
CREATE INDEX idx_drug_usage_category ON admin.t_admin_drug_usage USING btree (drug_category);

-- index admin.t_admin_drug_usage
CREATE INDEX idx_drug_usage_dept ON admin.t_admin_drug_usage USING btree (department_id);

-- index admin.t_admin_drug_usage
CREATE INDEX idx_drug_usage_month ON admin.t_admin_drug_usage USING btree (record_month);

-- index admin.t_admin_drug_usage
CREATE INDEX idx_drug_usages_org ON admin.t_admin_drug_usage USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_incident
CREATE INDEX idx_incident_dept_type ON admin.t_admin_incident USING btree (dept_id, incident_type);

-- index admin.t_admin_incident
CREATE INDEX idx_incident_level_time ON admin.t_admin_incident USING btree (incident_level, occur_time);

-- index admin.t_admin_incident
CREATE INDEX idx_incident_report_org ON admin.t_admin_incident USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_incident
CREATE INDEX idx_incident_status ON admin.t_admin_incident USING btree (status, created_at);

-- index admin.t_admin_incident_inv
CREATE INDEX idx_incident_invest_org ON admin.t_admin_incident_inv USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_incident_inv
CREATE INDEX idx_investigation_report ON admin.t_admin_incident_inv USING btree (report_id);

-- index admin.t_admin_mdt
CREATE INDEX idx_mdt_applicant ON admin.t_admin_mdt USING btree (applicant_id, status);

-- index admin.t_admin_mdt
CREATE INDEX idx_mdt_apply_dept ON admin.t_admin_mdt USING btree (apply_dept_id, status);

-- index admin.t_admin_mdt
CREATE INDEX idx_mdt_no ON admin.t_admin_mdt USING btree (mdt_no);

-- index admin.t_admin_mdt
CREATE INDEX idx_mdt_status_time ON admin.t_admin_mdt USING btree (status, scheduled_time);

-- index admin.t_admin_mdt_member
CREATE INDEX idx_mdt_member_consultation ON admin.t_admin_mdt_member USING btree (mdt_consultation_id);

-- index admin.t_admin_mdt_member
CREATE INDEX idx_mdt_member_physician ON admin.t_admin_mdt_member USING btree (physician_id);

-- index admin.t_admin_mod_activities
CREATE INDEX idx_medadmin_act ON admin.t_admin_mod_activities USING btree (module_id, department_id);

-- index admin.t_admin_mod_functions
CREATE INDEX idx_medadmin_func ON admin.t_admin_mod_functions USING btree (module_id, sort_order);

-- index admin.t_admin_mod_modules
CREATE INDEX idx_medadmin_module ON admin.t_admin_mod_modules USING btree (version, module_index);

-- index admin.t_admin_new_tech
CREATE INDEX idx_tech_apply_dept ON admin.t_admin_new_tech USING btree (dept_id, status);

-- index admin.t_admin_new_tech
CREATE INDEX idx_tech_apply_no ON admin.t_admin_new_tech USING btree (apply_no);

-- index admin.t_admin_new_tech
CREATE INDEX idx_tech_apply_physician ON admin.t_admin_new_tech USING btree (apply_physician_id, status);

-- index admin.t_admin_notice
CREATE INDEX idx_notice_org ON admin.t_admin_notice USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_notice
CREATE INDEX idx_notice_status ON admin.t_admin_notice USING btree (status, published_at);

-- index admin.t_admin_notice
CREATE INDEX idx_notice_type ON admin.t_admin_notice USING btree (notice_type, status);

-- index admin.t_admin_notice_read
CREATE INDEX idx_notice_read_user ON admin.t_admin_notice_read USING btree (user_id, notice_id);

-- index admin.t_admin_phys_assess
CREATE INDEX idx_assess_period ON admin.t_admin_phys_assess USING btree (assessment_period, assessment_result);

-- index admin.t_admin_phys_assess
CREATE INDEX idx_assess_physician ON admin.t_admin_phys_assess USING btree (physician_id, assessment_period);

-- index admin.t_admin_phys_assess
CREATE INDEX idx_assess_type ON admin.t_admin_phys_assess USING btree (assessment_type);

-- index admin.t_admin_phys_edu
CREATE INDEX idx_edu_physician ON admin.t_admin_phys_edu USING btree (physician_id);

-- index admin.t_admin_phys_title_log
CREATE INDEX idx_title_log_physician ON admin.t_admin_phys_title_log USING btree (physician_id);

-- index admin.t_admin_phys_title_log
CREATE INDEX idx_title_log_status ON admin.t_admin_phys_title_log USING btree (status, created_at);

-- index admin.t_admin_physician
CREATE INDEX idx_physician_code ON admin.t_admin_physician USING btree (physician_code);

-- index admin.t_admin_physician
CREATE INDEX idx_physician_dept_status ON admin.t_admin_physician USING btree (dept_id, status);

-- index admin.t_admin_physician
CREATE INDEX idx_physician_name ON admin.t_admin_physician USING btree (name);

-- index admin.t_admin_physician
CREATE INDEX idx_physician_org ON admin.t_admin_physician USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_physician
CREATE INDEX idx_physician_practitioner ON admin.t_admin_physician USING btree (practitioner_no);

-- index admin.t_admin_policy
CREATE INDEX idx_policy_category ON admin.t_admin_policy USING btree (category, is_active);

-- index admin.t_admin_policy
CREATE INDEX idx_policy_doc_org ON admin.t_admin_policy USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_policy
CREATE INDEX idx_policy_title ON admin.t_admin_policy USING btree (title);

-- index admin.t_admin_qc_alert
CREATE INDEX idx_qc_alerts_created ON admin.t_admin_qc_alert USING btree (created_at DESC);

-- index admin.t_admin_qc_alert
CREATE INDEX idx_qc_alerts_level ON admin.t_admin_qc_alert USING btree (level);

-- index admin.t_admin_qc_alert
CREATE INDEX idx_qc_alerts_org ON admin.t_admin_qc_alert USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_qc_alert
CREATE INDEX idx_qc_alerts_status ON admin.t_admin_qc_alert USING btree (status);

-- index admin.t_admin_residency
CREATE INDEX idx_residency_org ON admin.t_admin_residency USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_residency
CREATE INDEX idx_residency_physician ON admin.t_admin_residency USING btree (physician_id, status);

-- index admin.t_admin_risk_alert
CREATE INDEX idx_risk_record_entity ON admin.t_admin_risk_alert USING btree (entity_type, entity_id);

-- index admin.t_admin_risk_alert
CREATE INDEX idx_risk_record_level ON admin.t_admin_risk_alert USING btree (alert_level);

-- index admin.t_admin_risk_alert
CREATE INDEX idx_risk_record_rule ON admin.t_admin_risk_alert USING btree (rule_id);

-- index admin.t_admin_risk_alert
CREATE INDEX idx_risk_record_status ON admin.t_admin_risk_alert USING btree (status, created_at);

-- index admin.t_admin_risk_rule
CREATE INDEX idx_risk_rule_active ON admin.t_admin_risk_rule USING btree (is_active, rule_category);

-- index admin.t_admin_risk_rule
CREATE INDEX idx_risk_rule_code ON admin.t_admin_risk_rule USING btree (rule_code);

-- index admin.t_admin_rule_def
CREATE INDEX idx_rule_group ON admin.t_admin_rule_def USING btree (rule_group, status);

-- index admin.t_admin_rule_def
CREATE INDEX idx_rule_id ON admin.t_admin_rule_def USING btree (rule_id);

-- index admin.t_admin_schedule
CREATE INDEX idx_schedule_date ON admin.t_admin_schedule USING btree (schedule_date, dept_id);

-- index admin.t_admin_schedule
CREATE INDEX idx_schedule_org ON admin.t_admin_schedule USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_schedule
CREATE INDEX idx_schedule_physician ON admin.t_admin_schedule USING btree (physician_id, schedule_date);

-- index admin.t_admin_superv_plan
CREATE INDEX idx_supervision_plan_dept ON admin.t_admin_superv_plan USING gin (target_dept_ids);

-- index admin.t_admin_superv_plan
CREATE INDEX idx_supervision_plan_org ON admin.t_admin_superv_plan USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_superv_plan
CREATE INDEX idx_supervision_plan_type ON admin.t_admin_superv_plan USING btree (check_type, status);

-- index admin.t_admin_superv_rec
CREATE INDEX idx_super_dept_date ON admin.t_admin_superv_rec USING btree (dept_id, check_date);

-- index admin.t_admin_superv_rec
CREATE INDEX idx_super_physician ON admin.t_admin_superv_rec USING btree (physician_id, check_date);

-- index admin.t_admin_superv_rec
CREATE INDEX idx_super_plan ON admin.t_admin_superv_rec USING btree (plan_id);

-- index admin.t_admin_superv_rec
CREATE INDEX idx_super_status ON admin.t_admin_superv_rec USING btree (status, rectification_deadline) WHERE (is_deleted = 0);

-- index admin.t_admin_superv_rec
CREATE INDEX idx_supervision_record_org ON admin.t_admin_superv_rec USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_surg_rep
CREATE INDEX idx_surgery_date ON admin.t_admin_surg_rep USING btree (surgery_date, status);

-- index admin.t_admin_surg_rep
CREATE INDEX idx_surgery_physician ON admin.t_admin_surg_rep USING btree (physician_id, status);

-- index admin.t_admin_surg_rep
CREATE INDEX idx_surgery_report_org ON admin.t_admin_surg_rep USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_survey
CREATE INDEX idx_survey_code ON admin.t_admin_survey USING btree (survey_code);

-- index admin.t_admin_survey
CREATE INDEX idx_survey_status ON admin.t_admin_survey USING btree (status);

-- index admin.t_admin_survey
CREATE INDEX idx_survey_type_date ON admin.t_admin_survey USING btree (survey_type, start_date, end_date);

-- index admin.t_admin_survey_resp
CREATE INDEX idx_response_dept ON admin.t_admin_survey_resp USING btree (respondent_dept_id);

-- index admin.t_admin_survey_resp
CREATE INDEX idx_response_physician ON admin.t_admin_survey_resp USING btree (respondent_physician_id);

-- index admin.t_admin_survey_resp
CREATE INDEX idx_response_survey ON admin.t_admin_survey_resp USING btree (survey_id);

-- index admin.t_admin_survey_resp
CREATE INDEX idx_response_time ON admin.t_admin_survey_resp USING btree (submitted_at DESC);

-- index admin.t_admin_train_course
CREATE INDEX idx_training_course_code ON admin.t_admin_train_course USING btree (course_code);

-- index admin.t_admin_train_course
CREATE INDEX idx_training_course_dates ON admin.t_admin_train_course USING btree (start_date, end_date);

-- index admin.t_admin_train_course
CREATE INDEX idx_training_course_type ON admin.t_admin_train_course USING btree (course_type, status);

-- index admin.t_admin_train_enroll
CREATE INDEX idx_enrollment_course ON admin.t_admin_train_enroll USING btree (course_id);

-- index admin.t_admin_train_enroll
CREATE INDEX idx_enrollment_physician ON admin.t_admin_train_enroll USING btree (physician_id);

-- index admin.t_admin_train_enroll
CREATE INDEX idx_enrollment_status ON admin.t_admin_train_enroll USING btree (status);

-- index admin.t_admin_train_exam
CREATE INDEX idx_exam_enrollment ON admin.t_admin_train_exam USING btree (enrollment_id);

-- index admin.t_admin_train_exam
CREATE INDEX idx_exam_passed ON admin.t_admin_train_exam USING btree (passed, created_at);

-- index admin.t_admin_train_q
CREATE INDEX idx_question_course ON admin.t_admin_train_q USING btree (course_id, is_deleted);

-- index admin.t_admin_train_q
CREATE INDEX idx_question_type ON admin.t_admin_train_q USING btree (question_type, difficulty);

-- index admin.t_admin_virtue
CREATE INDEX idx_virtue_dept_date ON admin.t_admin_virtue USING btree (dept_id, event_date);

-- index admin.t_admin_virtue
CREATE INDEX idx_virtue_log_org ON admin.t_admin_virtue USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index admin.t_admin_virtue
CREATE INDEX idx_virtue_physician ON admin.t_admin_virtue USING btree (physician_id, event_type);

-- index admin.t_admin_ward_round
CREATE INDEX idx_ward_rounds_date ON admin.t_admin_ward_round USING btree (round_date);

-- index admin.t_admin_ward_round
CREATE INDEX idx_ward_rounds_dept ON admin.t_admin_ward_round USING btree (department_id);

-- index admin.t_admin_ward_round
CREATE INDEX idx_ward_rounds_level ON admin.t_admin_ward_round USING btree (round_level);

-- index admin.t_admin_ward_round
CREATE INDEX idx_ward_rounds_org ON admin.t_admin_ward_round USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index public.department
CREATE INDEX idx_department_org ON public.department USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index public.department
CREATE INDEX idx_dept_category ON public.department USING btree (category, status);

-- index public.department
CREATE INDEX idx_dept_code ON public.department USING btree (dept_code);

-- index public.department
CREATE INDEX idx_dept_parent ON public.department USING btree (parent_id);

-- function fn_auto_updated_at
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

-- function fn_auto_audit_log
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

-- function fn_audit_trigger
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

-- sequence public.seq_consultation_no（共享）
-- =============================================
-- =============================================
-- 第四步半：业务函数（定义自真实库导出 2026-08-17；编号生成 + 状态变更）
-- =============================================
-- 业务编号序列（fn_generate_* 函数依赖；幂等创建，已有环境不重置）
CREATE SEQUENCE IF NOT EXISTS public.seq_consultation_no START 1;

-- sequence public.seq_credential_no（共享）
CREATE SEQUENCE IF NOT EXISTS public.seq_credential_no START 1;

-- sequence public.seq_incident_no（共享）
CREATE SEQUENCE IF NOT EXISTS public.seq_incident_no START 1;

-- sequence public.seq_mdt_no（共享）
CREATE SEQUENCE IF NOT EXISTS public.seq_mdt_no START 1;

-- sequence public.seq_surgery_report_no（共享）
CREATE SEQUENCE IF NOT EXISTS public.seq_surgery_report_no START 1;

-- function fn_change_physician_status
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

-- function fn_generate_consult_no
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

-- function fn_generate_credential_no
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

-- function fn_generate_incident_no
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

-- function fn_generate_mdt_no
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

-- function fn_generate_physician_code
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

-- function fn_generate_surgery_report_no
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

-- function fn_generate_survey_code
CREATE OR REPLACE FUNCTION public.fn_generate_survey_code()
 RETURNS text
 LANGUAGE plpgsql
AS $function$ BEGIN RETURN 'SAT' || TO_CHAR(NOW(), 'YYYYMMDDHH24MISS') || LPAD((NEXTVAL('satisfaction_survey_id_seq'))::text, 4, '0'); END;$function$;

-- trigger admin.t_admin_consult
-- 第五步：附加审计触发器到各业务表
-- =============================================
CREATE TRIGGER trg_audit_consultation AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_consult FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_consult
CREATE TRIGGER trg_consultation_updated_at BEFORE UPDATE ON admin.t_admin_consult FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_cred_type
CREATE TRIGGER trg_audit_credential_type AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_cred_type FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_cred_type
CREATE TRIGGER trg_credential_type_updated_at BEFORE UPDATE ON admin.t_admin_cred_type FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_credential
CREATE TRIGGER trg_audit_credential AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_credential FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_credential
CREATE TRIGGER trg_credential_updated_at BEFORE UPDATE ON admin.t_admin_credential FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_drug_usage
CREATE TRIGGER trg_audit_drug_usage AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_drug_usage FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_drug_usage
CREATE TRIGGER trg_drug_usage_updated_at BEFORE UPDATE ON admin.t_admin_drug_usage FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_incident
CREATE TRIGGER trg_audit_incident_report AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_incident FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_incident
CREATE TRIGGER trg_incident_report_updated_at BEFORE UPDATE ON admin.t_admin_incident FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_incident_inv
CREATE TRIGGER trg_incident_investigation_updated_at BEFORE UPDATE ON admin.t_admin_incident_inv FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_mod_activities
CREATE TRIGGER trg_audit_medadmin AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_mod_activities FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_notice
CREATE TRIGGER trg_audit_notice AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_notice FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_notice
CREATE TRIGGER trg_notice_updated_at BEFORE UPDATE ON admin.t_admin_notice FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_phys_edu
CREATE TRIGGER trg_audit_physician_education AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_phys_edu FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_phys_edu
CREATE TRIGGER trg_physician_education_updated_at BEFORE UPDATE ON admin.t_admin_phys_edu FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_phys_title_log
CREATE TRIGGER trg_audit_physician_title_log AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_phys_title_log FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_phys_title_log
CREATE TRIGGER trg_physician_title_log_updated_at BEFORE UPDATE ON admin.t_admin_phys_title_log FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_physician
CREATE TRIGGER trg_audit_physician AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_physician FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_physician
CREATE TRIGGER trg_physician_updated_at BEFORE UPDATE ON admin.t_admin_physician FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_policy
CREATE TRIGGER trg_audit_policy_doc AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_policy FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_policy
CREATE TRIGGER trg_policy_doc_updated_at BEFORE UPDATE ON admin.t_admin_policy FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_qc_alert
CREATE TRIGGER trg_audit_qc_alerts AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_qc_alert FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_residency
CREATE TRIGGER trg_audit_residency_total AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_residency FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_residency
CREATE TRIGGER trg_residency_total_updated_at BEFORE UPDATE ON admin.t_admin_residency FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_schedule
CREATE TRIGGER trg_audit_schedule AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_schedule FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_schedule
CREATE TRIGGER trg_schedule_updated_at BEFORE UPDATE ON admin.t_admin_schedule FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_superv_plan
CREATE TRIGGER trg_audit_supervision_plan AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_superv_plan FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_superv_plan
CREATE TRIGGER trg_supervision_plan_updated_at BEFORE UPDATE ON admin.t_admin_superv_plan FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_superv_rec
CREATE TRIGGER trg_audit_supervision_record AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_superv_rec FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_superv_rec
CREATE TRIGGER trg_supervision_record_updated_at BEFORE UPDATE ON admin.t_admin_superv_rec FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_surg_rep
CREATE TRIGGER trg_audit_surgery_report AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_surg_rep FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_surg_rep
CREATE TRIGGER trg_surgery_report_updated_at BEFORE UPDATE ON admin.t_admin_surg_rep FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger admin.t_admin_virtue
CREATE TRIGGER trg_audit_virtue_log AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_virtue FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_ward_round
CREATE TRIGGER trg_audit_ward_rounds AFTER INSERT OR DELETE OR UPDATE ON admin.t_admin_ward_round FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger admin.t_admin_ward_round
CREATE TRIGGER trg_ward_rounds_updated_at BEFORE UPDATE ON admin.t_admin_ward_round FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger public.department
CREATE TRIGGER trg_audit_department AFTER INSERT OR DELETE OR UPDATE ON public.department FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger public.department
CREATE TRIGGER trg_department_updated_at BEFORE UPDATE ON public.department FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
