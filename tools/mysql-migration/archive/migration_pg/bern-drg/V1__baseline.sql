-- bern-drg 服务 baseline（V1）
-- 来源：docs/数据库初始化脚本.sql 按归属拆分（约定文档第 2 节）
-- 已部署环境首次接入：使用 migration.run(..., baseline_version=1) 登记，不重复执行

-- schema drg
CREATE SCHEMA IF NOT EXISTS drg AUTHORIZATION med_admin;

-- sequence drg.cn_drg_catalog_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.cn_drg_catalog_id_seq;

-- sequence drg.drg_anomaly_record_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.drg_anomaly_record_id_seq;

-- sequence drg.drg_group_analysis_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.drg_group_analysis_id_seq;

-- sequence drg.hqms_field_mapping_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.hqms_field_mapping_id_seq;

-- sequence drg.medical_dept_dict_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.medical_dept_dict_id_seq;

-- sequence drg.medical_record_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.medical_record_id_seq;

-- sequence drg.performance_indicator_ext_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.performance_indicator_ext_id_seq;

-- sequence drg.performance_indicator_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.performance_indicator_id_seq;

-- sequence drg.single_disease_catalog_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.single_disease_catalog_id_seq;

-- sequence drg.surgery_level_catalog_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.surgery_level_catalog_id_seq;

-- sequence drg.t_drg_main_id_seq
CREATE SEQUENCE IF NOT EXISTS drg.t_drg_main_id_seq;

-- table drg.t_drg_anomaly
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

-- comment drg.t_drg_anomaly
COMMENT ON TABLE "drg"."t_drg_anomaly" IS 'DRG入组异常记录表';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."id" IS '主键ID';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."record_id" IS 'recordID';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."drg_code" IS 'drg编码';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."drg_name" IS 'drg名称';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."anomaly_type" IS 'anomaly_type';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."anomaly_detail" IS 'anomaly_detail';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."severity" IS 'severity';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."status" IS '状态';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."reviewer_id" IS 'reviewerID';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."reviewed_at" IS '时间';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."review_comment" IS 'review_comment';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."created_at" IS '创建时间';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."updated_at" IS '更新时间';

-- comment drg.t_drg_anomaly
COMMENT ON COLUMN "drg"."t_drg_anomaly"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_cn_catalog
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

-- comment drg.t_drg_cn_catalog
COMMENT ON TABLE "drg"."t_drg_cn_catalog" IS 'CN-DRG分组目录表';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."id" IS '主键ID';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."mdc_code" IS 'mdc编码';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."mdc_name" IS 'mdc名称';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."adrg_code" IS 'adrg编码';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."adrg_name" IS 'adrg名称';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."drg_code" IS 'drg编码';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."drg_name" IS 'drg名称';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."specialty" IS 'specialty';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."manual_version" IS 'manual_version';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."is_active" IS '是否启用';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."created_at" IS '创建时间';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."updated_at" IS '更新时间';

-- comment drg.t_drg_cn_catalog
COMMENT ON COLUMN "drg"."t_drg_cn_catalog"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_dept_dict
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

-- comment drg.t_drg_dept_dict
COMMENT ON TABLE "drg"."t_drg_dept_dict" IS '医疗科室标准字典表';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."id" IS '主键ID';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."dept_code" IS 'dept编码';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."dept_name" IS 'dept名称';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."dept_category" IS 'dept_category';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."source_note" IS 'source_note';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."created_at" IS '创建时间';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."updated_at" IS '更新时间';

-- comment drg.t_drg_dept_dict
COMMENT ON COLUMN "drg"."t_drg_dept_dict"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_group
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

-- comment drg.t_drg_group
COMMENT ON TABLE "drg"."t_drg_group" IS '病组深度分析表';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."id" IS '主键ID';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."drg_code" IS 'drg编码';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."drg_name" IS 'drg名称';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."mdc_code" IS 'mdc编码';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."analysis_period" IS 'analysis_period';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."case_count" IS 'case数量';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."avg_length_of_stay" IS 'avg_length_of_stay';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."avg_cost" IS 'avg_cost';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."cost_range_low" IS 'cost_range_low';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."cost_range_high" IS 'cost_range_high';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."mortality_count" IS 'mortality数量';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."readmission_count" IS 'readmission数量';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."complication_count" IS 'complication数量';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."weight_total" IS 'weight_total';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."points_total" IS 'points_total';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."risk_level" IS 'risk_level';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."created_at" IS '创建时间';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."updated_at" IS '更新时间';

-- comment drg.t_drg_group
COMMENT ON COLUMN "drg"."t_drg_group"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_hqms_map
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

-- comment drg.t_drg_hqms_map
COMMENT ON TABLE "drg"."t_drg_hqms_map" IS '病案首页字段映射表（HQMS=西医卫通=中医卫通）';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."id" IS '主键ID';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."field_name" IS 'field名称';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."hqms_code" IS 'hqms编码';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."xiyi_wt_code" IS 'xiyi_wt编码';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."zhongyi_wt_code" IS 'zhongyi_wt编码';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."created_at" IS '创建时间';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."updated_at" IS '更新时间';

-- comment drg.t_drg_hqms_map
COMMENT ON COLUMN "drg"."t_drg_hqms_map"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_main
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

-- comment drg.t_drg_main
COMMENT ON TABLE "drg"."t_drg_main" IS 'DRG分组主表';

-- table drg.t_drg_mr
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

