-- ============================================================================
-- V3__lowercase_seed_idents.sql
-- 目的（P1-2/P1-3）：修复种子数据大写标识符与 API 白名单（^[a-z_]...）的三处矛盾——
--   ① df_view_def 标识符列全大写（UPDATE_DATE/RELATION_FIELD/CMS_V_*），PUT 保存必 422；
--   ② sync_runner._pg_safe 对大写 uniq_field 直接抛错，同步任务 first-run 必崩；
--   ③ 前端占位提示同步改为小写（代码修改，不在本文件）。
-- 可重放：WHERE 条件保证幂等（已小写的行不再命中）。
-- 注意：表默认排序规则 utf8mb4_0900_ai_ci 大小写不敏感，`col != LOWER(col)` 恒假，
--       必须用 CAST(col AS BINARY) 做大小写敏感比较。
-- 范围说明：df_sync_task.task_code 由种子用 lower(v.view_code) 生成、本就小写；
--       df_watermark.watermark_value 存的是水位"值"而非标识符，均不在归一范围。
-- ============================================================================

-- 1) df_view_def：源对象与三键字段统一小写（值本身不受影响，只动标识符拼写）
UPDATE datafront.df_view_def
SET source_object = LOWER(source_object)
WHERE source_object IS NOT NULL
  AND CAST(source_object AS BINARY) <> LOWER(source_object);

UPDATE datafront.df_view_def
SET uniq_field = LOWER(uniq_field)
WHERE uniq_field IS NOT NULL
  AND CAST(uniq_field AS BINARY) <> LOWER(uniq_field);

UPDATE datafront.df_view_def
SET relation_field = LOWER(relation_field)
WHERE relation_field IS NOT NULL
  AND CAST(relation_field AS BINARY) <> LOWER(relation_field);

UPDATE datafront.df_view_def
SET watermark_field = LOWER(watermark_field)
WHERE watermark_field IS NOT NULL
  AND CAST(watermark_field AS BINARY) <> LOWER(watermark_field);

-- 2) df_sync_task.task_code 防御性归一（种子已小写；跳过会造成唯一键冲突的行，
--    避免 LOWER 后与既有小写任务撞 unique key 使迁移整体失败）
UPDATE datafront.df_sync_task
SET task_code = LOWER(task_code)
WHERE CAST(task_code AS BINARY) <> LOWER(task_code)
  AND task_code NOT IN (
      SELECT lc FROM (
          SELECT LOWER(task_code) AS lc FROM datafront.df_sync_task
      ) existing_lc
  );

-- 3) df_field_map 防御性归一（发现链路已小写，覆盖人工补录的大写行；
--    source_field 源侧大小写不敏感、target_column 受目标白名单约束）
UPDATE datafront.df_field_map
SET source_field = LOWER(source_field)
WHERE source_field IS NOT NULL
  AND CAST(source_field AS BINARY) <> LOWER(source_field);

UPDATE datafront.df_field_map
SET target_column = LOWER(target_column)
WHERE target_column IS NOT NULL
  AND CAST(target_column AS BINARY) <> LOWER(target_column);
