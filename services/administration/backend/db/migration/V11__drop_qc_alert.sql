-- administration 删除孤儿质控预警表（2026-11-04）
-- 目的：t_admin_qc_alert 仅存建表/审计触发器与 qc_alert:* 权限点，
--       全仓无任何 API/服务/SQL 业务代码引用（冗余审计确认为死表），随审计日志一并移除。
-- 契约：先 USE `admin`；表上的审计触发器随 DROP TABLE 自动删除；幂等可重放。
USE `admin`;

DROP TABLE IF EXISTS `admin`.`t_admin_qc_alert`;
