-- quota 院级指标目录去重（冗余治理批次3，2026-11-04）
-- 背景：质量看板填报目录 t_quota_qc_ind 中「三四级手术占比」「不良事件上报例数」
--       与指标配置目录 t_quota_metric 的同名指标重复（SURG_L34 / INC_CNT）。
--       按既定方案：指标定义以 t_quota_metric 为唯一权威，看板目录只保留
--       医政过程类独有指标（督导/资质/手术核查/会诊等 8 项）。
-- 数据处理：重复项的历史填报值先迁移进 t_quota_metric_data（保留来源备注），
--           再删除看板目录行与 qc 数据行，避免跨目录双份统计。
-- 契约：先 USE `quota`；幂等可重放。
USE `quota`;

-- ==== 1. 重复项填报数据迁入指标实际值表（同科室同期间已存在则跳过） ====
INSERT INTO `quota`.`t_quota_metric_data`
    (metric_id, report_dept_id, report_period, actual_value, baseline_value,
     compare_result, data_source, remark, created_by, created_at, updated_at, is_deleted)
SELECT m.id,
       q.dept_id,
       DATE_FORMAT(q.period_start, '%Y%m'),
       q.value,
       NULL,
       NULL,
       'admin 业务过程数据（自 t_quota_qc_data 迁移）',
       q.source_note,
       q.created_by,
       q.created_at,
       q.updated_at,
       0
FROM `quota`.`t_quota_qc_data` q
JOIN `quota`.`t_quota_metric` m
  ON m.metric_code = CASE q.indicator_code
                        WHEN 'SURG_L34' THEN 'LEVEL34_RATIO'
                        WHEN 'INC_CNT'  THEN 'INCIDENT_CNT'
                     END
 AND m.is_deleted = 0
WHERE q.indicator_code IN ('SURG_L34', 'INC_CNT')
  AND q.is_deleted = 0
  AND q.value IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM `quota`.`t_quota_metric_data` d
      WHERE d.metric_id = m.id
        AND d.report_dept_id = q.dept_id
        AND d.report_period = DATE_FORMAT(q.period_start, '%Y%m')
        AND d.is_deleted = 0
  );

-- ==== 2. 删除重复的看板目录行与填报数据 ====
DELETE FROM `quota`.`t_quota_qc_data` WHERE `indicator_code` IN ('SURG_L34', 'INC_CNT');
DELETE FROM `quota`.`t_quota_qc_ind`  WHERE `indicator_code` IN ('SURG_L34', 'INC_CNT');

-- ==== 3. 目录收敛说明 ====
ALTER TABLE `quota`.`t_quota_qc_ind`
    COMMENT = '医政过程指标填报目录（质量看板）；与 t_quota_metric 重名的指标以 metric 为唯一权威';
