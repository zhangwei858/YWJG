-- bern-drg V3：消费任务状态表（datafront 跑批调度中心契约，见 docs/data-front服务设计方案.md 3.5）
-- 各消费服务只持有自己的状态水印；任务登记/调度配置/监控回写在 datafront.df_consume_task
CREATE TABLE IF NOT EXISTS "drg"."t_drg_consume_state" (
  task_code varchar(64) PRIMARY KEY,
  watermark_value text,
  rows_processed bigint NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now()
);

COMMENT ON TABLE "drg"."t_drg_consume_state" IS 'bern-drg 消费任务运行状态（水位/累计行数）';
