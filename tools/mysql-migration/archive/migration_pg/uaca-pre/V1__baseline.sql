-- uaca-pre 服务 baseline（V1）
-- 来源：docs/数据库初始化脚本.sql 按归属拆分（约定文档第 2 节）
-- 已部署环境首次接入：使用 migration.run(..., baseline_version=1) 登记，不重复执行

-- sequence public.audit_log_id_seq
CREATE SEQUENCE IF NOT EXISTS public.audit_log_id_seq;

-- sequence public.department_id_seq
CREATE SEQUENCE IF NOT EXISTS public.department_id_seq;

-- sequence public.dict_item_id_seq
CREATE SEQUENCE IF NOT EXISTS public.dict_item_id_seq;

-- sequence public.institution_id_seq
CREATE SEQUENCE IF NOT EXISTS public.institution_id_seq;

-- sequence public.sys_config_id_seq
CREATE SEQUENCE IF NOT EXISTS public.sys_config_id_seq;

-- sequence public.sys_permission_id_seq
CREATE SEQUENCE IF NOT EXISTS public.sys_permission_id_seq;

-- sequence public.sys_role_id_seq
CREATE SEQUENCE IF NOT EXISTS public.sys_role_id_seq;

-- sequence public.sys_role_permission_id_seq
CREATE SEQUENCE IF NOT EXISTS public.sys_role_permission_id_seq;

-- sequence public.sys_user_id_seq
CREATE SEQUENCE IF NOT EXISTS public.sys_user_id_seq;

-- table public.audit_log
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

-- table public.audit_log_p202608
CREATE TABLE IF NOT EXISTS "public"."audit_log_p202608" PARTITION OF "public"."audit_log" FOR VALUES FROM (MINVALUE) TO ('2026-09-01 00:00:00+08');

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."id" IS '主键ID';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."user_id" IS 'userID';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."user_name" IS 'user名称';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."user_role" IS 'user_role';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."module" IS 'module';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."action" IS 'action';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."target_type" IS 'target_type';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."target_id" IS 'targetID';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."target_name" IS 'target名称';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."before_data" IS 'before_data';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."after_data" IS 'after_data';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."request_url" IS 'URL地址';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."request_method" IS 'request_method';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."request_ip" IS 'request_ip';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."user_agent" IS 'user_agent';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."result" IS 'result';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."error_msg" IS 'error_msg';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."created_at" IS '创建时间';

-- comment public.audit_log_p202608
COMMENT ON COLUMN "public"."audit_log_p202608"."is_deleted" IS '软删除：0正常 1删除';

-- table public.audit_log_p202609
--                                     
CREATE TABLE IF NOT EXISTS "public"."audit_log_p202609" PARTITION OF "public"."audit_log" FOR VALUES FROM ('2026-09-01 00:00:00+08') TO ('2026-10-01 00:00:00+08');

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."id" IS '主键ID';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."user_id" IS 'userID';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."user_name" IS 'user名称';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."user_role" IS 'user_role';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."module" IS 'module';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."action" IS 'action';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."target_type" IS 'target_type';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."target_id" IS 'targetID';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."target_name" IS 'target名称';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."before_data" IS 'before_data';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."after_data" IS 'after_data';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."request_url" IS 'URL地址';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."request_method" IS 'request_method';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."request_ip" IS 'request_ip';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."user_agent" IS 'user_agent';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."result" IS 'result';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."error_msg" IS 'error_msg';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."created_at" IS '创建时间';

-- comment public.audit_log_p202609
COMMENT ON COLUMN "public"."audit_log_p202609"."is_deleted" IS '软删除：0正常 1删除';

-- table public.audit_log_pmax
--                                     
CREATE TABLE IF NOT EXISTS "public"."audit_log_pmax" PARTITION OF "public"."audit_log" DEFAULT;

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."id" IS '主键ID';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."user_id" IS 'userID';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."user_name" IS 'user名称';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."user_role" IS 'user_role';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."module" IS 'module';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."action" IS 'action';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."target_type" IS 'target_type';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."target_id" IS 'targetID';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."target_name" IS 'target名称';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."before_data" IS 'before_data';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."after_data" IS 'after_data';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."request_url" IS 'URL地址';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."request_method" IS 'request_method';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."request_ip" IS 'request_ip';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."user_agent" IS 'user_agent';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."result" IS 'result';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."error_msg" IS 'error_msg';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."created_at" IS '创建时间';

-- comment public.audit_log_pmax
COMMENT ON COLUMN "public"."audit_log_pmax"."is_deleted" IS '软删除：0正常 1删除';

