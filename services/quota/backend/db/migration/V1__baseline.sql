-- quota 服务 baseline（V1）
-- 来源：docs/数据库初始化脚本.sql 按归属拆分（约定文档第 2 节）
-- 已部署环境首次接入：使用 migration.run(..., baseline_version=1) 登记，不重复执行

-- schema quota
CREATE SCHEMA IF NOT EXISTS quota AUTHORIZATION med_admin;

-- sequence quota.accreditation_chapters_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_chapters_id_seq;

-- sequence quota.accreditation_indicators_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_indicators_id_seq;

-- sequence quota.accreditation_scores_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_scores_id_seq;

-- sequence quota.accreditation_sections_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.accreditation_sections_id_seq;

-- sequence quota.homepage_qc_records_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.homepage_qc_records_id_seq;

-- sequence quota.ph_assessment_indicators_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_indicators_id_seq;

-- sequence quota.ph_assessment_scores_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_scores_id_seq;

-- sequence quota.quality_data_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.quality_data_id_seq;

-- sequence quota.quality_indicator_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.quality_indicator_id_seq;

-- sequence quota.quality_metric_config_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.quality_metric_config_id_seq;

-- sequence quota.quality_metric_data_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.quality_metric_data_id_seq;

-- sequence quota.quality_metric_target_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.quality_metric_target_id_seq;

-- sequence quota.record_qc_tasks_id_seq
CREATE SEQUENCE IF NOT EXISTS quota.record_qc_tasks_id_seq;

-- sequence quota.ph_assessment_indicators_id_seq1
--                                     
-- 修复（2026-08-17，migration 接入验证发现）：原 dump 语句引用序列但缺失 CREATE SEQUENCE，
-- 且 real 为非法精度语法；全新库从未成功执行过（旧环境被 IF NOT EXISTS 掩盖）
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_indicators_id_seq1;

-- table quota.ph_assessment_indicators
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

-- sequence quota.ph_assessment_scores_id_seq1
--                                     
CREATE SEQUENCE IF NOT EXISTS quota.ph_assessment_scores_id_seq1;

-- table quota.ph_assessment_scores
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

-- table quota.t_quota_acc_chap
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

-- comment quota.t_quota_acc_chap
COMMENT ON TABLE "quota"."t_quota_acc_chap" IS '等级评审章节表';

-- comment quota.t_quota_acc_chap
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."id" IS '主键ID';

-- comment quota.t_quota_acc_chap
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."part" IS 'part';

-- comment quota.t_quota_acc_chap
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."chapter_number" IS 'chapter_number';

-- comment quota.t_quota_acc_chap
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."chapter_name" IS 'chapter名称';

-- comment quota.t_quota_acc_chap
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."description" IS '描述';

-- comment quota.t_quota_acc_chap
COMMENT ON COLUMN "quota"."t_quota_acc_chap"."sort_order" IS '排序序号';

-- table quota.t_quota_acc_ind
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

-- comment quota.t_quota_acc_ind
COMMENT ON TABLE "quota"."t_quota_acc_ind" IS '等级评审指标表';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."id" IS '主键ID';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."section_id" IS 'sectionID';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."indicator_code" IS 'indicator编码';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."indicator_name" IS 'indicator名称';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."category" IS '分类';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."requirement" IS 'requirement';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."target_value" IS 'target_value';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."unit" IS 'unit';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."is_key" IS 'is_key';

-- comment quota.t_quota_acc_ind
COMMENT ON COLUMN "quota"."t_quota_acc_ind"."sort_order" IS '排序序号';

-- table quota.t_quota_acc_score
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

