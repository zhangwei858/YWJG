-- V5__single_disease_icd_catalog.sql
-- 新建两张单病种目录表（HQMS / 临床路径），并写入 seed 数据
-- 原 t_drg_single_disease 保留，不再使用 keywords 模糊匹配，由这两张表接管

-- ── 序列创建（须先于表创建，DEFAULT nextval 引用）───────────────────────────
CREATE SEQUENCE IF NOT EXISTS drg.hqms_single_disease_id_seq;
CREATE SEQUENCE IF NOT EXISTS drg.clinical_path_single_disease_id_seq;

-- ── 表1：HQMS 单病种目录 ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS drg.t_drg_hqms_single_disease (
  id            bigint NOT NULL DEFAULT nextval('drg.hqms_single_disease_id_seq'::regclass),
  disease_code  varchar(32)  NOT NULL,
  disease_name  varchar(128) NOT NULL,
  icd_dx        text         NULL,   -- 主要诊断 ICD-10 前缀（逗号分隔）
  icd_oper      text         NULL,   -- 主要手术 ICD-9-CM-3 前缀（逗号分隔）
  exclude_dx    text         NULL,   -- 排除诊断 ICD-10（逗号分隔）
  age_from      int          NULL,   -- 年龄下限（岁），NULL=无限制
  age_to        int          NULL,   -- 年龄上限（岁），NULL=无限制
  is_deleted    smallint     NULL DEFAULT 0,
  created_at    timestamptz  NULL DEFAULT now(),
  updated_at    timestamptz  NULL DEFAULT now(),
  PRIMARY KEY (id),
  CONSTRAINT hqms_single_disease_code_key UNIQUE (disease_code)
);

COMMENT ON TABLE drg.t_drg_hqms_single_disease IS 'HQMS 单病种目录表（10组，按 ICD 编码精确匹配）';
COMMENT ON COLUMN drg.t_drg_hqms_single_disease.icd_dx IS '主要诊断ICD-10前缀，匹配出院主要诊断编码 LIKE';
COMMENT ON COLUMN drg.t_drg_hqms_single_disease.icd_oper IS '主要手术ICD-9-CM-3前缀，匹配主要手术操作编码 LIKE';
COMMENT ON COLUMN drg.t_drg_hqms_single_disease.exclude_dx IS '排除诊断ICD-10前缀（逗号分隔）';
COMMENT ON COLUMN drg.t_drg_hqms_single_disease.age_from IS '年龄下限（岁）';
COMMENT ON COLUMN drg.t_drg_hqms_single_disease.age_to IS '年龄上限（岁）';

-- ── 表2：临床路径/术种公式单病种目录 ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS drg.t_drg_clinical_path_single_disease (
  id            bigint NOT NULL DEFAULT nextval('drg.clinical_path_single_disease_id_seq'::regclass),
  disease_code  varchar(32)  NOT NULL,
  disease_name  varchar(128) NOT NULL,
  icd_dx        text         NULL,   -- 主要诊断 ICD-10 前缀（逗号分隔）
  icd_oper      text         NULL,   -- 主要手术 ICD-9-CM-3 前缀（逗号分隔）
  exclude_dx    text         NULL,   -- 排除诊断 ICD-10（逗号分隔）
  age_from      int          NULL,   -- 年龄下限（岁），NULL=无限制
  age_to        int          NULL,   -- 年龄上限（岁），NULL=无限制
  is_deleted    smallint     NULL DEFAULT 0,
  created_at    timestamptz  NULL DEFAULT now(),
  updated_at    timestamptz  NULL DEFAULT now(),
  PRIMARY KEY (id),
  CONSTRAINT clinical_path_single_disease_code_key UNIQUE (disease_code)
);

COMMENT ON TABLE drg.t_drg_clinical_path_single_disease IS '临床路径/术种公式单病种目录表（55组，按 ICD 编码精确匹配）';
COMMENT ON COLUMN drg.t_drg_clinical_path_single_disease.icd_dx IS '主要诊断ICD-10前缀，匹配出院主要诊断编码 LIKE';
COMMENT ON COLUMN drg.t_drg_clinical_path_single_disease.icd_oper IS '主要手术ICD-9-CM-3前缀，匹配主要手术操作编码 LIKE';
COMMENT ON COLUMN drg.t_drg_clinical_path_single_disease.exclude_dx IS '排除诊断ICD-10前缀（逗号分隔）';
COMMENT ON COLUMN drg.t_drg_clinical_path_single_disease.age_from IS '年龄下限（岁）';
COMMENT ON COLUMN drg.t_drg_clinical_path_single_disease.age_to IS '年龄上限（岁）';