-- comment drg.t_drg_mr
COMMENT ON TABLE "drg"."t_drg_mr" IS '病案首页原始数据宽表（外部ETL导入，只读）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."id" IS '主键ID';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."组织机构代码" IS '组织机构代码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."医疗机构名称" IS '医疗机构名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病案号" IS '病案号';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."住院次数" IS '住院次数';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院时间" IS '入院时间';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院时间" IS '出院时间';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."健康卡号" IS '健康卡号';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."医疗付费方式" IS '医疗付费方式';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."姓名" IS '姓名';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."性别" IS '性别';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出生日期" IS '出生日期';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."年龄（岁）" IS '年龄（岁）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."国籍" IS '国籍';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."婚姻" IS '婚姻';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."职业" IS '职业';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."民族" IS '民族';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."证件类别" IS '证件类别';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."籍贯省（自治区、直辖市）" IS '籍贯省（自治区、直辖市）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."户口地址" IS '户口地址';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."户口地址邮政编码" IS '户口地址邮政编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."现住址" IS '现住址';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."现住址电话" IS '现住址电话';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."现住址邮政编码" IS '现住址邮政编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."工作单位及地址" IS '工作单位及地址';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."工作单位电话" IS '工作单位电话';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."工作单位邮政编码" IS '工作单位邮政编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人姓名" IS '联系人姓名';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人关系" IS '联系人关系';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人地址" IS '联系人地址';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."联系人电话" IS '联系人电话';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."是否为日间手术" IS '是否为日间手术';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院途径" IS '入院途径';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院科别" IS '入院科别';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院病房" IS '入院病房';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."转科科别" IS '转科科别';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院科别" IS '出院科别';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院病房" IS '出院病房';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."实际住院（天）" IS '实际住院（天）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."门（急）诊诊断编码" IS '门（急）诊诊断编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."门（急）诊诊断名称" IS '门（急）诊诊断名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院时情况" IS '入院时情况';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院诊断编码" IS '入院诊断编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院诊断名称" IS '入院诊断名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."入院后确诊日期" IS '入院后确诊日期';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院主要诊断编码" IS '出院主要诊断编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院主要诊断名称" IS '出院主要诊断名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院主要诊断入院病情" IS '出院主要诊断入院病情';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要诊断出院情况" IS '主要诊断出院情况';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码1" IS '出院其他诊断编码1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称1" IS '出院其他诊断名称1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情1" IS '出院其他诊断入院病情1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况1" IS '其他诊断出院情况1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码2" IS '出院其他诊断编码2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称2" IS '出院其他诊断名称2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情2" IS '出院其他诊断入院病情2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况2" IS '其他诊断出院情况2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码3" IS '出院其他诊断编码3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称3" IS '出院其他诊断名称3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情3" IS '出院其他诊断入院病情3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况3" IS '其他诊断出院情况3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码4" IS '出院其他诊断编码4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称4" IS '出院其他诊断名称4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情4" IS '出院其他诊断入院病情4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况4" IS '其他诊断出院情况4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码5" IS '出院其他诊断编码5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称5" IS '出院其他诊断名称5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情5" IS '出院其他诊断入院病情5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况5" IS '其他诊断出院情况5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码6" IS '出院其他诊断编码6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称6" IS '出院其他诊断名称6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情6" IS '出院其他诊断入院病情6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况6" IS '其他诊断出院情况6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码7" IS '出院其他诊断编码7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称7" IS '出院其他诊断名称7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情7" IS '出院其他诊断入院病情7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况7" IS '其他诊断出院情况7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码8" IS '出院其他诊断编码8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称8" IS '出院其他诊断名称8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情8" IS '出院其他诊断入院病情8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况8" IS '其他诊断出院情况8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码9" IS '出院其他诊断编码9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称9" IS '出院其他诊断名称9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情9" IS '出院其他诊断入院病情9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况9" IS '其他诊断出院情况9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码10" IS '出院其他诊断编码10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称10" IS '出院其他诊断名称10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情10" IS '出院其他诊断入院病情10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况10" IS '其他诊断出院情况10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码11" IS '出院其他诊断编码11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称11" IS '出院其他诊断名称11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情11" IS '出院其他诊断入院病情11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况11" IS '其他诊断出院情况11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码12" IS '出院其他诊断编码12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称12" IS '出院其他诊断名称12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情12" IS '出院其他诊断入院病情12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况12" IS '其他诊断出院情况12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码13" IS '出院其他诊断编码13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称13" IS '出院其他诊断名称13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情13" IS '出院其他诊断入院病情13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况13" IS '其他诊断出院情况13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码14" IS '出院其他诊断编码14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称14" IS '出院其他诊断名称14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情14" IS '出院其他诊断入院病情14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况14" IS '其他诊断出院情况14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码15" IS '出院其他诊断编码15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称15" IS '出院其他诊断名称15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情15" IS '出院其他诊断入院病情15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况15" IS '其他诊断出院情况15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码16" IS '出院其他诊断编码16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称16" IS '出院其他诊断名称16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情16" IS '出院其他诊断入院病情16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况16" IS '其他诊断出院情况16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码17" IS '出院其他诊断编码17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称17" IS '出院其他诊断名称17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情17" IS '出院其他诊断入院病情17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况17" IS '其他诊断出院情况17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码18" IS '出院其他诊断编码18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称18" IS '出院其他诊断名称18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情18" IS '出院其他诊断入院病情18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况18" IS '其他诊断出院情况18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码19" IS '出院其他诊断编码19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称19" IS '出院其他诊断名称19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情19" IS '出院其他诊断入院病情19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况19" IS '其他诊断出院情况19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码20" IS '出院其他诊断编码20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称20" IS '出院其他诊断名称20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情20" IS '出院其他诊断入院病情20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况20" IS '其他诊断出院情况20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码21" IS '出院其他诊断编码21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称21" IS '出院其他诊断名称21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情21" IS '出院其他诊断入院病情21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况21" IS '其他诊断出院情况21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码22" IS '出院其他诊断编码22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称22" IS '出院其他诊断名称22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情22" IS '出院其他诊断入院病情22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况22" IS '其他诊断出院情况22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码23" IS '出院其他诊断编码23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称23" IS '出院其他诊断名称23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情23" IS '出院其他诊断入院病情23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况23" IS '其他诊断出院情况23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码24" IS '出院其他诊断编码24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称24" IS '出院其他诊断名称24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情24" IS '出院其他诊断入院病情24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况24" IS '其他诊断出院情况24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码25" IS '出院其他诊断编码25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称25" IS '出院其他诊断名称25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情25" IS '出院其他诊断入院病情25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况25" IS '其他诊断出院情况25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码26" IS '出院其他诊断编码26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称26" IS '出院其他诊断名称26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情26" IS '出院其他诊断入院病情26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况26" IS '其他诊断出院情况26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码27" IS '出院其他诊断编码27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称27" IS '出院其他诊断名称27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情27" IS '出院其他诊断入院病情27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况27" IS '其他诊断出院情况27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码28" IS '出院其他诊断编码28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称28" IS '出院其他诊断名称28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情28" IS '出院其他诊断入院病情28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况28" IS '其他诊断出院情况28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码29" IS '出院其他诊断编码29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称29" IS '出院其他诊断名称29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情29" IS '出院其他诊断入院病情29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况29" IS '其他诊断出院情况29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码30" IS '出院其他诊断编码30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称30" IS '出院其他诊断名称30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情30" IS '出院其他诊断入院病情30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况30" IS '其他诊断出院情况30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码31" IS '出院其他诊断编码31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称31" IS '出院其他诊断名称31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情31" IS '出院其他诊断入院病情31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况31" IS '其他诊断出院情况31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码32" IS '出院其他诊断编码32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称32" IS '出院其他诊断名称32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情32" IS '出院其他诊断入院病情32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况32" IS '其他诊断出院情况32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码33" IS '出院其他诊断编码33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称33" IS '出院其他诊断名称33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情33" IS '出院其他诊断入院病情33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况33" IS '其他诊断出院情况33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码34" IS '出院其他诊断编码34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称34" IS '出院其他诊断名称34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情34" IS '出院其他诊断入院病情34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况34" IS '其他诊断出院情况34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码35" IS '出院其他诊断编码35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称35" IS '出院其他诊断名称35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情35" IS '出院其他诊断入院病情35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况35" IS '其他诊断出院情况35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码36" IS '出院其他诊断编码36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称36" IS '出院其他诊断名称36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情36" IS '出院其他诊断入院病情36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况36" IS '其他诊断出院情况36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码37" IS '出院其他诊断编码37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称37" IS '出院其他诊断名称37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情37" IS '出院其他诊断入院病情37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况37" IS '其他诊断出院情况37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码38" IS '出院其他诊断编码38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称38" IS '出院其他诊断名称38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情38" IS '出院其他诊断入院病情38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况38" IS '其他诊断出院情况38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码39" IS '出院其他诊断编码39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称39" IS '出院其他诊断名称39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情39" IS '出院其他诊断入院病情39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况39" IS '其他诊断出院情况39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断编码40" IS '出院其他诊断编码40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断名称40" IS '出院其他诊断名称40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院其他诊断入院病情40" IS '出院其他诊断入院病情40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他诊断出院情况40" IS '其他诊断出院情况40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断编码" IS '病理诊断编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断名称" IS '病理诊断名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理号" IS '病理号';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断编码1" IS '病理诊断编码1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断名称1" IS '病理诊断名称1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理号1" IS '病理号1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断编码2" IS '病理诊断编码2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理诊断名称2" IS '病理诊断名称2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病理号2" IS '病理号2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."损伤、中毒外部原因编码" IS '损伤、中毒外部原因编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."损伤、中毒外部原因名称" IS '损伤、中毒外部原因名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."有无药物过敏" IS '有无药物过敏';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."过敏药物名称" IS '过敏药物名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."HBsAg" IS 'HQMS: F10 / 西医卫通: RYH_XS / 中医卫通: ZFJE';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."HCV-Ab" IS 'HQMS: F11 / 西医卫通: ZFY / 中医卫通: YLFWF';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."HIV-Ab" IS 'HQMS: F12 / 西医卫通: ZFJE / 中医卫通: BZLZF';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."科主任编码" IS '科主任编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."科主任" IS '科主任';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主（副主）任医师编码" IS '主（副主）任医师编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主（副主）任医师" IS '主（副主）任医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主治医师编码" IS '主治医师编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主治医师" IS '主治医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."住院医师编码" IS '住院医师编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."住院医师" IS '住院医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."责任护士编码" IS '责任护士编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."责任护士" IS '责任护士';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."进修医师" IS '进修医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."实习医师" IS '实习医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."编码员" IS '编码员';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."病案质量" IS '病案质量';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."质控医师" IS '质控医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."质控护师" IS '质控护师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."质控日期" IS '质控日期';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."死亡患者尸检" IS '死亡患者尸检';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."ABO血型" IS 'HQMS: C26C / 西医卫通: ZCYF1 / 中医卫通: ZCYJF';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."Rh血型" IS 'HQMS: C27C / 西医卫通: XF / 中医卫通: ZYTNZL';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作编码" IS '主要手术操作编码';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作名称" IS '主要手术操作名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作日期" IS '主要手术操作日期';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作级别" IS '主要手术操作级别';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术持续时间" IS '主要手术持续时间';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作术者" IS '主要手术操作术者';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作Ⅰ助" IS '主要手术操作Ⅰ助';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作Ⅱ助" IS '主要手术操作Ⅱ助';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作切口愈合等级" IS '主要手术操作切口愈合等级';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作麻醉方式" IS '主要手术操作麻醉方式';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术麻醉分级" IS '主要手术麻醉分级';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."主要手术操作麻醉医师" IS '主要手术操作麻醉医师';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码1" IS '其他手术操作编码1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称1" IS '其他手术操作名称1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期1" IS '其他手术操作日期1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别1" IS '其他手术操作级别1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间1" IS '其他手术持续时间1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者1" IS '其他手术操作术者1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助1" IS '其他手术操作Ⅰ助1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助1" IS '其他手术操作Ⅱ助1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级1" IS '其他手术操作切口愈合等级1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式1" IS '其他手术操作麻醉方式1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级1" IS '其他手术麻醉分级1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师1" IS '其他手术操作麻醉医师1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码2" IS '其他手术操作编码2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称2" IS '其他手术操作名称2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期2" IS '其他手术操作日期2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别2" IS '其他手术操作级别2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间2" IS '其他手术持续时间2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者2" IS '其他手术操作术者2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助2" IS '其他手术操作Ⅰ助2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助2" IS '其他手术操作Ⅱ助2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级2" IS '其他手术操作切口愈合等级2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式2" IS '其他手术操作麻醉方式2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级2" IS '其他手术麻醉分级2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师2" IS '其他手术操作麻醉医师2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码3" IS '其他手术操作编码3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称3" IS '其他手术操作名称3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期3" IS '其他手术操作日期3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别3" IS '其他手术操作级别3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间3" IS '其他手术持续时间3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者3" IS '其他手术操作术者3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助3" IS '其他手术操作Ⅰ助3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助3" IS '其他手术操作Ⅱ助3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级3" IS '其他手术操作切口愈合等级3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式3" IS '其他手术操作麻醉方式3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级3" IS '其他手术麻醉分级3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师3" IS '其他手术操作麻醉医师3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码4" IS '其他手术操作编码4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称4" IS '其他手术操作名称4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期4" IS '其他手术操作日期4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别4" IS '其他手术操作级别4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间4" IS '其他手术持续时间4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者4" IS '其他手术操作术者4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助4" IS '其他手术操作Ⅰ助4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助4" IS '其他手术操作Ⅱ助4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级4" IS '其他手术操作切口愈合等级4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式4" IS '其他手术操作麻醉方式4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级4" IS '其他手术麻醉分级4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师4" IS '其他手术操作麻醉医师4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码5" IS '其他手术操作编码5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称5" IS '其他手术操作名称5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期5" IS '其他手术操作日期5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别5" IS '其他手术操作级别5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间5" IS '其他手术持续时间5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者5" IS '其他手术操作术者5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助5" IS '其他手术操作Ⅰ助5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助5" IS '其他手术操作Ⅱ助5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级5" IS '其他手术操作切口愈合等级5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式5" IS '其他手术操作麻醉方式5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级5" IS '其他手术麻醉分级5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师5" IS '其他手术操作麻醉医师5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码6" IS '其他手术操作编码6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称6" IS '其他手术操作名称6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期6" IS '其他手术操作日期6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别6" IS '其他手术操作级别6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间6" IS '其他手术持续时间6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者6" IS '其他手术操作术者6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助6" IS '其他手术操作Ⅰ助6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助6" IS '其他手术操作Ⅱ助6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级6" IS '其他手术操作切口愈合等级6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式6" IS '其他手术操作麻醉方式6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级6" IS '其他手术麻醉分级6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师6" IS '其他手术操作麻醉医师6';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码7" IS '其他手术操作编码7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称7" IS '其他手术操作名称7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期7" IS '其他手术操作日期7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别7" IS '其他手术操作级别7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间7" IS '其他手术持续时间7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者7" IS '其他手术操作术者7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助7" IS '其他手术操作Ⅰ助7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助7" IS '其他手术操作Ⅱ助7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级7" IS '其他手术操作切口愈合等级7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式7" IS '其他手术操作麻醉方式7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级7" IS '其他手术麻醉分级7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师7" IS '其他手术操作麻醉医师7';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码8" IS '其他手术操作编码8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称8" IS '其他手术操作名称8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期8" IS '其他手术操作日期8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别8" IS '其他手术操作级别8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间8" IS '其他手术持续时间8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者8" IS '其他手术操作术者8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助8" IS '其他手术操作Ⅰ助8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助8" IS '其他手术操作Ⅱ助8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级8" IS '其他手术操作切口愈合等级8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式8" IS '其他手术操作麻醉方式8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级8" IS '其他手术麻醉分级8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师8" IS '其他手术操作麻醉医师8';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码9" IS '其他手术操作编码9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称9" IS '其他手术操作名称9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期9" IS '其他手术操作日期9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别9" IS '其他手术操作级别9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间9" IS '其他手术持续时间9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者9" IS '其他手术操作术者9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助9" IS '其他手术操作Ⅰ助9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助9" IS '其他手术操作Ⅱ助9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级9" IS '其他手术操作切口愈合等级9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式9" IS '其他手术操作麻醉方式9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级9" IS '其他手术麻醉分级9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师9" IS '其他手术操作麻醉医师9';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码10" IS '其他手术操作编码10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称10" IS '其他手术操作名称10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期10" IS '其他手术操作日期10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别10" IS '其他手术操作级别10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间10" IS '其他手术持续时间10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者10" IS '其他手术操作术者10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助10" IS '其他手术操作Ⅰ助10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助10" IS '其他手术操作Ⅱ助10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级10" IS '其他手术操作切口愈合等级10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式10" IS '其他手术操作麻醉方式10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级10" IS '其他手术麻醉分级10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师10" IS '其他手术操作麻醉医师10';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码11" IS '其他手术操作编码11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称11" IS '其他手术操作名称11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期11" IS '其他手术操作日期11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别11" IS '其他手术操作级别11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间11" IS '其他手术持续时间11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者11" IS '其他手术操作术者11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助11" IS '其他手术操作Ⅰ助11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助11" IS '其他手术操作Ⅱ助11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级11" IS '其他手术操作切口愈合等级11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式11" IS '其他手术操作麻醉方式11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级11" IS '其他手术麻醉分级11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师11" IS '其他手术操作麻醉医师11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码12" IS '其他手术操作编码12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称12" IS '其他手术操作名称12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期12" IS '其他手术操作日期12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别12" IS '其他手术操作级别12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间12" IS '其他手术持续时间12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者12" IS '其他手术操作术者12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助12" IS '其他手术操作Ⅰ助12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助12" IS '其他手术操作Ⅱ助12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级12" IS '其他手术操作切口愈合等级12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式12" IS '其他手术操作麻醉方式12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级12" IS '其他手术麻醉分级12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师12" IS '其他手术操作麻醉医师12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码13" IS '其他手术操作编码13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称13" IS '其他手术操作名称13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期13" IS '其他手术操作日期13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别13" IS '其他手术操作级别13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间13" IS '其他手术持续时间13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者13" IS '其他手术操作术者13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助13" IS '其他手术操作Ⅰ助13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助13" IS '其他手术操作Ⅱ助13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级13" IS '其他手术操作切口愈合等级13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式13" IS '其他手术操作麻醉方式13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级13" IS '其他手术麻醉分级13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师13" IS '其他手术操作麻醉医师13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码14" IS '其他手术操作编码14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称14" IS '其他手术操作名称14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期14" IS '其他手术操作日期14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别14" IS '其他手术操作级别14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间14" IS '其他手术持续时间14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者14" IS '其他手术操作术者14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助14" IS '其他手术操作Ⅰ助14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助14" IS '其他手术操作Ⅱ助14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级14" IS '其他手术操作切口愈合等级14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式14" IS '其他手术操作麻醉方式14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级14" IS '其他手术麻醉分级14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师14" IS '其他手术操作麻醉医师14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码15" IS '其他手术操作编码15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称15" IS '其他手术操作名称15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期15" IS '其他手术操作日期15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别15" IS '其他手术操作级别15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间15" IS '其他手术持续时间15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者15" IS '其他手术操作术者15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助15" IS '其他手术操作Ⅰ助15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助15" IS '其他手术操作Ⅱ助15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级15" IS '其他手术操作切口愈合等级15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式15" IS '其他手术操作麻醉方式15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级15" IS '其他手术麻醉分级15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师15" IS '其他手术操作麻醉医师15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码16" IS '其他手术操作编码16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称16" IS '其他手术操作名称16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期16" IS '其他手术操作日期16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别16" IS '其他手术操作级别16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间16" IS '其他手术持续时间16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者16" IS '其他手术操作术者16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助16" IS '其他手术操作Ⅰ助16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助16" IS '其他手术操作Ⅱ助16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级16" IS '其他手术操作切口愈合等级16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式16" IS '其他手术操作麻醉方式16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级16" IS '其他手术麻醉分级16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师16" IS '其他手术操作麻醉医师16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码17" IS '其他手术操作编码17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称17" IS '其他手术操作名称17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期17" IS '其他手术操作日期17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别17" IS '其他手术操作级别17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间17" IS '其他手术持续时间17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者17" IS '其他手术操作术者17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助17" IS '其他手术操作Ⅰ助17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助17" IS '其他手术操作Ⅱ助17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级17" IS '其他手术操作切口愈合等级17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式17" IS '其他手术操作麻醉方式17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级17" IS '其他手术麻醉分级17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师17" IS '其他手术操作麻醉医师17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码18" IS '其他手术操作编码18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称18" IS '其他手术操作名称18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期18" IS '其他手术操作日期18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别18" IS '其他手术操作级别18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间18" IS '其他手术持续时间18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者18" IS '其他手术操作术者18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助18" IS '其他手术操作Ⅰ助18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助18" IS '其他手术操作Ⅱ助18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级18" IS '其他手术操作切口愈合等级18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式18" IS '其他手术操作麻醉方式18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级18" IS '其他手术麻醉分级18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师18" IS '其他手术操作麻醉医师18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码19" IS '其他手术操作编码19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称19" IS '其他手术操作名称19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期19" IS '其他手术操作日期19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别19" IS '其他手术操作级别19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间19" IS '其他手术持续时间19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者19" IS '其他手术操作术者19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助19" IS '其他手术操作Ⅰ助19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助19" IS '其他手术操作Ⅱ助19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级19" IS '其他手术操作切口愈合等级19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式19" IS '其他手术操作麻醉方式19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级19" IS '其他手术麻醉分级19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师19" IS '其他手术操作麻醉医师19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码20" IS '其他手术操作编码20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称20" IS '其他手术操作名称20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期20" IS '其他手术操作日期20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别20" IS '其他手术操作级别20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间20" IS '其他手术持续时间20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者20" IS '其他手术操作术者20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助20" IS '其他手术操作Ⅰ助20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助20" IS '其他手术操作Ⅱ助20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级20" IS '其他手术操作切口愈合等级20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式20" IS '其他手术操作麻醉方式20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级20" IS '其他手术麻醉分级20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师20" IS '其他手术操作麻醉医师20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码21" IS '其他手术操作编码21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称21" IS '其他手术操作名称21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期21" IS '其他手术操作日期21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别21" IS '其他手术操作级别21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间21" IS '其他手术持续时间21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者21" IS '其他手术操作术者21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助21" IS '其他手术操作Ⅰ助21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助21" IS '其他手术操作Ⅱ助21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级21" IS '其他手术操作切口愈合等级21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式21" IS '其他手术操作麻醉方式21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级21" IS '其他手术麻醉分级21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师21" IS '其他手术操作麻醉医师21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码22" IS '其他手术操作编码22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称22" IS '其他手术操作名称22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期22" IS '其他手术操作日期22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别22" IS '其他手术操作级别22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间22" IS '其他手术持续时间22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者22" IS '其他手术操作术者22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助22" IS '其他手术操作Ⅰ助22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助22" IS '其他手术操作Ⅱ助22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级22" IS '其他手术操作切口愈合等级22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式22" IS '其他手术操作麻醉方式22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级22" IS '其他手术麻醉分级22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师22" IS '其他手术操作麻醉医师22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码23" IS '其他手术操作编码23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称23" IS '其他手术操作名称23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期23" IS '其他手术操作日期23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别23" IS '其他手术操作级别23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间23" IS '其他手术持续时间23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者23" IS '其他手术操作术者23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助23" IS '其他手术操作Ⅰ助23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助23" IS '其他手术操作Ⅱ助23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级23" IS '其他手术操作切口愈合等级23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式23" IS '其他手术操作麻醉方式23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级23" IS '其他手术麻醉分级23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师23" IS '其他手术操作麻醉医师23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码24" IS '其他手术操作编码24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称24" IS '其他手术操作名称24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期24" IS '其他手术操作日期24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别24" IS '其他手术操作级别24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间24" IS '其他手术持续时间24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者24" IS '其他手术操作术者24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助24" IS '其他手术操作Ⅰ助24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助24" IS '其他手术操作Ⅱ助24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级24" IS '其他手术操作切口愈合等级24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式24" IS '其他手术操作麻醉方式24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级24" IS '其他手术麻醉分级24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师24" IS '其他手术操作麻醉医师24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码25" IS '其他手术操作编码25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称25" IS '其他手术操作名称25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期25" IS '其他手术操作日期25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别25" IS '其他手术操作级别25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间25" IS '其他手术持续时间25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者25" IS '其他手术操作术者25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助25" IS '其他手术操作Ⅰ助25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助25" IS '其他手术操作Ⅱ助25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级25" IS '其他手术操作切口愈合等级25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式25" IS '其他手术操作麻醉方式25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级25" IS '其他手术麻醉分级25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师25" IS '其他手术操作麻醉医师25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码26" IS '其他手术操作编码26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称26" IS '其他手术操作名称26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期26" IS '其他手术操作日期26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别26" IS '其他手术操作级别26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间26" IS '其他手术持续时间26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者26" IS '其他手术操作术者26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助26" IS '其他手术操作Ⅰ助26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助26" IS '其他手术操作Ⅱ助26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级26" IS '其他手术操作切口愈合等级26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式26" IS '其他手术操作麻醉方式26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级26" IS '其他手术麻醉分级26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师26" IS '其他手术操作麻醉医师26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码27" IS '其他手术操作编码27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称27" IS '其他手术操作名称27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期27" IS '其他手术操作日期27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别27" IS '其他手术操作级别27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间27" IS '其他手术持续时间27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者27" IS '其他手术操作术者27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助27" IS '其他手术操作Ⅰ助27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助27" IS '其他手术操作Ⅱ助27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级27" IS '其他手术操作切口愈合等级27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式27" IS '其他手术操作麻醉方式27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级27" IS '其他手术麻醉分级27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师27" IS '其他手术操作麻醉医师27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码28" IS '其他手术操作编码28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称28" IS '其他手术操作名称28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期28" IS '其他手术操作日期28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别28" IS '其他手术操作级别28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间28" IS '其他手术持续时间28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者28" IS '其他手术操作术者28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助28" IS '其他手术操作Ⅰ助28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助28" IS '其他手术操作Ⅱ助28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级28" IS '其他手术操作切口愈合等级28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式28" IS '其他手术操作麻醉方式28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级28" IS '其他手术麻醉分级28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师28" IS '其他手术操作麻醉医师28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码29" IS '其他手术操作编码29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称29" IS '其他手术操作名称29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期29" IS '其他手术操作日期29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别29" IS '其他手术操作级别29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间29" IS '其他手术持续时间29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者29" IS '其他手术操作术者29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助29" IS '其他手术操作Ⅰ助29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助29" IS '其他手术操作Ⅱ助29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级29" IS '其他手术操作切口愈合等级29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式29" IS '其他手术操作麻醉方式29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级29" IS '其他手术麻醉分级29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师29" IS '其他手术操作麻醉医师29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码30" IS '其他手术操作编码30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称30" IS '其他手术操作名称30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期30" IS '其他手术操作日期30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别30" IS '其他手术操作级别30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间30" IS '其他手术持续时间30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者30" IS '其他手术操作术者30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助30" IS '其他手术操作Ⅰ助30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助30" IS '其他手术操作Ⅱ助30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级30" IS '其他手术操作切口愈合等级30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式30" IS '其他手术操作麻醉方式30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级30" IS '其他手术麻醉分级30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师30" IS '其他手术操作麻醉医师30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码31" IS '其他手术操作编码31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称31" IS '其他手术操作名称31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期31" IS '其他手术操作日期31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别31" IS '其他手术操作级别31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间31" IS '其他手术持续时间31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者31" IS '其他手术操作术者31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助31" IS '其他手术操作Ⅰ助31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助31" IS '其他手术操作Ⅱ助31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级31" IS '其他手术操作切口愈合等级31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式31" IS '其他手术操作麻醉方式31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级31" IS '其他手术麻醉分级31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师31" IS '其他手术操作麻醉医师31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码32" IS '其他手术操作编码32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称32" IS '其他手术操作名称32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期32" IS '其他手术操作日期32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别32" IS '其他手术操作级别32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间32" IS '其他手术持续时间32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者32" IS '其他手术操作术者32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助32" IS '其他手术操作Ⅰ助32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助32" IS '其他手术操作Ⅱ助32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级32" IS '其他手术操作切口愈合等级32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式32" IS '其他手术操作麻醉方式32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级32" IS '其他手术麻醉分级32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师32" IS '其他手术操作麻醉医师32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码33" IS '其他手术操作编码33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称33" IS '其他手术操作名称33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期33" IS '其他手术操作日期33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别33" IS '其他手术操作级别33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间33" IS '其他手术持续时间33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者33" IS '其他手术操作术者33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助33" IS '其他手术操作Ⅰ助33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助33" IS '其他手术操作Ⅱ助33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级33" IS '其他手术操作切口愈合等级33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式33" IS '其他手术操作麻醉方式33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级33" IS '其他手术麻醉分级33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师33" IS '其他手术操作麻醉医师33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码34" IS '其他手术操作编码34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称34" IS '其他手术操作名称34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期34" IS '其他手术操作日期34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别34" IS '其他手术操作级别34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间34" IS '其他手术持续时间34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者34" IS '其他手术操作术者34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助34" IS '其他手术操作Ⅰ助34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助34" IS '其他手术操作Ⅱ助34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级34" IS '其他手术操作切口愈合等级34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式34" IS '其他手术操作麻醉方式34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级34" IS '其他手术麻醉分级34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师34" IS '其他手术操作麻醉医师34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码35" IS '其他手术操作编码35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称35" IS '其他手术操作名称35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期35" IS '其他手术操作日期35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别35" IS '其他手术操作级别35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间35" IS '其他手术持续时间35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者35" IS '其他手术操作术者35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助35" IS '其他手术操作Ⅰ助35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助35" IS '其他手术操作Ⅱ助35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级35" IS '其他手术操作切口愈合等级35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式35" IS '其他手术操作麻醉方式35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级35" IS '其他手术麻醉分级35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师35" IS '其他手术操作麻醉医师35';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码36" IS '其他手术操作编码36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称36" IS '其他手术操作名称36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期36" IS '其他手术操作日期36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别36" IS '其他手术操作级别36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间36" IS '其他手术持续时间36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者36" IS '其他手术操作术者36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助36" IS '其他手术操作Ⅰ助36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助36" IS '其他手术操作Ⅱ助36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级36" IS '其他手术操作切口愈合等级36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式36" IS '其他手术操作麻醉方式36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级36" IS '其他手术麻醉分级36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师36" IS '其他手术操作麻醉医师36';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码37" IS '其他手术操作编码37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称37" IS '其他手术操作名称37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期37" IS '其他手术操作日期37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别37" IS '其他手术操作级别37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间37" IS '其他手术持续时间37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者37" IS '其他手术操作术者37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助37" IS '其他手术操作Ⅰ助37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助37" IS '其他手术操作Ⅱ助37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级37" IS '其他手术操作切口愈合等级37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式37" IS '其他手术操作麻醉方式37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级37" IS '其他手术麻醉分级37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师37" IS '其他手术操作麻醉医师37';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码38" IS '其他手术操作编码38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称38" IS '其他手术操作名称38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期38" IS '其他手术操作日期38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别38" IS '其他手术操作级别38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间38" IS '其他手术持续时间38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者38" IS '其他手术操作术者38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助38" IS '其他手术操作Ⅰ助38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助38" IS '其他手术操作Ⅱ助38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级38" IS '其他手术操作切口愈合等级38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式38" IS '其他手术操作麻醉方式38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级38" IS '其他手术麻醉分级38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术作麻醉医师38" IS '其他手术作麻醉医师38';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码39" IS '其他手术操作编码39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称39" IS '其他手术操作名称39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期39" IS '其他手术操作日期39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别39" IS '其他手术操作级别39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间39" IS '其他手术持续时间39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者39" IS '其他手术操作术者39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助39" IS '其他手术操作Ⅰ助39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助39" IS '其他手术操作Ⅱ助39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级39" IS '其他手术操作切口愈合等级39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式39" IS '其他手术操作麻醉方式39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级39" IS '其他手术麻醉分级39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师39" IS '其他手术操作麻醉医师39';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作编码40" IS '其他手术操作编码40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作名称40" IS '其他手术操作名称40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作日期40" IS '其他手术操作日期40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作级别40" IS '其他手术操作级别40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术持续时间40" IS '其他手术持续时间40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作术者40" IS '其他手术操作术者40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅰ助40" IS '其他手术操作Ⅰ助40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作Ⅱ助40" IS '其他手术操作Ⅱ助40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作切口愈合等级40" IS '其他手术操作切口愈合等级40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉方式40" IS '其他手术操作麻醉方式40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术麻醉分级40" IS '其他手术麻醉分级40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其他手术操作麻醉医师40" IS '其他手术操作麻醉医师40';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."特级护理天数" IS '特级护理天数';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."一级护理天数" IS '一级护理天数';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."二级护理天数" IS '二级护理天数';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."三级护理天数" IS '三级护理天数';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."输血反应" IS '输血反应';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."红细胞" IS '红细胞';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."血小板" IS '血小板';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."血浆" IS '血浆';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."全血" IS '全血';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."自体血回输" IS '自体血回输';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."年龄不足1周岁的年龄（天）" IS '年龄不足1周岁的年龄（天）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）" IS '新生儿出生体重（克）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）2" IS '新生儿出生体重（克）2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）3" IS '新生儿出生体重（克）3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）4" IS '新生儿出生体重（克）4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿出生体重（克）5" IS '新生儿出生体重（克）5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."新生儿入院体重（克）" IS '新生儿入院体重（克）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院前昏迷时间（天）" IS '颅脑损伤患者入院前昏迷时间（天）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院前昏迷时间（小时）" IS '颅脑损伤患者入院前昏迷时间（小时）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院前昏迷时间（分钟）" IS '颅脑损伤患者入院前昏迷时间（分钟）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院后昏迷时间（天）" IS '颅脑损伤患者入院后昏迷时间（天）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院后昏迷时间（小时）" IS '颅脑损伤患者入院后昏迷时间（小时）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."颅脑损伤患者入院后昏迷时间（分钟）" IS '颅脑损伤患者入院后昏迷时间（分钟）';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."有创呼吸机使用时间" IS '有创呼吸机使用时间';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称1" IS '重症监护室名称1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间1" IS '进入时间1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间1" IS '退出时间1';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称2" IS '重症监护室名称2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间2" IS '进入时间2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间2" IS '退出时间2';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称3" IS '重症监护室名称3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间3" IS '进入时间3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间3" IS '退出时间3';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称4" IS '重症监护室名称4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间4" IS '进入时间4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间4" IS '退出时间4';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."重症监护室名称5" IS '重症监护室名称5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."进入时间5" IS '进入时间5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."退出时间5" IS '退出时间5';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."是否有出院31日内再住院计划" IS '是否有出院31日内再住院计划';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."出院31天再住院计划目的" IS '出院31天再住院计划目的';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."离院方式" IS '离院方式';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."医嘱转院社区或乡镇卫生院名称" IS '医嘱转院社区或乡镇卫生院名称';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."住院总费用" IS '住院总费用';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."住院总费用其中自付金额" IS '住院总费用其中自付金额';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."1.一般医疗服务费" IS 'HQMS: D11';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."2.一般治疗操作费" IS 'HQMS: D12';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."3.护理费" IS 'HQMS: D13';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."4.综合医疗服务类其他费用" IS 'HQMS: D14';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."5.病理诊断费" IS 'HQMS: D15';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."6.实验室诊断费" IS 'HQMS: D16';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."7.影像学诊断费" IS 'HQMS: D17';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."8.临床诊断项目费" IS 'HQMS: D18';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."9.非手术治疗项目费" IS 'HQMS: D19';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：临床物理治疗费" IS '其中：临床物理治疗费';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."10.手术治疗费" IS 'HQMS: D20';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：麻醉费" IS '其中：麻醉费';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：手术费" IS '其中：手术费';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."11.康复费" IS 'HQMS: D21';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."12.中医治疗费" IS 'HQMS: D22';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."13.西药费" IS 'HQMS: D23';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."其中：抗菌药物费" IS '其中：抗菌药物费';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."14.中成药费" IS 'HQMS: D24';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."15.中草药费" IS 'HQMS: D25';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."16.血费" IS 'HQMS: D26';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."17.白蛋白类制品费" IS 'HQMS: D27';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."18.球蛋白类制品费" IS 'HQMS: D28';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."19.凝血因子类制品费" IS 'HQMS: D29';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."20.细胞因子类制品费" IS 'HQMS: D30';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."21.检查用一次性医用材料费" IS 'HQMS: D31';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."22.治疗用一次性医用材料费" IS 'HQMS: D32';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."23.手术用一次性医用材料费" IS 'HQMS: D33';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."24.其他费：" IS 'HQMS: D34';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."created_at" IS '创建时间';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."updated_at" IS '更新时间';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."is_deleted" IS '软删除：0正常 1删除';

