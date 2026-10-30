-- V5：t_drg_main.record_id 放宽为可空（审核 P0-B）
-- 背景：V1 基线 record_id BIGINT NOT NULL 无默认值，而 upsert_drg_main 补录
-- DIP 病组目录时只提供 drg_code/drg_name（目录补录场景本就无病案），
-- STRICT 模式必报 1364，批次永远 failed。
-- record_id 语义：病案主表 t_drg_mr.id（归组追溯字段）；目录补录行置 NULL。

USE `drg`;
SET time_zone = '+08:00';

ALTER TABLE `t_drg_main`
  MODIFY `record_id` BIGINT NULL DEFAULT NULL COMMENT '病案主表ID（t_drg_mr.id，归组追溯）；目录补录/无病案病组为 NULL';
