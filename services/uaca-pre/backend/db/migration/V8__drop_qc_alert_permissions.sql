-- uaca-pre 移除孤儿质控预警权限点（2026-11-04）
-- 目的：admin.t_admin_qc_alert 已删除（administration V11），清除 qc_alert:read/write
--       两个无归属功能的平台权限码及其角色绑定。
-- 契约：先 USE `public`；先删绑定再删权限点；幂等可重放。
USE `public`;

DELETE FROM `public`.`sys_role_permission`
WHERE `perm_id` IN (
  SELECT `id` FROM `public`.`sys_permission` WHERE `perm_code` LIKE 'qc_alert:%'
);

DELETE FROM `public`.`sys_permission` WHERE `perm_code` LIKE 'qc_alert:%';
