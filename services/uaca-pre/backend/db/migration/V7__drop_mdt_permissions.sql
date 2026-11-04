-- uaca-pre 移除 MDT 权限点（2026-11-01）
-- 目的：MDT 功能下线（administration V10 删表删路由），清除 5 个 mdt:* 平台权限码
-- 及其角色绑定，避免权限配置界面残留死权限。
-- 契约：先 USE `public`；先删绑定再删权限点；幂等可重放。
USE `public`;

DELETE FROM `public`.`sys_role_permission`
WHERE `perm_id` IN (
  SELECT `id` FROM `public`.`sys_permission` WHERE `perm_code` LIKE 'mdt:%'
);

DELETE FROM `public`.`sys_permission` WHERE `perm_code` LIKE 'mdt:%';
