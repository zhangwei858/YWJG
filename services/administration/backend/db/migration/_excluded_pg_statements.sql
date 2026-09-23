-- 以下 PG 语句 MySQL 无对应写法，未进入基线（迁移定案：不产出但必须留痕）。
-- 若线上确有依赖，需人工改写为 MySQL 等价实现。

-- 原因：GIN 索引 MySQL 无对应实现
-- CREATE INDEX idx_supervision_plan_dept ON admin.t_admin_superv_plan USING gin (target_dept_ids)