-- comment quota.t_quota_acc_score
COMMENT ON TABLE "quota"."t_quota_acc_score" IS '等级评审得分表';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."id" IS '主键ID';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."department_id" IS 'departmentID';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."indicator_id" IS 'indicatorID';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."score" IS 'score';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."max_score" IS 'max_score';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."compliance_rate" IS 'compliance比例';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."status" IS '状态';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."evaluator" IS 'evaluator';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."eval_date" IS '时间';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."evidence" IS 'evidence';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."issues" IS 'issues';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."created_at" IS '创建时间';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."updated_at" IS '更新时间';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."created_by" IS '创建人ID';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."is_deleted" IS '软删除：0正常 1删除';

-- comment quota.t_quota_acc_score
COMMENT ON COLUMN "quota"."t_quota_acc_score"."updated_by" IS '最后更新人ID';

-- table quota.t_quota_acc_sec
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

-- comment quota.t_quota_acc_sec
COMMENT ON TABLE "quota"."t_quota_acc_sec" IS '等级评审节表';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."id" IS '主键ID';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."chapter_id" IS 'chapterID';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."section_number" IS 'section_number';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."section_name" IS 'section名称';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."description" IS '描述';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."item_count" IS 'item数量';

-- comment quota.t_quota_acc_sec
COMMENT ON COLUMN "quota"."t_quota_acc_sec"."sort_order" IS '排序序号';

-- table quota.t_quota_home_qc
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

-- comment quota.t_quota_home_qc
COMMENT ON TABLE "quota"."t_quota_home_qc" IS '病案首页质控记录表';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."id" IS '主键ID';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."department_id" IS 'departmentID';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."patient_name" IS 'patient名称';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."record_id" IS 'recordID';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."score" IS 'score';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."defect_count" IS 'defect数量';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."defects" IS 'defects';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."qc_type" IS 'qc_type';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."checker_id" IS 'checkerID';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."check_date" IS '时间';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."status" IS '状态';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."created_at" IS '创建时间';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."updated_at" IS '更新时间';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."created_by" IS '创建人ID';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."updated_by" IS '最后更新人ID';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."is_deleted" IS '软删除：0正常 1删除';

-- comment quota.t_quota_home_qc
COMMENT ON COLUMN "quota"."t_quota_home_qc"."org_id" IS '所属机构ID';

-- table quota.t_quota_metric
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

-- comment quota.t_quota_metric
COMMENT ON TABLE "quota"."t_quota_metric" IS '质量指标配置表（16项）';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."id" IS '主键ID';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."metric_code" IS 'metric编码';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."metric_name" IS 'metric名称';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."metric_group" IS 'metric_group';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."definition" IS 'definition';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."calculation_formula" IS 'calculation_formula';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."data_source" IS 'data_source';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."unit" IS 'unit';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."target_value" IS 'target_value';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."warning_low" IS 'warning_low';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."warning_high" IS 'warning_high';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."weight" IS 'weight';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."refresh_cycle" IS 'refresh_cycle';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."is_active" IS '是否启用';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."sort_order" IS '排序序号';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."created_by" IS '创建人ID';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."updated_by" IS '最后更新人ID';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."created_at" IS '创建时间';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."updated_at" IS '更新时间';

-- comment quota.t_quota_metric
COMMENT ON COLUMN "quota"."t_quota_metric"."is_deleted" IS '软删除：0正常 1删除';

-- table quota.t_quota_metric_data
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

-- comment quota.t_quota_metric_data
COMMENT ON TABLE "quota"."t_quota_metric_data" IS '指标实际值表';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."id" IS '主键ID';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."metric_id" IS 'metricID';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."report_dept_id" IS 'report_deptID';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."report_period" IS 'report_period';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."actual_value" IS 'actual_value';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."baseline_value" IS 'baseline_value';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."compare_result" IS 'compare_result';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."data_source" IS 'data_source';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."remark" IS '备注';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."created_by" IS '创建人ID';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."created_at" IS '创建时间';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."updated_at" IS '更新时间';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."is_deleted" IS '软删除：0正常 1删除';

-- comment quota.t_quota_metric_data
COMMENT ON COLUMN "quota"."t_quota_metric_data"."updated_by" IS '最后更新人ID';

