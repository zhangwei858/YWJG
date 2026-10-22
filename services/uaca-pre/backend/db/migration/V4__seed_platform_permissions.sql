-- V4（UACA-004 [P0] 平台级权限点播种）：
-- 全仓扫描 6 个服务 backend/src 中 require_permission(...) 实际使用的全部权限码（共 111 个）：
-- 要求分配（require 调用数，多服务复用码只数一次，归属取优先服务）：uaca-pre→system:9, data-front→data-front:6, administration→administration:81, quota→quota:14, bern-drg→drg:2, cooperation-main→cooperation:5。
-- uaca-pre 的 public 库 sys_permission 原只有 6 个 df:* 码（V1 播种），本迁移补齐全量平台码；
-- 并将 system:*（uaca 自用权限）绑定到内置 admin 角色（is_admin 代码旁路语义不变）。
-- 幂等：INSERT SELECT ... NOT EXISTS，重复执行无副作用。
USE `public`;
SET time_zone = '+08:00';

INSERT INTO `public`.`sys_permission` (`perm_code`, `perm_name`, `module`, `is_system`, `sort_order`)
SELECT v.perm_code, v.perm_name, v.module, 1, v.sort_order
FROM (
  SELECT 'accreditation:read' AS perm_code, 'accreditation:read' AS perm_name, 'quota' AS module, 1 AS sort_order
  UNION ALL SELECT 'accreditation:write' AS perm_code, 'accreditation:write' AS perm_name, 'quota' AS module, 2 AS sort_order
  UNION ALL SELECT 'analytics' AS perm_code, '医疗统计分析' AS perm_name, 'quota' AS module, 3 AS sort_order
  UNION ALL SELECT 'assessment:read' AS perm_code, 'assessment:read' AS perm_name, 'administration' AS module, 4 AS sort_order
  UNION ALL SELECT 'assessment:write' AS perm_code, 'assessment:write' AS perm_name, 'administration' AS module, 5 AS sort_order
  UNION ALL SELECT 'core_system:read' AS perm_code, 'core_system:read' AS perm_name, 'administration' AS module, 6 AS sort_order
  UNION ALL SELECT 'core_system:write' AS perm_code, 'core_system:write' AS perm_name, 'administration' AS module, 7 AS sort_order
  UNION ALL SELECT 'credential:apply' AS perm_code, 'credential:apply' AS perm_name, 'administration' AS module, 8 AS sort_order
  UNION ALL SELECT 'credential:approve' AS perm_code, 'credential:approve' AS perm_name, 'administration' AS module, 9 AS sort_order
  UNION ALL SELECT 'credential:config' AS perm_code, 'credential:config' AS perm_name, 'administration' AS module, 10 AS sort_order
  UNION ALL SELECT 'credential:read' AS perm_code, 'credential:read' AS perm_name, 'administration' AS module, 11 AS sort_order
  UNION ALL SELECT 'credential:revoke' AS perm_code, 'credential:revoke' AS perm_name, 'administration' AS module, 12 AS sort_order
  UNION ALL SELECT 'dashboard:read' AS perm_code, '工作台看板' AS perm_name, 'cooperation' AS module, 13 AS sort_order
  UNION ALL SELECT 'department:create' AS perm_code, 'department:create' AS perm_name, 'administration' AS module, 14 AS sort_order
  UNION ALL SELECT 'department:delete' AS perm_code, 'department:delete' AS perm_name, 'administration' AS module, 15 AS sort_order
  UNION ALL SELECT 'department:read' AS perm_code, 'department:read' AS perm_name, 'administration' AS module, 16 AS sort_order
  UNION ALL SELECT 'department:update' AS perm_code, 'department:update' AS perm_name, 'administration' AS module, 17 AS sort_order
  UNION ALL SELECT 'df:batch:operate' AS perm_code, 'df:batch:operate' AS perm_name, 'data-front' AS module, 18 AS sort_order
  UNION ALL SELECT 'df:connection:write' AS perm_code, 'df:connection:write' AS perm_name, 'data-front' AS module, 19 AS sort_order
  UNION ALL SELECT 'df:import:write' AS perm_code, 'df:import:write' AS perm_name, 'data-front' AS module, 20 AS sort_order
  UNION ALL SELECT 'df:monitor:read' AS perm_code, 'df:monitor:read' AS perm_name, 'data-front' AS module, 21 AS sort_order
  UNION ALL SELECT 'df:task:write' AS perm_code, 'df:task:write' AS perm_name, 'data-front' AS module, 22 AS sort_order
  UNION ALL SELECT 'df:view:write' AS perm_code, 'df:view:write' AS perm_name, 'data-front' AS module, 23 AS sort_order
  UNION ALL SELECT 'drg:read' AS perm_code, 'drg:read' AS perm_name, 'drg' AS module, 24 AS sort_order
  UNION ALL SELECT 'drg:write' AS perm_code, 'drg:write' AS perm_name, 'drg' AS module, 25 AS sort_order
  UNION ALL SELECT 'drug_usage:read' AS perm_code, 'drug_usage:read' AS perm_name, 'administration' AS module, 26 AS sort_order
  UNION ALL SELECT 'homepage_qc:read' AS perm_code, 'homepage_qc:read' AS perm_name, 'quota' AS module, 27 AS sort_order
  UNION ALL SELECT 'incident:investigate' AS perm_code, 'incident:investigate' AS perm_name, 'administration' AS module, 28 AS sort_order
  UNION ALL SELECT 'incident:read' AS perm_code, 'incident:read' AS perm_name, 'administration' AS module, 29 AS sort_order
  UNION ALL SELECT 'incident:rectify' AS perm_code, 'incident:rectify' AS perm_name, 'administration' AS module, 30 AS sort_order
  UNION ALL SELECT 'incident:report' AS perm_code, 'incident:report' AS perm_name, 'administration' AS module, 31 AS sort_order
  UNION ALL SELECT 'institution:read' AS perm_code, '机构信息查看' AS perm_name, 'cooperation' AS module, 32 AS sort_order
  UNION ALL SELECT 'institution:write' AS perm_code, '机构信息维护' AS perm_name, 'cooperation' AS module, 33 AS sort_order
  UNION ALL SELECT 'mdt:approve' AS perm_code, 'mdt:approve' AS perm_name, 'administration' AS module, 34 AS sort_order
  UNION ALL SELECT 'mdt:complete' AS perm_code, 'mdt:complete' AS perm_name, 'administration' AS module, 35 AS sort_order
  UNION ALL SELECT 'mdt:create' AS perm_code, 'mdt:create' AS perm_name, 'administration' AS module, 36 AS sort_order
  UNION ALL SELECT 'mdt:member' AS perm_code, 'mdt:member' AS perm_name, 'administration' AS module, 37 AS sort_order
  UNION ALL SELECT 'mdt:read' AS perm_code, 'mdt:read' AS perm_name, 'administration' AS module, 38 AS sort_order
  UNION ALL SELECT 'med_admin:read' AS perm_code, 'med_admin:read' AS perm_name, 'administration' AS module, 39 AS sort_order
  UNION ALL SELECT 'metrics:read' AS perm_code, 'metrics:read' AS perm_name, 'quota' AS module, 40 AS sort_order
  UNION ALL SELECT 'metrics:write' AS perm_code, 'metrics:write' AS perm_name, 'quota' AS module, 41 AS sort_order
  UNION ALL SELECT 'new_tech:approve' AS perm_code, 'new_tech:approve' AS perm_name, 'administration' AS module, 42 AS sort_order
  UNION ALL SELECT 'new_tech:create' AS perm_code, 'new_tech:create' AS perm_name, 'administration' AS module, 43 AS sort_order
  UNION ALL SELECT 'new_tech:read' AS perm_code, 'new_tech:read' AS perm_name, 'administration' AS module, 44 AS sort_order
  UNION ALL SELECT 'policy:read' AS perm_code, 'policy:read' AS perm_name, 'administration' AS module, 45 AS sort_order
  UNION ALL SELECT 'policy:write' AS perm_code, 'policy:write' AS perm_name, 'administration' AS module, 46 AS sort_order
  UNION ALL SELECT 'qc_alert:read' AS perm_code, 'qc_alert:read' AS perm_name, 'administration' AS module, 47 AS sort_order
  UNION ALL SELECT 'qc_alert:write' AS perm_code, 'qc_alert:write' AS perm_name, 'administration' AS module, 48 AS sort_order
  UNION ALL SELECT 'quality:read' AS perm_code, 'quality:read' AS perm_name, 'quota' AS module, 49 AS sort_order
  UNION ALL SELECT 'quality:write' AS perm_code, 'quality:write' AS perm_name, 'quota' AS module, 50 AS sort_order
  UNION ALL SELECT 'record_qc:read' AS perm_code, 'record_qc:read' AS perm_name, 'quota' AS module, 51 AS sort_order
  UNION ALL SELECT 'record_qc:write' AS perm_code, 'record_qc:write' AS perm_name, 'quota' AS module, 52 AS sort_order
  UNION ALL SELECT 'residency:apply' AS perm_code, 'residency:apply' AS perm_name, 'administration' AS module, 53 AS sort_order
  UNION ALL SELECT 'residency:approve' AS perm_code, 'residency:approve' AS perm_name, 'administration' AS module, 54 AS sort_order
  UNION ALL SELECT 'residency:read' AS perm_code, 'residency:read' AS perm_name, 'administration' AS module, 55 AS sort_order
  UNION ALL SELECT 'risk:read' AS perm_code, 'risk:read' AS perm_name, 'administration' AS module, 56 AS sort_order
  UNION ALL SELECT 'risk:write' AS perm_code, 'risk:write' AS perm_name, 'administration' AS module, 57 AS sort_order
  UNION ALL SELECT 'supervision:execute' AS perm_code, 'supervision:execute' AS perm_name, 'administration' AS module, 58 AS sort_order
  UNION ALL SELECT 'supervision:plan:create' AS perm_code, 'supervision:plan:create' AS perm_name, 'administration' AS module, 59 AS sort_order
  UNION ALL SELECT 'supervision:read' AS perm_code, 'supervision:read' AS perm_name, 'administration' AS module, 60 AS sort_order
  UNION ALL SELECT 'supervision:rectify' AS perm_code, 'supervision:rectify' AS perm_name, 'administration' AS module, 61 AS sort_order
  UNION ALL SELECT 'supervision:verify' AS perm_code, 'supervision:verify' AS perm_name, 'administration' AS module, 62 AS sort_order
  UNION ALL SELECT 'surgery:apply' AS perm_code, 'surgery:apply' AS perm_name, 'administration' AS module, 63 AS sort_order
  UNION ALL SELECT 'surgery:approve' AS perm_code, 'surgery:approve' AS perm_name, 'administration' AS module, 64 AS sort_order
  UNION ALL SELECT 'surgery:read' AS perm_code, 'surgery:read' AS perm_name, 'administration' AS module, 65 AS sort_order
  UNION ALL SELECT 'survey:create' AS perm_code, 'survey:create' AS perm_name, 'administration' AS module, 66 AS sort_order
  UNION ALL SELECT 'survey:delete' AS perm_code, 'survey:delete' AS perm_name, 'administration' AS module, 67 AS sort_order
  UNION ALL SELECT 'survey:read' AS perm_code, 'survey:read' AS perm_name, 'administration' AS module, 68 AS sort_order
  UNION ALL SELECT 'survey:submit' AS perm_code, 'survey:submit' AS perm_name, 'administration' AS module, 69 AS sort_order
  UNION ALL SELECT 'system:audit:read' AS perm_code, '审计日志查看' AS perm_name, 'system' AS module, 70 AS sort_order
  UNION ALL SELECT 'system:config:read' AS perm_code, '系统配置查看' AS perm_name, 'system' AS module, 71 AS sort_order
  UNION ALL SELECT 'system:config:write' AS perm_code, '系统配置维护' AS perm_name, 'system' AS module, 72 AS sort_order
  UNION ALL SELECT 'system:department:read' AS perm_code, '科室查看' AS perm_name, 'system' AS module, 73 AS sort_order
  UNION ALL SELECT 'system:dict:read' AS perm_code, '字典查看' AS perm_name, 'system' AS module, 74 AS sort_order
  UNION ALL SELECT 'system:dict:write' AS perm_code, '字典维护' AS perm_name, 'system' AS module, 75 AS sort_order
  UNION ALL SELECT 'system:role:manage' AS perm_code, '角色管理' AS perm_name, 'system' AS module, 76 AS sort_order
  UNION ALL SELECT 'system:user:manage' AS perm_code, '用户管理' AS perm_name, 'system' AS module, 77 AS sort_order
  UNION ALL SELECT 'system:user:password' AS perm_code, '修改自身密码' AS perm_name, 'system' AS module, 78 AS sort_order
  UNION ALL SELECT 'system_users' AS perm_code, 'system_users' AS perm_name, 'administration' AS module, 79 AS sort_order
  UNION ALL SELECT 't_admin_committee:create' AS perm_code, 't_admin_committee:create' AS perm_name, 'administration' AS module, 80 AS sort_order
  UNION ALL SELECT 't_admin_committee:read' AS perm_code, 't_admin_committee:read' AS perm_name, 'administration' AS module, 81 AS sort_order
  UNION ALL SELECT 't_admin_complaint:create' AS perm_code, 't_admin_complaint:create' AS perm_name, 'administration' AS module, 82 AS sort_order
  UNION ALL SELECT 't_admin_complaint:read' AS perm_code, 't_admin_complaint:read' AS perm_name, 'administration' AS module, 83 AS sort_order
  UNION ALL SELECT 't_admin_complaint:transfer' AS perm_code, 't_admin_complaint:transfer' AS perm_name, 'administration' AS module, 84 AS sort_order
  UNION ALL SELECT 't_admin_complaint:update' AS perm_code, 't_admin_complaint:update' AS perm_name, 'administration' AS module, 85 AS sort_order
  UNION ALL SELECT 't_admin_consult:apply' AS perm_code, 't_admin_consult:apply' AS perm_name, 'administration' AS module, 86 AS sort_order
  UNION ALL SELECT 't_admin_consult:approve' AS perm_code, 't_admin_consult:approve' AS perm_name, 'administration' AS module, 87 AS sort_order
  UNION ALL SELECT 't_admin_consult:complete' AS perm_code, 't_admin_consult:complete' AS perm_name, 'administration' AS module, 88 AS sort_order
  UNION ALL SELECT 't_admin_consult:read' AS perm_code, 't_admin_consult:read' AS perm_name, 'administration' AS module, 89 AS sort_order
  UNION ALL SELECT 't_admin_notice:read' AS perm_code, 't_admin_notice:read' AS perm_name, 'administration' AS module, 90 AS sort_order
  UNION ALL SELECT 't_admin_notice:write' AS perm_code, 't_admin_notice:write' AS perm_name, 'administration' AS module, 91 AS sort_order
  UNION ALL SELECT 't_admin_physician:create' AS perm_code, 't_admin_physician:create' AS perm_name, 'administration' AS module, 92 AS sort_order
  UNION ALL SELECT 't_admin_physician:delete' AS perm_code, 't_admin_physician:delete' AS perm_name, 'administration' AS module, 93 AS sort_order
  UNION ALL SELECT 't_admin_physician:export' AS perm_code, 't_admin_physician:export' AS perm_name, 'administration' AS module, 94 AS sort_order
  UNION ALL SELECT 't_admin_physician:import' AS perm_code, 't_admin_physician:import' AS perm_name, 'administration' AS module, 95 AS sort_order
  UNION ALL SELECT 't_admin_physician:read' AS perm_code, 't_admin_physician:read' AS perm_name, 'administration' AS module, 96 AS sort_order
  UNION ALL SELECT 't_admin_physician:status:change' AS perm_code, 't_admin_physician:status:change' AS perm_name, 'administration' AS module, 97 AS sort_order
  UNION ALL SELECT 't_admin_physician:title:change' AS perm_code, 't_admin_physician:title:change' AS perm_name, 'administration' AS module, 98 AS sort_order
  UNION ALL SELECT 't_admin_physician:update' AS perm_code, 't_admin_physician:update' AS perm_name, 'administration' AS module, 99 AS sort_order
  UNION ALL SELECT 't_admin_schedule:read' AS perm_code, 't_admin_schedule:read' AS perm_name, 'administration' AS module, 100 AS sort_order
  UNION ALL SELECT 't_admin_schedule:write' AS perm_code, 't_admin_schedule:write' AS perm_name, 'administration' AS module, 101 AS sort_order
  UNION ALL SELECT 'training:create' AS perm_code, 'training:create' AS perm_name, 'administration' AS module, 102 AS sort_order
  UNION ALL SELECT 'training:delete' AS perm_code, 'training:delete' AS perm_name, 'administration' AS module, 103 AS sort_order
  UNION ALL SELECT 'training:enroll' AS perm_code, 'training:enroll' AS perm_name, 'administration' AS module, 104 AS sort_order
  UNION ALL SELECT 'training:read' AS perm_code, 'training:read' AS perm_name, 'administration' AS module, 105 AS sort_order
  UNION ALL SELECT 'training:start' AS perm_code, 'training:start' AS perm_name, 'administration' AS module, 106 AS sort_order
  UNION ALL SELECT 'training:submit' AS perm_code, 'training:submit' AS perm_name, 'administration' AS module, 107 AS sort_order
  UNION ALL SELECT 'training:update' AS perm_code, 'training:update' AS perm_name, 'administration' AS module, 108 AS sort_order
  UNION ALL SELECT 'virtue:read' AS perm_code, 'virtue:read' AS perm_name, 'administration' AS module, 109 AS sort_order
  UNION ALL SELECT 'virtue:write' AS perm_code, 'virtue:write' AS perm_name, 'administration' AS module, 110 AS sort_order
  UNION ALL SELECT 'ward_round:read' AS perm_code, 'ward_round:read' AS perm_name, 'administration' AS module, 111 AS sort_order
) AS v
WHERE NOT EXISTS (SELECT 1 FROM public.sys_permission p WHERE p.perm_code = v.perm_code);

-- system:* 绑定 admin 角色
INSERT INTO public.sys_role_permission (role_id, perm_id)
SELECT r.id, p.id
FROM public.sys_role r, public.sys_permission p
WHERE r.role_code = 'admin' AND p.perm_code LIKE 'system:%'
  AND NOT EXISTS (SELECT 1 FROM public.sys_role_permission rp WHERE rp.role_id = r.id AND rp.perm_id = p.id);