-- comment drg.t_drg_mr
COMMENT ON COLUMN "drg"."t_drg_mr"."org_id" IS '所属机构ID';

-- table drg.t_drg_perf_ind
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

-- comment drg.t_drg_perf_ind
COMMENT ON TABLE "drg"."t_drg_perf_ind" IS '国考绩效监测指标定义表';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."id" IS '主键ID';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_no" IS '编码';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_code" IS 'indicator编码';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_name" IS 'indicator名称';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."is_national" IS '是否国考指标';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."indicator_type" IS 'indicator_type';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."unit" IS 'unit';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."orientation" IS 'orientation';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."formula" IS 'formula';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."numerator_desc" IS '描述';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."denominator_desc" IS '描述';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."notes" IS 'notes';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."data_source" IS 'data_source';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."interpreter" IS 'interpreter';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."manual_version" IS 'manual_version';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."sort_order" IS '排序序号';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."is_active" IS '是否启用';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."created_at" IS '创建时间';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."updated_at" IS '更新时间';

-- comment drg.t_drg_perf_ind
COMMENT ON COLUMN "drg"."t_drg_perf_ind"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_perf_ind_ext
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

-- comment drg.t_drg_perf_ind_ext
COMMENT ON TABLE "drg"."t_drg_perf_ind_ext" IS '指标延伸/子项公式表';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."id" IS '主键ID';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."indicator_id" IS 'indicatorID';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_no" IS '编码';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_name" IS 'ext名称';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_formula" IS 'ext_formula';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_unit" IS 'ext_unit';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_orientation" IS 'ext_orientation';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."ext_notes" IS 'ext_notes';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."sort_order" IS '排序序号';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."created_at" IS '创建时间';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."updated_at" IS '更新时间';

