-- quota 绩效考核目录 CMI 同口径重复清理（冗余治理批次3，2026-11-04）
-- 背景：PH 考核目录中 D-07「DRG-CMI值」（医疗质量）与 F-01「专科能力（CMI）」（持续发展）
--       为同一指标两处定义；保留 D-07 为唯一 CMI 口径，删除 F-01 及其模拟得分。
-- 契约：先 USE `quota`；幂等可重放（新环境种子代码已同步移除 F-01）。
USE `quota`;

DELETE FROM `quota`.`t_quota_ph_score`
WHERE `indicator_id` IN (
    SELECT id FROM (
        SELECT `id` FROM `quota`.`t_quota_ph_ind` WHERE `indicator_code` = 'F-01'
    ) k
);

DELETE FROM `quota`.`t_quota_ph_ind` WHERE `indicator_code` = 'F-01';