-- table public.dict_item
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

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."id" IS '主键ID';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."dict_code" IS 'dict编码';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."dict_value" IS 'dict_value';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."dict_label" IS 'dict_label';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."parent_code" IS 'parent编码';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."sort_order" IS '排序序号';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."is_active" IS '是否启用';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."remark" IS '备注';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."created_at" IS '创建时间';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."updated_at" IS '更新时间';

-- comment public.dict_item
COMMENT ON COLUMN "public"."dict_item"."is_deleted" IS '软删除：0正常 1删除';

-- table public.sys_config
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

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."id" IS '主键ID';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."config_key" IS 'config_key';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."config_value" IS 'config_value';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."category" IS '分类';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."description" IS '描述';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."updated_by" IS '最后更新人ID';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."updated_at" IS '更新时间';

-- comment public.sys_config
COMMENT ON COLUMN "public"."sys_config"."is_deleted" IS '软删除：0正常 1删除';

-- table public.sys_permission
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

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."id" IS '主键ID';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."perm_code" IS 'perm编码';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."perm_name" IS 'perm名称';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."module" IS 'module';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."parent_id" IS 'parentID';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."sort_order" IS '排序序号';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."is_system" IS '是否系统内置';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."created_at" IS '创建时间';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."updated_at" IS '更新时间';

-- comment public.sys_permission
COMMENT ON COLUMN "public"."sys_permission"."is_deleted" IS '软删除：0正常 1删除';

-- table public.sys_role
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

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."id" IS '主键ID';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."role_code" IS 'role编码';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."role_name" IS 'role名称';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."description" IS '描述';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."is_system" IS '是否系统内置';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."level" IS '级别';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."created_at" IS '创建时间';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."updated_at" IS '更新时间';

-- comment public.sys_role
COMMENT ON COLUMN "public"."sys_role"."is_deleted" IS '软删除：0正常 1删除';

-- table public.sys_role_permission
--                                     
CREATE TABLE IF NOT EXISTS "public"."sys_role_permission" (
  id bigint NOT NULL DEFAULT nextval('sys_role_permission_id_seq'::regclass),
  role_id bigint NOT NULL,
  perm_id bigint NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT sys_role_permission_role_id_perm_id_key UNIQUE (role_id, perm_id)
);

-- comment public.sys_role_permission
COMMENT ON COLUMN "public"."sys_role_permission"."id" IS '主键ID';

-- comment public.sys_role_permission
COMMENT ON COLUMN "public"."sys_role_permission"."role_id" IS 'roleID';

-- comment public.sys_role_permission
COMMENT ON COLUMN "public"."sys_role_permission"."perm_id" IS 'permID';

-- table public.sys_user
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

-- comment public.sys_user
COMMENT ON TABLE "public"."sys_user" IS '系统登录用户表';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."id" IS '主键ID';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."username" IS 'username';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."password_hash" IS 'password_hash';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."real_name" IS 'real名称';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."phone_encrypted" IS '手机号(AES加密)';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."email" IS 'email';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."id_card_encrypted" IS '身份证号(AES加密)';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."role_id" IS 'roleID';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."physician_id" IS 'physicianID';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."dept_id" IS 'deptID';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."status" IS '状态';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."last_login_at" IS '时间';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."login_fail_count" IS 'login_fail数量';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."locked_until" IS '锁定截止时间';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."password_expired_at" IS '时间';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."created_at" IS '创建时间';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."updated_at" IS '更新时间';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."is_deleted" IS '软删除：0正常 1删除';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."org_id" IS '所属机构ID';

-- comment public.sys_user
COMMENT ON COLUMN "public"."sys_user"."updated_by" IS '最后更新人ID';

-- index public.audit_log
CREATE INDEX idx_audit_after_gin ON ONLY public.audit_log USING gin (after_data);

-- index public.audit_log
CREATE INDEX idx_audit_module_time ON ONLY public.audit_log USING btree (module, created_at);

-- index public.audit_log
CREATE INDEX idx_audit_target ON ONLY public.audit_log USING btree (target_type, target_id);

-- index public.audit_log
CREATE INDEX idx_audit_user_time ON ONLY public.audit_log USING btree (user_id, created_at);

-- index public.audit_log_p202608
CREATE INDEX audit_log_p202608_after_data_idx ON public.audit_log_p202608 USING gin (after_data);

-- index public.audit_log_p202608
CREATE INDEX audit_log_p202608_module_created_at_idx ON public.audit_log_p202608 USING btree (module, created_at);