-- comment drg.t_drg_perf_ind_ext
COMMENT ON COLUMN "drg"."t_drg_perf_ind_ext"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_single_disease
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

-- comment drg.t_drg_single_disease
COMMENT ON TABLE "drg"."t_drg_single_disease" IS '单病种目录表';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."id" IS '主键ID';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."disease_code" IS 'disease编码';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."disease_name" IS 'disease名称';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."system_name" IS 'system名称';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."keywords" IS 'keywords';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."created_at" IS '创建时间';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."updated_at" IS '更新时间';

-- comment drg.t_drg_single_disease
COMMENT ON COLUMN "drg"."t_drg_single_disease"."is_deleted" IS '软删除：0正常 1删除';

-- table drg.t_drg_surgery_catalog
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

-- comment drg.t_drg_surgery_catalog
COMMENT ON TABLE "drg"."t_drg_surgery_catalog" IS '手术级别目录表';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."id" IS '主键ID';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."catalog_type" IS 'catalog_type';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."procedure_code" IS 'procedure编码';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."procedure_name" IS 'procedure名称';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."category" IS '分类';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."level" IS '级别';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."is_minimally_invasive" IS 'is_minimally_invasive';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."source_version" IS 'source_version';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."manual_version" IS 'manual_version';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."is_active" IS '是否启用';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."created_at" IS '创建时间';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."updated_at" IS '更新时间';