-- table quota.t_quota_metric_tgt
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

-- comment quota.t_quota_metric_tgt
COMMENT ON TABLE "quota"."t_quota_metric_tgt" IS '指标目标值与达标阈值表';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."id" IS '主键ID';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."metric_id" IS 'metricID';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."report_dept_id" IS 'report_deptID';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."target_year" IS 'target_year';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."target_value" IS 'target_value';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."passing_threshold" IS 'passing_threshold';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."excellent_threshold" IS 'excellent_threshold';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."created_by" IS '创建人ID';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."updated_by" IS '最后更新人ID';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."created_at" IS '创建时间';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."updated_at" IS '更新时间';

-- comment quota.t_quota_metric_tgt
COMMENT ON COLUMN "quota"."t_quota_metric_tgt"."is_deleted" IS '软删除：0正常 1删除';

-- table quota.t_quota_ph_ind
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

-- comment quota.t_quota_ph_ind
COMMENT ON TABLE "quota"."t_quota_ph_ind" IS '国考指标定义表';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."id" IS '主键ID';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."dimension" IS 'dimension';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."indicator_code" IS 'indicator编码';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."indicator_name" IS 'indicator名称';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."unit" IS 'unit';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."target_value" IS 'target_value';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."direction" IS 'direction';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."is_national_monitor" IS 'is_national_monitor';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."weight" IS 'weight';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."sort_order" IS '排序序号';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."created_at" IS '创建时间';

-- comment quota.t_quota_ph_ind
COMMENT ON COLUMN "quota"."t_quota_ph_ind"."updated_at" IS '更新时间';

-- table quota.t_quota_ph_score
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

-- comment quota.t_quota_ph_score
COMMENT ON TABLE "quota"."t_quota_ph_score" IS '国考得分表';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."id" IS '主键ID';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."indicator_id" IS 'indicatorID';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."current_value" IS 'current_value';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."score" IS 'score';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."max_score" IS 'max_score';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."national_avg" IS 'national_avg';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."province_avg" IS 'province_avg';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."rank_national" IS 'rank_national';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."rank_province" IS 'rank_province';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."trend" IS 'trend';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."status" IS '状态';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."eval_period" IS 'eval_period';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."data_source" IS 'data_source';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."remark" IS '备注';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."created_at" IS '创建时间';

-- comment quota.t_quota_ph_score
COMMENT ON COLUMN "quota"."t_quota_ph_score"."updated_at" IS '更新时间';

-- table quota.t_quota_qc_data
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

-- comment quota.t_quota_qc_data
COMMENT ON TABLE "quota"."t_quota_qc_data" IS '质量指标数据表';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."id" IS '主键ID';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."indicator_code" IS 'indicator编码';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."dept_id" IS 'deptID';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."period_start" IS 'period_start';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."period_end" IS 'period_end';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."value" IS 'value';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."unit" IS 'unit';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."source_note" IS 'source_note';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."created_by" IS '创建人ID';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."created_at" IS '创建时间';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."updated_at" IS '更新时间';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."is_deleted" IS '软删除：0正常 1删除';

-- comment quota.t_quota_qc_data
COMMENT ON COLUMN "quota"."t_quota_qc_data"."org_id" IS '所属机构ID';

-- table quota.t_quota_qc_ind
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

-- comment quota.t_quota_qc_ind
COMMENT ON TABLE "quota"."t_quota_qc_ind" IS '质量指标定义表';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."id" IS '主键ID';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."indicator_code" IS 'indicator编码';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."indicator_name" IS 'indicator名称';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."category" IS '分类';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."formula" IS 'formula';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."data_source" IS 'data_source';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."target_value" IS 'target_value';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."threshold_low" IS 'threshold_low';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."threshold_high" IS 'threshold_high';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."unit" IS 'unit';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."refresh_cycle" IS 'refresh_cycle';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."is_active" IS '是否启用';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."created_at" IS '创建时间';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."updated_at" IS '更新时间';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."is_deleted" IS '软删除：0正常 1删除';

