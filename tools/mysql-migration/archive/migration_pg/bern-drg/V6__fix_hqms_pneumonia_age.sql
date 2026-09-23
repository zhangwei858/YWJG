-- V6__fix_hqms_pneumonia_age.sql
-- 修复：HQMS-03 成人肺炎 / HQMS-04 儿童肺炎 缺少年龄约束，导致两组纳入同一批病例
-- 口径：成人肺炎 ≥ 18 岁；儿童肺炎 < 18 岁（0-17 岁）

UPDATE drg.t_drg_hqms_single_disease
SET age_from = 18, age_to = NULL, updated_at = now()
WHERE disease_code = 'HQMS-03';

UPDATE drg.t_drg_hqms_single_disease
SET age_from = NULL, age_to = 17, updated_at = now()
WHERE disease_code = 'HQMS-04';