-- comment drg.t_drg_surgery_catalog
COMMENT ON COLUMN "drg"."t_drg_surgery_catalog"."is_deleted" IS '软删除：0正常 1删除';

-- view drg.medical_record_fact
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

-- index drg.t_drg_anomaly
CREATE INDEX idx_drg_anomaly_record ON drg.t_drg_anomaly USING btree (record_id);

-- index drg.t_drg_anomaly
CREATE INDEX idx_drg_anomaly_severity ON drg.t_drg_anomaly USING btree (severity, status);

-- index drg.t_drg_anomaly
CREATE INDEX idx_drg_anomaly_type ON drg.t_drg_anomaly USING btree (anomaly_type, status);

-- index drg.t_drg_cn_catalog
CREATE INDEX idx_cn_drg_adrg ON drg.t_drg_cn_catalog USING btree (adrg_code, is_active);

-- index drg.t_drg_cn_catalog
CREATE INDEX idx_cn_drg_drg ON drg.t_drg_cn_catalog USING btree (drg_code, is_active);

-- index drg.t_drg_cn_catalog
CREATE INDEX idx_cn_drg_mdc ON drg.t_drg_cn_catalog USING btree (mdc_code, is_active);

-- index drg.t_drg_group
CREATE INDEX idx_drg_analysis_drg ON drg.t_drg_group USING btree (drg_code, analysis_period DESC);

