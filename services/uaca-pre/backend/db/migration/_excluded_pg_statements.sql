-- 以下 PG 语句 MySQL 无对应写法，未进入基线（迁移定案：不产出但必须留痕）。
-- 若线上确有依赖，需人工改写为 MySQL 等价实现。

-- 原因：GIN 索引 MySQL 无对应实现
-- CREATE INDEX idx_audit_after_gin ON ONLY public.audit_log USING gin (after_data)

-- 原因：GIN 索引 MySQL 无对应实现
-- CREATE INDEX audit_log_p202608_after_data_idx ON public.audit_log_p202608 USING gin (after_data)

-- 原因：GIN 索引 MySQL 无对应实现
-- CREATE INDEX audit_log_p202609_after_data_idx ON public.audit_log_p202609 USING gin (after_data)

-- 原因：GIN 索引 MySQL 无对应实现
-- CREATE INDEX audit_log_pmax_after_data_idx ON public.audit_log_pmax USING gin (after_data)
