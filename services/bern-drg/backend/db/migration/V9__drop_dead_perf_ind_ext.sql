-- drg 死表清理尾迁移（冗余审计第一批续，2026-10-25）
-- t_drg_perf_ind_ext（指标延伸/子项公式表）是 PG 归档期原型，MySQL 化后指标口径由
-- t_drg_perf_ind 单表承载，全平台应用代码零引用，本地真库 0 行。
-- 表上 V2 建的 4 个触发器（3 审计 + 1 updated_at）随 DROP 自动消失。
--
-- 约定：不修改任何已应用版本（校验和不可变），V1/V2 里的 CREATE 保留作为历史；
-- 全新环境重放时按版本顺序 先建后删，终态一致。语句幂等可重放。

USE `drg`;
SET time_zone = '+08:00';

DROP TABLE IF EXISTS `drg`.`t_drg_perf_ind_ext`;
