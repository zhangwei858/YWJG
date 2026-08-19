-- uaca-pre V3：新增 data_admin 角色 + data-front 模块权限码
-- 依据：docs/data-front服务设计方案.md 第六节（认证集成）
-- sys_role/sys_permission owner 为 uaca-pre，故本 migration 放此处

-- data-front 模块权限码
INSERT INTO public.sys_permission (perm_code, perm_name, module, is_system)
SELECT v.perm_code, v.perm_name, 'data-front', 1
FROM (VALUES
('df:connection:write', '连接管理'),
('df:view:write', '视图对接配置'),
('df:task:write', '跑批任务配置'),
('df:batch:operate', '批次操作（重跑/回补）'),
('df:import:write', '绩效文件导入'),
('df:monitor:read', '运行监控与数据预览')
) AS v(perm_code, perm_name)
WHERE NOT EXISTS (SELECT 1 FROM public.sys_permission p WHERE p.perm_code = v.perm_code);

-- data_admin 角色（系统内置，level 80）
INSERT INTO public.sys_role (role_code, role_name, description, level, is_system)
SELECT v.role_code, v.role_name, v.description, v.level, v.is_system
FROM (VALUES ('data_admin', '数据管理员', 'data-front 数据接入配置与监控', 80, 1)) AS v(role_code, role_name, description, level, is_system)
WHERE NOT EXISTS (SELECT 1 FROM public.sys_role r WHERE r.role_code = v.role_code);

-- data_admin 挂全部 df:* 权限
INSERT INTO public.sys_role_permission (role_id, perm_id)
SELECT r.id, p.id
FROM public.sys_role r, public.sys_permission p
WHERE r.role_code = 'data_admin' AND p.perm_code LIKE 'df:%'
  AND NOT EXISTS (
    SELECT 1 FROM public.sys_role_permission rp
    WHERE rp.role_id = r.id AND rp.perm_id = p.id
  );
