-- administration V3：消费任务状态表（datafront 跑批调度中心契约，见 docs/data-front服务设计方案.md 3.5）
CREATE TABLE IF NOT EXISTS "admin"."t_admin_consume_state" (
  task_code varchar(64) PRIMARY KEY,
  watermark_value text,
  rows_processed bigint NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now()
);

COMMENT ON TABLE "admin"."t_admin_consume_state" IS 'administration 消费任务运行状态（水位/累计行数）';