-- comment quota.t_quota_qc_ind
COMMENT ON COLUMN "quota"."t_quota_qc_ind"."org_id" IS '所属机构ID';

-- table quota.t_quota_rec_qc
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

-- comment quota.t_quota_rec_qc
COMMENT ON TABLE "quota"."t_quota_rec_qc" IS '病历内涵质控任务表';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."id" IS '主键ID';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."department_id" IS 'departmentID';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."patient_name" IS 'patient名称';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."record_type" IS 'record_type';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."qc_type" IS 'qc_type';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."score" IS 'score';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."diagnosis_logic" IS 'diagnosis_logic';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."treatment_rationality" IS 'treatment_rationality';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."record_timeliness" IS 'record_timeliness';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."logic_consistency" IS 'logic_consistency';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."defect_count" IS 'defect数量';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."defects" IS 'defects';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."qc_person_id" IS 'qc_personID';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."qc_date" IS '时间';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."status" IS '状态';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."created_at" IS '创建时间';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."updated_at" IS '更新时间';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."created_by" IS '创建人ID';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."updated_by" IS '最后更新人ID';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."is_deleted" IS '软删除：0正常 1删除';

-- comment quota.t_quota_rec_qc
COMMENT ON COLUMN "quota"."t_quota_rec_qc"."org_id" IS '所属机构ID';

-- matview public.mv_quality_trend_monthly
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

-- index public.mv_quality_trend_monthly
CREATE UNIQUE INDEX idx_mv_quality_trend_unique ON public.mv_quality_trend_monthly USING btree (indicator_code, dept_id, month);

-- index quota.ph_assessment_indicators
CREATE UNIQUE INDEX ph_assessment_indicators_pkey1 ON quota.ph_assessment_indicators USING btree (id);

-- index quota.ph_assessment_scores
CREATE UNIQUE INDEX ph_assessment_scores_pkey1 ON quota.ph_assessment_scores USING btree (id);

-- index quota.t_quota_acc_chap
CREATE INDEX idx_accred_chapter ON quota.t_quota_acc_chap USING btree (part, sort_order);

-- index quota.t_quota_acc_ind
CREATE INDEX idx_accred_indicator ON quota.t_quota_acc_ind USING btree (section_id, is_key);

-- index quota.t_quota_acc_score
CREATE INDEX idx_accred_score ON quota.t_quota_acc_score USING btree (indicator_id, status);

-- index quota.t_quota_acc_sec
CREATE INDEX idx_accred_section ON quota.t_quota_acc_sec USING btree (chapter_id, sort_order);

-- index quota.t_quota_home_qc
CREATE INDEX idx_homepage_qc_date ON quota.t_quota_home_qc USING btree (check_date);

-- index quota.t_quota_home_qc
CREATE INDEX idx_homepage_qc_dept ON quota.t_quota_home_qc USING btree (department_id);

-- index quota.t_quota_home_qc
CREATE INDEX idx_homepage_qc_org ON quota.t_quota_home_qc USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index quota.t_quota_home_qc
CREATE INDEX idx_homepage_qc_status ON quota.t_quota_home_qc USING btree (status);

-- index quota.t_quota_metric
CREATE INDEX idx_metric_config_code ON quota.t_quota_metric USING btree (metric_code);

-- index quota.t_quota_metric
CREATE INDEX idx_metric_config_group ON quota.t_quota_metric USING btree (metric_group, is_active);

-- index quota.t_quota_metric
CREATE INDEX idx_metric_config_sort ON quota.t_quota_metric USING btree (sort_order);

-- index quota.t_quota_metric_data
CREATE INDEX idx_metric_data_dept_period ON quota.t_quota_metric_data USING btree (report_dept_id, report_period DESC);

