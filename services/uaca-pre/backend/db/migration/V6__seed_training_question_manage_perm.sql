-- V6（ADMIN-008 / T-1 转呈项：题库答案可见权补种）
-- B4 为 administration 题库接口新增权限码 training:question:manage
-- （services/administration/backend/src/api/v1/training.py:95,117：非该码持有者一律
--  剥离 correct_answer/explanation），但 uaca-pre V4 的 111 码全集播种早于该码诞生，
-- 导致"非 admin 的题库管理者"永久拿不到此权，题库编辑功能事实上仅超管可用。
-- 本迁移补种该码并绑定内置 admin 角色；其余角色由角色管理界面按需分配。
-- 幂等：NOT EXISTS 守卫，重复执行无副作用。
USE `public`;
SET time_zone = '+08:00';

INSERT INTO `public`.`sys_permission` (`perm_code`, `perm_name`, `module`, `is_system`, `sort_order`)
SELECT 'training:question:manage', 'training:question:manage', 'administration', 1, 112
WHERE NOT EXISTS (
  SELECT 1 FROM `public`.`sys_permission` WHERE `perm_code` = 'training:question:manage'
);

-- 绑定内置 admin 角色（与 V4 的 system:* 绑定同一口径：代码里 is_admin 亦旁路，
-- 但权限清单需完整，避免穿梭框出现"未分配的系统码"）
INSERT INTO `public`.`sys_role_permission` (`role_id`, `perm_id`)
SELECT r.id, p.id
FROM `public`.`sys_role` r, `public`.`sys_permission` p
WHERE r.role_code = 'admin' AND r.is_deleted = 0
  AND p.perm_code = 'training:question:manage' AND p.is_deleted = 0
  AND NOT EXISTS (
    SELECT 1 FROM `public`.`sys_role_permission` rp
    WHERE rp.role_id = r.id AND rp.perm_id = p.id
  );