-- ── HQMS 单病种 10 组 seed ───────────────────────────────────────────────────
INSERT INTO drg.t_drg_hqms_single_disease (disease_code, disease_name, icd_dx, icd_oper, exclude_dx, age_from, age_to)
VALUES
    ('HQMS-01', '急性心肌梗死',       'I21',     NULL, NULL, NULL, NULL),
    ('HQMS-02', '心力衰竭',           'I11.0,I13.0,I13.2,I50', NULL, NULL, NULL, NULL),
    ('HQMS-03', '肺炎（住院、成人）', 'J13,J14,J15,J18', NULL, NULL, NULL, NULL),
    ('HQMS-04', '肺炎（住院、儿童）', 'J13,J14,J15,J18', NULL, NULL, NULL, NULL),
    ('HQMS-05', '脑梗死',             'I63',     NULL, 'I63.301,I63.302,I63.401,I63.801,I63.802', NULL, NULL),
    ('HQMS-06', '髋关节置换术',       NULL,      '81.5100,81.5200', NULL, NULL, NULL),
    ('HQMS-07', '膝关节置换术',       NULL,      '81.54',          NULL, NULL, NULL),
    ('HQMS-08', '冠状动脉旁路移植术', NULL,      '36.1',           NULL, NULL, NULL),
    ('HQMS-09', '剖宫产',             NULL,      '74.0,74.1,74.2', NULL, NULL, NULL),
    ('HQMS-10', '慢性阻塞性肺疾病',   'J44.0,J44.1,J44.9', NULL, NULL, NULL, NULL)
ON CONFLICT (disease_code) DO UPDATE SET
    disease_name = EXCLUDED.disease_name,
    icd_dx       = EXCLUDED.icd_dx,
    icd_oper     = EXCLUDED.icd_oper,
    exclude_dx   = EXCLUDED.exclude_dx,
    age_from     = EXCLUDED.age_from,
    age_to       = EXCLUDED.age_to,
    updated_at   = now();