-- index quota.t_quota_metric_data
CREATE INDEX idx_metric_data_metric ON quota.t_quota_metric_data USING btree (metric_id);

-- index quota.t_quota_metric_data
CREATE INDEX idx_metric_data_period ON quota.t_quota_metric_data USING btree (report_period DESC);

-- index quota.t_quota_metric_tgt
CREATE INDEX idx_metric_target_dept ON quota.t_quota_metric_tgt USING btree (report_dept_id, target_year DESC);

-- index quota.t_quota_metric_tgt
CREATE INDEX idx_metric_target_metric ON quota.t_quota_metric_tgt USING btree (metric_id, target_year);

-- index quota.t_quota_ph_ind
CREATE INDEX idx_ph_assessment_indicators_dim ON quota.t_quota_ph_ind USING btree (dimension);

-- index quota.t_quota_ph_score
CREATE INDEX idx_ph_assessment_scores_indicator ON quota.t_quota_ph_score USING btree (indicator_id);

-- index quota.t_quota_qc_data
CREATE INDEX idx_quality_data_dept ON quota.t_quota_qc_data USING btree (dept_id, indicator_code, period_start);

-- index quota.t_quota_qc_data
CREATE INDEX idx_quality_data_indicator ON quota.t_quota_qc_data USING btree (indicator_code, period_start DESC);

-- index quota.t_quota_qc_data
CREATE INDEX idx_quality_data_org ON quota.t_quota_qc_data USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index quota.t_quota_qc_ind
CREATE INDEX idx_quality_indicator_category ON quota.t_quota_qc_ind USING btree (category, is_active);

-- index quota.t_quota_qc_ind
CREATE INDEX idx_quality_indicator_org ON quota.t_quota_qc_ind USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index quota.t_quota_rec_qc
CREATE INDEX idx_record_qc_date ON quota.t_quota_rec_qc USING btree (qc_date);

-- index quota.t_quota_rec_qc
CREATE INDEX idx_record_qc_dept ON quota.t_quota_rec_qc USING btree (department_id);

-- index quota.t_quota_rec_qc
CREATE INDEX idx_record_qc_org ON quota.t_quota_rec_qc USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index quota.t_quota_rec_qc
CREATE INDEX idx_record_qc_qctype ON quota.t_quota_rec_qc USING btree (qc_type);

-- index quota.t_quota_rec_qc
CREATE INDEX idx_record_qc_status ON quota.t_quota_rec_qc USING btree (status);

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

-- trigger quota.t_quota_acc_score
CREATE TRIGGER trg_accred_updated_at BEFORE UPDATE ON quota.t_quota_acc_score FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger quota.t_quota_acc_score
CREATE TRIGGER trg_audit_accred AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_acc_score FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger quota.t_quota_home_qc
CREATE TRIGGER trg_audit_homepage_qc AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_home_qc FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger quota.t_quota_home_qc
CREATE TRIGGER trg_homepage_qc_updated_at BEFORE UPDATE ON quota.t_quota_home_qc FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger quota.t_quota_qc_data
CREATE TRIGGER trg_audit_quality_data AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_qc_data FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger quota.t_quota_qc_data
CREATE TRIGGER trg_quality_data_updated_at BEFORE UPDATE ON quota.t_quota_qc_data FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger quota.t_quota_qc_ind
CREATE TRIGGER trg_audit_quality_indicator AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_qc_ind FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger quota.t_quota_qc_ind
CREATE TRIGGER trg_quality_indicator_updated_at BEFORE UPDATE ON quota.t_quota_qc_ind FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger quota.t_quota_rec_qc
CREATE TRIGGER trg_audit_record_qc AFTER INSERT OR DELETE OR UPDATE ON quota.t_quota_rec_qc FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger quota.t_quota_rec_qc
CREATE TRIGGER trg_record_qc_updated_at BEFORE UPDATE ON quota.t_quota_rec_qc FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
