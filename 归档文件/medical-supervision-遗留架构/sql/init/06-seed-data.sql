-- sql/init/06-seed-data.sql
-- 种子数据：角色、权限、角色-权限映射、科室、管理员、示例医师

-- 启用 pgcrypto 扩展（用于 bcrypt 密码哈希）
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- =====================================================
-- 1. 角色
-- =====================================================
INSERT INTO sys_role (role_code, role_name, description, is_system, level) VALUES
    ('admin',       '系统管理员',     '系统全部权限',          1, 100),
    ('med_office',  '医务科管理员',   '医务科管理全部权限',    1, 80),
    ('dept_head',   '科室主任',       '本科室管理权限',        1, 60),
    ('physician',   '普通医师',       '个人数据操作权限',      1, 40),
    ('qc_staff',    '质控人员',       '质量管理相关权限',      1, 50),
    ('leader',      '院领导',         '只读统计看板权限',      1, 70)
ON CONFLICT (role_code) DO NOTHING;

-- =====================================================
-- 2. 权限
-- =====================================================
INSERT INTO sys_permission (perm_code, perm_name, module, parent_id, sort_order, is_system) VALUES
    ('physician:read',           '查看医师档案',       'physician',  NULL, 1, 1),
    ('physician:create',         '创建医师档案',       'physician',  NULL, 2, 1),
    ('physician:update',         '修改医师档案',       'physician',  NULL, 3, 1),
    ('physician:delete',         '删除医师档案',       'physician',  NULL, 4, 1),
    ('physician:import',         '导入医师档案',       'physician',  NULL, 5, 1),
    ('physician:export',         '导出医师档案',       'physician',  NULL, 6, 1),
    ('physician:status:change',  '变更医师状态',       'physician',  NULL, 7, 1),
    ('physician:title:change',   '职称变更申请',       'physician',  NULL, 8, 1),
    ('department:read',          '查看科室',           'department', NULL, 1, 1),
    ('department:create',        '创建科室',           'department', NULL, 2, 1),
    ('department:update',        '修改科室',           'department', NULL, 3, 1),
    ('department:delete',        '删除科室',           'department', NULL, 4, 1),
    ('system:user:manage',       '用户管理',           'system',     NULL, 1, 1),
    ('system:role:manage',       '角色管理',           'system',     NULL, 2, 1)
ON CONFLICT (perm_code) DO NOTHING;

-- =====================================================
-- 3. 角色-权限映射
-- =====================================================
-- admin 拥有所有权限
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT r.id, p.id FROM sys_role r, sys_permission p
WHERE r.role_code = 'admin'
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 医务科管理员：physician/department/system 全部
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT r.id, p.id FROM sys_role r, sys_permission p
WHERE r.role_code = 'med_office'
  AND p.module IN ('physician', 'department', 'system')
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 科室主任
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT r.id, p.id FROM sys_role r, sys_permission p
WHERE r.role_code = 'dept_head'
  AND p.perm_code IN ('physician:read', 'physician:update', 'department:read')
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 普通医师
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT r.id, p.id FROM sys_role r, sys_permission p
WHERE r.role_code = 'physician'
  AND p.perm_code = 'physician:read'
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 质控人员
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT r.id, p.id FROM sys_role r, sys_permission p
WHERE r.role_code = 'qc_staff'
  AND p.perm_code IN ('physician:read', 'department:read')
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- 院领导
INSERT INTO sys_role_permission (role_id, perm_id)
SELECT r.id, p.id FROM sys_role r, sys_permission p
WHERE r.role_code = 'leader'
  AND p.perm_code IN ('physician:read', 'department:read')
ON CONFLICT (role_id, perm_id) DO NOTHING;

-- =====================================================
-- 4. 科室（设计稿 4.2.5 子科室 INSERT 把字符串 'DEPT001' 写入 BIGINT parent_id，
--    类型不匹配。此处修正为子查询获取父科室 ID）
-- =====================================================
INSERT INTO department (dept_code, dept_name, parent_id, category, sort_order, status) VALUES
    ('DEPT001', '内科',   NULL, 'clinical', 1, 1),
    ('DEPT002', '外科',   NULL, 'clinical', 2, 1),
    ('DEPT003', '急诊科', NULL, 'clinical', 3, 1),
    ('DEPT004', '药剂科', NULL, 'clinical', 4, 1),
    ('DEPT005', '医务科', NULL, 'admin',    5, 1),
    ('DEPT006', '质控科', NULL, 'admin',    6, 1),
    ('DEPT007', '信息科', NULL, 'admin',    7, 1)
ON CONFLICT (dept_code) DO NOTHING;

