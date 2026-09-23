-- data-front 服务 baseline（V1）：datafront schema + 元数据表
-- 依据：docs/data-front服务设计方案.md 第 4 节（11 张元数据表）
-- 贴源 ods 表见 V2（由 docs/生成ods库表migration.py 从对外接口规范生成）
-- 白名单（约定 3.1 登记）：
--   bern-drg / quota / administration 对 datafront.ods_* 仅 SELECT；
--   三消费服务对 datafront.df_consume_task 允许 SELECT + UPDATE（状态回写，方案 3.5 契约）

-- schema datafront
CREATE SCHEMA IF NOT EXISTS datafront AUTHORIZATION med_admin;

-- ============================================================
-- 1. df_connection 源库连接（凭据 AES-256-GCM 加密，界面永不明文回显）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_connection (
  id BIGSERIAL PRIMARY KEY,
  conn_name VARCHAR(100) NOT NULL,
  db_type VARCHAR(20) NOT NULL,             -- oracle / mssql
  host VARCHAR(255) NOT NULL,
  port INTEGER NOT NULL,
  service_name VARCHAR(255) NOT NULL,       -- Oracle service / MSSQL database
  username VARCHAR(128) NOT NULL,
  password_enc TEXT NOT NULL,               -- AES-256-GCM 密文
  status SMALLINT NOT NULL DEFAULT 1,       -- 1-启用 0-停用
  last_test_at TIMESTAMPTZ,
  last_test_ok SMALLINT,
  last_test_msg VARCHAR(500),
  created_by BIGINT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE datafront.df_connection IS 'data-front 源库连接配置';

-- ============================================================
-- 2. df_view_def 视图对接主档（状态机 draft→mapping→tested→live→paused/error）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_view_def (
  id BIGSERIAL PRIMARY KEY,
  view_code VARCHAR(64) NOT NULL UNIQUE,    -- 如 CMS_V_BA_CHS
  view_name VARCHAR(200) NOT NULL,
  source_conn_id BIGINT REFERENCES datafront.df_connection(id),
  source_object VARCHAR(128) NOT NULL,      -- 源库视图/表名
  category VARCHAR(50),                     -- 病案/费用/医嘱/字典/检验/绩效…
  sync_mode VARCHAR(20) NOT NULL DEFAULT 'incremental',  -- incremental/full/group_refresh/file_import
  uniq_field VARCHAR(64),
  relation_field VARCHAR(64),
  watermark_field VARCHAR(64),
  target_table VARCHAR(64) NOT NULL,        -- datafront.ods_*
  status VARCHAR(20) NOT NULL DEFAULT 'draft',
  doc_ref VARCHAR(255),                     -- 对外规范 sheet 引用
  remark VARCHAR(500),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_df_view_def_status ON datafront.df_view_def (status);

-- ============================================================
-- 3. df_field_map 字段映射（TEMP：默认同名直通，重构方向见设计方案 3.4）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_field_map (
  id BIGSERIAL PRIMARY KEY,
  view_def_id BIGINT NOT NULL REFERENCES datafront.df_view_def(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL DEFAULT 0,
  source_field VARCHAR(128) NOT NULL,
  source_type_raw VARCHAR(64),
  target_column VARCHAR(64) NOT NULL,
  target_type VARCHAR(64),
  transform_type VARCHAR(20) NOT NULL DEFAULT 'direct',  -- direct/value_map/encrypt/date_parse/const
  value_map_id BIGINT,
  required_yn SMALLINT NOT NULL DEFAULT 0,
  pk_yn SMALLINT NOT NULL DEFAULT 0,
  remark VARCHAR(255)
);
CREATE INDEX IF NOT EXISTS idx_df_field_map_view ON datafront.df_field_map (view_def_id);

-- ============================================================
-- 4. df_value_map 值域映射（医院原值域 → 国标码）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_value_map (
  id BIGSERIAL PRIMARY KEY,
  map_code VARCHAR(64) NOT NULL,            -- gender / discharge_way / incision_grade …
  source_value VARCHAR(128) NOT NULL,
  std_code VARCHAR(64) NOT NULL,
  std_name VARCHAR(128),
  UNIQUE (map_code, source_value)
);

-- ============================================================
-- 5. df_sync_task 同步任务表（两张 task 表之一：HIS→datafront 拉取，data-front 执行）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_sync_task (
  id BIGSERIAL PRIMARY KEY,
  task_code VARCHAR(64) NOT NULL UNIQUE,    -- sync_cms_v_ba_chs
  view_def_id BIGINT NOT NULL REFERENCES datafront.df_view_def(id),
  cron_expr VARCHAR(64) NOT NULL DEFAULT '0 2 * * *',
  enabled SMALLINT NOT NULL DEFAULT 1,
  batch_size INTEGER NOT NULL DEFAULT 5000,
  max_rows_per_run INTEGER NOT NULL DEFAULT 0,   -- 0=不限
  overlap_policy VARCHAR(10) NOT NULL DEFAULT 'skip',  -- skip/queue
  priority INTEGER NOT NULL DEFAULT 5,
  next_run_at TIMESTAMPTZ,
  last_run_at TIMESTAMPTZ,
  last_status VARCHAR(20),                  -- running/success/failed/partial
  last_message VARCHAR(500),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_df_sync_task_enabled ON datafront.df_sync_task (enabled);

-- ============================================================
-- 6. df_consume_task 消费任务表（两张 task 表之二：各功能服务从 datafront 读数计算）
--    执行者=各消费服务内置调度器；data-front 只管配置与监控（方案 3.5 契约）；
--    三消费服务 SELECT + UPDATE 本表（白名单例外，见文件头注释）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_consume_task (
  id BIGSERIAL PRIMARY KEY,
  task_code VARCHAR(64) NOT NULL UNIQUE,    -- drg_case_batch
  consumer_service VARCHAR(32) NOT NULL,    -- bern-drg / quota / administration
  task_name VARCHAR(200) NOT NULL,
  cron_expr VARCHAR(64) NOT NULL DEFAULT '0 3 * * *',
  enabled SMALLINT NOT NULL DEFAULT 1,
  depends_on_task_code VARCHAR(64),         -- 依赖的同步任务 task_code（当日成功才跑）
  trigger_requested SMALLINT NOT NULL DEFAULT 0,  -- 界面手动触发标志（消费服务 30s 轮询）
  next_run_at TIMESTAMPTZ,
  last_run_at TIMESTAMPTZ,
  last_status VARCHAR(20),                  -- running/success/failed/skipped
  last_message VARCHAR(500),
  rows_processed BIGINT NOT NULL DEFAULT 0,
  duration_ms BIGINT NOT NULL DEFAULT 0,
  version BIGINT NOT NULL DEFAULT 0,        -- 乐观锁
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_df_consume_task_svc ON datafront.df_consume_task (consumer_service, enabled);

-- ============================================================
-- 7. df_watermark 水位（成功才推进）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_watermark (
  view_def_id BIGINT PRIMARY KEY REFERENCES datafront.df_view_def(id),
  watermark_value TEXT,
  watermark_at TIMESTAMPTZ,
  last_batch_id BIGINT
);

-- ============================================================
-- 8. df_batch 批次日志（sync/consume 两类任务共用）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_batch (
  id BIGSERIAL PRIMARY KEY,
  task_type VARCHAR(10) NOT NULL,           -- sync / consume
  view_def_id BIGINT,
  task_id BIGINT NOT NULL,                  -- df_sync_task.id 或 df_consume_task.id
  trigger_type VARCHAR(10) NOT NULL DEFAULT 'cron',  -- cron/manual/backfill/trigger_requested
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at TIMESTAMPTZ,
  status VARCHAR(20) NOT NULL DEFAULT 'running',  -- running/success/failed/partial
  rows_scanned BIGINT NOT NULL DEFAULT 0,
  rows_upserted BIGINT NOT NULL DEFAULT 0,
  rows_revoked BIGINT NOT NULL DEFAULT 0,
  duration_ms BIGINT NOT NULL DEFAULT 0,
  error_summary VARCHAR(2000)
);
CREATE INDEX IF NOT EXISTS idx_df_batch_task ON datafront.df_batch (task_type, task_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_df_batch_time ON datafront.df_batch (started_at DESC);

-- ============================================================
-- 9. df_check_result 对账结果
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_check_result (
  id BIGSERIAL PRIMARY KEY,
  batch_id BIGINT NOT NULL REFERENCES datafront.df_batch(id) ON DELETE CASCADE,
  check_type VARCHAR(32) NOT NULL,          -- row_count/uniq_dup/required_rate/fee_three_way/orphan
  passed SMALLINT NOT NULL,
  expect_value VARCHAR(128),
  actual_value VARCHAR(128),
  diff_detail_json JSONB
);

-- ============================================================
-- 10. df_ddl_history DDL 生成审计（TEMP 方案配套，见设计方案 3.4）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_ddl_history (
  id BIGSERIAL PRIMARY KEY,
  view_def_id BIGINT NOT NULL REFERENCES datafront.df_view_def(id),
  target_table VARCHAR(64) NOT NULL,
  ddl_content TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'generated',  -- generated/applied
  migration_file VARCHAR(255),
  applied_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ============================================================
-- 11. df_import_file 文件导入记录（绩效回传，file_hash 幂等）
-- ============================================================
CREATE TABLE IF NOT EXISTS datafront.df_import_file (
  id BIGSERIAL PRIMARY KEY,
  view_def_id BIGINT NOT NULL REFERENCES datafront.df_view_def(id),
  file_name VARCHAR(255) NOT NULL,
  file_hash VARCHAR(64) NOT NULL,
  uploader_id BIGINT,
  batch_id BIGINT,
  status VARCHAR(20) NOT NULL DEFAULT 'parsing',  -- parsing/imported/rejected
  error_msg VARCHAR(2000),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (view_def_id, file_hash)
);

-- ============================================================
-- 种子数据：23 个视图对接主档（预登记，状态 draft，界面逐个激活）
-- ============================================================
INSERT INTO datafront.df_view_def (view_code, view_name, category, sync_mode, uniq_field, relation_field, watermark_field, target_table, doc_ref, source_object) VALUES
('CMS_V_BA_INDEX', '病案索引视图', '病案', 'incremental', 'RELATION_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_ba_index', 'CMS_V_BA_INDEX', 'CMS_V_BA_INDEX'),
('CMS_V_BA_CHS', '基本信息视图（编目后）', '病案', 'incremental', 'RELATION_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_ba', '基本信息视图CMS_V_BA_CHS', 'CMS_V_BA_CHS'),
('CMS_V_DIAG_CHS', '诊断视图（编目后）', '病案', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_diag', '诊断视图CMS_V_DIAG_CHS', 'CMS_V_DIAG_CHS'),
('CMS_V_OPER_CHS', '手术视图（编目后）', '病案', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_oper', '手术视图CMS_V_OPER_CHS', 'CMS_V_OPER_CHS'),
('CMS_V_FEE', '首页费用视图', '费用', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_fee', '首页费用视图CMS_V_FEE', 'CMS_V_FEE'),
('CMS_V_FEE_YB', '清单费用视图', '费用', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_fee_yb', '清单费用视图CMS_V_FEE_YB', 'CMS_V_FEE_YB'),
('CMS_V_BALB', '病案列表视图', '病案', 'incremental', 'RELATION_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_balb', '病案列表视图CMS_V_BALB', 'CMS_V_BALB'),
('CMS_V_FY', '住院费用明细视图', '费用', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_fee_detail', '住院费用视图CMS_V_FY', 'CMS_V_FY'),
('CMS_V_YZ', '医嘱视图', '医嘱', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_order', '医嘱视图CMS_V_YZ', 'CMS_V_YZ'),
('CMS_V_ICU', '重症监护视图', '重症', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_icu', '重症监护视图CMS_V_ICU', 'CMS_V_ICU'),
('CMS_V_BLOODTRANS', '输血视图', '输血', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_blood_trans', '输血视图CMS_V_BLOODTRANS', 'CMS_V_BLOODTRANS'),
('CMS_V_QBA', '全病案视图（文书）', '文书', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_mr_doc', '全病案视图CMS_V_QBA', 'CMS_V_QBA'),
('CMS_V_JCBG', '检查报告视图', '检查', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_exam_report', '检查报告视图CMS_V_JCBG', 'CMS_V_JCBG'),
('CMS_V_JYBG', '检验报告视图', '检验', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_lab_report', '检验报告视图CMS_V_JYBG', 'CMS_V_JYBG'),
('CMS_V_BLJCBG', '病理检查报告视图', '病理', 'incremental', 'UNIQ_FIELD', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_pathology_report', '病理检查报告视图CMS_V_BLJCBG', 'CMS_V_BLJCBG'),
('DICT_USER', '医师字典视图', '字典', 'full', 'YSDM', NULL, NULL, 'ods_dict_physician', 'DICT_USER', 'DICT_USER'),
('DICT_DEPT', '科室字典视图', '字典', 'full', 'KSDM', NULL, NULL, 'ods_dict_dept', 'DICT_DEPT', 'DICT_DEPT'),
('CMS_V_YG', '院感事件视图', '院感', 'incremental', 'YGBH', 'RELATION_FIELD', 'UPDATE_DATE', 'ods_infection', '院感事件视图CMS_V_YG', 'CMS_V_YG'),
('CMS_V_SCHEDULE', '排班视图', '排班', 'incremental', 'UNIQ_FIELD', NULL, 'UPDATE_DATE', 'ods_schedule', '排班视图CMS_V_SCHEDULE', 'CMS_V_SCHEDULE'),
('CMS_V_OPER_HG', '手术扩展视图', '手术', 'group_refresh', NULL, 'RELATION_FIELD', NULL, 'ods_oper_ext', '手术扩展视图CMS_V_OPER_HG', 'CMS_V_OPER_HG'),
('CMS_V_DRUG_DDD', '药品字典视图（DDD）', '字典', 'full', 'YPBM', NULL, NULL, 'ods_drug_ddd', '药品字典视图CMS_V_DRUG_DDD', 'CMS_V_DRUG_DDD'),
('CMS_V_BRXX', '绩效回传-病例级', '绩效', 'file_import', 'bah', 'bah', NULL, 'ods_dip_case', '绩效回传-CMS_V_BRXX', 'CMS_V_BRXX'),
('CMS_V_KSZS', '绩效回传-科室月度', '绩效', 'file_import', 'stat_time', 'ksbm', NULL, 'ods_dip_dept_index', '绩效回传-CMS_V_KSZS', 'CMS_V_KSZS')
ON CONFLICT (view_code) DO NOTHING;

-- 种子数据：23 个同步任务（默认停用；界面配置连接并试跑通过后启用）
-- cron 预设：字典类 01:00 全量 / 主线增量 02:00-02:30 / 明细整组 02:10-02:40 / 报告类 02:50
INSERT INTO datafront.df_sync_task (task_code, view_def_id, cron_expr, enabled, priority)
SELECT 'sync_' || lower(v.view_code), v.id,
  CASE WHEN v.category IN ('字典') THEN '0 1 * * *'
       WHEN v.sync_mode = 'group_refresh' THEN '10 2 * * *'
       WHEN v.category IN ('检查','检验','病理','文书') THEN '50 2 * * *'
       ELSE '0 2 * * *' END,
  0,
  CASE WHEN v.view_code IN ('CMS_V_BA_INDEX','CMS_V_BA_CHS') THEN 1 ELSE 5 END
FROM datafront.df_view_def v
ON CONFLICT (task_code) DO NOTHING;

-- 种子数据：消费任务（三服务首批各 2 个，时刻表对齐设计方案 7 节 02:00-05:00 窗口）
INSERT INTO datafront.df_consume_task (task_code, consumer_service, task_name, cron_expr, enabled, depends_on_task_code) VALUES
('drg_case_batch', 'bern-drg', '病案主数据跑批（ods_ba→drg.t_drg_mr 及子表）', '0 3 * * *', 1, 'sync_cms_v_ba_chs'),
('drg_dict_batch', 'bern-drg', '字典同步跑批（ods_dict_dept/ods_dip_*→drg）', '30 3 * * *', 1, NULL),
('quota_metric_batch', 'quota', '质控指标计算跑批（ods_ba 等→quota.t_quota_metric_data）', '0 4 * * *', 1, 'sync_cms_v_ba_chs'),
('quota_qc_batch', 'quota', '病案质控跑批（ods_mr_doc→quota 质控记录）', '30 4 * * *', 1, NULL),
('admin_dict_batch', 'administration', '医师资质同步（ods_dict_physician→admin.t_admin_physician）', '0 5 * * *', 1, NULL),
('admin_med_batch', 'administration', '合理用药/手术扩展数据准备（ods_order/ods_oper_ext→admin）', '30 5 * * *', 1, NULL)
ON CONFLICT (task_code) DO NOTHING;