-- ── 临床路径/术种公式 55 组 seed ──────────────────────────────────────────────
INSERT INTO drg.t_drg_clinical_path_single_disease (disease_code, disease_name, icd_dx, icd_oper, exclude_dx, age_from, age_to)
VALUES
    ('SD-01',  '慢性阻塞性肺疾病急性发作（住院）', 'J44.0,J44.1,J44.9', NULL, NULL, 18, NULL),
    ('SD-02',  '哮喘（成人，急性发作，住院）',     'J45,J46',           NULL, NULL, 18, NULL),
    ('SD-03',  '社区获得性肺炎（儿童，首次住院）', 'J13,J16,J18',       NULL, NULL, 2,  17),
    ('SD-04',  '社区获得性肺炎（成人，首次住院）', 'J13,J16,J18',       NULL, NULL, 18, NULL),
    ('SD-05',  '急性肺血栓栓塞症',                 'I26.9',             NULL, NULL, NULL, NULL),
    ('SD-06',  '哮喘（儿童，住院）',               'J45,J46',           NULL, NULL, 2,  17),
    ('SD-07',  '口腔种植术',                       NULL,                '23.5,23.6,76.09,76.91,76.92,22.79', NULL, NULL, NULL),
    ('SD-08',  '腮腺肿瘤（手术治疗）',             'D11.0,D33.2,D10.5,C07,C71.9,C10.2', '26.2,26.3,04.42,04.03,04.04,40.30', NULL, NULL, NULL),
    ('SD-09',  '舌鳞状细胞癌（手术治疗）',         'C01,C02',           '25.1,25.4,40.5', NULL, NULL, NULL),
    ('SD-10',  '终末期肾病血液透析',               'N18.0',             '38.95,39.27,39.42,39.95', NULL, NULL, NULL),
    ('SD-11',  '糖尿病肾病',                       'E10,E14',           '55.23', NULL, NULL, NULL),
    ('SD-12',  '终末期肾病腹膜透析',               'N18.0',             '54.99', NULL, NULL, NULL),
    ('SD-13',  '脑梗死（首次住院）',               'I63.0,I63.9',       NULL, NULL, NULL, NULL),
    ('SD-14',  '惊厥性癫痫持续状态',               'G41.0,G41.8,G41.9', NULL, NULL, NULL, NULL),
    ('SD-15',  '帕金森病',                         'G20.',              NULL, NULL, NULL, NULL),
    ('SD-16',  '脑出血',                           'I61.0,I61.9',       NULL, NULL, NULL, NULL),
    ('SD-17',  '短暂性脑缺血发作',                 'G45.0,G45.4,G45.8,G45.9', NULL, NULL, NULL, NULL),
    ('SD-18',  '急性动脉瘤性蛛网膜下腔出血（初发，手术治疗）', 'I60.0,I60.9', '01.3,02.2,02.3,38.3,38.4,38.6,39.5', NULL, NULL, NULL),
    ('SD-19',  '胶质瘤（初发，手术治疗）',         'C71',               '01.52,01.53,01.59', NULL, NULL, NULL),
    ('SD-20',  '脑膜瘤（初发手术治疗）',           'C70.0,C70.9,D32.0,D32.9,D42.9', '01.51,01.59', NULL, NULL, NULL),
    ('SD-21',  '垂体腺瘤（初发，手术治疗）',       'D35.2,C75.1,D44.3,E22.0,E23.6', '07.61,07.69,07.71,07.72,07.79,01.59', NULL, NULL, NULL),
    ('SD-22',  '剖宫产',                           NULL,                '74.0,74.1,74.2,74.4,74.99', NULL, NULL, NULL),
    ('SD-23',  '异位妊娠（手术治疗）',             'O00',               '65.01,66.01,66.02,66.62,66.95,74.3', NULL, NULL, NULL),
    ('SD-24',  '子宫肌瘤（手术治疗）',             'D25',               '68.3,68.5,68.29,68.9', NULL, NULL, NULL),
    ('SD-25',  '房颤',                             'I48',               NULL, NULL, NULL, NULL),
    ('SD-26',  '急性心肌梗死（ST段抬高型，首次住院）', 'I21.0,I21.3',    NULL, NULL, NULL, NULL),
    ('SD-27',  '心力衰竭',                         'I05,I09,I11,I13,I20,I21,I40,I41,I42,I43,I50', NULL, NULL, NULL, NULL),
    ('SD-28',  '房间隔缺损手术',                   NULL,                '35.51,35.52,35.61,35.71', NULL, NULL, NULL),
    ('SD-29',  '主动脉瓣置换术',                   NULL,                '35.0,35.2', NULL, NULL, NULL),
    ('SD-30',  '冠状动脉旁路移植术',               NULL,                '36.1', NULL, NULL, NULL),
    ('SD-31',  '二尖瓣置换术',                     NULL,                '35.02,35.12,35.23,35.24', NULL, NULL, NULL),
    ('SD-32',  '室间隔缺损手术',                   NULL,                '35.53,35.55,35.62,35.72', NULL, NULL, NULL),
    ('SD-33',  '主动脉腔内修复术',                 NULL,                '39.73,39.78,39.71', NULL, NULL, NULL),
    ('SD-34',  '原发性急性闭角型青光眼（手术治疗）', 'H26.2,H40.0,H40.2,H40.9', '12.71,12.73,10.1,10.49,10.6,10.91,10.99,12.11,12.12,12.64,12.66,12.67,12.79,12.83,12.85,12.87,12.91,12.92,12.99,13.19,13.3,13.41,13.59,13.70,13.71,13.90,14.73,14.74,14.79', NULL, NULL, NULL),
    ('SD-35',  '复杂性视网膜脱离（手术治疗）',     'H33.0,H33.5,E10.3,E11.3,E14.3,H59.8', '13.19,13.3,13.41,13.42,13.43,13.59,13.64,13.65,13.69,13.70,13.71,13.72,13.8,13.90,14.29,14.31,14.49,14.51,14.52,14.53,14.54,14.59,14.71,14.72,14.73,14.74,14.75,14.9', NULL, NULL, NULL),
    ('SD-36',  '髋关节置换术',                     NULL,                '81.51,81.53,00.7', NULL, NULL, NULL),
    ('SD-37',  '膝关节置换术',                     NULL,                '00.80,00.84,81.54,81.55', NULL, NULL, NULL),
    ('SD-38',  '发育性髋关节发育不良',             'Q65.0,Q65.6,Q65.8,Q65.9', '79.85,77.25,77.29', NULL, NULL, NULL),
    ('SD-39',  '乳腺癌（手术治疗）',               'C50',               '85.2,85.4', NULL, NULL, NULL),
    ('SD-40',  '甲状腺癌（手术治疗）',             'C73',               '06.2,06.5', NULL, NULL, NULL),
    ('SD-41',  '结肠癌（手术治疗）',               'C18',               '17.31,17.36,45.73,45.79,17.39,45.4,45.8', NULL, NULL, NULL),
    ('SD-42',  '胃癌（手术治疗）',                 'C16',               '43.4,43.9', NULL, NULL, NULL),
    ('SD-43',  '肺癌（手术治疗）',                 'C34',               '32.2,32.6,32.9', NULL, NULL, NULL),
    ('SD-44',  '宫颈癌（手术治疗）',               'C53',               '67.2,67.4,68.4,68.5,68.6,68.7', NULL, NULL, NULL),
    ('SD-45',  '甲状腺结节（手术治疗）',           'D34,E04.0,E04.1,E04.2,E04.9', '06.2,06.5', NULL, NULL, NULL),
    ('SD-46',  'HBV感染分娩母婴阻断',              'O98.4,Z22.5,Z37',   NULL, NULL, NULL, NULL),
    ('SD-47',  '住院精神疾病',                     'F00,F99',           NULL, NULL, NULL, NULL),
    ('SD-48',  '严重脓毒症和脓毒症休克早期治疗',   'A40.0,A40.9,A41.0,A41.9,A02.1,A22.7,A32.7,A42.70,A54.8,B00.701,B37.700,B49,R57.2,R57.8,T80.2,T81.40,T81.41,T88.0', NULL, NULL, NULL, NULL),
    ('SD-49',  '急性呼吸窘迫综合征',               'J80.,J81.,O99.5,J95.8', NULL, NULL, NULL, NULL),
    ('SD-50',  '急性重症胰腺炎（初始治疗）',       'K85.0,K85.9',       NULL, NULL, NULL, NULL),
    ('SD-51',  '儿童急性淋巴细胞白血病（初始诱导化疗）', 'C91.0', '99.25', NULL, NULL, 17),
    ('SD-52',  '儿童急性早幼粒细胞白血病（初始化疗）', 'C92.4,Z51.2', '99.25,03.92', NULL, NULL, 17),
    ('SD-53',  '围手术期预防深静脉血栓栓塞',       NULL,                '35.00,35.04,35.21,35.28,81.01,81.08,81.31,81.38,81.51,81.53,00.80,00.83,43.6,43.7,43.8,43.9,45.7,48.5,48.6,50.3,55.4,55.5,57.6,57.7,65.2,65.3,65.4,65.5,65.6,68.2,68.3,68.4,68.5,68.6,68.7,68.8,00.7,81.54,81.55,36.1', NULL, NULL, NULL),
    ('SD-54',  '围手术期预防感染',                 NULL,                '06.2,06.5,13.0,13.9,17.11,17.13,17.21,17.24,53.00,53.17,85.2,85.4,80.50,80.59,76.72,76.79,79.30,79.39,78.5,78.6,65.2,65.6,83.11,83.14,62.0,62.9,64.0,64.4,81.51,81.53,00.80,00.83,80.6,38.1,81.1,01.24,03.53,21.72,76.94,79.8,64.9,35.62,35.61,00.7,81.54,81.55,36.1,74.0,74.1,74.2,74.4,74.99', NULL, NULL, NULL),
    ('SD-55',  '中高危风险患者预防静脉血栓栓塞症', 'C00,C97',           NULL, NULL, NULL, NULL)
ON CONFLICT (disease_code) DO UPDATE SET
    disease_name = EXCLUDED.disease_name,
    icd_dx       = EXCLUDED.icd_dx,
    icd_oper     = EXCLUDED.icd_oper,
    exclude_dx   = EXCLUDED.exclude_dx,
    age_from     = EXCLUDED.age_from,
    age_to       = EXCLUDED.age_to,
    updated_at   = now();
