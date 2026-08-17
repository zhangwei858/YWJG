-- T3 种子数据：覆盖 8 个空数据域（全部 SEED_ 前缀标识）
-- 幂等：先删后插；回滚：DELETE ... WHERE xxx LIKE 'SEED_%' 或 rule_code LIKE 'SEED_%'
-- 引用真实主键：admin.t_admin_physician(88 等)、public.department
BEGIN;
-- 外键基準：真实 user_admin id（sys_user 存在性由子查询保证）
-- 所有 created_by / assessor_id / triggered_by / updated_by 均引用 user_admin

-- 0) 清理旧种子（幂等）
DELETE FROM admin.t_admin_train_exam WHERE enrollment_id IN (SELECT e.id FROM admin.t_admin_train_enroll e JOIN admin.t_admin_train_course c ON e.course_id=c.id WHERE c.course_code LIKE 'SEED_%');
DELETE FROM admin.t_admin_train_enroll WHERE course_id IN (SELECT id FROM admin.t_admin_train_course WHERE course_code LIKE 'SEED_%');
DELETE FROM admin.t_admin_train_course WHERE course_code LIKE 'SEED_%';
DELETE FROM admin.t_admin_risk_alert WHERE rule_id IN (SELECT id FROM admin.t_admin_risk_rule WHERE rule_code LIKE 'SEED_%');
DELETE FROM admin.t_admin_risk_rule WHERE rule_code LIKE 'SEED_%';
DELETE FROM admin.t_admin_complaint WHERE complaint_no LIKE 'SEED_%';
DELETE FROM admin.t_admin_new_tech WHERE apply_no LIKE 'SEED_%';
DELETE FROM admin.t_admin_mdt WHERE mdt_no LIKE 'SEED_%';
DELETE FROM admin.t_admin_phys_assess WHERE assessment_period LIKE 'SEED%';
DELETE FROM admin.t_admin_committee WHERE committee_code LIKE 'SEED_%';
DELETE FROM quota.t_quota_metric_data WHERE metric_id IN (SELECT id FROM quota.t_quota_metric WHERE metric_code LIKE 'SEED_%');
DELETE FROM quota.t_quota_metric_tgt WHERE metric_id IN (SELECT id FROM quota.t_quota_metric WHERE metric_code LIKE 'SEED_%');
DELETE FROM quota.t_quota_metric WHERE metric_code LIKE 'SEED_%';

-- 1) 委员会（3）
INSERT INTO admin.t_admin_committee (committee_code, committee_name, committee_type, description, chair_id, members, meeting_cycle, quorum_count, status, created_by, is_deleted)
VALUES
('SEED_ETY', 'SEED_医疗质量管理与持续改进委员会', '医疗质量', '统筹医疗质量管理体系建设与持续改进', 88, '[88,89,90]', '每月', 5, 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_ETH', 'SEED_医学伦理委员会', '伦理', '审查临床新技术与科研项目的伦理合规性', 89, '[88,90,91]', '每季度', 5, 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_DRG', 'SEED_病案管理委员会', '病案管理', '督导病案首页质量与 DRG 分组数据治理', 90, '[89,91,92]', '每月', 3, 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);

-- 2) 医师考核（6，引用真实医师）
INSERT INTO admin.t_admin_phys_assess (physician_id, assessment_period, assessment_type, clinical_skills, medical_quality, teaching_score, research_score, ethics_score, overall_score, assessment_result, comment, assessor_id, created_by, is_deleted)
SELECT p.id, 'SEED2026H1', '年度考核', 88, 92, 85, 80, 95, 90, '优秀', 'SEED_综合表现优秀', (SELECT id FROM public.sys_user WHERE username='user_admin'), (SELECT id FROM public.sys_user WHERE username='user_admin'), 0
FROM admin.t_admin_physician p WHERE p.is_deleted=0 ORDER BY p.id LIMIT 3;
INSERT INTO admin.t_admin_phys_assess (physician_id, assessment_period, assessment_type, clinical_skills, medical_quality, teaching_score, research_score, ethics_score, overall_score, assessment_result, comment, assessor_id, created_by, is_deleted)
SELECT p.id, 'SEED2026H1', '年度考核', 78, 75, 70, 72, 80, 76, '合格', 'SEED_达到岗位要求', (SELECT id FROM public.sys_user WHERE username='user_admin'), (SELECT id FROM public.sys_user WHERE username='user_admin'), 0
FROM admin.t_admin_physician p WHERE p.is_deleted=0 ORDER BY p.id DESC LIMIT 3;