-- index drg.t_drg_group
CREATE INDEX idx_drg_analysis_mdc ON drg.t_drg_group USING btree (mdc_code, analysis_period DESC);

-- index drg.t_drg_group
CREATE INDEX idx_drg_analysis_period ON drg.t_drg_group USING btree (analysis_period DESC);

-- index drg.t_drg_main
CREATE INDEX idx_t_drg_main_code ON drg.t_drg_main USING btree (drg_code);

-- index drg.t_drg_main
CREATE INDEX idx_t_drg_main_record ON drg.t_drg_main USING btree (record_id);

-- index drg.t_drg_mr
CREATE INDEX idx_medical_record_dept_code ON drg.t_drg_mr USING btree ("出院科别") WHERE ("出院时间" ~ '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'::text);

-- index drg.t_drg_mr
CREATE INDEX idx_medical_record_discharge_time_pattern ON drg.t_drg_mr USING btree ("出院时间" text_pattern_ops) WHERE ("出院时间" ~ '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'::text);

-- index drg.t_drg_mr
CREATE INDEX idx_medical_record_org ON drg.t_drg_mr USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index drg.t_drg_mr
CREATE INDEX idx_medical_record_patient ON drg.t_drg_mr USING btree ("组织机构代码", "病案号", "住院次数");