-- index public.audit_log_p202608
CREATE INDEX audit_log_p202608_target_type_target_id_idx ON public.audit_log_p202608 USING btree (target_type, target_id);

-- index public.audit_log_p202608
CREATE INDEX audit_log_p202608_user_id_created_at_idx ON public.audit_log_p202608 USING btree (user_id, created_at);

-- index public.audit_log_p202609
CREATE INDEX audit_log_p202609_after_data_idx ON public.audit_log_p202609 USING gin (after_data);

-- index public.audit_log_p202609
CREATE INDEX audit_log_p202609_module_created_at_idx ON public.audit_log_p202609 USING btree (module, created_at);

-- index public.audit_log_p202609
CREATE INDEX audit_log_p202609_target_type_target_id_idx ON public.audit_log_p202609 USING btree (target_type, target_id);

-- index public.audit_log_p202609
CREATE INDEX audit_log_p202609_user_id_created_at_idx ON public.audit_log_p202609 USING btree (user_id, created_at);

-- index public.audit_log_pmax
CREATE INDEX audit_log_pmax_after_data_idx ON public.audit_log_pmax USING gin (after_data);

-- index public.audit_log_pmax
CREATE INDEX audit_log_pmax_module_created_at_idx ON public.audit_log_pmax USING btree (module, created_at);

-- index public.audit_log_pmax
CREATE INDEX audit_log_pmax_target_type_target_id_idx ON public.audit_log_pmax USING btree (target_type, target_id);

-- index public.audit_log_pmax
CREATE INDEX audit_log_pmax_user_id_created_at_idx ON public.audit_log_pmax USING btree (user_id, created_at);

-- index public.dict_item
CREATE INDEX idx_dict_code ON public.dict_item USING btree (dict_code, is_active);

-- index public.sys_permission
CREATE INDEX idx_sys_perm_code ON public.sys_permission USING btree (perm_code);

-- index public.sys_permission
CREATE INDEX idx_sys_perm_module ON public.sys_permission USING btree (module);

-- index public.sys_role
CREATE INDEX idx_sys_role_code ON public.sys_role USING btree (role_code);

-- index public.sys_role_permission
CREATE INDEX idx_role_perm_role ON public.sys_role_permission USING btree (role_id);

-- index public.sys_user
CREATE INDEX idx_sys_user_dept ON public.sys_user USING btree (dept_id);

-- index public.sys_user
CREATE INDEX idx_sys_user_org ON public.sys_user USING btree (org_id) WHERE (org_id IS NOT NULL);

-- index public.sys_user
CREATE INDEX idx_sys_user_role ON public.sys_user USING btree (role_id);

-- index public.sys_user
CREATE INDEX idx_sys_user_status ON public.sys_user USING btree (status);

-- index public.sys_user
CREATE INDEX idx_sys_user_username ON public.sys_user USING btree (username);

-- index public.sys_user
CREATE UNIQUE INDEX uk_sys_user_username_active ON public.sys_user USING btree (username) WHERE (is_deleted = 0);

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

-- trigger public.dict_item
CREATE TRIGGER trg_audit_dict_item AFTER INSERT OR DELETE OR UPDATE ON public.dict_item FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('dict_item');

-- trigger public.dict_item
CREATE TRIGGER trg_dict_item_updated_at BEFORE UPDATE ON public.dict_item FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger public.sys_config
CREATE TRIGGER trg_audit_sys_config AFTER INSERT OR DELETE OR UPDATE ON public.sys_config FOR EACH ROW EXECUTE FUNCTION fn_auto_audit_log('sys_config');

-- trigger public.sys_config
CREATE TRIGGER trg_sys_config_updated_at BEFORE UPDATE ON public.sys_config FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger public.sys_permission
CREATE TRIGGER trg_sys_permission_updated_at BEFORE UPDATE ON public.sys_permission FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger public.sys_role
CREATE TRIGGER trg_audit_sys_role AFTER INSERT OR DELETE OR UPDATE ON public.sys_role FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger public.sys_role
CREATE TRIGGER trg_sys_role_updated_at BEFORE UPDATE ON public.sys_role FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

-- trigger public.sys_user
CREATE TRIGGER trg_audit_sys_user AFTER INSERT OR DELETE OR UPDATE ON public.sys_user FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

-- trigger public.sys_user
CREATE TRIGGER trg_sys_user_updated_at BEFORE UPDATE ON public.sys_user FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