-- 3) MDT（3）
INSERT INTO admin.t_admin_mdt (mdt_no, title, apply_dept_id, applicant_id, disease_diag, chief_complaint, consult_purpose, required_departments, scheduled_time, location, status, conclusion, created_by, is_deleted)
VALUES
('SEED_MDT001', 'SEED_肺占位多学科会诊', (SELECT id FROM public.department ORDER BY id LIMIT 1), 88, '右肺占位性质待查', '咳嗽 2 月加重', '明确诊疗路径', '[101,102]', now()+interval '3 day', '会诊中心一室', 1, NULL, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_MDT002', 'SEED_胃癌新辅助治疗方案讨论', (SELECT id FROM public.department ORDER BY id OFFSET 1 LIMIT 1), 89, '胃体低分化腺癌', '上腹痛伴消瘦', '评估新辅助化疗指征', '[103,104]', now()+interval '5 day', '会诊中心二室', 2, 'SEED_建议先行两周期化疗', (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_MDT003', 'SEED_复杂冠心病介入策略会诊', (SELECT id FROM public.department ORDER BY id OFFSET 2 LIMIT 1), 90, '三支病变', '反复胸闷气短', '制定血运重建策略', '[105,106]', now()+interval '7 day', '远程会诊室', 0, NULL, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);

-- 4) 新技术（3）
INSERT INTO admin.t_admin_new_tech (apply_no, title, apply_physician_id, dept_id, tech_category, tech_description, literature_ref, risk_assessment, expected_benefit, status, created_by, is_deleted)
VALUES
('SEED_NT001', 'SEED_单孔胸腔镜肺段切除术', 88, (SELECT id FROM public.department ORDER BY id LIMIT 1), '三级手术', '单孔 VATS 解剖性肺段切除', 'SEED_文献综述', '中风险，围术期管理成熟', '减少创伤缩短住院日', 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_NT002', 'SEED_ECMO 支持下危重症转运', 89, (SELECT id FROM public.department ORDER BY id OFFSET 1 LIMIT 1), '限制类技术', '院内 ECMO 转运体系', NULL, '高风险，需专项培训', '提升危重症救治能力', 0, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_NT003', 'SEED_人工智能辅助阅片', 90, (SELECT id FROM public.department ORDER BY id OFFSET 2 LIMIT 1), '信息化', 'AI 肺结节检出辅助', NULL, '低风险', '提高阅片效率', 2, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);

-- 5) 投诉（3，加密列填占位）
INSERT INTO admin.t_admin_complaint (complaint_no, title, complainant_name, complainant_phone_encrypted, patient_name, dept_id, involved_physician_id, complaint_type, severity_level, description, status, created_by, is_deleted)
VALUES
('SEED_CP001', 'SEED_候诊时间过长投诉', '张三', NULL, '张某某', (SELECT id FROM public.department ORDER BY id LIMIT 1), 88, '服务态度', 2, 'SEED_门诊候诊超 2 小时', 0, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_CP002', 'SEED_检查报告延迟投诉', '李四', NULL, '李某某', (SELECT id FROM public.department ORDER BY id OFFSET 1 LIMIT 1), 89, '流程效率', 1, 'SEED_报告超时未出', 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_CP003', 'SEED_费用明细疑问', '王五', NULL, '王某某', (SELECT id FROM public.department ORDER BY id OFFSET 2 LIMIT 1), 90, '收费争议', 3, 'SEED_对耗材费用有异议', 2, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);