-- index drg.t_drg_perf_ind
CREATE INDEX idx_perf_indicator_sort ON drg.t_drg_perf_ind USING btree (sort_order, is_active);

-- index drg.t_drg_perf_ind
CREATE INDEX idx_perf_indicator_type ON drg.t_drg_perf_ind USING btree (indicator_type, is_active);

-- index drg.t_drg_perf_ind_ext
CREATE INDEX idx_perf_ext_indicator ON drg.t_drg_perf_ind_ext USING btree (indicator_id);

-- index drg.t_drg_surgery_catalog
CREATE INDEX idx_surg_catalog_code ON drg.t_drg_surgery_catalog USING btree (procedure_code, is_active);

-- index drg.t_drg_surgery_catalog
CREATE INDEX idx_surg_catalog_type ON drg.t_drg_surgery_catalog USING btree (catalog_type, is_active);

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

-- trigger drg.t_drg_cn_catalog
CREATE TRIGGER trg_audit_cn_drg_catalog AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_cn_catalog FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_cn_catalog
CREATE TRIGGER trg_cn_drg_catalog_updated_at BEFORE UPDATE ON drg.t_drg_cn_catalog FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_dept_dict
CREATE TRIGGER trg_audit_medical_dept_dict AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_dept_dict FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_dept_dict
CREATE TRIGGER trg_medical_dept_dict_updated_at BEFORE UPDATE ON drg.t_drg_dept_dict FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_hqms_map
CREATE TRIGGER trg_audit_hqms_field_mapping AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_hqms_map FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_hqms_map
CREATE TRIGGER trg_hqms_field_mapping_updated_at BEFORE UPDATE ON drg.t_drg_hqms_map FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_mr
CREATE TRIGGER trg_audit_medical_record AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_mr FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_mr
CREATE TRIGGER trg_medical_record_updated_at BEFORE UPDATE ON drg.t_drg_mr FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_perf_ind
CREATE TRIGGER trg_audit_performance_indicator AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_perf_ind FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_perf_ind
CREATE TRIGGER trg_performance_indicator_updated_at BEFORE UPDATE ON drg.t_drg_perf_ind FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_perf_ind_ext
CREATE TRIGGER trg_audit_performance_indicator_ext AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_perf_ind_ext FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_perf_ind_ext
CREATE TRIGGER trg_performance_indicator_ext_updated_at BEFORE UPDATE ON drg.t_drg_perf_ind_ext FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_single_disease
CREATE TRIGGER trg_audit_single_disease_catalog AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_single_disease FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_single_disease
CREATE TRIGGER trg_single_disease_catalog_updated_at BEFORE UPDATE ON drg.t_drg_single_disease FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger drg.t_drg_surgery_catalog
CREATE TRIGGER trg_audit_surgery_level_catalog AFTER INSERT OR DELETE OR UPDATE ON drg.t_drg_surgery_catalog FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger drg.t_drg_surgery_catalog
CREATE TRIGGER trg_surgery_level_catalog_updated_at BEFORE UPDATE ON drg.t_drg_surgery_catalog FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