-- 子科室（parent_id 为 BIGINT，使用子查询取父科室 id）
INSERT INTO department (dept_code, dept_name, parent_id, category, sort_order, status)
SELECT 'DEPT001001', '消化内科',   d.id, 'clinical', 1, 1 FROM department d WHERE d.dept_code = 'DEPT001'
UNION ALL
SELECT 'DEPT001002', '呼吸内科',   d.id, 'clinical', 2, 1 FROM department d WHERE d.dept_code = 'DEPT001'
UNION ALL
SELECT 'DEPT001003', '心血管内科', d.id, 'clinical', 3, 1 FROM department d WHERE d.dept_code = 'DEPT001'
UNION ALL
SELECT 'DEPT002001', '普通外科',   d.id, 'clinical', 1, 1 FROM department d WHERE d.dept_code = 'DEPT002'
UNION ALL
SELECT 'DEPT002002', '骨科',       d.id, 'clinical', 2, 1 FROM department d WHERE d.dept_code = 'DEPT002'
UNION ALL
SELECT 'DEPT002003', '神经外科',   d.id, 'clinical', 3, 1 FROM department d WHERE d.dept_code = 'DEPT002'
ON CONFLICT (dept_code) DO NOTHING;

-- =====================================================
-- 5. 管理员账号（密码 Admin@123，使用 pgcrypto 的 crypt+gen_salt 生成 bcrypt hash）
--    设计稿给的是占位 hash，无法通过 bcrypt 验证；这里用 pgcrypto 实时生成
-- =====================================================
INSERT INTO sys_user (username, password_hash, real_name, role_id, status, password_expired_at)
SELECT 'admin',
       crypt('Admin@123', gen_salt('bf', 12)),
       '系统管理员', r.id, 1, NOW() + INTERVAL '90 days'
FROM sys_role r WHERE r.role_code = 'admin'
ON CONFLICT (username) DO NOTHING;

-- 示例医师账号
INSERT INTO sys_user (username, password_hash, real_name, role_id, status)
SELECT 'zhangsan',
       crypt('Admin@123', gen_salt('bf', 12)),
       '张三', r.id, 1
FROM sys_role r WHERE r.role_code = 'physician'
ON CONFLICT (username) DO NOTHING;

-- =====================================================
-- 6. 示例医师数据
-- =====================================================
INSERT INTO physician (physician_code, practitioner_no, name, gender, birth_date,
    dept_id, title_code, title_name, practice_category, practice_scope,
    practice_location, status, hire_date, created_by, is_deleted)
SELECT 'PHY-2026-0001', '11000020260001', '李医生', 1, '1985-06-15',
     d.id, '071', '副主任医师', '临床', '消化内科', '本院',
     1, '2020-01-15', u.id, 0
FROM department d, sys_user u
WHERE d.dept_code = 'DEPT001001' AND u.username = 'admin'
ON CONFLICT (physician_code) DO NOTHING;

INSERT INTO physician (physician_code, practitioner_no, name, gender, birth_date,
    dept_id, title_code, title_name, practice_category, practice_scope,
    practice_location, status, hire_date, created_by, is_deleted)
SELECT 'PHY-2026-0002', '11000020260002', '王医生', 1, '1990-03-20',
     d.id, '061', '主治医师', '临床', '普通外科', '本院',
     1, '2018-07-01', u.id, 0
FROM department d, sys_user u
WHERE d.dept_code = 'DEPT002001' AND u.username = 'admin'
ON CONFLICT (physician_code) DO NOTHING;

-- =====================================================
-- 7. 示例教育经历
-- =====================================================
INSERT INTO physician_education (physician_id, education_level, school, major, degree, start_date, graduate_date, is_primary)
SELECT p.id, '本科', '北京医科大学', '临床医学', '学士', '2003-09-01', '2008-07-01', 1
FROM physician p WHERE p.physician_code = 'PHY-2026-0001'
ON CONFLICT DO NOTHING;

INSERT INTO physician_education (physician_id, education_level, school, major, degree, start_date, graduate_date, is_primary)
SELECT p.id, '硕士', '协和医学院', '消化内科', '硕士', '2008-09-01', '2011-07-01', 0
FROM physician p WHERE p.physician_code = 'PHY-2026-0001'
ON CONFLICT DO NOTHING;

INSERT INTO physician_education (physician_id, education_level, school, major, degree, start_date, graduate_date, is_primary)
SELECT p.id, '本科', '上海医科大学', '临床医学', '学士', '2005-09-01', '2010-07-01', 1
FROM physician p WHERE p.physician_code = 'PHY-2026-0002'
ON CONFLICT DO NOTHING;
