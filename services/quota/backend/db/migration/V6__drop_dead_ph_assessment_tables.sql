-- quota 死表清理尾迁移（冗余审计第一批续，2026-10-25）
-- ph_assessment_indicators / ph_assessment_scores 是 PG 归档期的"病案首页考核指标"原型表，
-- MySQL 化后被 t_quota_ph_ind / t_quota_ph_score 取代（指标体系收敛进 metrics(21)/ph(76)）。
-- 全平台应用代码零引用，本地真库两表均 0 行。目录式保留只会误导后来人以为有两套 ph 体系。
--
-- 约定：不修改任何已应用版本（校验和不可变），V1 基线里的 CREATE 保留作为历史；
-- 全新环境重放时按版本顺序 先建后删，终态一致。语句幂等可重放。

USE `quota`;
SET time_zone = '+08:00';

DROP TABLE IF EXISTS `quota`.`ph_assessment_scores`;
DROP TABLE IF EXISTS `quota`.`ph_assessment_indicators`;