-- 6) 风险规则（4）+ 预警（5）
INSERT INTO admin.t_admin_risk_rule (rule_code, rule_name, rule_category, trigger_condition, alert_level, notify_roles, is_active, created_by, is_deleted)
VALUES
('SEED_R01', 'SEED_非计划再手术率超阈值', '手术质量', '{"metric":"unplanned_reoperation","op":"gt","value":2}', 2, 'dept_head', 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_R02', 'SEED_抗菌药物使用强度超标', '合理用药', '{"metric":"antibiotic_did","op":"gt","value":40}', 2, 'pharmacist', 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_R03', 'SEED_病案首页主要诊断编码缺失', '病案质量', '{"field":"principal_dx","op":"empty"}', 1, 'coder', 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_R04', 'SEED_31天再入院率异常升高', '结局指标', '{"metric":"readmit_30d","op":"gt","value":3}', 3, 'quality_office', 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);
INSERT INTO admin.t_admin_risk_alert (rule_id, triggered_by, entity_type, entity_id, alert_level, alert_message, status, is_deleted)
SELECT r.id, (SELECT id FROM public.sys_user WHERE username='user_admin'), 'department', d.id, r.alert_level, 'SEED_触发规则：'||r.rule_name, 0, 0
FROM admin.t_admin_risk_rule r, public.department d
WHERE r.rule_code LIKE 'SEED_%' AND d.id <= (SELECT min(id)+1 FROM public.department);

-- 7) 培训链：课程(2)→报名(4)→考试(3)
INSERT INTO admin.t_admin_train_course (course_code, course_name, course_type, description, duration_minutes, difficulty_level, max_enrollment, start_date, end_date, pass_score, status, created_by, is_deleted)
VALUES
('SEED_TC01', 'SEED_医疗质量安全核心制度培训', '必修', 'SEED_十八项核心制度要点', 120, 2, 100, current_date, current_date+30, 80, 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_TC02', 'SEED_DRG 入组规则与病案首页规范', '选修', 'SEED_DRG 分组逻辑实操', 90, 3, 60, current_date+7, current_date+37, 75, 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);
-- 修正：课程名统一 SEED_ 前缀
UPDATE admin.t_admin_train_course SET course_name='SEED_医疗质量安全核心制度培训' WHERE course_code='SEED_TC01';

INSERT INTO admin.t_admin_train_enroll (course_id, physician_id, enrolled_at, learn_progress, status, is_deleted)
SELECT c.id, p.id, now(), 100, 2, 0
FROM admin.t_admin_train_course c, admin.t_admin_physician p
WHERE c.course_code='SEED_TC01' AND p.is_deleted=0 ORDER BY p.id LIMIT 3;
INSERT INTO admin.t_admin_train_enroll (course_id, physician_id, enrolled_at, learn_progress, status, is_deleted)
SELECT c.id, p.id, now(), 45, 1, 0
FROM admin.t_admin_train_course c, admin.t_admin_physician p
WHERE c.course_code='SEED_TC02' AND p.is_deleted=0 ORDER BY p.id DESC LIMIT 1;

INSERT INTO admin.t_admin_train_exam (enrollment_id, exam_score, passed, submit_time, duration_seconds, is_deleted)
SELECT e.id, 92, 1, now(), 1800, 0 FROM admin.t_admin_train_enroll e
JOIN admin.t_admin_train_course c ON e.course_id=c.id WHERE c.course_code='SEED_TC01' ORDER BY e.id LIMIT 2;
INSERT INTO admin.t_admin_train_exam (enrollment_id, exam_score, passed, submit_time, duration_seconds, is_deleted)
SELECT e.id, 65, 0, now(), 2400, 0 FROM admin.t_admin_train_enroll e
JOIN admin.t_admin_train_course c ON e.course_id=c.id WHERE c.course_code='SEED_TC01' ORDER BY e.id DESC LIMIT 1;

-- 8) quota 指标运维（5 指标 × 数据 20 × 目标 5）
INSERT INTO quota.t_quota_metric (metric_code, metric_name, metric_group, definition, calculation_formula, data_source, unit, target_value, warning_low, warning_high, weight, refresh_cycle, is_active, sort_order, created_by, is_deleted)
VALUES
('SEED_M01', 'SEED_病案首页主要诊断编码正确率', '病案质量', '主要诊断编码与病案内容符合比例', '正确数/抽查数×100', '病案系统', '%', 98, 95, 100, 0.1, '月', 1, 1, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_M02', 'SEED_平均住院日', '运行效率', '出院患者平均住院天数', '总床日/出院人数', 'HIS', '天', 8, 6, 9, 0.15, '月', 1, 2, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_M03', 'SEED_抗菌药物使用强度', '合理用药', '每百人天消耗抗菌药物 DDD', 'DDD累计/床日×100', '合理用药系统', 'DDD', 40, 30, 45, 0.15, '月', 1, 3, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_M04', 'SEED_择期手术取消率', '手术管理', '择期手术当日取消比例', '取消数/计划数×100', '手术麻醉系统', '%', 3, 1, 5, 0.1, '月', 1, 4, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0),
('SEED_M05', 'SEED_CMI 值', '学科能力', '病例组合指数', 'Σ(权重×例数)/总例数', 'DRG 系统', '-', 1.1, 1, 1.3, 0.2, '月', 1, 5, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0);

INSERT INTO quota.t_quota_metric_data (metric_id, report_dept_id, report_period, actual_value, baseline_value, compare_result, data_source, is_deleted)
SELECT m.id, d.id, pp.period, pp.val, pp.base, 1, 'SEED', 0
FROM quota.t_quota_metric m
CROSS JOIN (SELECT id FROM public.department ORDER BY id LIMIT 2) d
CROSS JOIN (VALUES ('2026-06', 92.5, 91.0), ('2026-07', 94.1, 91.0)) AS pp(period, val, base)
WHERE m.metric_code LIKE 'SEED_%';

INSERT INTO quota.t_quota_metric_tgt (metric_id, report_dept_id, target_year, target_value, passing_threshold, excellent_threshold, created_by, is_deleted)
SELECT m.id, d.id, 2026, m.target_value, m.warning_low, m.warning_high, (SELECT id FROM public.sys_user WHERE username='user_admin'), 0
FROM quota.t_quota_metric m
CROSS JOIN (SELECT id FROM public.department ORDER BY id LIMIT 1) d
WHERE m.metric_code LIKE 'SEED_%';

COMMIT;

-- 验证行数
SELECT 'committee' k, count(*) FROM admin.t_admin_committee WHERE committee_code LIKE 'SEED_%'
UNION ALL SELECT 'phys_assess', count(*) FROM admin.t_admin_phys_assess WHERE assessment_period LIKE 'SEED%'
UNION ALL SELECT 'mdt', count(*) FROM admin.t_admin_mdt WHERE mdt_no LIKE 'SEED_%'
UNION ALL SELECT 'new_tech', count(*) FROM admin.t_admin_new_tech WHERE apply_no LIKE 'SEED_%'
UNION ALL SELECT 'complaint', count(*) FROM admin.t_admin_complaint WHERE complaint_no LIKE 'SEED_%'
UNION ALL SELECT 'risk_rule', count(*) FROM admin.t_admin_risk_rule WHERE rule_code LIKE 'SEED_%'
UNION ALL SELECT 'risk_alert', count(*) FROM admin.t_admin_risk_alert WHERE rule_id IN (SELECT id FROM admin.t_admin_risk_rule WHERE rule_code LIKE 'SEED_%')
UNION ALL SELECT 'train_course', count(*) FROM admin.t_admin_train_course WHERE course_code LIKE 'SEED_%'
UNION ALL SELECT 'train_enroll', count(*) FROM admin.t_admin_train_enroll WHERE course_id IN (SELECT id FROM admin.t_admin_train_course WHERE course_code LIKE 'SEED_%')
UNION ALL SELECT 'train_exam', count(*) FROM admin.t_admin_train_exam WHERE enrollment_id IN (SELECT e.id FROM admin.t_admin_train_enroll e JOIN admin.t_admin_train_course c ON e.course_id=c.id WHERE c.course_code LIKE 'SEED_%')
UNION ALL SELECT 'quota_metric', count(*) FROM quota.t_quota_metric WHERE metric_code LIKE 'SEED_%'
UNION ALL SELECT 'quota_metric_data', count(*) FROM quota.t_quota_metric_data WHERE data_source='SEED'
UNION ALL SELECT 'quota_metric_tgt', count(*) FROM quota.t_quota_metric_tgt WHERE metric_id IN (SELECT id FROM quota.t_quota_metric WHERE metric_code LIKE 'SEED_%');
