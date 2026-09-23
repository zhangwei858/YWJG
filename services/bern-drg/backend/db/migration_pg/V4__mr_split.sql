-- V4__mr_split.sql —— t_drg_mr 宽表拆分（自动生成，生成器：qa-tests/gen_mr_split_tmp.py）
-- 决策出处：docs/dataResult数据对接设计方案.md §8.1（2026-08-18 评审）
-- 结构：t_drg_mr 主表(患者/住院/结算) + t_drg_diag/t_drg_oper/t_drg_fee 子表 + v_drg_mr_wide 兼容视图
-- 幂等性：仅首次执行（Flyway 版本控制）；脚本不带 BEGIN/COMMIT，Runner 自带事务包裹

CREATE TABLE IF NOT EXISTS drg.t_drg_diag (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mr_id bigint NOT NULL REFERENCES drg.t_drg_mr(id) ON DELETE CASCADE,
    diag_type smallint NOT NULL DEFAULT 2,  -- 1=主诊断(预留) 2=其他诊断
    seq int NOT NULL,                       -- 原宽表顺位 1..40
    dx_code text,
    dx_name text,
    admission_condition text,
    discharge_condition text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    is_deleted  smallint NOT NULL DEFAULT 0,
    org_id      bigint NOT NULL DEFAULT 1,
    UNIQUE (mr_id, diag_type, seq)
);
CREATE INDEX IF NOT EXISTS idx_t_drg_diag_code ON drg.t_drg_diag (dx_code);

CREATE TABLE IF NOT EXISTS drg.t_drg_oper (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mr_id bigint NOT NULL REFERENCES drg.t_drg_mr(id) ON DELETE CASCADE,
    oper_type smallint NOT NULL,            -- 1=主要手术 2=其他手术
    seq int NOT NULL,                       -- 同类型内顺位（主要=1，其他=1..40）
    oper_code text, oper_name text, oper_date text, oper_level text,
    duration_min text, surgeon text, assistant1 text, assistant2 text,
    incision_healing text, anesthesia text, anesthesia_grade text, anesthetist text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    is_deleted  smallint NOT NULL DEFAULT 0,
    org_id      bigint NOT NULL DEFAULT 1,
    UNIQUE (mr_id, oper_type, seq)
);
CREATE INDEX IF NOT EXISTS idx_t_drg_oper_code ON drg.t_drg_oper (oper_code);
CREATE INDEX IF NOT EXISTS idx_t_drg_oper_level ON drg.t_drg_oper (oper_level);

CREATE TABLE IF NOT EXISTS drg.t_drg_fee (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mr_id bigint NOT NULL REFERENCES drg.t_drg_mr(id) ON DELETE CASCADE,
    fee_code text NOT NULL,                 -- 01..24 + 09a/10a/10b/13a（其中项）
    fee_name text,                          -- 原中文列名（对账/透视锚点）
    amount text,                            -- 原值原样（text，脏数据由查询侧正则守卫）
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    is_deleted  smallint NOT NULL DEFAULT 0,
    org_id      bigint NOT NULL DEFAULT 1,
    UNIQUE (mr_id, fee_code)
);

-- 回填其他诊断（编码/名称/入院病情/出院情况 四数组并行 unnest，全空槽跳过）
INSERT INTO drg.t_drg_diag (mr_id, diag_type, seq, dx_code, dx_name, admission_condition, discharge_condition)
SELECT mr.id, 2, s.seq, NULLIF(s.c, ''), NULLIF(s.n, ''), NULLIF(s.a, ''), NULLIF(s.d, '')
FROM drg.t_drg_mr mr,
     unnest(ARRAY["出院其他诊断编码1", "出院其他诊断编码2", "出院其他诊断编码3", "出院其他诊断编码4", "出院其他诊断编码5", "出院其他诊断编码6", "出院其他诊断编码7", "出院其他诊断编码8", "出院其他诊断编码9", "出院其他诊断编码10", "出院其他诊断编码11", "出院其他诊断编码12", "出院其他诊断编码13", "出院其他诊断编码14", "出院其他诊断编码15", "出院其他诊断编码16", "出院其他诊断编码17", "出院其他诊断编码18", "出院其他诊断编码19", "出院其他诊断编码20", "出院其他诊断编码21", "出院其他诊断编码22", "出院其他诊断编码23", "出院其他诊断编码24", "出院其他诊断编码25", "出院其他诊断编码26", "出院其他诊断编码27", "出院其他诊断编码28", "出院其他诊断编码29", "出院其他诊断编码30", "出院其他诊断编码31", "出院其他诊断编码32", "出院其他诊断编码33", "出院其他诊断编码34", "出院其他诊断编码35", "出院其他诊断编码36", "出院其他诊断编码37", "出院其他诊断编码38", "出院其他诊断编码39", "出院其他诊断编码40"],
       ARRAY["出院其他诊断名称1", "出院其他诊断名称2", "出院其他诊断名称3", "出院其他诊断名称4", "出院其他诊断名称5", "出院其他诊断名称6", "出院其他诊断名称7", "出院其他诊断名称8", "出院其他诊断名称9", "出院其他诊断名称10", "出院其他诊断名称11", "出院其他诊断名称12", "出院其他诊断名称13", "出院其他诊断名称14", "出院其他诊断名称15", "出院其他诊断名称16", "出院其他诊断名称17", "出院其他诊断名称18", "出院其他诊断名称19", "出院其他诊断名称20", "出院其他诊断名称21", "出院其他诊断名称22", "出院其他诊断名称23", "出院其他诊断名称24", "出院其他诊断名称25", "出院其他诊断名称26", "出院其他诊断名称27", "出院其他诊断名称28", "出院其他诊断名称29", "出院其他诊断名称30", "出院其他诊断名称31", "出院其他诊断名称32", "出院其他诊断名称33", "出院其他诊断名称34", "出院其他诊断名称35", "出院其他诊断名称36", "出院其他诊断名称37", "出院其他诊断名称38", "出院其他诊断名称39", "出院其他诊断名称40"],
       ARRAY["出院其他诊断入院病情1", "出院其他诊断入院病情2", "出院其他诊断入院病情3", "出院其他诊断入院病情4", "出院其他诊断入院病情5", "出院其他诊断入院病情6", "出院其他诊断入院病情7", "出院其他诊断入院病情8", "出院其他诊断入院病情9", "出院其他诊断入院病情10", "出院其他诊断入院病情11", "出院其他诊断入院病情12", "出院其他诊断入院病情13", "出院其他诊断入院病情14", "出院其他诊断入院病情15", "出院其他诊断入院病情16", "出院其他诊断入院病情17", "出院其他诊断入院病情18", "出院其他诊断入院病情19", "出院其他诊断入院病情20", "出院其他诊断入院病情21", "出院其他诊断入院病情22", "出院其他诊断入院病情23", "出院其他诊断入院病情24", "出院其他诊断入院病情25", "出院其他诊断入院病情26", "出院其他诊断入院病情27", "出院其他诊断入院病情28", "出院其他诊断入院病情29", "出院其他诊断入院病情30", "出院其他诊断入院病情31", "出院其他诊断入院病情32", "出院其他诊断入院病情33", "出院其他诊断入院病情34", "出院其他诊断入院病情35", "出院其他诊断入院病情36", "出院其他诊断入院病情37", "出院其他诊断入院病情38", "出院其他诊断入院病情39", "出院其他诊断入院病情40"],
       ARRAY["其他诊断出院情况1", "其他诊断出院情况2", "其他诊断出院情况3", "其他诊断出院情况4", "其他诊断出院情况5", "其他诊断出院情况6", "其他诊断出院情况7", "其他诊断出院情况8", "其他诊断出院情况9", "其他诊断出院情况10", "其他诊断出院情况11", "其他诊断出院情况12", "其他诊断出院情况13", "其他诊断出院情况14", "其他诊断出院情况15", "其他诊断出院情况16", "其他诊断出院情况17", "其他诊断出院情况18", "其他诊断出院情况19", "其他诊断出院情况20", "其他诊断出院情况21", "其他诊断出院情况22", "其他诊断出院情况23", "其他诊断出院情况24", "其他诊断出院情况25", "其他诊断出院情况26", "其他诊断出院情况27", "其他诊断出院情况28", "其他诊断出院情况29", "其他诊断出院情况30", "其他诊断出院情况31", "其他诊断出院情况32", "其他诊断出院情况33", "其他诊断出院情况34", "其他诊断出院情况35", "其他诊断出院情况36", "其他诊断出院情况37", "其他诊断出院情况38", "其他诊断出院情况39", "其他诊断出院情况40"],
             ARRAY[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40]) AS s(c, n, a, d, seq)
WHERE COALESCE(s.c, '') <> '' OR COALESCE(s.n, '') <> ''
  OR COALESCE(s.a, '') <> '' OR COALESCE(s.d, '') <> '';

-- 回填主要手术（type=1, seq=1；12 属性任一非空即落行，保持 has_surgery 语义）
INSERT INTO drg.t_drg_oper (mr_id, oper_type, seq, oper_code, oper_name, oper_date, oper_level,
                            duration_min, surgeon, assistant1, assistant2,
                            incision_healing, anesthesia, anesthesia_grade, anesthetist)
SELECT mr.id, 1, 1,
       NULLIF(mr."主要手术操作编码", '') AS oper_code,
       NULLIF(mr."主要手术操作名称", '') AS oper_name,
       NULLIF(mr."主要手术操作日期", '') AS oper_date,
       NULLIF(mr."主要手术操作级别", '') AS oper_level,
       NULLIF(mr."主要手术持续时间", '') AS duration_min,
       NULLIF(mr."主要手术操作术者", '') AS surgeon,
       NULLIF(mr."主要手术操作Ⅰ助", '') AS assistant1,
       NULLIF(mr."主要手术操作Ⅱ助", '') AS assistant2,
       NULLIF(mr."主要手术操作切口愈合等级", '') AS incision_healing,
       NULLIF(mr."主要手术操作麻醉方式", '') AS anesthesia,
       NULLIF(mr."主要手术麻醉分级", '') AS anesthesia_grade,
       NULLIF(mr."主要手术操作麻醉医师", '') AS anesthetist
FROM drg.t_drg_mr mr
WHERE COALESCE(mr."主要手术操作编码", '') <> ''
       OR COALESCE(mr."主要手术操作名称", '') <> ''
       OR COALESCE(mr."主要手术操作日期", '') <> ''
       OR COALESCE(mr."主要手术操作级别", '') <> ''
       OR COALESCE(mr."主要手术持续时间", '') <> ''
       OR COALESCE(mr."主要手术操作术者", '') <> ''
       OR COALESCE(mr."主要手术操作Ⅰ助", '') <> ''
       OR COALESCE(mr."主要手术操作Ⅱ助", '') <> ''
       OR COALESCE(mr."主要手术操作切口愈合等级", '') <> ''
       OR COALESCE(mr."主要手术操作麻醉方式", '') <> ''
       OR COALESCE(mr."主要手术麻醉分级", '') <> ''
       OR COALESCE(mr."主要手术操作麻醉医师", '') <> '';

-- 回填其他手术 1-40（type=2，12 数组并行 unnest，12 属性任一非空即落行）
INSERT INTO drg.t_drg_oper (mr_id, oper_type, seq, oper_code, oper_name, oper_date, oper_level,
                            duration_min, surgeon, assistant1, assistant2,
                            incision_healing, anesthesia, anesthesia_grade, anesthetist)
SELECT mr.id, 2, s.seq, s.c, s.n, s.dt, s.lv, s.du, s.sg, s.a1, s.a2, s.ih, s.an, s.ag, s.ae
FROM drg.t_drg_mr mr,
     unnest(ARRAY["其他手术操作编码1", "其他手术操作编码2", "其他手术操作编码3", "其他手术操作编码4", "其他手术操作编码5", "其他手术操作编码6", "其他手术操作编码7", "其他手术操作编码8", "其他手术操作编码9", "其他手术操作编码10", "其他手术操作编码11", "其他手术操作编码12", "其他手术操作编码13", "其他手术操作编码14", "其他手术操作编码15", "其他手术操作编码16", "其他手术操作编码17", "其他手术操作编码18", "其他手术操作编码19", "其他手术操作编码20", "其他手术操作编码21", "其他手术操作编码22", "其他手术操作编码23", "其他手术操作编码24", "其他手术操作编码25", "其他手术操作编码26", "其他手术操作编码27", "其他手术操作编码28", "其他手术操作编码29", "其他手术操作编码30", "其他手术操作编码31", "其他手术操作编码32", "其他手术操作编码33", "其他手术操作编码34", "其他手术操作编码35", "其他手术操作编码36", "其他手术操作编码37", "其他手术操作编码38", "其他手术操作编码39", "其他手术操作编码40"],
       ARRAY["其他手术操作名称1", "其他手术操作名称2", "其他手术操作名称3", "其他手术操作名称4", "其他手术操作名称5", "其他手术操作名称6", "其他手术操作名称7", "其他手术操作名称8", "其他手术操作名称9", "其他手术操作名称10", "其他手术操作名称11", "其他手术操作名称12", "其他手术操作名称13", "其他手术操作名称14", "其他手术操作名称15", "其他手术操作名称16", "其他手术操作名称17", "其他手术操作名称18", "其他手术操作名称19", "其他手术操作名称20", "其他手术操作名称21", "其他手术操作名称22", "其他手术操作名称23", "其他手术操作名称24", "其他手术操作名称25", "其他手术操作名称26", "其他手术操作名称27", "其他手术操作名称28", "其他手术操作名称29", "其他手术操作名称30", "其他手术操作名称31", "其他手术操作名称32", "其他手术操作名称33", "其他手术操作名称34", "其他手术操作名称35", "其他手术操作名称36", "其他手术操作名称37", "其他手术操作名称38", "其他手术操作名称39", "其他手术操作名称40"],
       ARRAY["其他手术操作日期1", "其他手术操作日期2", "其他手术操作日期3", "其他手术操作日期4", "其他手术操作日期5", "其他手术操作日期6", "其他手术操作日期7", "其他手术操作日期8", "其他手术操作日期9", "其他手术操作日期10", "其他手术操作日期11", "其他手术操作日期12", "其他手术操作日期13", "其他手术操作日期14", "其他手术操作日期15", "其他手术操作日期16", "其他手术操作日期17", "其他手术操作日期18", "其他手术操作日期19", "其他手术操作日期20", "其他手术操作日期21", "其他手术操作日期22", "其他手术操作日期23", "其他手术操作日期24", "其他手术操作日期25", "其他手术操作日期26", "其他手术操作日期27", "其他手术操作日期28", "其他手术操作日期29", "其他手术操作日期30", "其他手术操作日期31", "其他手术操作日期32", "其他手术操作日期33", "其他手术操作日期34", "其他手术操作日期35", "其他手术操作日期36", "其他手术操作日期37", "其他手术操作日期38", "其他手术操作日期39", "其他手术操作日期40"],
       ARRAY["其他手术操作级别1", "其他手术操作级别2", "其他手术操作级别3", "其他手术操作级别4", "其他手术操作级别5", "其他手术操作级别6", "其他手术操作级别7", "其他手术操作级别8", "其他手术操作级别9", "其他手术操作级别10", "其他手术操作级别11", "其他手术操作级别12", "其他手术操作级别13", "其他手术操作级别14", "其他手术操作级别15", "其他手术操作级别16", "其他手术操作级别17", "其他手术操作级别18", "其他手术操作级别19", "其他手术操作级别20", "其他手术操作级别21", "其他手术操作级别22", "其他手术操作级别23", "其他手术操作级别24", "其他手术操作级别25", "其他手术操作级别26", "其他手术操作级别27", "其他手术操作级别28", "其他手术操作级别29", "其他手术操作级别30", "其他手术操作级别31", "其他手术操作级别32", "其他手术操作级别33", "其他手术操作级别34", "其他手术操作级别35", "其他手术操作级别36", "其他手术操作级别37", "其他手术操作级别38", "其他手术操作级别39", "其他手术操作级别40"],
       ARRAY["其他手术持续时间1", "其他手术持续时间2", "其他手术持续时间3", "其他手术持续时间4", "其他手术持续时间5", "其他手术持续时间6", "其他手术持续时间7", "其他手术持续时间8", "其他手术持续时间9", "其他手术持续时间10", "其他手术持续时间11", "其他手术持续时间12", "其他手术持续时间13", "其他手术持续时间14", "其他手术持续时间15", "其他手术持续时间16", "其他手术持续时间17", "其他手术持续时间18", "其他手术持续时间19", "其他手术持续时间20", "其他手术持续时间21", "其他手术持续时间22", "其他手术持续时间23", "其他手术持续时间24", "其他手术持续时间25", "其他手术持续时间26", "其他手术持续时间27", "其他手术持续时间28", "其他手术持续时间29", "其他手术持续时间30", "其他手术持续时间31", "其他手术持续时间32", "其他手术持续时间33", "其他手术持续时间34", "其他手术持续时间35", "其他手术持续时间36", "其他手术持续时间37", "其他手术持续时间38", "其他手术持续时间39", "其他手术持续时间40"],
       ARRAY["其他手术操作术者1", "其他手术操作术者2", "其他手术操作术者3", "其他手术操作术者4", "其他手术操作术者5", "其他手术操作术者6", "其他手术操作术者7", "其他手术操作术者8", "其他手术操作术者9", "其他手术操作术者10", "其他手术操作术者11", "其他手术操作术者12", "其他手术操作术者13", "其他手术操作术者14", "其他手术操作术者15", "其他手术操作术者16", "其他手术操作术者17", "其他手术操作术者18", "其他手术操作术者19", "其他手术操作术者20", "其他手术操作术者21", "其他手术操作术者22", "其他手术操作术者23", "其他手术操作术者24", "其他手术操作术者25", "其他手术操作术者26", "其他手术操作术者27", "其他手术操作术者28", "其他手术操作术者29", "其他手术操作术者30", "其他手术操作术者31", "其他手术操作术者32", "其他手术操作术者33", "其他手术操作术者34", "其他手术操作术者35", "其他手术操作术者36", "其他手术操作术者37", "其他手术操作术者38", "其他手术操作术者39", "其他手术操作术者40"],
       ARRAY["其他手术操作Ⅰ助1", "其他手术操作Ⅰ助2", "其他手术操作Ⅰ助3", "其他手术操作Ⅰ助4", "其他手术操作Ⅰ助5", "其他手术操作Ⅰ助6", "其他手术操作Ⅰ助7", "其他手术操作Ⅰ助8", "其他手术操作Ⅰ助9", "其他手术操作Ⅰ助10", "其他手术操作Ⅰ助11", "其他手术操作Ⅰ助12", "其他手术操作Ⅰ助13", "其他手术操作Ⅰ助14", "其他手术操作Ⅰ助15", "其他手术操作Ⅰ助16", "其他手术操作Ⅰ助17", "其他手术操作Ⅰ助18", "其他手术操作Ⅰ助19", "其他手术操作Ⅰ助20", "其他手术操作Ⅰ助21", "其他手术操作Ⅰ助22", "其他手术操作Ⅰ助23", "其他手术操作Ⅰ助24", "其他手术操作Ⅰ助25", "其他手术操作Ⅰ助26", "其他手术操作Ⅰ助27", "其他手术操作Ⅰ助28", "其他手术操作Ⅰ助29", "其他手术操作Ⅰ助30", "其他手术操作Ⅰ助31", "其他手术操作Ⅰ助32", "其他手术操作Ⅰ助33", "其他手术操作Ⅰ助34", "其他手术操作Ⅰ助35", "其他手术操作Ⅰ助36", "其他手术操作Ⅰ助37", "其他手术操作Ⅰ助38", "其他手术操作Ⅰ助39", "其他手术操作Ⅰ助40"],
       ARRAY["其他手术操作Ⅱ助1", "其他手术操作Ⅱ助2", "其他手术操作Ⅱ助3", "其他手术操作Ⅱ助4", "其他手术操作Ⅱ助5", "其他手术操作Ⅱ助6", "其他手术操作Ⅱ助7", "其他手术操作Ⅱ助8", "其他手术操作Ⅱ助9", "其他手术操作Ⅱ助10", "其他手术操作Ⅱ助11", "其他手术操作Ⅱ助12", "其他手术操作Ⅱ助13", "其他手术操作Ⅱ助14", "其他手术操作Ⅱ助15", "其他手术操作Ⅱ助16", "其他手术操作Ⅱ助17", "其他手术操作Ⅱ助18", "其他手术操作Ⅱ助19", "其他手术操作Ⅱ助20", "其他手术操作Ⅱ助21", "其他手术操作Ⅱ助22", "其他手术操作Ⅱ助23", "其他手术操作Ⅱ助24", "其他手术操作Ⅱ助25", "其他手术操作Ⅱ助26", "其他手术操作Ⅱ助27", "其他手术操作Ⅱ助28", "其他手术操作Ⅱ助29", "其他手术操作Ⅱ助30", "其他手术操作Ⅱ助31", "其他手术操作Ⅱ助32", "其他手术操作Ⅱ助33", "其他手术操作Ⅱ助34", "其他手术操作Ⅱ助35", "其他手术操作Ⅱ助36", "其他手术操作Ⅱ助37", "其他手术操作Ⅱ助38", "其他手术操作Ⅱ助39", "其他手术操作Ⅱ助40"],
       ARRAY["其他手术操作切口愈合等级1", "其他手术操作切口愈合等级2", "其他手术操作切口愈合等级3", "其他手术操作切口愈合等级4", "其他手术操作切口愈合等级5", "其他手术操作切口愈合等级6", "其他手术操作切口愈合等级7", "其他手术操作切口愈合等级8", "其他手术操作切口愈合等级9", "其他手术操作切口愈合等级10", "其他手术操作切口愈合等级11", "其他手术操作切口愈合等级12", "其他手术操作切口愈合等级13", "其他手术操作切口愈合等级14", "其他手术操作切口愈合等级15", "其他手术操作切口愈合等级16", "其他手术操作切口愈合等级17", "其他手术操作切口愈合等级18", "其他手术操作切口愈合等级19", "其他手术操作切口愈合等级20", "其他手术操作切口愈合等级21", "其他手术操作切口愈合等级22", "其他手术操作切口愈合等级23", "其他手术操作切口愈合等级24", "其他手术操作切口愈合等级25", "其他手术操作切口愈合等级26", "其他手术操作切口愈合等级27", "其他手术操作切口愈合等级28", "其他手术操作切口愈合等级29", "其他手术操作切口愈合等级30", "其他手术操作切口愈合等级31", "其他手术操作切口愈合等级32", "其他手术操作切口愈合等级33", "其他手术操作切口愈合等级34", "其他手术操作切口愈合等级35", "其他手术操作切口愈合等级36", "其他手术操作切口愈合等级37", "其他手术操作切口愈合等级38", "其他手术操作切口愈合等级39", "其他手术操作切口愈合等级40"],
       ARRAY["其他手术操作麻醉方式1", "其他手术操作麻醉方式2", "其他手术操作麻醉方式3", "其他手术操作麻醉方式4", "其他手术操作麻醉方式5", "其他手术操作麻醉方式6", "其他手术操作麻醉方式7", "其他手术操作麻醉方式8", "其他手术操作麻醉方式9", "其他手术操作麻醉方式10", "其他手术操作麻醉方式11", "其他手术操作麻醉方式12", "其他手术操作麻醉方式13", "其他手术操作麻醉方式14", "其他手术操作麻醉方式15", "其他手术操作麻醉方式16", "其他手术操作麻醉方式17", "其他手术操作麻醉方式18", "其他手术操作麻醉方式19", "其他手术操作麻醉方式20", "其他手术操作麻醉方式21", "其他手术操作麻醉方式22", "其他手术操作麻醉方式23", "其他手术操作麻醉方式24", "其他手术操作麻醉方式25", "其他手术操作麻醉方式26", "其他手术操作麻醉方式27", "其他手术操作麻醉方式28", "其他手术操作麻醉方式29", "其他手术操作麻醉方式30", "其他手术操作麻醉方式31", "其他手术操作麻醉方式32", "其他手术操作麻醉方式33", "其他手术操作麻醉方式34", "其他手术操作麻醉方式35", "其他手术操作麻醉方式36", "其他手术操作麻醉方式37", "其他手术操作麻醉方式38", "其他手术操作麻醉方式39", "其他手术操作麻醉方式40"],
       ARRAY["其他手术麻醉分级1", "其他手术麻醉分级2", "其他手术麻醉分级3", "其他手术麻醉分级4", "其他手术麻醉分级5", "其他手术麻醉分级6", "其他手术麻醉分级7", "其他手术麻醉分级8", "其他手术麻醉分级9", "其他手术麻醉分级10", "其他手术麻醉分级11", "其他手术麻醉分级12", "其他手术麻醉分级13", "其他手术麻醉分级14", "其他手术麻醉分级15", "其他手术麻醉分级16", "其他手术麻醉分级17", "其他手术麻醉分级18", "其他手术麻醉分级19", "其他手术麻醉分级20", "其他手术麻醉分级21", "其他手术麻醉分级22", "其他手术麻醉分级23", "其他手术麻醉分级24", "其他手术麻醉分级25", "其他手术麻醉分级26", "其他手术麻醉分级27", "其他手术麻醉分级28", "其他手术麻醉分级29", "其他手术麻醉分级30", "其他手术麻醉分级31", "其他手术麻醉分级32", "其他手术麻醉分级33", "其他手术麻醉分级34", "其他手术麻醉分级35", "其他手术麻醉分级36", "其他手术麻醉分级37", "其他手术麻醉分级38", "其他手术麻醉分级39", "其他手术麻醉分级40"],
       ARRAY["其他手术操作麻醉医师1", "其他手术操作麻醉医师2", "其他手术操作麻醉医师3", "其他手术操作麻醉医师4", "其他手术操作麻醉医师5", "其他手术操作麻醉医师6", "其他手术操作麻醉医师7", "其他手术操作麻醉医师8", "其他手术操作麻醉医师9", "其他手术操作麻醉医师10", "其他手术操作麻醉医师11", "其他手术操作麻醉医师12", "其他手术操作麻醉医师13", "其他手术操作麻醉医师14", "其他手术操作麻醉医师15", "其他手术操作麻醉医师16", "其他手术操作麻醉医师17", "其他手术操作麻醉医师18", "其他手术操作麻醉医师19", "其他手术操作麻醉医师20", "其他手术操作麻醉医师21", "其他手术操作麻醉医师22", "其他手术操作麻醉医师23", "其他手术操作麻醉医师24", "其他手术操作麻醉医师25", "其他手术操作麻醉医师26", "其他手术操作麻醉医师27", "其他手术操作麻醉医师28", "其他手术操作麻醉医师29", "其他手术操作麻醉医师30", "其他手术操作麻醉医师31", "其他手术操作麻醉医师32", "其他手术操作麻醉医师33", "其他手术操作麻醉医师34", "其他手术操作麻醉医师35", "其他手术操作麻醉医师36", "其他手术操作麻醉医师37", "其他手术作麻醉医师38", "其他手术操作麻醉医师39", "其他手术操作麻醉医师40"],
             ARRAY[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40])
         AS s(c, n, dt, lv, du, sg, a1, a2, ih, an, ag, ae, seq)
WHERE COALESCE(s.c, '') <> ''
       OR COALESCE(s.n, '') <> ''
       OR COALESCE(s.dt, '') <> ''
       OR COALESCE(s.lv, '') <> ''
       OR COALESCE(s.du, '') <> ''
       OR COALESCE(s.sg, '') <> ''
       OR COALESCE(s.a1, '') <> ''
       OR COALESCE(s.a2, '') <> ''
       OR COALESCE(s.ih, '') <> ''
       OR COALESCE(s.an, '') <> ''
       OR COALESCE(s.ag, '') <> ''
       OR COALESCE(s.ae, '') <> '';

-- 回填费用（28 项分类 → 一行一项，金额非空落行）
INSERT INTO drg.t_drg_fee (mr_id, fee_code, fee_name, amount)
SELECT mr.id, v.fee_code, v.fee_name, v.amount
FROM drg.t_drg_mr mr,
     LATERAL (VALUES
('01', '1.一般医疗服务费', mr."1.一般医疗服务费"),
              ('02', '2.一般治疗操作费', mr."2.一般治疗操作费"),
              ('03', '3.护理费', mr."3.护理费"),
              ('04', '4.综合医疗服务类其他费用', mr."4.综合医疗服务类其他费用"),
              ('05', '5.病理诊断费', mr."5.病理诊断费"),
              ('06', '6.实验室诊断费', mr."6.实验室诊断费"),
              ('07', '7.影像学诊断费', mr."7.影像学诊断费"),
              ('08', '8.临床诊断项目费', mr."8.临床诊断项目费"),
              ('09', '9.非手术治疗项目费', mr."9.非手术治疗项目费"),
              ('09a', '其中：临床物理治疗费', mr."其中：临床物理治疗费"),
              ('10', '10.手术治疗费', mr."10.手术治疗费"),
              ('10a', '其中：麻醉费', mr."其中：麻醉费"),
              ('10b', '其中：手术费', mr."其中：手术费"),
              ('11', '11.康复费', mr."11.康复费"),
              ('12', '12.中医治疗费', mr."12.中医治疗费"),
              ('13', '13.西药费', mr."13.西药费"),
              ('13a', '其中：抗菌药物费', mr."其中：抗菌药物费"),
              ('14', '14.中成药费', mr."14.中成药费"),
              ('15', '15.中草药费', mr."15.中草药费"),
              ('16', '16.血费', mr."16.血费"),
              ('17', '17.白蛋白类制品费', mr."17.白蛋白类制品费"),
              ('18', '18.球蛋白类制品费', mr."18.球蛋白类制品费"),
              ('19', '19.凝血因子类制品费', mr."19.凝血因子类制品费"),
              ('20', '20.细胞因子类制品费', mr."20.细胞因子类制品费"),
              ('21', '21.检查用一次性医用材料费', mr."21.检查用一次性医用材料费"),
              ('22', '22.治疗用一次性医用材料费', mr."22.治疗用一次性医用材料费"),
              ('23', '23.手术用一次性医用材料费', mr."23.手术用一次性医用材料费"),
              ('24', '24.其他费：', mr."24.其他费：")) AS v(fee_code, fee_name, amount)
WHERE v.amount IS NOT NULL AND v.amount <> '';

-- 兼容视图：透视回原 814 列形态（列名/顺序与原表一致，现有 SQL 仅需改表名）
CREATE OR REPLACE VIEW drg.v_drg_mr_wide AS
SELECT
    mr."id",
    mr."组织机构代码",
    mr."医疗机构名称",
    mr."病案号",
    mr."住院次数",
    mr."入院时间",
    mr."出院时间",
    mr."健康卡号",
    mr."医疗付费方式",
    mr."姓名",
    mr."性别",
    mr."出生日期",
    mr."年龄（岁）",
    mr."国籍",
    mr."婚姻",
    mr."职业",
    mr."民族",
    mr."证件类别",
    mr."籍贯省（自治区、直辖市）",
    mr."户口地址",
    mr."户口地址邮政编码",
    mr."现住址",
    mr."现住址电话",
    mr."现住址邮政编码",
    mr."工作单位及地址",
    mr."工作单位电话",
    mr."工作单位邮政编码",
    mr."联系人姓名",
    mr."联系人关系",
    mr."联系人地址",
    mr."联系人电话",
    mr."是否为日间手术",
    mr."入院途径",
    mr."入院科别",
    mr."入院病房",
    mr."转科科别",
    mr."出院科别",
    mr."出院病房",
    mr."实际住院（天）",
    mr."门（急）诊诊断编码",
    mr."门（急）诊诊断名称",
    mr."入院时情况",
    mr."入院诊断编码",
    mr."入院诊断名称",
    mr."入院后确诊日期",
    mr."出院主要诊断编码",
    mr."出院主要诊断名称",
    mr."出院主要诊断入院病情",
    mr."主要诊断出院情况",
    mr."病理诊断编码",
    mr."病理诊断名称",
    mr."病理号",
    mr."病理诊断编码1",
    mr."病理诊断名称1",
    mr."病理号1",
    mr."病理诊断编码2",
    mr."病理诊断名称2",
    mr."病理号2",
    mr."损伤、中毒外部原因编码",
    mr."损伤、中毒外部原因名称",
    mr."有无药物过敏",
    mr."过敏药物名称",
    mr."HBsAg",
    mr."HCV-Ab",
    mr."HIV-Ab",
    mr."科主任编码",
    mr."科主任",
    mr."主（副主）任医师编码",
    mr."主（副主）任医师",
    mr."主治医师编码",
    mr."主治医师",
    mr."住院医师编码",
    mr."住院医师",
    mr."责任护士编码",
    mr."责任护士",
    mr."进修医师",
    mr."实习医师",
    mr."编码员",
    mr."病案质量",
    mr."质控医师",
    mr."质控护师",
    mr."质控日期",
    mr."死亡患者尸检",
    mr."ABO血型",
    mr."Rh血型",
    mr."特级护理天数",
    mr."一级护理天数",
    mr."二级护理天数",
    mr."三级护理天数",
    mr."输血反应",
    mr."红细胞",
    mr."血小板",
    mr."血浆",
    mr."全血",
    mr."自体血回输",
    mr."年龄不足1周岁的年龄（天）",
    mr."新生儿出生体重（克）",
    mr."新生儿出生体重（克）2",
    mr."新生儿出生体重（克）3",
    mr."新生儿出生体重（克）4",
    mr."新生儿出生体重（克）5",
    mr."新生儿入院体重（克）",
    mr."颅脑损伤患者入院前昏迷时间（天）",
    mr."颅脑损伤患者入院前昏迷时间（小时）",
    mr."颅脑损伤患者入院前昏迷时间（分钟）",
    mr."颅脑损伤患者入院后昏迷时间（天）",
    mr."颅脑损伤患者入院后昏迷时间（小时）",
    mr."颅脑损伤患者入院后昏迷时间（分钟）",
    mr."有创呼吸机使用时间",
    mr."重症监护室名称1",
    mr."进入时间1",
    mr."退出时间1",
    mr."重症监护室名称2",
    mr."进入时间2",
    mr."退出时间2",
    mr."重症监护室名称3",
    mr."进入时间3",
    mr."退出时间3",
    mr."重症监护室名称4",
    mr."进入时间4",
    mr."退出时间4",
    mr."重症监护室名称5",
    mr."进入时间5",
    mr."退出时间5",
    mr."是否有出院31日内再住院计划",
    mr."出院31天再住院计划目的",
    mr."离院方式",
    mr."医嘱转院社区或乡镇卫生院名称",
    mr."住院总费用",
    mr."住院总费用其中自付金额",
    mr."created_at",
    mr."updated_at",
    mr."is_deleted",
    mr."org_id"
    -- 其他诊断 1-40（FILTER 定位 seq，缺位为 NULL）
    , dx.c1 AS "出院其他诊断编码1"
    , dx.n1 AS "出院其他诊断名称1"
    , dx.g1 AS "出院其他诊断入院病情1"
    , dx.d1 AS "其他诊断出院情况1"
    , dx.c2 AS "出院其他诊断编码2"
    , dx.n2 AS "出院其他诊断名称2"
    , dx.g2 AS "出院其他诊断入院病情2"
    , dx.d2 AS "其他诊断出院情况2"
    , dx.c3 AS "出院其他诊断编码3"
    , dx.n3 AS "出院其他诊断名称3"
    , dx.g3 AS "出院其他诊断入院病情3"
    , dx.d3 AS "其他诊断出院情况3"
    , dx.c4 AS "出院其他诊断编码4"
    , dx.n4 AS "出院其他诊断名称4"
    , dx.g4 AS "出院其他诊断入院病情4"
    , dx.d4 AS "其他诊断出院情况4"
    , dx.c5 AS "出院其他诊断编码5"
    , dx.n5 AS "出院其他诊断名称5"
    , dx.g5 AS "出院其他诊断入院病情5"
    , dx.d5 AS "其他诊断出院情况5"
    , dx.c6 AS "出院其他诊断编码6"
    , dx.n6 AS "出院其他诊断名称6"
    , dx.g6 AS "出院其他诊断入院病情6"
    , dx.d6 AS "其他诊断出院情况6"
    , dx.c7 AS "出院其他诊断编码7"
    , dx.n7 AS "出院其他诊断名称7"
    , dx.g7 AS "出院其他诊断入院病情7"
    , dx.d7 AS "其他诊断出院情况7"
    , dx.c8 AS "出院其他诊断编码8"
    , dx.n8 AS "出院其他诊断名称8"
    , dx.g8 AS "出院其他诊断入院病情8"
    , dx.d8 AS "其他诊断出院情况8"
    , dx.c9 AS "出院其他诊断编码9"
    , dx.n9 AS "出院其他诊断名称9"
    , dx.g9 AS "出院其他诊断入院病情9"
    , dx.d9 AS "其他诊断出院情况9"
    , dx.c10 AS "出院其他诊断编码10"
    , dx.n10 AS "出院其他诊断名称10"
    , dx.g10 AS "出院其他诊断入院病情10"
    , dx.d10 AS "其他诊断出院情况10"
    , dx.c11 AS "出院其他诊断编码11"
    , dx.n11 AS "出院其他诊断名称11"
    , dx.g11 AS "出院其他诊断入院病情11"
    , dx.d11 AS "其他诊断出院情况11"
    , dx.c12 AS "出院其他诊断编码12"
    , dx.n12 AS "出院其他诊断名称12"
    , dx.g12 AS "出院其他诊断入院病情12"
    , dx.d12 AS "其他诊断出院情况12"
    , dx.c13 AS "出院其他诊断编码13"
    , dx.n13 AS "出院其他诊断名称13"
    , dx.g13 AS "出院其他诊断入院病情13"
    , dx.d13 AS "其他诊断出院情况13"
    , dx.c14 AS "出院其他诊断编码14"
    , dx.n14 AS "出院其他诊断名称14"
    , dx.g14 AS "出院其他诊断入院病情14"
    , dx.d14 AS "其他诊断出院情况14"
    , dx.c15 AS "出院其他诊断编码15"
    , dx.n15 AS "出院其他诊断名称15"
    , dx.g15 AS "出院其他诊断入院病情15"
    , dx.d15 AS "其他诊断出院情况15"
    , dx.c16 AS "出院其他诊断编码16"
    , dx.n16 AS "出院其他诊断名称16"
    , dx.g16 AS "出院其他诊断入院病情16"
    , dx.d16 AS "其他诊断出院情况16"
    , dx.c17 AS "出院其他诊断编码17"
    , dx.n17 AS "出院其他诊断名称17"
    , dx.g17 AS "出院其他诊断入院病情17"
    , dx.d17 AS "其他诊断出院情况17"
    , dx.c18 AS "出院其他诊断编码18"
    , dx.n18 AS "出院其他诊断名称18"
    , dx.g18 AS "出院其他诊断入院病情18"
    , dx.d18 AS "其他诊断出院情况18"
    , dx.c19 AS "出院其他诊断编码19"
    , dx.n19 AS "出院其他诊断名称19"
    , dx.g19 AS "出院其他诊断入院病情19"
    , dx.d19 AS "其他诊断出院情况19"
    , dx.c20 AS "出院其他诊断编码20"
    , dx.n20 AS "出院其他诊断名称20"
    , dx.g20 AS "出院其他诊断入院病情20"
    , dx.d20 AS "其他诊断出院情况20"
    , dx.c21 AS "出院其他诊断编码21"
    , dx.n21 AS "出院其他诊断名称21"
    , dx.g21 AS "出院其他诊断入院病情21"
    , dx.d21 AS "其他诊断出院情况21"
    , dx.c22 AS "出院其他诊断编码22"
    , dx.n22 AS "出院其他诊断名称22"
    , dx.g22 AS "出院其他诊断入院病情22"
    , dx.d22 AS "其他诊断出院情况22"
    , dx.c23 AS "出院其他诊断编码23"
    , dx.n23 AS "出院其他诊断名称23"
    , dx.g23 AS "出院其他诊断入院病情23"
    , dx.d23 AS "其他诊断出院情况23"
    , dx.c24 AS "出院其他诊断编码24"
    , dx.n24 AS "出院其他诊断名称24"
    , dx.g24 AS "出院其他诊断入院病情24"
    , dx.d24 AS "其他诊断出院情况24"
    , dx.c25 AS "出院其他诊断编码25"
    , dx.n25 AS "出院其他诊断名称25"
    , dx.g25 AS "出院其他诊断入院病情25"
    , dx.d25 AS "其他诊断出院情况25"
    , dx.c26 AS "出院其他诊断编码26"
    , dx.n26 AS "出院其他诊断名称26"
    , dx.g26 AS "出院其他诊断入院病情26"
    , dx.d26 AS "其他诊断出院情况26"
    , dx.c27 AS "出院其他诊断编码27"
    , dx.n27 AS "出院其他诊断名称27"
    , dx.g27 AS "出院其他诊断入院病情27"
    , dx.d27 AS "其他诊断出院情况27"
    , dx.c28 AS "出院其他诊断编码28"
    , dx.n28 AS "出院其他诊断名称28"
    , dx.g28 AS "出院其他诊断入院病情28"
    , dx.d28 AS "其他诊断出院情况28"
    , dx.c29 AS "出院其他诊断编码29"
    , dx.n29 AS "出院其他诊断名称29"
    , dx.g29 AS "出院其他诊断入院病情29"
    , dx.d29 AS "其他诊断出院情况29"
    , dx.c30 AS "出院其他诊断编码30"
    , dx.n30 AS "出院其他诊断名称30"
    , dx.g30 AS "出院其他诊断入院病情30"
    , dx.d30 AS "其他诊断出院情况30"
    , dx.c31 AS "出院其他诊断编码31"
    , dx.n31 AS "出院其他诊断名称31"
    , dx.g31 AS "出院其他诊断入院病情31"
    , dx.d31 AS "其他诊断出院情况31"
    , dx.c32 AS "出院其他诊断编码32"
    , dx.n32 AS "出院其他诊断名称32"
    , dx.g32 AS "出院其他诊断入院病情32"
    , dx.d32 AS "其他诊断出院情况32"
    , dx.c33 AS "出院其他诊断编码33"
    , dx.n33 AS "出院其他诊断名称33"
    , dx.g33 AS "出院其他诊断入院病情33"
    , dx.d33 AS "其他诊断出院情况33"
    , dx.c34 AS "出院其他诊断编码34"
    , dx.n34 AS "出院其他诊断名称34"
    , dx.g34 AS "出院其他诊断入院病情34"
    , dx.d34 AS "其他诊断出院情况34"
    , dx.c35 AS "出院其他诊断编码35"
    , dx.n35 AS "出院其他诊断名称35"
    , dx.g35 AS "出院其他诊断入院病情35"
    , dx.d35 AS "其他诊断出院情况35"
    , dx.c36 AS "出院其他诊断编码36"
    , dx.n36 AS "出院其他诊断名称36"
    , dx.g36 AS "出院其他诊断入院病情36"
    , dx.d36 AS "其他诊断出院情况36"
    , dx.c37 AS "出院其他诊断编码37"
    , dx.n37 AS "出院其他诊断名称37"
    , dx.g37 AS "出院其他诊断入院病情37"
    , dx.d37 AS "其他诊断出院情况37"
    , dx.c38 AS "出院其他诊断编码38"
    , dx.n38 AS "出院其他诊断名称38"
    , dx.g38 AS "出院其他诊断入院病情38"
    , dx.d38 AS "其他诊断出院情况38"
    , dx.c39 AS "出院其他诊断编码39"
    , dx.n39 AS "出院其他诊断名称39"
    , dx.g39 AS "出院其他诊断入院病情39"
    , dx.d39 AS "其他诊断出院情况39"
    , dx.c40 AS "出院其他诊断编码40"
    , dx.n40 AS "出院其他诊断名称40"
    , dx.g40 AS "出院其他诊断入院病情40"
    , dx.d40 AS "其他诊断出院情况40"
    -- 主要手术（type=1 单行）
    , om.oper_code AS "主要手术操作编码"
    , om.oper_name AS "主要手术操作名称"
    , om.oper_date AS "主要手术操作日期"
    , om.oper_level AS "主要手术操作级别"
    , om.duration_min AS "主要手术持续时间"
    , om.surgeon AS "主要手术操作术者"
    , om.assistant1 AS "主要手术操作Ⅰ助"
    , om.assistant2 AS "主要手术操作Ⅱ助"
    , om.incision_healing AS "主要手术操作切口愈合等级"
    , om.anesthesia AS "主要手术操作麻醉方式"
    , om.anesthesia_grade AS "主要手术麻醉分级"
    , om.anesthetist AS "主要手术操作麻醉医师"
    -- 其他手术 1-40
    , oo.x1_oper_code AS "其他手术操作编码1"
    , oo.x1_oper_name AS "其他手术操作名称1"
    , oo.x1_oper_date AS "其他手术操作日期1"
    , oo.x1_oper_level AS "其他手术操作级别1"
    , oo.x1_duration_min AS "其他手术持续时间1"
    , oo.x1_surgeon AS "其他手术操作术者1"
    , oo.x1_assistant1 AS "其他手术操作Ⅰ助1"
    , oo.x1_assistant2 AS "其他手术操作Ⅱ助1"
    , oo.x1_incision_healing AS "其他手术操作切口愈合等级1"
    , oo.x1_anesthesia AS "其他手术操作麻醉方式1"
    , oo.x1_anesthesia_grade AS "其他手术麻醉分级1"
    , oo.x1_anesthetist AS "其他手术操作麻醉医师1"
    , oo.x2_oper_code AS "其他手术操作编码2"
    , oo.x2_oper_name AS "其他手术操作名称2"
    , oo.x2_oper_date AS "其他手术操作日期2"
    , oo.x2_oper_level AS "其他手术操作级别2"
    , oo.x2_duration_min AS "其他手术持续时间2"
    , oo.x2_surgeon AS "其他手术操作术者2"
    , oo.x2_assistant1 AS "其他手术操作Ⅰ助2"
    , oo.x2_assistant2 AS "其他手术操作Ⅱ助2"
    , oo.x2_incision_healing AS "其他手术操作切口愈合等级2"
    , oo.x2_anesthesia AS "其他手术操作麻醉方式2"
    , oo.x2_anesthesia_grade AS "其他手术麻醉分级2"
    , oo.x2_anesthetist AS "其他手术操作麻醉医师2"
    , oo.x3_oper_code AS "其他手术操作编码3"
    , oo.x3_oper_name AS "其他手术操作名称3"
    , oo.x3_oper_date AS "其他手术操作日期3"
    , oo.x3_oper_level AS "其他手术操作级别3"
    , oo.x3_duration_min AS "其他手术持续时间3"
    , oo.x3_surgeon AS "其他手术操作术者3"
    , oo.x3_assistant1 AS "其他手术操作Ⅰ助3"
    , oo.x3_assistant2 AS "其他手术操作Ⅱ助3"
    , oo.x3_incision_healing AS "其他手术操作切口愈合等级3"
    , oo.x3_anesthesia AS "其他手术操作麻醉方式3"
    , oo.x3_anesthesia_grade AS "其他手术麻醉分级3"
    , oo.x3_anesthetist AS "其他手术操作麻醉医师3"
    , oo.x4_oper_code AS "其他手术操作编码4"
    , oo.x4_oper_name AS "其他手术操作名称4"
    , oo.x4_oper_date AS "其他手术操作日期4"
    , oo.x4_oper_level AS "其他手术操作级别4"
    , oo.x4_duration_min AS "其他手术持续时间4"
    , oo.x4_surgeon AS "其他手术操作术者4"
    , oo.x4_assistant1 AS "其他手术操作Ⅰ助4"
    , oo.x4_assistant2 AS "其他手术操作Ⅱ助4"
    , oo.x4_incision_healing AS "其他手术操作切口愈合等级4"
    , oo.x4_anesthesia AS "其他手术操作麻醉方式4"
    , oo.x4_anesthesia_grade AS "其他手术麻醉分级4"
    , oo.x4_anesthetist AS "其他手术操作麻醉医师4"
    , oo.x5_oper_code AS "其他手术操作编码5"
    , oo.x5_oper_name AS "其他手术操作名称5"
    , oo.x5_oper_date AS "其他手术操作日期5"
    , oo.x5_oper_level AS "其他手术操作级别5"
    , oo.x5_duration_min AS "其他手术持续时间5"
    , oo.x5_surgeon AS "其他手术操作术者5"
    , oo.x5_assistant1 AS "其他手术操作Ⅰ助5"
    , oo.x5_assistant2 AS "其他手术操作Ⅱ助5"
    , oo.x5_incision_healing AS "其他手术操作切口愈合等级5"
    , oo.x5_anesthesia AS "其他手术操作麻醉方式5"
    , oo.x5_anesthesia_grade AS "其他手术麻醉分级5"
    , oo.x5_anesthetist AS "其他手术操作麻醉医师5"
    , oo.x6_oper_code AS "其他手术操作编码6"
    , oo.x6_oper_name AS "其他手术操作名称6"
    , oo.x6_oper_date AS "其他手术操作日期6"
    , oo.x6_oper_level AS "其他手术操作级别6"
    , oo.x6_duration_min AS "其他手术持续时间6"
    , oo.x6_surgeon AS "其他手术操作术者6"
    , oo.x6_assistant1 AS "其他手术操作Ⅰ助6"
    , oo.x6_assistant2 AS "其他手术操作Ⅱ助6"
    , oo.x6_incision_healing AS "其他手术操作切口愈合等级6"
    , oo.x6_anesthesia AS "其他手术操作麻醉方式6"
    , oo.x6_anesthesia_grade AS "其他手术麻醉分级6"
    , oo.x6_anesthetist AS "其他手术操作麻醉医师6"
    , oo.x7_oper_code AS "其他手术操作编码7"
    , oo.x7_oper_name AS "其他手术操作名称7"
    , oo.x7_oper_date AS "其他手术操作日期7"
    , oo.x7_oper_level AS "其他手术操作级别7"
    , oo.x7_duration_min AS "其他手术持续时间7"
    , oo.x7_surgeon AS "其他手术操作术者7"
    , oo.x7_assistant1 AS "其他手术操作Ⅰ助7"
    , oo.x7_assistant2 AS "其他手术操作Ⅱ助7"
    , oo.x7_incision_healing AS "其他手术操作切口愈合等级7"
    , oo.x7_anesthesia AS "其他手术操作麻醉方式7"
    , oo.x7_anesthesia_grade AS "其他手术麻醉分级7"
    , oo.x7_anesthetist AS "其他手术操作麻醉医师7"
    , oo.x8_oper_code AS "其他手术操作编码8"
    , oo.x8_oper_name AS "其他手术操作名称8"
    , oo.x8_oper_date AS "其他手术操作日期8"
    , oo.x8_oper_level AS "其他手术操作级别8"
    , oo.x8_duration_min AS "其他手术持续时间8"
    , oo.x8_surgeon AS "其他手术操作术者8"
    , oo.x8_assistant1 AS "其他手术操作Ⅰ助8"
    , oo.x8_assistant2 AS "其他手术操作Ⅱ助8"
    , oo.x8_incision_healing AS "其他手术操作切口愈合等级8"
    , oo.x8_anesthesia AS "其他手术操作麻醉方式8"
    , oo.x8_anesthesia_grade AS "其他手术麻醉分级8"
    , oo.x8_anesthetist AS "其他手术操作麻醉医师8"
    , oo.x9_oper_code AS "其他手术操作编码9"
    , oo.x9_oper_name AS "其他手术操作名称9"
    , oo.x9_oper_date AS "其他手术操作日期9"
    , oo.x9_oper_level AS "其他手术操作级别9"
    , oo.x9_duration_min AS "其他手术持续时间9"
    , oo.x9_surgeon AS "其他手术操作术者9"
    , oo.x9_assistant1 AS "其他手术操作Ⅰ助9"
    , oo.x9_assistant2 AS "其他手术操作Ⅱ助9"
    , oo.x9_incision_healing AS "其他手术操作切口愈合等级9"
    , oo.x9_anesthesia AS "其他手术操作麻醉方式9"
    , oo.x9_anesthesia_grade AS "其他手术麻醉分级9"
    , oo.x9_anesthetist AS "其他手术操作麻醉医师9"
    , oo.x10_oper_code AS "其他手术操作编码10"
    , oo.x10_oper_name AS "其他手术操作名称10"
    , oo.x10_oper_date AS "其他手术操作日期10"
    , oo.x10_oper_level AS "其他手术操作级别10"
    , oo.x10_duration_min AS "其他手术持续时间10"
    , oo.x10_surgeon AS "其他手术操作术者10"
    , oo.x10_assistant1 AS "其他手术操作Ⅰ助10"
    , oo.x10_assistant2 AS "其他手术操作Ⅱ助10"
    , oo.x10_incision_healing AS "其他手术操作切口愈合等级10"
    , oo.x10_anesthesia AS "其他手术操作麻醉方式10"
    , oo.x10_anesthesia_grade AS "其他手术麻醉分级10"
    , oo.x10_anesthetist AS "其他手术操作麻醉医师10"
    , oo.x11_oper_code AS "其他手术操作编码11"
    , oo.x11_oper_name AS "其他手术操作名称11"
    , oo.x11_oper_date AS "其他手术操作日期11"
    , oo.x11_oper_level AS "其他手术操作级别11"
    , oo.x11_duration_min AS "其他手术持续时间11"
    , oo.x11_surgeon AS "其他手术操作术者11"
    , oo.x11_assistant1 AS "其他手术操作Ⅰ助11"
    , oo.x11_assistant2 AS "其他手术操作Ⅱ助11"
    , oo.x11_incision_healing AS "其他手术操作切口愈合等级11"
    , oo.x11_anesthesia AS "其他手术操作麻醉方式11"
    , oo.x11_anesthesia_grade AS "其他手术麻醉分级11"
    , oo.x11_anesthetist AS "其他手术操作麻醉医师11"
    , oo.x12_oper_code AS "其他手术操作编码12"
    , oo.x12_oper_name AS "其他手术操作名称12"
    , oo.x12_oper_date AS "其他手术操作日期12"
    , oo.x12_oper_level AS "其他手术操作级别12"
    , oo.x12_duration_min AS "其他手术持续时间12"
    , oo.x12_surgeon AS "其他手术操作术者12"
    , oo.x12_assistant1 AS "其他手术操作Ⅰ助12"
    , oo.x12_assistant2 AS "其他手术操作Ⅱ助12"
    , oo.x12_incision_healing AS "其他手术操作切口愈合等级12"
    , oo.x12_anesthesia AS "其他手术操作麻醉方式12"
    , oo.x12_anesthesia_grade AS "其他手术麻醉分级12"
    , oo.x12_anesthetist AS "其他手术操作麻醉医师12"
    , oo.x13_oper_code AS "其他手术操作编码13"
    , oo.x13_oper_name AS "其他手术操作名称13"
    , oo.x13_oper_date AS "其他手术操作日期13"
    , oo.x13_oper_level AS "其他手术操作级别13"
    , oo.x13_duration_min AS "其他手术持续时间13"
    , oo.x13_surgeon AS "其他手术操作术者13"
    , oo.x13_assistant1 AS "其他手术操作Ⅰ助13"
    , oo.x13_assistant2 AS "其他手术操作Ⅱ助13"
    , oo.x13_incision_healing AS "其他手术操作切口愈合等级13"
    , oo.x13_anesthesia AS "其他手术操作麻醉方式13"
    , oo.x13_anesthesia_grade AS "其他手术麻醉分级13"
    , oo.x13_anesthetist AS "其他手术操作麻醉医师13"
    , oo.x14_oper_code AS "其他手术操作编码14"
    , oo.x14_oper_name AS "其他手术操作名称14"
    , oo.x14_oper_date AS "其他手术操作日期14"
    , oo.x14_oper_level AS "其他手术操作级别14"
    , oo.x14_duration_min AS "其他手术持续时间14"
    , oo.x14_surgeon AS "其他手术操作术者14"
    , oo.x14_assistant1 AS "其他手术操作Ⅰ助14"
    , oo.x14_assistant2 AS "其他手术操作Ⅱ助14"
    , oo.x14_incision_healing AS "其他手术操作切口愈合等级14"
    , oo.x14_anesthesia AS "其他手术操作麻醉方式14"
    , oo.x14_anesthesia_grade AS "其他手术麻醉分级14"
    , oo.x14_anesthetist AS "其他手术操作麻醉医师14"
    , oo.x15_oper_code AS "其他手术操作编码15"
    , oo.x15_oper_name AS "其他手术操作名称15"
    , oo.x15_oper_date AS "其他手术操作日期15"
    , oo.x15_oper_level AS "其他手术操作级别15"
    , oo.x15_duration_min AS "其他手术持续时间15"
    , oo.x15_surgeon AS "其他手术操作术者15"
    , oo.x15_assistant1 AS "其他手术操作Ⅰ助15"
    , oo.x15_assistant2 AS "其他手术操作Ⅱ助15"
    , oo.x15_incision_healing AS "其他手术操作切口愈合等级15"
    , oo.x15_anesthesia AS "其他手术操作麻醉方式15"
    , oo.x15_anesthesia_grade AS "其他手术麻醉分级15"
    , oo.x15_anesthetist AS "其他手术操作麻醉医师15"
    , oo.x16_oper_code AS "其他手术操作编码16"
    , oo.x16_oper_name AS "其他手术操作名称16"
    , oo.x16_oper_date AS "其他手术操作日期16"
    , oo.x16_oper_level AS "其他手术操作级别16"
    , oo.x16_duration_min AS "其他手术持续时间16"
    , oo.x16_surgeon AS "其他手术操作术者16"
    , oo.x16_assistant1 AS "其他手术操作Ⅰ助16"
    , oo.x16_assistant2 AS "其他手术操作Ⅱ助16"
    , oo.x16_incision_healing AS "其他手术操作切口愈合等级16"
    , oo.x16_anesthesia AS "其他手术操作麻醉方式16"
    , oo.x16_anesthesia_grade AS "其他手术麻醉分级16"
    , oo.x16_anesthetist AS "其他手术操作麻醉医师16"
    , oo.x17_oper_code AS "其他手术操作编码17"
    , oo.x17_oper_name AS "其他手术操作名称17"
    , oo.x17_oper_date AS "其他手术操作日期17"
    , oo.x17_oper_level AS "其他手术操作级别17"
    , oo.x17_duration_min AS "其他手术持续时间17"
    , oo.x17_surgeon AS "其他手术操作术者17"
    , oo.x17_assistant1 AS "其他手术操作Ⅰ助17"
    , oo.x17_assistant2 AS "其他手术操作Ⅱ助17"
    , oo.x17_incision_healing AS "其他手术操作切口愈合等级17"
    , oo.x17_anesthesia AS "其他手术操作麻醉方式17"
    , oo.x17_anesthesia_grade AS "其他手术麻醉分级17"
    , oo.x17_anesthetist AS "其他手术操作麻醉医师17"
    , oo.x18_oper_code AS "其他手术操作编码18"
    , oo.x18_oper_name AS "其他手术操作名称18"
    , oo.x18_oper_date AS "其他手术操作日期18"
    , oo.x18_oper_level AS "其他手术操作级别18"
    , oo.x18_duration_min AS "其他手术持续时间18"
    , oo.x18_surgeon AS "其他手术操作术者18"
    , oo.x18_assistant1 AS "其他手术操作Ⅰ助18"
    , oo.x18_assistant2 AS "其他手术操作Ⅱ助18"
    , oo.x18_incision_healing AS "其他手术操作切口愈合等级18"
    , oo.x18_anesthesia AS "其他手术操作麻醉方式18"
    , oo.x18_anesthesia_grade AS "其他手术麻醉分级18"
    , oo.x18_anesthetist AS "其他手术操作麻醉医师18"
    , oo.x19_oper_code AS "其他手术操作编码19"
    , oo.x19_oper_name AS "其他手术操作名称19"
    , oo.x19_oper_date AS "其他手术操作日期19"
    , oo.x19_oper_level AS "其他手术操作级别19"
    , oo.x19_duration_min AS "其他手术持续时间19"
    , oo.x19_surgeon AS "其他手术操作术者19"
    , oo.x19_assistant1 AS "其他手术操作Ⅰ助19"
    , oo.x19_assistant2 AS "其他手术操作Ⅱ助19"
    , oo.x19_incision_healing AS "其他手术操作切口愈合等级19"
    , oo.x19_anesthesia AS "其他手术操作麻醉方式19"
    , oo.x19_anesthesia_grade AS "其他手术麻醉分级19"
    , oo.x19_anesthetist AS "其他手术操作麻醉医师19"
    , oo.x20_oper_code AS "其他手术操作编码20"
    , oo.x20_oper_name AS "其他手术操作名称20"
    , oo.x20_oper_date AS "其他手术操作日期20"
    , oo.x20_oper_level AS "其他手术操作级别20"
    , oo.x20_duration_min AS "其他手术持续时间20"
    , oo.x20_surgeon AS "其他手术操作术者20"
    , oo.x20_assistant1 AS "其他手术操作Ⅰ助20"
    , oo.x20_assistant2 AS "其他手术操作Ⅱ助20"
    , oo.x20_incision_healing AS "其他手术操作切口愈合等级20"
    , oo.x20_anesthesia AS "其他手术操作麻醉方式20"
    , oo.x20_anesthesia_grade AS "其他手术麻醉分级20"
    , oo.x20_anesthetist AS "其他手术操作麻醉医师20"
    , oo.x21_oper_code AS "其他手术操作编码21"
    , oo.x21_oper_name AS "其他手术操作名称21"
    , oo.x21_oper_date AS "其他手术操作日期21"
    , oo.x21_oper_level AS "其他手术操作级别21"
    , oo.x21_duration_min AS "其他手术持续时间21"
    , oo.x21_surgeon AS "其他手术操作术者21"
    , oo.x21_assistant1 AS "其他手术操作Ⅰ助21"
    , oo.x21_assistant2 AS "其他手术操作Ⅱ助21"
    , oo.x21_incision_healing AS "其他手术操作切口愈合等级21"
    , oo.x21_anesthesia AS "其他手术操作麻醉方式21"
    , oo.x21_anesthesia_grade AS "其他手术麻醉分级21"
    , oo.x21_anesthetist AS "其他手术操作麻醉医师21"
    , oo.x22_oper_code AS "其他手术操作编码22"
    , oo.x22_oper_name AS "其他手术操作名称22"
    , oo.x22_oper_date AS "其他手术操作日期22"
    , oo.x22_oper_level AS "其他手术操作级别22"
    , oo.x22_duration_min AS "其他手术持续时间22"
    , oo.x22_surgeon AS "其他手术操作术者22"
    , oo.x22_assistant1 AS "其他手术操作Ⅰ助22"
    , oo.x22_assistant2 AS "其他手术操作Ⅱ助22"
    , oo.x22_incision_healing AS "其他手术操作切口愈合等级22"
    , oo.x22_anesthesia AS "其他手术操作麻醉方式22"
    , oo.x22_anesthesia_grade AS "其他手术麻醉分级22"
    , oo.x22_anesthetist AS "其他手术操作麻醉医师22"
    , oo.x23_oper_code AS "其他手术操作编码23"
    , oo.x23_oper_name AS "其他手术操作名称23"
    , oo.x23_oper_date AS "其他手术操作日期23"
    , oo.x23_oper_level AS "其他手术操作级别23"
    , oo.x23_duration_min AS "其他手术持续时间23"
    , oo.x23_surgeon AS "其他手术操作术者23"
    , oo.x23_assistant1 AS "其他手术操作Ⅰ助23"
    , oo.x23_assistant2 AS "其他手术操作Ⅱ助23"
    , oo.x23_incision_healing AS "其他手术操作切口愈合等级23"
    , oo.x23_anesthesia AS "其他手术操作麻醉方式23"
    , oo.x23_anesthesia_grade AS "其他手术麻醉分级23"
    , oo.x23_anesthetist AS "其他手术操作麻醉医师23"
    , oo.x24_oper_code AS "其他手术操作编码24"
    , oo.x24_oper_name AS "其他手术操作名称24"
    , oo.x24_oper_date AS "其他手术操作日期24"
    , oo.x24_oper_level AS "其他手术操作级别24"
    , oo.x24_duration_min AS "其他手术持续时间24"
    , oo.x24_surgeon AS "其他手术操作术者24"
    , oo.x24_assistant1 AS "其他手术操作Ⅰ助24"
    , oo.x24_assistant2 AS "其他手术操作Ⅱ助24"
    , oo.x24_incision_healing AS "其他手术操作切口愈合等级24"
    , oo.x24_anesthesia AS "其他手术操作麻醉方式24"
    , oo.x24_anesthesia_grade AS "其他手术麻醉分级24"
    , oo.x24_anesthetist AS "其他手术操作麻醉医师24"
    , oo.x25_oper_code AS "其他手术操作编码25"
    , oo.x25_oper_name AS "其他手术操作名称25"
    , oo.x25_oper_date AS "其他手术操作日期25"
    , oo.x25_oper_level AS "其他手术操作级别25"
    , oo.x25_duration_min AS "其他手术持续时间25"
    , oo.x25_surgeon AS "其他手术操作术者25"
    , oo.x25_assistant1 AS "其他手术操作Ⅰ助25"
    , oo.x25_assistant2 AS "其他手术操作Ⅱ助25"
    , oo.x25_incision_healing AS "其他手术操作切口愈合等级25"
    , oo.x25_anesthesia AS "其他手术操作麻醉方式25"
    , oo.x25_anesthesia_grade AS "其他手术麻醉分级25"
    , oo.x25_anesthetist AS "其他手术操作麻醉医师25"
    , oo.x26_oper_code AS "其他手术操作编码26"
    , oo.x26_oper_name AS "其他手术操作名称26"
    , oo.x26_oper_date AS "其他手术操作日期26"
    , oo.x26_oper_level AS "其他手术操作级别26"
    , oo.x26_duration_min AS "其他手术持续时间26"
    , oo.x26_surgeon AS "其他手术操作术者26"
    , oo.x26_assistant1 AS "其他手术操作Ⅰ助26"
    , oo.x26_assistant2 AS "其他手术操作Ⅱ助26"
    , oo.x26_incision_healing AS "其他手术操作切口愈合等级26"
    , oo.x26_anesthesia AS "其他手术操作麻醉方式26"
    , oo.x26_anesthesia_grade AS "其他手术麻醉分级26"
    , oo.x26_anesthetist AS "其他手术操作麻醉医师26"
    , oo.x27_oper_code AS "其他手术操作编码27"
    , oo.x27_oper_name AS "其他手术操作名称27"
    , oo.x27_oper_date AS "其他手术操作日期27"
    , oo.x27_oper_level AS "其他手术操作级别27"
    , oo.x27_duration_min AS "其他手术持续时间27"
    , oo.x27_surgeon AS "其他手术操作术者27"
    , oo.x27_assistant1 AS "其他手术操作Ⅰ助27"
    , oo.x27_assistant2 AS "其他手术操作Ⅱ助27"
    , oo.x27_incision_healing AS "其他手术操作切口愈合等级27"
    , oo.x27_anesthesia AS "其他手术操作麻醉方式27"
    , oo.x27_anesthesia_grade AS "其他手术麻醉分级27"
    , oo.x27_anesthetist AS "其他手术操作麻醉医师27"
    , oo.x28_oper_code AS "其他手术操作编码28"
    , oo.x28_oper_name AS "其他手术操作名称28"
    , oo.x28_oper_date AS "其他手术操作日期28"
    , oo.x28_oper_level AS "其他手术操作级别28"
    , oo.x28_duration_min AS "其他手术持续时间28"
    , oo.x28_surgeon AS "其他手术操作术者28"
    , oo.x28_assistant1 AS "其他手术操作Ⅰ助28"
    , oo.x28_assistant2 AS "其他手术操作Ⅱ助28"
    , oo.x28_incision_healing AS "其他手术操作切口愈合等级28"
    , oo.x28_anesthesia AS "其他手术操作麻醉方式28"
    , oo.x28_anesthesia_grade AS "其他手术麻醉分级28"
    , oo.x28_anesthetist AS "其他手术操作麻醉医师28"
    , oo.x29_oper_code AS "其他手术操作编码29"
    , oo.x29_oper_name AS "其他手术操作名称29"
    , oo.x29_oper_date AS "其他手术操作日期29"
    , oo.x29_oper_level AS "其他手术操作级别29"
    , oo.x29_duration_min AS "其他手术持续时间29"
    , oo.x29_surgeon AS "其他手术操作术者29"
    , oo.x29_assistant1 AS "其他手术操作Ⅰ助29"
    , oo.x29_assistant2 AS "其他手术操作Ⅱ助29"
    , oo.x29_incision_healing AS "其他手术操作切口愈合等级29"
    , oo.x29_anesthesia AS "其他手术操作麻醉方式29"
    , oo.x29_anesthesia_grade AS "其他手术麻醉分级29"
    , oo.x29_anesthetist AS "其他手术操作麻醉医师29"
    , oo.x30_oper_code AS "其他手术操作编码30"
    , oo.x30_oper_name AS "其他手术操作名称30"
    , oo.x30_oper_date AS "其他手术操作日期30"
    , oo.x30_oper_level AS "其他手术操作级别30"
    , oo.x30_duration_min AS "其他手术持续时间30"
    , oo.x30_surgeon AS "其他手术操作术者30"
    , oo.x30_assistant1 AS "其他手术操作Ⅰ助30"
    , oo.x30_assistant2 AS "其他手术操作Ⅱ助30"
    , oo.x30_incision_healing AS "其他手术操作切口愈合等级30"
    , oo.x30_anesthesia AS "其他手术操作麻醉方式30"
    , oo.x30_anesthesia_grade AS "其他手术麻醉分级30"
    , oo.x30_anesthetist AS "其他手术操作麻醉医师30"
    , oo.x31_oper_code AS "其他手术操作编码31"
    , oo.x31_oper_name AS "其他手术操作名称31"
    , oo.x31_oper_date AS "其他手术操作日期31"
    , oo.x31_oper_level AS "其他手术操作级别31"
    , oo.x31_duration_min AS "其他手术持续时间31"
    , oo.x31_surgeon AS "其他手术操作术者31"
    , oo.x31_assistant1 AS "其他手术操作Ⅰ助31"
    , oo.x31_assistant2 AS "其他手术操作Ⅱ助31"
    , oo.x31_incision_healing AS "其他手术操作切口愈合等级31"
    , oo.x31_anesthesia AS "其他手术操作麻醉方式31"
    , oo.x31_anesthesia_grade AS "其他手术麻醉分级31"
    , oo.x31_anesthetist AS "其他手术操作麻醉医师31"
    , oo.x32_oper_code AS "其他手术操作编码32"
    , oo.x32_oper_name AS "其他手术操作名称32"
    , oo.x32_oper_date AS "其他手术操作日期32"
    , oo.x32_oper_level AS "其他手术操作级别32"
    , oo.x32_duration_min AS "其他手术持续时间32"
    , oo.x32_surgeon AS "其他手术操作术者32"
    , oo.x32_assistant1 AS "其他手术操作Ⅰ助32"
    , oo.x32_assistant2 AS "其他手术操作Ⅱ助32"
    , oo.x32_incision_healing AS "其他手术操作切口愈合等级32"
    , oo.x32_anesthesia AS "其他手术操作麻醉方式32"
    , oo.x32_anesthesia_grade AS "其他手术麻醉分级32"
    , oo.x32_anesthetist AS "其他手术操作麻醉医师32"
    , oo.x33_oper_code AS "其他手术操作编码33"
    , oo.x33_oper_name AS "其他手术操作名称33"
    , oo.x33_oper_date AS "其他手术操作日期33"
    , oo.x33_oper_level AS "其他手术操作级别33"
    , oo.x33_duration_min AS "其他手术持续时间33"
    , oo.x33_surgeon AS "其他手术操作术者33"
    , oo.x33_assistant1 AS "其他手术操作Ⅰ助33"
    , oo.x33_assistant2 AS "其他手术操作Ⅱ助33"
    , oo.x33_incision_healing AS "其他手术操作切口愈合等级33"
    , oo.x33_anesthesia AS "其他手术操作麻醉方式33"
    , oo.x33_anesthesia_grade AS "其他手术麻醉分级33"
    , oo.x33_anesthetist AS "其他手术操作麻醉医师33"
    , oo.x34_oper_code AS "其他手术操作编码34"
    , oo.x34_oper_name AS "其他手术操作名称34"
    , oo.x34_oper_date AS "其他手术操作日期34"
    , oo.x34_oper_level AS "其他手术操作级别34"
    , oo.x34_duration_min AS "其他手术持续时间34"
    , oo.x34_surgeon AS "其他手术操作术者34"
    , oo.x34_assistant1 AS "其他手术操作Ⅰ助34"
    , oo.x34_assistant2 AS "其他手术操作Ⅱ助34"
    , oo.x34_incision_healing AS "其他手术操作切口愈合等级34"
    , oo.x34_anesthesia AS "其他手术操作麻醉方式34"
    , oo.x34_anesthesia_grade AS "其他手术麻醉分级34"
    , oo.x34_anesthetist AS "其他手术操作麻醉医师34"
    , oo.x35_oper_code AS "其他手术操作编码35"
    , oo.x35_oper_name AS "其他手术操作名称35"
    , oo.x35_oper_date AS "其他手术操作日期35"
    , oo.x35_oper_level AS "其他手术操作级别35"
    , oo.x35_duration_min AS "其他手术持续时间35"
    , oo.x35_surgeon AS "其他手术操作术者35"
    , oo.x35_assistant1 AS "其他手术操作Ⅰ助35"
    , oo.x35_assistant2 AS "其他手术操作Ⅱ助35"
    , oo.x35_incision_healing AS "其他手术操作切口愈合等级35"
    , oo.x35_anesthesia AS "其他手术操作麻醉方式35"
    , oo.x35_anesthesia_grade AS "其他手术麻醉分级35"
    , oo.x35_anesthetist AS "其他手术操作麻醉医师35"
    , oo.x36_oper_code AS "其他手术操作编码36"
    , oo.x36_oper_name AS "其他手术操作名称36"
    , oo.x36_oper_date AS "其他手术操作日期36"
    , oo.x36_oper_level AS "其他手术操作级别36"
    , oo.x36_duration_min AS "其他手术持续时间36"
    , oo.x36_surgeon AS "其他手术操作术者36"
    , oo.x36_assistant1 AS "其他手术操作Ⅰ助36"
    , oo.x36_assistant2 AS "其他手术操作Ⅱ助36"
    , oo.x36_incision_healing AS "其他手术操作切口愈合等级36"
    , oo.x36_anesthesia AS "其他手术操作麻醉方式36"
    , oo.x36_anesthesia_grade AS "其他手术麻醉分级36"
    , oo.x36_anesthetist AS "其他手术操作麻醉医师36"
    , oo.x37_oper_code AS "其他手术操作编码37"
    , oo.x37_oper_name AS "其他手术操作名称37"
    , oo.x37_oper_date AS "其他手术操作日期37"
    , oo.x37_oper_level AS "其他手术操作级别37"
    , oo.x37_duration_min AS "其他手术持续时间37"
    , oo.x37_surgeon AS "其他手术操作术者37"
    , oo.x37_assistant1 AS "其他手术操作Ⅰ助37"
    , oo.x37_assistant2 AS "其他手术操作Ⅱ助37"
    , oo.x37_incision_healing AS "其他手术操作切口愈合等级37"
    , oo.x37_anesthesia AS "其他手术操作麻醉方式37"
    , oo.x37_anesthesia_grade AS "其他手术麻醉分级37"
    , oo.x37_anesthetist AS "其他手术操作麻醉医师37"
    , oo.x38_oper_code AS "其他手术操作编码38"
    , oo.x38_oper_name AS "其他手术操作名称38"
    , oo.x38_oper_date AS "其他手术操作日期38"
    , oo.x38_oper_level AS "其他手术操作级别38"
    , oo.x38_duration_min AS "其他手术持续时间38"
    , oo.x38_surgeon AS "其他手术操作术者38"
    , oo.x38_assistant1 AS "其他手术操作Ⅰ助38"
    , oo.x38_assistant2 AS "其他手术操作Ⅱ助38"
    , oo.x38_incision_healing AS "其他手术操作切口愈合等级38"
    , oo.x38_anesthesia AS "其他手术操作麻醉方式38"
    , oo.x38_anesthesia_grade AS "其他手术麻醉分级38"
    , oo.x38_anesthetist AS "其他手术作麻醉医师38"
    , oo.x39_oper_code AS "其他手术操作编码39"
    , oo.x39_oper_name AS "其他手术操作名称39"
    , oo.x39_oper_date AS "其他手术操作日期39"
    , oo.x39_oper_level AS "其他手术操作级别39"
    , oo.x39_duration_min AS "其他手术持续时间39"
    , oo.x39_surgeon AS "其他手术操作术者39"
    , oo.x39_assistant1 AS "其他手术操作Ⅰ助39"
    , oo.x39_assistant2 AS "其他手术操作Ⅱ助39"
    , oo.x39_incision_healing AS "其他手术操作切口愈合等级39"
    , oo.x39_anesthesia AS "其他手术操作麻醉方式39"
    , oo.x39_anesthesia_grade AS "其他手术麻醉分级39"
    , oo.x39_anesthetist AS "其他手术操作麻醉医师39"
    , oo.x40_oper_code AS "其他手术操作编码40"
    , oo.x40_oper_name AS "其他手术操作名称40"
    , oo.x40_oper_date AS "其他手术操作日期40"
    , oo.x40_oper_level AS "其他手术操作级别40"
    , oo.x40_duration_min AS "其他手术持续时间40"
    , oo.x40_surgeon AS "其他手术操作术者40"
    , oo.x40_assistant1 AS "其他手术操作Ⅰ助40"
    , oo.x40_assistant2 AS "其他手术操作Ⅱ助40"
    , oo.x40_incision_healing AS "其他手术操作切口愈合等级40"
    , oo.x40_anesthesia AS "其他手术操作麻醉方式40"
    , oo.x40_anesthesia_grade AS "其他手术麻醉分级40"
    , oo.x40_anesthetist AS "其他手术操作麻醉医师40"
    -- 费用 28 项
    , f.f_01 AS "1.一般医疗服务费"
    , f.f_02 AS "2.一般治疗操作费"
    , f.f_03 AS "3.护理费"
    , f.f_04 AS "4.综合医疗服务类其他费用"
    , f.f_05 AS "5.病理诊断费"
    , f.f_06 AS "6.实验室诊断费"
    , f.f_07 AS "7.影像学诊断费"
    , f.f_08 AS "8.临床诊断项目费"
    , f.f_09 AS "9.非手术治疗项目费"
    , f.f_09a AS "其中：临床物理治疗费"
    , f.f_10 AS "10.手术治疗费"
    , f.f_10a AS "其中：麻醉费"
    , f.f_10b AS "其中：手术费"
    , f.f_11 AS "11.康复费"
    , f.f_12 AS "12.中医治疗费"
    , f.f_13 AS "13.西药费"
    , f.f_13a AS "其中：抗菌药物费"
    , f.f_14 AS "14.中成药费"
    , f.f_15 AS "15.中草药费"
    , f.f_16 AS "16.血费"
    , f.f_17 AS "17.白蛋白类制品费"
    , f.f_18 AS "18.球蛋白类制品费"
    , f.f_19 AS "19.凝血因子类制品费"
    , f.f_20 AS "20.细胞因子类制品费"
    , f.f_21 AS "21.检查用一次性医用材料费"
    , f.f_22 AS "22.治疗用一次性医用材料费"
    , f.f_23 AS "23.手术用一次性医用材料费"
    , f.f_24 AS "24.其他费："
FROM drg.t_drg_mr mr
LEFT JOIN (
    SELECT mr_id,
           max(dx_code) FILTER (WHERE seq=1) AS c1,
           max(dx_name) FILTER (WHERE seq=1) AS n1,
           max(admission_condition) FILTER (WHERE seq=1) AS g1,
           max(discharge_condition) FILTER (WHERE seq=1) AS d1,
           max(dx_code) FILTER (WHERE seq=2) AS c2,
           max(dx_name) FILTER (WHERE seq=2) AS n2,
           max(admission_condition) FILTER (WHERE seq=2) AS g2,
           max(discharge_condition) FILTER (WHERE seq=2) AS d2,
           max(dx_code) FILTER (WHERE seq=3) AS c3,
           max(dx_name) FILTER (WHERE seq=3) AS n3,
           max(admission_condition) FILTER (WHERE seq=3) AS g3,
           max(discharge_condition) FILTER (WHERE seq=3) AS d3,
           max(dx_code) FILTER (WHERE seq=4) AS c4,
           max(dx_name) FILTER (WHERE seq=4) AS n4,
           max(admission_condition) FILTER (WHERE seq=4) AS g4,
           max(discharge_condition) FILTER (WHERE seq=4) AS d4,
           max(dx_code) FILTER (WHERE seq=5) AS c5,
           max(dx_name) FILTER (WHERE seq=5) AS n5,
           max(admission_condition) FILTER (WHERE seq=5) AS g5,
           max(discharge_condition) FILTER (WHERE seq=5) AS d5,
           max(dx_code) FILTER (WHERE seq=6) AS c6,
           max(dx_name) FILTER (WHERE seq=6) AS n6,
           max(admission_condition) FILTER (WHERE seq=6) AS g6,
           max(discharge_condition) FILTER (WHERE seq=6) AS d6,
           max(dx_code) FILTER (WHERE seq=7) AS c7,
           max(dx_name) FILTER (WHERE seq=7) AS n7,
           max(admission_condition) FILTER (WHERE seq=7) AS g7,
           max(discharge_condition) FILTER (WHERE seq=7) AS d7,
           max(dx_code) FILTER (WHERE seq=8) AS c8,
           max(dx_name) FILTER (WHERE seq=8) AS n8,
           max(admission_condition) FILTER (WHERE seq=8) AS g8,
           max(discharge_condition) FILTER (WHERE seq=8) AS d8,
           max(dx_code) FILTER (WHERE seq=9) AS c9,
           max(dx_name) FILTER (WHERE seq=9) AS n9,
           max(admission_condition) FILTER (WHERE seq=9) AS g9,
           max(discharge_condition) FILTER (WHERE seq=9) AS d9,
           max(dx_code) FILTER (WHERE seq=10) AS c10,
           max(dx_name) FILTER (WHERE seq=10) AS n10,
           max(admission_condition) FILTER (WHERE seq=10) AS g10,
           max(discharge_condition) FILTER (WHERE seq=10) AS d10,
           max(dx_code) FILTER (WHERE seq=11) AS c11,
           max(dx_name) FILTER (WHERE seq=11) AS n11,
           max(admission_condition) FILTER (WHERE seq=11) AS g11,
           max(discharge_condition) FILTER (WHERE seq=11) AS d11,
           max(dx_code) FILTER (WHERE seq=12) AS c12,
           max(dx_name) FILTER (WHERE seq=12) AS n12,
           max(admission_condition) FILTER (WHERE seq=12) AS g12,
           max(discharge_condition) FILTER (WHERE seq=12) AS d12,
           max(dx_code) FILTER (WHERE seq=13) AS c13,
           max(dx_name) FILTER (WHERE seq=13) AS n13,
           max(admission_condition) FILTER (WHERE seq=13) AS g13,
           max(discharge_condition) FILTER (WHERE seq=13) AS d13,
           max(dx_code) FILTER (WHERE seq=14) AS c14,
           max(dx_name) FILTER (WHERE seq=14) AS n14,
           max(admission_condition) FILTER (WHERE seq=14) AS g14,
           max(discharge_condition) FILTER (WHERE seq=14) AS d14,
           max(dx_code) FILTER (WHERE seq=15) AS c15,
           max(dx_name) FILTER (WHERE seq=15) AS n15,
           max(admission_condition) FILTER (WHERE seq=15) AS g15,
           max(discharge_condition) FILTER (WHERE seq=15) AS d15,
           max(dx_code) FILTER (WHERE seq=16) AS c16,
           max(dx_name) FILTER (WHERE seq=16) AS n16,
           max(admission_condition) FILTER (WHERE seq=16) AS g16,
           max(discharge_condition) FILTER (WHERE seq=16) AS d16,
           max(dx_code) FILTER (WHERE seq=17) AS c17,
           max(dx_name) FILTER (WHERE seq=17) AS n17,
           max(admission_condition) FILTER (WHERE seq=17) AS g17,
           max(discharge_condition) FILTER (WHERE seq=17) AS d17,
           max(dx_code) FILTER (WHERE seq=18) AS c18,
           max(dx_name) FILTER (WHERE seq=18) AS n18,
           max(admission_condition) FILTER (WHERE seq=18) AS g18,
           max(discharge_condition) FILTER (WHERE seq=18) AS d18,
           max(dx_code) FILTER (WHERE seq=19) AS c19,
           max(dx_name) FILTER (WHERE seq=19) AS n19,
           max(admission_condition) FILTER (WHERE seq=19) AS g19,
           max(discharge_condition) FILTER (WHERE seq=19) AS d19,
           max(dx_code) FILTER (WHERE seq=20) AS c20,
           max(dx_name) FILTER (WHERE seq=20) AS n20,
           max(admission_condition) FILTER (WHERE seq=20) AS g20,
           max(discharge_condition) FILTER (WHERE seq=20) AS d20,
           max(dx_code) FILTER (WHERE seq=21) AS c21,
           max(dx_name) FILTER (WHERE seq=21) AS n21,
           max(admission_condition) FILTER (WHERE seq=21) AS g21,
           max(discharge_condition) FILTER (WHERE seq=21) AS d21,
           max(dx_code) FILTER (WHERE seq=22) AS c22,
           max(dx_name) FILTER (WHERE seq=22) AS n22,
           max(admission_condition) FILTER (WHERE seq=22) AS g22,
           max(discharge_condition) FILTER (WHERE seq=22) AS d22,
           max(dx_code) FILTER (WHERE seq=23) AS c23,
           max(dx_name) FILTER (WHERE seq=23) AS n23,
           max(admission_condition) FILTER (WHERE seq=23) AS g23,
           max(discharge_condition) FILTER (WHERE seq=23) AS d23,
           max(dx_code) FILTER (WHERE seq=24) AS c24,
           max(dx_name) FILTER (WHERE seq=24) AS n24,
           max(admission_condition) FILTER (WHERE seq=24) AS g24,
           max(discharge_condition) FILTER (WHERE seq=24) AS d24,
           max(dx_code) FILTER (WHERE seq=25) AS c25,
           max(dx_name) FILTER (WHERE seq=25) AS n25,
           max(admission_condition) FILTER (WHERE seq=25) AS g25,
           max(discharge_condition) FILTER (WHERE seq=25) AS d25,
           max(dx_code) FILTER (WHERE seq=26) AS c26,
           max(dx_name) FILTER (WHERE seq=26) AS n26,
           max(admission_condition) FILTER (WHERE seq=26) AS g26,
           max(discharge_condition) FILTER (WHERE seq=26) AS d26,
           max(dx_code) FILTER (WHERE seq=27) AS c27,
           max(dx_name) FILTER (WHERE seq=27) AS n27,
           max(admission_condition) FILTER (WHERE seq=27) AS g27,
           max(discharge_condition) FILTER (WHERE seq=27) AS d27,
           max(dx_code) FILTER (WHERE seq=28) AS c28,
           max(dx_name) FILTER (WHERE seq=28) AS n28,
           max(admission_condition) FILTER (WHERE seq=28) AS g28,
           max(discharge_condition) FILTER (WHERE seq=28) AS d28,
           max(dx_code) FILTER (WHERE seq=29) AS c29,
           max(dx_name) FILTER (WHERE seq=29) AS n29,
           max(admission_condition) FILTER (WHERE seq=29) AS g29,
           max(discharge_condition) FILTER (WHERE seq=29) AS d29,
           max(dx_code) FILTER (WHERE seq=30) AS c30,
           max(dx_name) FILTER (WHERE seq=30) AS n30,
           max(admission_condition) FILTER (WHERE seq=30) AS g30,
           max(discharge_condition) FILTER (WHERE seq=30) AS d30,
           max(dx_code) FILTER (WHERE seq=31) AS c31,
           max(dx_name) FILTER (WHERE seq=31) AS n31,
           max(admission_condition) FILTER (WHERE seq=31) AS g31,
           max(discharge_condition) FILTER (WHERE seq=31) AS d31,
           max(dx_code) FILTER (WHERE seq=32) AS c32,
           max(dx_name) FILTER (WHERE seq=32) AS n32,
           max(admission_condition) FILTER (WHERE seq=32) AS g32,
           max(discharge_condition) FILTER (WHERE seq=32) AS d32,
           max(dx_code) FILTER (WHERE seq=33) AS c33,
           max(dx_name) FILTER (WHERE seq=33) AS n33,
           max(admission_condition) FILTER (WHERE seq=33) AS g33,
           max(discharge_condition) FILTER (WHERE seq=33) AS d33,
           max(dx_code) FILTER (WHERE seq=34) AS c34,
           max(dx_name) FILTER (WHERE seq=34) AS n34,
           max(admission_condition) FILTER (WHERE seq=34) AS g34,
           max(discharge_condition) FILTER (WHERE seq=34) AS d34,
           max(dx_code) FILTER (WHERE seq=35) AS c35,
           max(dx_name) FILTER (WHERE seq=35) AS n35,
           max(admission_condition) FILTER (WHERE seq=35) AS g35,
           max(discharge_condition) FILTER (WHERE seq=35) AS d35,
           max(dx_code) FILTER (WHERE seq=36) AS c36,
           max(dx_name) FILTER (WHERE seq=36) AS n36,
           max(admission_condition) FILTER (WHERE seq=36) AS g36,
           max(discharge_condition) FILTER (WHERE seq=36) AS d36,
           max(dx_code) FILTER (WHERE seq=37) AS c37,
           max(dx_name) FILTER (WHERE seq=37) AS n37,
           max(admission_condition) FILTER (WHERE seq=37) AS g37,
           max(discharge_condition) FILTER (WHERE seq=37) AS d37,
           max(dx_code) FILTER (WHERE seq=38) AS c38,
           max(dx_name) FILTER (WHERE seq=38) AS n38,
           max(admission_condition) FILTER (WHERE seq=38) AS g38,
           max(discharge_condition) FILTER (WHERE seq=38) AS d38,
           max(dx_code) FILTER (WHERE seq=39) AS c39,
           max(dx_name) FILTER (WHERE seq=39) AS n39,
           max(admission_condition) FILTER (WHERE seq=39) AS g39,
           max(discharge_condition) FILTER (WHERE seq=39) AS d39,
           max(dx_code) FILTER (WHERE seq=40) AS c40,
           max(dx_name) FILTER (WHERE seq=40) AS n40,
           max(admission_condition) FILTER (WHERE seq=40) AS g40,
           max(discharge_condition) FILTER (WHERE seq=40) AS d40
    FROM drg.t_drg_diag WHERE diag_type=2 AND COALESCE(is_deleted,0)=0
    GROUP BY mr_id
) dx ON dx.mr_id = mr.id
LEFT JOIN (
    SELECT mr_id,
           oper_code,
           oper_name,
           oper_date,
           oper_level,
           duration_min,
           surgeon,
           assistant1,
           assistant2,
           incision_healing,
           anesthesia,
           anesthesia_grade,
           anesthetist
    FROM drg.t_drg_oper WHERE oper_type=1 AND COALESCE(is_deleted,0)=0 AND seq=1
) om ON om.mr_id = mr.id
LEFT JOIN (
    SELECT mr_id,
           max(oper_code) FILTER (WHERE seq=1) AS x1_oper_code,
           max(oper_name) FILTER (WHERE seq=1) AS x1_oper_name,
           max(oper_date) FILTER (WHERE seq=1) AS x1_oper_date,
           max(oper_level) FILTER (WHERE seq=1) AS x1_oper_level,
           max(duration_min) FILTER (WHERE seq=1) AS x1_duration_min,
           max(surgeon) FILTER (WHERE seq=1) AS x1_surgeon,
           max(assistant1) FILTER (WHERE seq=1) AS x1_assistant1,
           max(assistant2) FILTER (WHERE seq=1) AS x1_assistant2,
           max(incision_healing) FILTER (WHERE seq=1) AS x1_incision_healing,
           max(anesthesia) FILTER (WHERE seq=1) AS x1_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=1) AS x1_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=1) AS x1_anesthetist,
           max(oper_code) FILTER (WHERE seq=2) AS x2_oper_code,
           max(oper_name) FILTER (WHERE seq=2) AS x2_oper_name,
           max(oper_date) FILTER (WHERE seq=2) AS x2_oper_date,
           max(oper_level) FILTER (WHERE seq=2) AS x2_oper_level,
           max(duration_min) FILTER (WHERE seq=2) AS x2_duration_min,
           max(surgeon) FILTER (WHERE seq=2) AS x2_surgeon,
           max(assistant1) FILTER (WHERE seq=2) AS x2_assistant1,
           max(assistant2) FILTER (WHERE seq=2) AS x2_assistant2,
           max(incision_healing) FILTER (WHERE seq=2) AS x2_incision_healing,
           max(anesthesia) FILTER (WHERE seq=2) AS x2_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=2) AS x2_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=2) AS x2_anesthetist,
           max(oper_code) FILTER (WHERE seq=3) AS x3_oper_code,
           max(oper_name) FILTER (WHERE seq=3) AS x3_oper_name,
           max(oper_date) FILTER (WHERE seq=3) AS x3_oper_date,
           max(oper_level) FILTER (WHERE seq=3) AS x3_oper_level,
           max(duration_min) FILTER (WHERE seq=3) AS x3_duration_min,
           max(surgeon) FILTER (WHERE seq=3) AS x3_surgeon,
           max(assistant1) FILTER (WHERE seq=3) AS x3_assistant1,
           max(assistant2) FILTER (WHERE seq=3) AS x3_assistant2,
           max(incision_healing) FILTER (WHERE seq=3) AS x3_incision_healing,
           max(anesthesia) FILTER (WHERE seq=3) AS x3_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=3) AS x3_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=3) AS x3_anesthetist,
           max(oper_code) FILTER (WHERE seq=4) AS x4_oper_code,
           max(oper_name) FILTER (WHERE seq=4) AS x4_oper_name,
           max(oper_date) FILTER (WHERE seq=4) AS x4_oper_date,
           max(oper_level) FILTER (WHERE seq=4) AS x4_oper_level,
           max(duration_min) FILTER (WHERE seq=4) AS x4_duration_min,
           max(surgeon) FILTER (WHERE seq=4) AS x4_surgeon,
           max(assistant1) FILTER (WHERE seq=4) AS x4_assistant1,
           max(assistant2) FILTER (WHERE seq=4) AS x4_assistant2,
           max(incision_healing) FILTER (WHERE seq=4) AS x4_incision_healing,
           max(anesthesia) FILTER (WHERE seq=4) AS x4_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=4) AS x4_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=4) AS x4_anesthetist,
           max(oper_code) FILTER (WHERE seq=5) AS x5_oper_code,
           max(oper_name) FILTER (WHERE seq=5) AS x5_oper_name,
           max(oper_date) FILTER (WHERE seq=5) AS x5_oper_date,
           max(oper_level) FILTER (WHERE seq=5) AS x5_oper_level,
           max(duration_min) FILTER (WHERE seq=5) AS x5_duration_min,
           max(surgeon) FILTER (WHERE seq=5) AS x5_surgeon,
           max(assistant1) FILTER (WHERE seq=5) AS x5_assistant1,
           max(assistant2) FILTER (WHERE seq=5) AS x5_assistant2,
           max(incision_healing) FILTER (WHERE seq=5) AS x5_incision_healing,
           max(anesthesia) FILTER (WHERE seq=5) AS x5_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=5) AS x5_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=5) AS x5_anesthetist,
           max(oper_code) FILTER (WHERE seq=6) AS x6_oper_code,
           max(oper_name) FILTER (WHERE seq=6) AS x6_oper_name,
           max(oper_date) FILTER (WHERE seq=6) AS x6_oper_date,
           max(oper_level) FILTER (WHERE seq=6) AS x6_oper_level,
           max(duration_min) FILTER (WHERE seq=6) AS x6_duration_min,
           max(surgeon) FILTER (WHERE seq=6) AS x6_surgeon,
           max(assistant1) FILTER (WHERE seq=6) AS x6_assistant1,
           max(assistant2) FILTER (WHERE seq=6) AS x6_assistant2,
           max(incision_healing) FILTER (WHERE seq=6) AS x6_incision_healing,
           max(anesthesia) FILTER (WHERE seq=6) AS x6_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=6) AS x6_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=6) AS x6_anesthetist,
           max(oper_code) FILTER (WHERE seq=7) AS x7_oper_code,
           max(oper_name) FILTER (WHERE seq=7) AS x7_oper_name,
           max(oper_date) FILTER (WHERE seq=7) AS x7_oper_date,
           max(oper_level) FILTER (WHERE seq=7) AS x7_oper_level,
           max(duration_min) FILTER (WHERE seq=7) AS x7_duration_min,
           max(surgeon) FILTER (WHERE seq=7) AS x7_surgeon,
           max(assistant1) FILTER (WHERE seq=7) AS x7_assistant1,
           max(assistant2) FILTER (WHERE seq=7) AS x7_assistant2,
           max(incision_healing) FILTER (WHERE seq=7) AS x7_incision_healing,
           max(anesthesia) FILTER (WHERE seq=7) AS x7_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=7) AS x7_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=7) AS x7_anesthetist,
           max(oper_code) FILTER (WHERE seq=8) AS x8_oper_code,
           max(oper_name) FILTER (WHERE seq=8) AS x8_oper_name,
           max(oper_date) FILTER (WHERE seq=8) AS x8_oper_date,
           max(oper_level) FILTER (WHERE seq=8) AS x8_oper_level,
           max(duration_min) FILTER (WHERE seq=8) AS x8_duration_min,
           max(surgeon) FILTER (WHERE seq=8) AS x8_surgeon,
           max(assistant1) FILTER (WHERE seq=8) AS x8_assistant1,
           max(assistant2) FILTER (WHERE seq=8) AS x8_assistant2,
           max(incision_healing) FILTER (WHERE seq=8) AS x8_incision_healing,
           max(anesthesia) FILTER (WHERE seq=8) AS x8_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=8) AS x8_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=8) AS x8_anesthetist,
           max(oper_code) FILTER (WHERE seq=9) AS x9_oper_code,
           max(oper_name) FILTER (WHERE seq=9) AS x9_oper_name,
           max(oper_date) FILTER (WHERE seq=9) AS x9_oper_date,
           max(oper_level) FILTER (WHERE seq=9) AS x9_oper_level,
           max(duration_min) FILTER (WHERE seq=9) AS x9_duration_min,
           max(surgeon) FILTER (WHERE seq=9) AS x9_surgeon,
           max(assistant1) FILTER (WHERE seq=9) AS x9_assistant1,
           max(assistant2) FILTER (WHERE seq=9) AS x9_assistant2,
           max(incision_healing) FILTER (WHERE seq=9) AS x9_incision_healing,
           max(anesthesia) FILTER (WHERE seq=9) AS x9_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=9) AS x9_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=9) AS x9_anesthetist,
           max(oper_code) FILTER (WHERE seq=10) AS x10_oper_code,
           max(oper_name) FILTER (WHERE seq=10) AS x10_oper_name,
           max(oper_date) FILTER (WHERE seq=10) AS x10_oper_date,
           max(oper_level) FILTER (WHERE seq=10) AS x10_oper_level,
           max(duration_min) FILTER (WHERE seq=10) AS x10_duration_min,
           max(surgeon) FILTER (WHERE seq=10) AS x10_surgeon,
           max(assistant1) FILTER (WHERE seq=10) AS x10_assistant1,
           max(assistant2) FILTER (WHERE seq=10) AS x10_assistant2,
           max(incision_healing) FILTER (WHERE seq=10) AS x10_incision_healing,
           max(anesthesia) FILTER (WHERE seq=10) AS x10_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=10) AS x10_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=10) AS x10_anesthetist,
           max(oper_code) FILTER (WHERE seq=11) AS x11_oper_code,
           max(oper_name) FILTER (WHERE seq=11) AS x11_oper_name,
           max(oper_date) FILTER (WHERE seq=11) AS x11_oper_date,
           max(oper_level) FILTER (WHERE seq=11) AS x11_oper_level,
           max(duration_min) FILTER (WHERE seq=11) AS x11_duration_min,
           max(surgeon) FILTER (WHERE seq=11) AS x11_surgeon,
           max(assistant1) FILTER (WHERE seq=11) AS x11_assistant1,
           max(assistant2) FILTER (WHERE seq=11) AS x11_assistant2,
           max(incision_healing) FILTER (WHERE seq=11) AS x11_incision_healing,
           max(anesthesia) FILTER (WHERE seq=11) AS x11_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=11) AS x11_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=11) AS x11_anesthetist,
           max(oper_code) FILTER (WHERE seq=12) AS x12_oper_code,
           max(oper_name) FILTER (WHERE seq=12) AS x12_oper_name,
           max(oper_date) FILTER (WHERE seq=12) AS x12_oper_date,
           max(oper_level) FILTER (WHERE seq=12) AS x12_oper_level,
           max(duration_min) FILTER (WHERE seq=12) AS x12_duration_min,
           max(surgeon) FILTER (WHERE seq=12) AS x12_surgeon,
           max(assistant1) FILTER (WHERE seq=12) AS x12_assistant1,
           max(assistant2) FILTER (WHERE seq=12) AS x12_assistant2,
           max(incision_healing) FILTER (WHERE seq=12) AS x12_incision_healing,
           max(anesthesia) FILTER (WHERE seq=12) AS x12_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=12) AS x12_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=12) AS x12_anesthetist,
           max(oper_code) FILTER (WHERE seq=13) AS x13_oper_code,
           max(oper_name) FILTER (WHERE seq=13) AS x13_oper_name,
           max(oper_date) FILTER (WHERE seq=13) AS x13_oper_date,
           max(oper_level) FILTER (WHERE seq=13) AS x13_oper_level,
           max(duration_min) FILTER (WHERE seq=13) AS x13_duration_min,
           max(surgeon) FILTER (WHERE seq=13) AS x13_surgeon,
           max(assistant1) FILTER (WHERE seq=13) AS x13_assistant1,
           max(assistant2) FILTER (WHERE seq=13) AS x13_assistant2,
           max(incision_healing) FILTER (WHERE seq=13) AS x13_incision_healing,
           max(anesthesia) FILTER (WHERE seq=13) AS x13_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=13) AS x13_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=13) AS x13_anesthetist,
           max(oper_code) FILTER (WHERE seq=14) AS x14_oper_code,
           max(oper_name) FILTER (WHERE seq=14) AS x14_oper_name,
           max(oper_date) FILTER (WHERE seq=14) AS x14_oper_date,
           max(oper_level) FILTER (WHERE seq=14) AS x14_oper_level,
           max(duration_min) FILTER (WHERE seq=14) AS x14_duration_min,
           max(surgeon) FILTER (WHERE seq=14) AS x14_surgeon,
           max(assistant1) FILTER (WHERE seq=14) AS x14_assistant1,
           max(assistant2) FILTER (WHERE seq=14) AS x14_assistant2,
           max(incision_healing) FILTER (WHERE seq=14) AS x14_incision_healing,
           max(anesthesia) FILTER (WHERE seq=14) AS x14_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=14) AS x14_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=14) AS x14_anesthetist,
           max(oper_code) FILTER (WHERE seq=15) AS x15_oper_code,
           max(oper_name) FILTER (WHERE seq=15) AS x15_oper_name,
           max(oper_date) FILTER (WHERE seq=15) AS x15_oper_date,
           max(oper_level) FILTER (WHERE seq=15) AS x15_oper_level,
           max(duration_min) FILTER (WHERE seq=15) AS x15_duration_min,
           max(surgeon) FILTER (WHERE seq=15) AS x15_surgeon,
           max(assistant1) FILTER (WHERE seq=15) AS x15_assistant1,
           max(assistant2) FILTER (WHERE seq=15) AS x15_assistant2,
           max(incision_healing) FILTER (WHERE seq=15) AS x15_incision_healing,
           max(anesthesia) FILTER (WHERE seq=15) AS x15_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=15) AS x15_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=15) AS x15_anesthetist,
           max(oper_code) FILTER (WHERE seq=16) AS x16_oper_code,
           max(oper_name) FILTER (WHERE seq=16) AS x16_oper_name,
           max(oper_date) FILTER (WHERE seq=16) AS x16_oper_date,
           max(oper_level) FILTER (WHERE seq=16) AS x16_oper_level,
           max(duration_min) FILTER (WHERE seq=16) AS x16_duration_min,
           max(surgeon) FILTER (WHERE seq=16) AS x16_surgeon,
           max(assistant1) FILTER (WHERE seq=16) AS x16_assistant1,
           max(assistant2) FILTER (WHERE seq=16) AS x16_assistant2,
           max(incision_healing) FILTER (WHERE seq=16) AS x16_incision_healing,
           max(anesthesia) FILTER (WHERE seq=16) AS x16_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=16) AS x16_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=16) AS x16_anesthetist,
           max(oper_code) FILTER (WHERE seq=17) AS x17_oper_code,
           max(oper_name) FILTER (WHERE seq=17) AS x17_oper_name,
           max(oper_date) FILTER (WHERE seq=17) AS x17_oper_date,
           max(oper_level) FILTER (WHERE seq=17) AS x17_oper_level,
           max(duration_min) FILTER (WHERE seq=17) AS x17_duration_min,
           max(surgeon) FILTER (WHERE seq=17) AS x17_surgeon,
           max(assistant1) FILTER (WHERE seq=17) AS x17_assistant1,
           max(assistant2) FILTER (WHERE seq=17) AS x17_assistant2,
           max(incision_healing) FILTER (WHERE seq=17) AS x17_incision_healing,
           max(anesthesia) FILTER (WHERE seq=17) AS x17_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=17) AS x17_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=17) AS x17_anesthetist,
           max(oper_code) FILTER (WHERE seq=18) AS x18_oper_code,
           max(oper_name) FILTER (WHERE seq=18) AS x18_oper_name,
           max(oper_date) FILTER (WHERE seq=18) AS x18_oper_date,
           max(oper_level) FILTER (WHERE seq=18) AS x18_oper_level,
           max(duration_min) FILTER (WHERE seq=18) AS x18_duration_min,
           max(surgeon) FILTER (WHERE seq=18) AS x18_surgeon,
           max(assistant1) FILTER (WHERE seq=18) AS x18_assistant1,
           max(assistant2) FILTER (WHERE seq=18) AS x18_assistant2,
           max(incision_healing) FILTER (WHERE seq=18) AS x18_incision_healing,
           max(anesthesia) FILTER (WHERE seq=18) AS x18_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=18) AS x18_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=18) AS x18_anesthetist,
           max(oper_code) FILTER (WHERE seq=19) AS x19_oper_code,
           max(oper_name) FILTER (WHERE seq=19) AS x19_oper_name,
           max(oper_date) FILTER (WHERE seq=19) AS x19_oper_date,
           max(oper_level) FILTER (WHERE seq=19) AS x19_oper_level,
           max(duration_min) FILTER (WHERE seq=19) AS x19_duration_min,
           max(surgeon) FILTER (WHERE seq=19) AS x19_surgeon,
           max(assistant1) FILTER (WHERE seq=19) AS x19_assistant1,
           max(assistant2) FILTER (WHERE seq=19) AS x19_assistant2,
           max(incision_healing) FILTER (WHERE seq=19) AS x19_incision_healing,
           max(anesthesia) FILTER (WHERE seq=19) AS x19_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=19) AS x19_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=19) AS x19_anesthetist,
           max(oper_code) FILTER (WHERE seq=20) AS x20_oper_code,
           max(oper_name) FILTER (WHERE seq=20) AS x20_oper_name,
           max(oper_date) FILTER (WHERE seq=20) AS x20_oper_date,
           max(oper_level) FILTER (WHERE seq=20) AS x20_oper_level,
           max(duration_min) FILTER (WHERE seq=20) AS x20_duration_min,
           max(surgeon) FILTER (WHERE seq=20) AS x20_surgeon,
           max(assistant1) FILTER (WHERE seq=20) AS x20_assistant1,
           max(assistant2) FILTER (WHERE seq=20) AS x20_assistant2,
           max(incision_healing) FILTER (WHERE seq=20) AS x20_incision_healing,
           max(anesthesia) FILTER (WHERE seq=20) AS x20_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=20) AS x20_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=20) AS x20_anesthetist,
           max(oper_code) FILTER (WHERE seq=21) AS x21_oper_code,
           max(oper_name) FILTER (WHERE seq=21) AS x21_oper_name,
           max(oper_date) FILTER (WHERE seq=21) AS x21_oper_date,
           max(oper_level) FILTER (WHERE seq=21) AS x21_oper_level,
           max(duration_min) FILTER (WHERE seq=21) AS x21_duration_min,
           max(surgeon) FILTER (WHERE seq=21) AS x21_surgeon,
           max(assistant1) FILTER (WHERE seq=21) AS x21_assistant1,
           max(assistant2) FILTER (WHERE seq=21) AS x21_assistant2,
           max(incision_healing) FILTER (WHERE seq=21) AS x21_incision_healing,
           max(anesthesia) FILTER (WHERE seq=21) AS x21_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=21) AS x21_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=21) AS x21_anesthetist,
           max(oper_code) FILTER (WHERE seq=22) AS x22_oper_code,
           max(oper_name) FILTER (WHERE seq=22) AS x22_oper_name,
           max(oper_date) FILTER (WHERE seq=22) AS x22_oper_date,
           max(oper_level) FILTER (WHERE seq=22) AS x22_oper_level,
           max(duration_min) FILTER (WHERE seq=22) AS x22_duration_min,
           max(surgeon) FILTER (WHERE seq=22) AS x22_surgeon,
           max(assistant1) FILTER (WHERE seq=22) AS x22_assistant1,
           max(assistant2) FILTER (WHERE seq=22) AS x22_assistant2,
           max(incision_healing) FILTER (WHERE seq=22) AS x22_incision_healing,
           max(anesthesia) FILTER (WHERE seq=22) AS x22_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=22) AS x22_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=22) AS x22_anesthetist,
           max(oper_code) FILTER (WHERE seq=23) AS x23_oper_code,
           max(oper_name) FILTER (WHERE seq=23) AS x23_oper_name,
           max(oper_date) FILTER (WHERE seq=23) AS x23_oper_date,
           max(oper_level) FILTER (WHERE seq=23) AS x23_oper_level,
           max(duration_min) FILTER (WHERE seq=23) AS x23_duration_min,
           max(surgeon) FILTER (WHERE seq=23) AS x23_surgeon,
           max(assistant1) FILTER (WHERE seq=23) AS x23_assistant1,
           max(assistant2) FILTER (WHERE seq=23) AS x23_assistant2,
           max(incision_healing) FILTER (WHERE seq=23) AS x23_incision_healing,
           max(anesthesia) FILTER (WHERE seq=23) AS x23_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=23) AS x23_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=23) AS x23_anesthetist,
           max(oper_code) FILTER (WHERE seq=24) AS x24_oper_code,
           max(oper_name) FILTER (WHERE seq=24) AS x24_oper_name,
           max(oper_date) FILTER (WHERE seq=24) AS x24_oper_date,
           max(oper_level) FILTER (WHERE seq=24) AS x24_oper_level,
           max(duration_min) FILTER (WHERE seq=24) AS x24_duration_min,
           max(surgeon) FILTER (WHERE seq=24) AS x24_surgeon,
           max(assistant1) FILTER (WHERE seq=24) AS x24_assistant1,
           max(assistant2) FILTER (WHERE seq=24) AS x24_assistant2,
           max(incision_healing) FILTER (WHERE seq=24) AS x24_incision_healing,
           max(anesthesia) FILTER (WHERE seq=24) AS x24_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=24) AS x24_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=24) AS x24_anesthetist,
           max(oper_code) FILTER (WHERE seq=25) AS x25_oper_code,
           max(oper_name) FILTER (WHERE seq=25) AS x25_oper_name,
           max(oper_date) FILTER (WHERE seq=25) AS x25_oper_date,
           max(oper_level) FILTER (WHERE seq=25) AS x25_oper_level,
           max(duration_min) FILTER (WHERE seq=25) AS x25_duration_min,
           max(surgeon) FILTER (WHERE seq=25) AS x25_surgeon,
           max(assistant1) FILTER (WHERE seq=25) AS x25_assistant1,
           max(assistant2) FILTER (WHERE seq=25) AS x25_assistant2,
           max(incision_healing) FILTER (WHERE seq=25) AS x25_incision_healing,
           max(anesthesia) FILTER (WHERE seq=25) AS x25_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=25) AS x25_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=25) AS x25_anesthetist,
           max(oper_code) FILTER (WHERE seq=26) AS x26_oper_code,
           max(oper_name) FILTER (WHERE seq=26) AS x26_oper_name,
           max(oper_date) FILTER (WHERE seq=26) AS x26_oper_date,
           max(oper_level) FILTER (WHERE seq=26) AS x26_oper_level,
           max(duration_min) FILTER (WHERE seq=26) AS x26_duration_min,
           max(surgeon) FILTER (WHERE seq=26) AS x26_surgeon,
           max(assistant1) FILTER (WHERE seq=26) AS x26_assistant1,
           max(assistant2) FILTER (WHERE seq=26) AS x26_assistant2,
           max(incision_healing) FILTER (WHERE seq=26) AS x26_incision_healing,
           max(anesthesia) FILTER (WHERE seq=26) AS x26_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=26) AS x26_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=26) AS x26_anesthetist,
           max(oper_code) FILTER (WHERE seq=27) AS x27_oper_code,
           max(oper_name) FILTER (WHERE seq=27) AS x27_oper_name,
           max(oper_date) FILTER (WHERE seq=27) AS x27_oper_date,
           max(oper_level) FILTER (WHERE seq=27) AS x27_oper_level,
           max(duration_min) FILTER (WHERE seq=27) AS x27_duration_min,
           max(surgeon) FILTER (WHERE seq=27) AS x27_surgeon,
           max(assistant1) FILTER (WHERE seq=27) AS x27_assistant1,
           max(assistant2) FILTER (WHERE seq=27) AS x27_assistant2,
           max(incision_healing) FILTER (WHERE seq=27) AS x27_incision_healing,
           max(anesthesia) FILTER (WHERE seq=27) AS x27_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=27) AS x27_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=27) AS x27_anesthetist,
           max(oper_code) FILTER (WHERE seq=28) AS x28_oper_code,
           max(oper_name) FILTER (WHERE seq=28) AS x28_oper_name,
           max(oper_date) FILTER (WHERE seq=28) AS x28_oper_date,
           max(oper_level) FILTER (WHERE seq=28) AS x28_oper_level,
           max(duration_min) FILTER (WHERE seq=28) AS x28_duration_min,
           max(surgeon) FILTER (WHERE seq=28) AS x28_surgeon,
           max(assistant1) FILTER (WHERE seq=28) AS x28_assistant1,
           max(assistant2) FILTER (WHERE seq=28) AS x28_assistant2,
           max(incision_healing) FILTER (WHERE seq=28) AS x28_incision_healing,
           max(anesthesia) FILTER (WHERE seq=28) AS x28_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=28) AS x28_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=28) AS x28_anesthetist,
           max(oper_code) FILTER (WHERE seq=29) AS x29_oper_code,
           max(oper_name) FILTER (WHERE seq=29) AS x29_oper_name,
           max(oper_date) FILTER (WHERE seq=29) AS x29_oper_date,
           max(oper_level) FILTER (WHERE seq=29) AS x29_oper_level,
           max(duration_min) FILTER (WHERE seq=29) AS x29_duration_min,
           max(surgeon) FILTER (WHERE seq=29) AS x29_surgeon,
           max(assistant1) FILTER (WHERE seq=29) AS x29_assistant1,
           max(assistant2) FILTER (WHERE seq=29) AS x29_assistant2,
           max(incision_healing) FILTER (WHERE seq=29) AS x29_incision_healing,
           max(anesthesia) FILTER (WHERE seq=29) AS x29_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=29) AS x29_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=29) AS x29_anesthetist,
           max(oper_code) FILTER (WHERE seq=30) AS x30_oper_code,
           max(oper_name) FILTER (WHERE seq=30) AS x30_oper_name,
           max(oper_date) FILTER (WHERE seq=30) AS x30_oper_date,
           max(oper_level) FILTER (WHERE seq=30) AS x30_oper_level,
           max(duration_min) FILTER (WHERE seq=30) AS x30_duration_min,
           max(surgeon) FILTER (WHERE seq=30) AS x30_surgeon,
           max(assistant1) FILTER (WHERE seq=30) AS x30_assistant1,
           max(assistant2) FILTER (WHERE seq=30) AS x30_assistant2,
           max(incision_healing) FILTER (WHERE seq=30) AS x30_incision_healing,
           max(anesthesia) FILTER (WHERE seq=30) AS x30_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=30) AS x30_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=30) AS x30_anesthetist,
           max(oper_code) FILTER (WHERE seq=31) AS x31_oper_code,
           max(oper_name) FILTER (WHERE seq=31) AS x31_oper_name,
           max(oper_date) FILTER (WHERE seq=31) AS x31_oper_date,
           max(oper_level) FILTER (WHERE seq=31) AS x31_oper_level,
           max(duration_min) FILTER (WHERE seq=31) AS x31_duration_min,
           max(surgeon) FILTER (WHERE seq=31) AS x31_surgeon,
           max(assistant1) FILTER (WHERE seq=31) AS x31_assistant1,
           max(assistant2) FILTER (WHERE seq=31) AS x31_assistant2,
           max(incision_healing) FILTER (WHERE seq=31) AS x31_incision_healing,
           max(anesthesia) FILTER (WHERE seq=31) AS x31_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=31) AS x31_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=31) AS x31_anesthetist,
           max(oper_code) FILTER (WHERE seq=32) AS x32_oper_code,
           max(oper_name) FILTER (WHERE seq=32) AS x32_oper_name,
           max(oper_date) FILTER (WHERE seq=32) AS x32_oper_date,
           max(oper_level) FILTER (WHERE seq=32) AS x32_oper_level,
           max(duration_min) FILTER (WHERE seq=32) AS x32_duration_min,
           max(surgeon) FILTER (WHERE seq=32) AS x32_surgeon,
           max(assistant1) FILTER (WHERE seq=32) AS x32_assistant1,
           max(assistant2) FILTER (WHERE seq=32) AS x32_assistant2,
           max(incision_healing) FILTER (WHERE seq=32) AS x32_incision_healing,
           max(anesthesia) FILTER (WHERE seq=32) AS x32_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=32) AS x32_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=32) AS x32_anesthetist,
           max(oper_code) FILTER (WHERE seq=33) AS x33_oper_code,
           max(oper_name) FILTER (WHERE seq=33) AS x33_oper_name,
           max(oper_date) FILTER (WHERE seq=33) AS x33_oper_date,
           max(oper_level) FILTER (WHERE seq=33) AS x33_oper_level,
           max(duration_min) FILTER (WHERE seq=33) AS x33_duration_min,
           max(surgeon) FILTER (WHERE seq=33) AS x33_surgeon,
           max(assistant1) FILTER (WHERE seq=33) AS x33_assistant1,
           max(assistant2) FILTER (WHERE seq=33) AS x33_assistant2,
           max(incision_healing) FILTER (WHERE seq=33) AS x33_incision_healing,
           max(anesthesia) FILTER (WHERE seq=33) AS x33_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=33) AS x33_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=33) AS x33_anesthetist,
           max(oper_code) FILTER (WHERE seq=34) AS x34_oper_code,
           max(oper_name) FILTER (WHERE seq=34) AS x34_oper_name,
           max(oper_date) FILTER (WHERE seq=34) AS x34_oper_date,
           max(oper_level) FILTER (WHERE seq=34) AS x34_oper_level,
           max(duration_min) FILTER (WHERE seq=34) AS x34_duration_min,
           max(surgeon) FILTER (WHERE seq=34) AS x34_surgeon,
           max(assistant1) FILTER (WHERE seq=34) AS x34_assistant1,
           max(assistant2) FILTER (WHERE seq=34) AS x34_assistant2,
           max(incision_healing) FILTER (WHERE seq=34) AS x34_incision_healing,
           max(anesthesia) FILTER (WHERE seq=34) AS x34_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=34) AS x34_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=34) AS x34_anesthetist,
           max(oper_code) FILTER (WHERE seq=35) AS x35_oper_code,
           max(oper_name) FILTER (WHERE seq=35) AS x35_oper_name,
           max(oper_date) FILTER (WHERE seq=35) AS x35_oper_date,
           max(oper_level) FILTER (WHERE seq=35) AS x35_oper_level,
           max(duration_min) FILTER (WHERE seq=35) AS x35_duration_min,
           max(surgeon) FILTER (WHERE seq=35) AS x35_surgeon,
           max(assistant1) FILTER (WHERE seq=35) AS x35_assistant1,
           max(assistant2) FILTER (WHERE seq=35) AS x35_assistant2,
           max(incision_healing) FILTER (WHERE seq=35) AS x35_incision_healing,
           max(anesthesia) FILTER (WHERE seq=35) AS x35_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=35) AS x35_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=35) AS x35_anesthetist,
           max(oper_code) FILTER (WHERE seq=36) AS x36_oper_code,
           max(oper_name) FILTER (WHERE seq=36) AS x36_oper_name,
           max(oper_date) FILTER (WHERE seq=36) AS x36_oper_date,
           max(oper_level) FILTER (WHERE seq=36) AS x36_oper_level,
           max(duration_min) FILTER (WHERE seq=36) AS x36_duration_min,
           max(surgeon) FILTER (WHERE seq=36) AS x36_surgeon,
           max(assistant1) FILTER (WHERE seq=36) AS x36_assistant1,
           max(assistant2) FILTER (WHERE seq=36) AS x36_assistant2,
           max(incision_healing) FILTER (WHERE seq=36) AS x36_incision_healing,
           max(anesthesia) FILTER (WHERE seq=36) AS x36_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=36) AS x36_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=36) AS x36_anesthetist,
           max(oper_code) FILTER (WHERE seq=37) AS x37_oper_code,
           max(oper_name) FILTER (WHERE seq=37) AS x37_oper_name,
           max(oper_date) FILTER (WHERE seq=37) AS x37_oper_date,
           max(oper_level) FILTER (WHERE seq=37) AS x37_oper_level,
           max(duration_min) FILTER (WHERE seq=37) AS x37_duration_min,
           max(surgeon) FILTER (WHERE seq=37) AS x37_surgeon,
           max(assistant1) FILTER (WHERE seq=37) AS x37_assistant1,
           max(assistant2) FILTER (WHERE seq=37) AS x37_assistant2,
           max(incision_healing) FILTER (WHERE seq=37) AS x37_incision_healing,
           max(anesthesia) FILTER (WHERE seq=37) AS x37_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=37) AS x37_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=37) AS x37_anesthetist,
           max(oper_code) FILTER (WHERE seq=38) AS x38_oper_code,
           max(oper_name) FILTER (WHERE seq=38) AS x38_oper_name,
           max(oper_date) FILTER (WHERE seq=38) AS x38_oper_date,
           max(oper_level) FILTER (WHERE seq=38) AS x38_oper_level,
           max(duration_min) FILTER (WHERE seq=38) AS x38_duration_min,
           max(surgeon) FILTER (WHERE seq=38) AS x38_surgeon,
           max(assistant1) FILTER (WHERE seq=38) AS x38_assistant1,
           max(assistant2) FILTER (WHERE seq=38) AS x38_assistant2,
           max(incision_healing) FILTER (WHERE seq=38) AS x38_incision_healing,
           max(anesthesia) FILTER (WHERE seq=38) AS x38_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=38) AS x38_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=38) AS x38_anesthetist,
           max(oper_code) FILTER (WHERE seq=39) AS x39_oper_code,
           max(oper_name) FILTER (WHERE seq=39) AS x39_oper_name,
           max(oper_date) FILTER (WHERE seq=39) AS x39_oper_date,
           max(oper_level) FILTER (WHERE seq=39) AS x39_oper_level,
           max(duration_min) FILTER (WHERE seq=39) AS x39_duration_min,
           max(surgeon) FILTER (WHERE seq=39) AS x39_surgeon,
           max(assistant1) FILTER (WHERE seq=39) AS x39_assistant1,
           max(assistant2) FILTER (WHERE seq=39) AS x39_assistant2,
           max(incision_healing) FILTER (WHERE seq=39) AS x39_incision_healing,
           max(anesthesia) FILTER (WHERE seq=39) AS x39_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=39) AS x39_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=39) AS x39_anesthetist,
           max(oper_code) FILTER (WHERE seq=40) AS x40_oper_code,
           max(oper_name) FILTER (WHERE seq=40) AS x40_oper_name,
           max(oper_date) FILTER (WHERE seq=40) AS x40_oper_date,
           max(oper_level) FILTER (WHERE seq=40) AS x40_oper_level,
           max(duration_min) FILTER (WHERE seq=40) AS x40_duration_min,
           max(surgeon) FILTER (WHERE seq=40) AS x40_surgeon,
           max(assistant1) FILTER (WHERE seq=40) AS x40_assistant1,
           max(assistant2) FILTER (WHERE seq=40) AS x40_assistant2,
           max(incision_healing) FILTER (WHERE seq=40) AS x40_incision_healing,
           max(anesthesia) FILTER (WHERE seq=40) AS x40_anesthesia,
           max(anesthesia_grade) FILTER (WHERE seq=40) AS x40_anesthesia_grade,
           max(anesthetist) FILTER (WHERE seq=40) AS x40_anesthetist
    FROM drg.t_drg_oper WHERE oper_type=2 AND COALESCE(is_deleted,0)=0
    GROUP BY mr_id
) oo ON oo.mr_id = mr.id
LEFT JOIN (
    SELECT mr_id,
           max(amount) FILTER (WHERE fee_code='01') AS f_01,
           max(amount) FILTER (WHERE fee_code='02') AS f_02,
           max(amount) FILTER (WHERE fee_code='03') AS f_03,
           max(amount) FILTER (WHERE fee_code='04') AS f_04,
           max(amount) FILTER (WHERE fee_code='05') AS f_05,
           max(amount) FILTER (WHERE fee_code='06') AS f_06,
           max(amount) FILTER (WHERE fee_code='07') AS f_07,
           max(amount) FILTER (WHERE fee_code='08') AS f_08,
           max(amount) FILTER (WHERE fee_code='09') AS f_09,
           max(amount) FILTER (WHERE fee_code='09a') AS f_09a,
           max(amount) FILTER (WHERE fee_code='10') AS f_10,
           max(amount) FILTER (WHERE fee_code='10a') AS f_10a,
           max(amount) FILTER (WHERE fee_code='10b') AS f_10b,
           max(amount) FILTER (WHERE fee_code='11') AS f_11,
           max(amount) FILTER (WHERE fee_code='12') AS f_12,
           max(amount) FILTER (WHERE fee_code='13') AS f_13,
           max(amount) FILTER (WHERE fee_code='13a') AS f_13a,
           max(amount) FILTER (WHERE fee_code='14') AS f_14,
           max(amount) FILTER (WHERE fee_code='15') AS f_15,
           max(amount) FILTER (WHERE fee_code='16') AS f_16,
           max(amount) FILTER (WHERE fee_code='17') AS f_17,
           max(amount) FILTER (WHERE fee_code='18') AS f_18,
           max(amount) FILTER (WHERE fee_code='19') AS f_19,
           max(amount) FILTER (WHERE fee_code='20') AS f_20,
           max(amount) FILTER (WHERE fee_code='21') AS f_21,
           max(amount) FILTER (WHERE fee_code='22') AS f_22,
           max(amount) FILTER (WHERE fee_code='23') AS f_23,
           max(amount) FILTER (WHERE fee_code='24') AS f_24
    FROM drg.t_drg_fee WHERE COALESCE(is_deleted,0)=0
    GROUP BY mr_id
) f ON f.mr_id = mr.id;

-- 重建 medical_record_fact：数据源改读 v_drg_mr_wide（列名/类型/守卫与 V1 原版一致）
CREATE OR REPLACE VIEW drg.medical_record_fact AS
 SELECT v.id,
    v."出院科别" AS dept_code,
    COALESCE(d.dept_name, ('科室'::text || v."出院科别")::character varying)::character varying(128) AS dept_name,
    to_date(v."出院时间", 'YYYY/MM/DD'::text) AS discharge_date,
    to_char(to_date(v."出院时间", 'YYYY/MM/DD'::text)::timestamp with time zone, 'YYYY-MM'::text) AS month_key,
        CASE
            WHEN v."实际住院（天）" ~ '^[0-9]+(\.[0-9]+)?$'::text THEN v."实际住院（天）"::numeric
            ELSE NULL::numeric
        END AS los_days,
        CASE
            WHEN v."住院总费用" ~ '^[0-9]+(\.[0-9]+)?$'::text THEN v."住院总费用"::numeric
            ELSE NULL::numeric
        END AS total_cost,
        CASE
            WHEN v."住院总费用其中自付金额" ~ '^[0-9]+(\.[0-9]+)?$'::text THEN v."住院总费用其中自付金额"::numeric
            ELSE NULL::numeric
        END AS self_pay,
    v."离院方式" AS discharge_way,
    v."离院方式" = '5'::text AS is_death,
    v."离院方式" = '4'::text AS is_noncompliant,
    NULLIF(v."出院主要诊断编码", ''::text) AS dx_code,
    NULLIF(v."出院主要诊断名称", ''::text) AS dx_name,
    NULLIF(v."主要手术操作名称", ''::text) AS surgery_name,
    NULLIF(v."主要手术操作编码", ''::text) AS surgery_code,
    NULLIF(v."主要手术操作级别", '-'::text) AS surgery_level,
    COALESCE(v."主要手术操作级别", '-'::text) <> '-'::text AS has_surgery,
    NULLIF(v."医疗付费方式", ''::text) AS pay_way,
    NULLIF(v."入院途径", ''::text) AS admission_way,
    NULLIF(v."年龄（岁）", ''::text) AS age,
    NULLIF(v."性别", ''::text) AS gender,
    NULLIF(v."病案质量", ''::text) AS record_quality,
    NULLIF(v."是否为日间手术", ''::text) AS day_surgery
   FROM drg.v_drg_mr_wide v
     LEFT JOIN drg.t_drg_dept_dict d ON d.dept_code::text = v."出院科别" AND d.is_deleted = 0
  WHERE v."出院时间" ~ '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'::text;

-- 主表删除被拆走的宽列（680 列）
ALTER TABLE drg.t_drg_mr
    DROP COLUMN "出院其他诊断名称6",
    DROP COLUMN "其他手术操作名称40",
    DROP COLUMN "其他手术操作麻醉医师26",
    DROP COLUMN "其他手术操作麻醉方式25",
    DROP COLUMN "出院其他诊断编码10",
    DROP COLUMN "其他手术操作术者24",
    DROP COLUMN "其他手术操作日期10",
    DROP COLUMN "其他手术操作编码16",
    DROP COLUMN "其他手术持续时间23",
    DROP COLUMN "其他手术操作日期6",
    DROP COLUMN "其他手术操作名称29",
    DROP COLUMN "其他手术操作切口愈合等级32",
    DROP COLUMN "其他手术操作编码18",
    DROP COLUMN "其他手术操作麻醉医师10",
    DROP COLUMN "其他手术操作级别5",
    DROP COLUMN "其他手术操作术者39",
    DROP COLUMN "其他手术操作切口愈合等级36",
    DROP COLUMN "其他手术持续时间15",
    DROP COLUMN "其他手术操作日期9",
    DROP COLUMN "出院其他诊断名称14",
    DROP COLUMN "其他手术操作切口愈合等级5",
    DROP COLUMN "其他手术操作日期26",
    DROP COLUMN "其他手术操作级别6",
    DROP COLUMN "其他手术操作Ⅰ助32",
    DROP COLUMN "其他手术操作编码19",
    DROP COLUMN "出院其他诊断名称24",
    DROP COLUMN "其他手术操作Ⅰ助13",
    DROP COLUMN "其他手术操作编码11",
    DROP COLUMN "其他手术持续时间22",
    DROP COLUMN "其他手术操作级别32",
    DROP COLUMN "其他手术操作麻醉方式39",
    DROP COLUMN "出院其他诊断名称31",
    DROP COLUMN "其他手术持续时间21",
    DROP COLUMN "7.影像学诊断费",
    DROP COLUMN "其他手术操作名称28",
    DROP COLUMN "出院其他诊断入院病情29",
    DROP COLUMN "其他手术操作编码34",
    DROP COLUMN "其他手术操作麻醉方式18",
    DROP COLUMN "其他手术麻醉分级5",
    DROP COLUMN "其他手术操作Ⅱ助14",
    DROP COLUMN "其他手术操作麻醉方式3",
    DROP COLUMN "出院其他诊断编码32",
    DROP COLUMN "其他手术操作编码4",
    DROP COLUMN "其他手术操作Ⅰ助31",
    DROP COLUMN "其他手术操作切口愈合等级18",
    DROP COLUMN "其他诊断出院情况3",
    DROP COLUMN "出院其他诊断名称15",
    DROP COLUMN "其他手术麻醉分级24",
    DROP COLUMN "其他手术操作编码2",
    DROP COLUMN "其他手术操作麻醉方式27",
    DROP COLUMN "出院其他诊断名称5",
    DROP COLUMN "6.实验室诊断费",
    DROP COLUMN "其他诊断出院情况17",
    DROP COLUMN "其他手术操作Ⅱ助31",
    DROP COLUMN "其他手术操作术者27",
    DROP COLUMN "11.康复费",
    DROP COLUMN "主要手术操作Ⅱ助",
    DROP COLUMN "其他手术持续时间17",
    DROP COLUMN "其他手术麻醉分级2",
    DROP COLUMN "其他手术操作级别14",
    DROP COLUMN "其他手术操作编码7",
    DROP COLUMN "其他手术操作麻醉方式22",
    DROP COLUMN "其他手术操作名称38",
    DROP COLUMN "其他手术操作编码14",
    DROP COLUMN "其他手术操作切口愈合等级25",
    DROP COLUMN "其他诊断出院情况6",
    DROP COLUMN "其他手术麻醉分级11",
    DROP COLUMN "其他手术操作麻醉医师6",
    DROP COLUMN "主要手术操作术者",
    DROP COLUMN "其他手术操作Ⅱ助12",
    DROP COLUMN "主要手术操作编码",
    DROP COLUMN "其他手术持续时间11",
    DROP COLUMN "出院其他诊断入院病情1",
    DROP COLUMN "其他手术麻醉分级33",
    DROP COLUMN "其他手术操作切口愈合等级8",
    DROP COLUMN "出院其他诊断编码7",
    DROP COLUMN "出院其他诊断入院病情19",
    DROP COLUMN "其他手术麻醉分级6",
    DROP COLUMN "其他手术操作切口愈合等级12",
    DROP COLUMN "其他手术操作编码20",
    DROP COLUMN "出院其他诊断编码22",
    DROP COLUMN "出院其他诊断编码9",
    DROP COLUMN "其他手术操作日期36",
    DROP COLUMN "其他手术操作麻醉方式21",
    DROP COLUMN "其他手术操作麻醉医师4",
    DROP COLUMN "其他手术操作术者31",
    DROP COLUMN "出院其他诊断入院病情9",
    DROP COLUMN "出院其他诊断编码34",
    DROP COLUMN "其他手术操作麻醉方式29",
    DROP COLUMN "其他手术持续时间28",
    DROP COLUMN "其他手术操作名称13",
    DROP COLUMN "出院其他诊断名称32",
    DROP COLUMN "出院其他诊断入院病情8",
    DROP COLUMN "其他手术操作Ⅱ助7",
    DROP COLUMN "其他手术操作名称23",
    DROP COLUMN "其他手术麻醉分级29",
    DROP COLUMN "其他诊断出院情况2",
    DROP COLUMN "其他手术操作术者4",
    DROP COLUMN "其他手术操作切口愈合等级31",
    DROP COLUMN "其他手术操作日期38",
    DROP COLUMN "其他诊断出院情况33",
    DROP COLUMN "其他手术操作Ⅰ助23",
    DROP COLUMN "其他手术操作级别11",
    DROP COLUMN "其他手术操作名称16",
    DROP COLUMN "其他手术操作麻醉医师27",
    DROP COLUMN "其他手术操作级别40",
    DROP COLUMN "出院其他诊断编码31",
    DROP COLUMN "其他手术操作编码3",
    DROP COLUMN "其他手术持续时间6",
    DROP COLUMN "出院其他诊断入院病情30",
    DROP COLUMN "其他手术麻醉分级36",
    DROP COLUMN "其他手术操作编码15",
    DROP COLUMN "出院其他诊断名称19",
    DROP COLUMN "其他手术操作日期23",
    DROP COLUMN "其他手术操作麻醉方式4",
    DROP COLUMN "其他手术持续时间9",
    DROP COLUMN "主要手术持续时间",
    DROP COLUMN "其他手术操作名称1",
    DROP COLUMN "其他手术操作切口愈合等级2",
    DROP COLUMN "出院其他诊断名称25",
    DROP COLUMN "其他手术麻醉分级26",
    DROP COLUMN "其他手术麻醉分级21",
    DROP COLUMN "其他手术麻醉分级34",
    DROP COLUMN "其他手术操作麻醉医师23",
    DROP COLUMN "其他手术操作切口愈合等级13",
    DROP COLUMN "其他手术操作编码33",
    DROP COLUMN "其他手术操作日期34",
    DROP COLUMN "出院其他诊断名称27",
    DROP COLUMN "其他手术操作级别1",
    DROP COLUMN "其他手术麻醉分级8",
    DROP COLUMN "出院其他诊断名称34",
    DROP COLUMN "其他手术操作术者23",
    DROP COLUMN "其他诊断出院情况9",
    DROP COLUMN "其他诊断出院情况11",
    DROP COLUMN "其他手术操作名称24",
    DROP COLUMN "其他手术操作麻醉方式6",
    DROP COLUMN "出院其他诊断编码14",
    DROP COLUMN "18.球蛋白类制品费",
    DROP COLUMN "出院其他诊断编码39",
    DROP COLUMN "其他手术操作麻醉医师15",
    DROP COLUMN "其他手术操作Ⅰ助40",
    DROP COLUMN "其他手术操作麻醉方式31",
    DROP COLUMN "其他手术操作级别33",
    DROP COLUMN "其他手术操作日期32",
    DROP COLUMN "其他手术持续时间14",
    DROP COLUMN "其他手术操作编码35",
    DROP COLUMN "出院其他诊断入院病情5",
    DROP COLUMN "其他手术操作Ⅰ助36",
    DROP COLUMN "其他手术持续时间20",
    DROP COLUMN "其他手术操作级别25",
    DROP COLUMN "出院其他诊断入院病情12",
    DROP COLUMN "出院其他诊断入院病情23",
    DROP COLUMN "1.一般医疗服务费",
    DROP COLUMN "其他手术操作切口愈合等级17",
    DROP COLUMN "其他手术麻醉分级3",
    DROP COLUMN "其他手术操作Ⅱ助5",
    DROP COLUMN "其他手术操作麻醉方式30",
    DROP COLUMN "其他手术操作级别17",
    DROP COLUMN "出院其他诊断入院病情31",
    DROP COLUMN "其他手术操作术者33",
    DROP COLUMN "出院其他诊断编码26",
    DROP COLUMN "出院其他诊断名称39",
    DROP COLUMN "其他手术持续时间4",
    DROP COLUMN "其他手术操作麻醉方式19",
    DROP COLUMN "其他手术操作Ⅱ助13",
    DROP COLUMN "出院其他诊断编码1",
    DROP COLUMN "其他手术操作日期24",
    DROP COLUMN "主要手术操作麻醉方式",
    DROP COLUMN "其他手术操作术者40",
    DROP COLUMN "19.凝血因子类制品费",
    DROP COLUMN "其他手术持续时间40",
    DROP COLUMN "其他手术操作Ⅰ助33",
    DROP COLUMN "其他手术操作Ⅱ助20",
    DROP COLUMN "其他手术操作Ⅱ助1",
    DROP COLUMN "其他手术操作名称26",
    DROP COLUMN "其他手术操作级别10",
    DROP COLUMN "其他手术操作日期14",
    DROP COLUMN "其他手术操作级别37",
    DROP COLUMN "出院其他诊断入院病情14",
    DROP COLUMN "其他手术操作级别24",
    DROP COLUMN "出院其他诊断编码17",
    DROP COLUMN "其他诊断出院情况25",
    DROP COLUMN "出院其他诊断编码38",
    DROP COLUMN "出院其他诊断编码40",
    DROP COLUMN "出院其他诊断编码8",
    DROP COLUMN "其他手术操作术者30",
    DROP COLUMN "其他手术麻醉分级31",
    DROP COLUMN "其他手术操作级别30",
    DROP COLUMN "其他手术操作级别3",
    DROP COLUMN "其他手术麻醉分级32",
    DROP COLUMN "主要手术操作Ⅰ助",
    DROP COLUMN "其他手术操作编码5",
    DROP COLUMN "其他手术操作术者6",
    DROP COLUMN "出院其他诊断编码18",
    DROP COLUMN "9.非手术治疗项目费",
    DROP COLUMN "出院其他诊断入院病情21",
    DROP COLUMN "其他手术麻醉分级10",
    DROP COLUMN "其他诊断出院情况38",
    DROP COLUMN "其他手术操作麻醉方式37",
    DROP COLUMN "其他手术操作名称4",
    DROP COLUMN "其他诊断出院情况21",
    DROP COLUMN "其他手术操作麻醉方式14",
    DROP COLUMN "其他手术操作Ⅰ助15",
    DROP COLUMN "出院其他诊断编码36",
    DROP COLUMN "8.临床诊断项目费",
    DROP COLUMN "出院其他诊断入院病情39",
    DROP COLUMN "其他手术操作麻醉方式15",
    DROP COLUMN "其他诊断出院情况16",
    DROP COLUMN "其他手术持续时间18",
    DROP COLUMN "其他手术操作名称6",
    DROP COLUMN "其他手术操作Ⅱ助25",
    DROP COLUMN "其他手术操作麻醉方式17",
    DROP COLUMN "其他手术操作麻醉方式20",
    DROP COLUMN "其他手术操作Ⅱ助37",
    DROP COLUMN "12.中医治疗费",
    DROP COLUMN "其他手术操作麻醉方式40",
    DROP COLUMN "出院其他诊断编码29",
    DROP COLUMN "其他手术操作日期16",
    DROP COLUMN "其他手术操作级别26",
    DROP COLUMN "出院其他诊断入院病情18",
    DROP COLUMN "其他手术操作麻醉方式24",
    DROP COLUMN "其他手术操作Ⅰ助27",
    DROP COLUMN "其他手术操作名称8",
    DROP COLUMN "其他诊断出院情况39",
    DROP COLUMN "其他手术操作麻醉医师8",
    DROP COLUMN "其他手术操作麻醉医师20",
    DROP COLUMN "其他手术操作切口愈合等级40",
    DROP COLUMN "其他诊断出院情况10",
    DROP COLUMN "其他手术作麻醉医师38",
    DROP COLUMN "其他手术操作日期22",
    DROP COLUMN "其他手术麻醉分级17",
    DROP COLUMN "其他手术操作Ⅰ助25",
    DROP COLUMN "其他手术操作麻醉方式36",
    DROP COLUMN "其他手术操作日期40",
    DROP COLUMN "其他手术麻醉分级13",
    DROP COLUMN "出院其他诊断入院病情6",
    DROP COLUMN "其他手术操作日期35",
    DROP COLUMN "其他诊断出院情况26",
    DROP COLUMN "其他诊断出院情况20",
    DROP COLUMN "其他诊断出院情况15",
    DROP COLUMN "其他手术操作切口愈合等级24",
    DROP COLUMN "其他手术操作名称34",
    DROP COLUMN "其他手术操作切口愈合等级29",
    DROP COLUMN "其他手术持续时间35",
    DROP COLUMN "其他手术操作名称36",
    DROP COLUMN "出院其他诊断编码23",
    DROP COLUMN "出院其他诊断名称20",
    DROP COLUMN "其他手术操作麻醉医师19",
    DROP COLUMN "其他手术操作术者11",
    DROP COLUMN "其他手术操作Ⅱ助11",
    DROP COLUMN "其他诊断出院情况27",
    DROP COLUMN "其他手术操作切口愈合等级20",
    DROP COLUMN "其他手术操作编码23",
    DROP COLUMN "其他诊断出院情况30",
    DROP COLUMN "其他手术操作编码21",
    DROP COLUMN "其他手术操作Ⅱ助22",
    DROP COLUMN "其他手术操作Ⅱ助40",
    DROP COLUMN "出院其他诊断编码5",
    DROP COLUMN "其他手术操作麻醉方式33",
    DROP COLUMN "10.手术治疗费",
    DROP COLUMN "出院其他诊断名称21",
    DROP COLUMN "其他手术操作麻醉医师18",
    DROP COLUMN "其他手术操作Ⅱ助8",
    DROP COLUMN "其他手术持续时间39",
    DROP COLUMN "其他手术麻醉分级23",
    DROP COLUMN "其他手术操作编码22",
    DROP COLUMN "22.治疗用一次性医用材料费",
    DROP COLUMN "其他手术持续时间31",
    DROP COLUMN "其他手术麻醉分级16",
    DROP COLUMN "其他手术操作级别2",
    DROP COLUMN "其中：抗菌药物费",
    DROP COLUMN "其他诊断出院情况23",
    DROP COLUMN "其他手术操作日期31",
    DROP COLUMN "其他诊断出院情况4",
    DROP COLUMN "其他手术操作编码27",
    DROP COLUMN "其他手术操作Ⅰ助1",
    DROP COLUMN "其他手术操作术者29",
    DROP COLUMN "其他手术操作切口愈合等级15",
    DROP COLUMN "其他手术操作切口愈合等级9",
    DROP COLUMN "出院其他诊断编码24",
    DROP COLUMN "其他手术操作编码37",
    DROP COLUMN "其他手术操作麻醉方式28",
    DROP COLUMN "其他手术操作麻醉医师3",
    DROP COLUMN "其他手术持续时间32",
    DROP COLUMN "其他手术操作麻醉医师13",
    DROP COLUMN "其他手术操作日期28",
    DROP COLUMN "其他手术操作麻醉医师31",
    DROP COLUMN "其他手术持续时间26",
    DROP COLUMN "其他手术操作麻醉方式10",
    DROP COLUMN "其他手术麻醉分级37",
    DROP COLUMN "其他手术操作级别8",
    DROP COLUMN "其他手术持续时间33",
    DROP COLUMN "出院其他诊断名称3",
    DROP COLUMN "其他手术持续时间29",
    DROP COLUMN "其他手术操作麻醉方式2",
    DROP COLUMN "出院其他诊断编码3",
    DROP COLUMN "出院其他诊断编码2",
    DROP COLUMN "其他手术操作日期30",
    DROP COLUMN "出院其他诊断名称28",
    DROP COLUMN "其他手术操作Ⅰ助19",
    DROP COLUMN "17.白蛋白类制品费",
    DROP COLUMN "其他手术操作编码12",
    DROP COLUMN "其他手术操作日期8",
    DROP COLUMN "其他手术操作名称15",
    DROP COLUMN "其他手术持续时间38",
    DROP COLUMN "其他手术操作麻醉方式38",
    DROP COLUMN "其他手术操作术者37",
    DROP COLUMN "其他手术操作编码17",
    DROP COLUMN "其他手术操作切口愈合等级27",
    DROP COLUMN "其他手术操作切口愈合等级14",
    DROP COLUMN "出院其他诊断名称18",
    DROP COLUMN "出院其他诊断入院病情22",
    DROP COLUMN "其他手术操作术者25",
    DROP COLUMN "其他手术操作名称22",
    DROP COLUMN "其他手术操作术者26",
    DROP COLUMN "其他手术操作日期7",
    DROP COLUMN "其他手术操作麻醉医师40",
    DROP COLUMN "出院其他诊断名称11",
    DROP COLUMN "其他手术操作Ⅰ助35",
    DROP COLUMN "出院其他诊断入院病情40",
    DROP COLUMN "其他手术操作Ⅱ助17",
    DROP COLUMN "其他手术操作切口愈合等级1",
    DROP COLUMN "其他手术操作编码6",
    DROP COLUMN "出院其他诊断名称8",
    DROP COLUMN "其他手术操作术者35",
    DROP COLUMN "其他手术操作术者34",
    DROP COLUMN "14.中成药费",
    DROP COLUMN "其他手术操作Ⅱ助24",
    DROP COLUMN "其他手术操作编码28",
    DROP COLUMN "其他手术操作麻醉医师33",
    DROP COLUMN "出院其他诊断入院病情20",
    DROP COLUMN "24.其他费：",
    DROP COLUMN "其他手术操作Ⅰ助2",
    DROP COLUMN "其他手术操作Ⅰ助9",
    DROP COLUMN "出院其他诊断名称37",
    DROP COLUMN "其他手术操作Ⅰ助39",
    DROP COLUMN "出院其他诊断编码33",
    DROP COLUMN "出院其他诊断名称30",
    DROP COLUMN "其他手术操作Ⅰ助28",
    DROP COLUMN "其他手术操作编码1",
    DROP COLUMN "其他手术操作日期12",
    DROP COLUMN "其他手术操作Ⅱ助15",
    DROP COLUMN "其他诊断出院情况8",
    DROP COLUMN "其他手术麻醉分级9",
    DROP COLUMN "其他手术持续时间12",
    DROP COLUMN "出院其他诊断编码21",
    DROP COLUMN "其他手术操作日期39",
    DROP COLUMN "其他手术操作编码8",
    DROP COLUMN "主要手术操作切口愈合等级",
    DROP COLUMN "其他手术操作术者15",
    DROP COLUMN "21.检查用一次性医用材料费",
    DROP COLUMN "其他手术操作术者17",
    DROP COLUMN "其他手术操作Ⅱ助26",
    DROP COLUMN "3.护理费",
    DROP COLUMN "其他手术操作日期4",
    DROP COLUMN "其他手术操作级别38",
    DROP COLUMN "出院其他诊断名称2",
    DROP COLUMN "其他手术操作Ⅱ助33",
    DROP COLUMN "其他手术麻醉分级28",
    DROP COLUMN "出院其他诊断编码19",
    DROP COLUMN "其他手术操作麻醉方式1",
    DROP COLUMN "出院其他诊断编码4",
    DROP COLUMN "主要手术操作日期",
    DROP COLUMN "其他诊断出院情况24",
    DROP COLUMN "其他手术操作Ⅰ助14",
    DROP COLUMN "出院其他诊断入院病情34",
    DROP COLUMN "其他手术操作Ⅰ助16",
    DROP COLUMN "其他手术持续时间2",
    DROP COLUMN "其他手术操作Ⅰ助26",
    DROP COLUMN "其他手术操作Ⅱ助18",
    DROP COLUMN "其他手术麻醉分级7",
    DROP COLUMN "其他手术操作Ⅰ助7",
    DROP COLUMN "其他手术操作Ⅱ助30",
    DROP COLUMN "其他手术操作级别12",
    DROP COLUMN "其他手术操作日期2",
    DROP COLUMN "其他手术操作名称17",
    DROP COLUMN "其他手术操作日期29",
    DROP COLUMN "其他手术持续时间36",
    DROP COLUMN "其他手术持续时间16",
    DROP COLUMN "其他手术操作名称33",
    DROP COLUMN "其他手术持续时间7",
    DROP COLUMN "其他手术操作Ⅰ助10",
    DROP COLUMN "其他手术操作麻醉方式5",
    DROP COLUMN "其他手术操作麻醉方式11",
    DROP COLUMN "其他手术操作麻醉医师24",
    DROP COLUMN "其他手术操作名称27",
    DROP COLUMN "其他手术操作术者32",
    DROP COLUMN "其他手术操作术者16",
    DROP COLUMN "其他手术操作日期3",
    DROP COLUMN "主要手术操作级别",
    DROP COLUMN "其他手术操作术者9",
    DROP COLUMN "其他手术操作Ⅰ助11",
    DROP COLUMN "其他手术操作级别28",
    DROP COLUMN "其他手术操作切口愈合等级28",
    DROP COLUMN "其他手术操作Ⅱ助38",
    DROP COLUMN "出院其他诊断入院病情26",
    DROP COLUMN "主要手术麻醉分级",
    DROP COLUMN "其他手术麻醉分级4",
    DROP COLUMN "其他手术麻醉分级40",
    DROP COLUMN "其他诊断出院情况35",
    DROP COLUMN "其他手术操作麻醉医师30",
    DROP COLUMN "其他手术麻醉分级1",
    DROP COLUMN "其他手术操作编码30",
    DROP COLUMN "其他手术操作术者38",
    DROP COLUMN "其他手术麻醉分级18",
    DROP COLUMN "其他手术操作术者19",
    DROP COLUMN "出院其他诊断名称36",
    DROP COLUMN "其他手术操作Ⅰ助29",
    DROP COLUMN "出院其他诊断名称40",
    DROP COLUMN "其他手术操作名称3",
    DROP COLUMN "其他手术操作切口愈合等级7",
    DROP COLUMN "其他手术操作麻醉方式23",
    DROP COLUMN "其他诊断出院情况29",
    DROP COLUMN "23.手术用一次性医用材料费",
    DROP COLUMN "其他手术操作麻醉方式13",
    DROP COLUMN "出院其他诊断名称13",
    DROP COLUMN "出院其他诊断名称17",
    DROP COLUMN "出院其他诊断名称9",
    DROP COLUMN "其他手术操作麻醉医师21",
    DROP COLUMN "其他诊断出院情况37",
    DROP COLUMN "其他手术操作麻醉医师9",
    DROP COLUMN "其他手术操作Ⅰ助21",
    DROP COLUMN "其他手术持续时间37",
    DROP COLUMN "其他手术持续时间34",
    DROP COLUMN "其他手术持续时间24",
    DROP COLUMN "出院其他诊断入院病情3",
    DROP COLUMN "其他诊断出院情况13",
    DROP COLUMN "出院其他诊断编码15",
    DROP COLUMN "其他手术操作麻醉医师16",
    DROP COLUMN "其他手术操作Ⅱ助29",
    DROP COLUMN "5.病理诊断费",
    DROP COLUMN "其他手术操作Ⅰ助34",
    DROP COLUMN "其他手术操作术者18",
    DROP COLUMN "其他手术操作麻醉医师34",
    DROP COLUMN "出院其他诊断名称1",
    DROP COLUMN "其他手术操作Ⅰ助4",
    DROP COLUMN "出院其他诊断入院病情11",
    DROP COLUMN "其他手术操作级别15",
    DROP COLUMN "其他手术操作日期27",
    DROP COLUMN "其他手术持续时间10",
    DROP COLUMN "其他手术操作切口愈合等级16",
    DROP COLUMN "其他手术操作麻醉方式35",
    DROP COLUMN "其他手术操作Ⅱ助10",
    DROP COLUMN "其他手术操作名称11",
    DROP COLUMN "出院其他诊断名称22",
    DROP COLUMN "其他手术操作麻醉方式16",
    DROP COLUMN "其他手术操作编码13",
    DROP COLUMN "其他手术麻醉分级12",
    DROP COLUMN "其他手术操作级别16",
    DROP COLUMN "其他手术操作麻醉方式8",
    DROP COLUMN "其他手术操作麻醉医师1",
    DROP COLUMN "其他手术操作级别18",
    DROP COLUMN "其他手术持续时间3",
    DROP COLUMN "其他手术操作Ⅰ助17",
    DROP COLUMN "其他手术操作名称30",
    DROP COLUMN "其他手术操作名称7",
    DROP COLUMN "其他手术操作麻醉医师39",
    DROP COLUMN "其他手术操作名称19",
    DROP COLUMN "其他手术操作名称21",
    DROP COLUMN "4.综合医疗服务类其他费用",
    DROP COLUMN "其他手术操作Ⅱ助39",
    DROP COLUMN "出院其他诊断入院病情28",
    DROP COLUMN "出院其他诊断编码13",
    DROP COLUMN "其他手术麻醉分级39",
    DROP COLUMN "其他手术持续时间1",
    DROP COLUMN "其他手术操作日期33",
    DROP COLUMN "其他手术操作切口愈合等级26",
    DROP COLUMN "其他手术操作名称39",
    DROP COLUMN "其他诊断出院情况36",
    DROP COLUMN "其他手术操作编码39",
    DROP COLUMN "其他手术操作麻醉方式7",
    DROP COLUMN "其他手术操作名称9",
    DROP COLUMN "出院其他诊断编码20",
    DROP COLUMN "其他手术操作日期13",
    DROP COLUMN "其他手术操作麻醉医师37",
    DROP COLUMN "其他手术操作日期1",
    DROP COLUMN "其他手术操作麻醉医师28",
    DROP COLUMN "其他诊断出院情况22",
    DROP COLUMN "其他诊断出院情况19",
    DROP COLUMN "其他手术操作术者21",
    DROP COLUMN "其他手术操作麻醉方式34",
    DROP COLUMN "其中：手术费",
    DROP COLUMN "其他手术操作编码9",
    DROP COLUMN "其他手术操作麻醉医师29",
    DROP COLUMN "其他手术持续时间25",
    DROP COLUMN "其他手术操作术者28",
    DROP COLUMN "其他手术操作术者20",
    DROP COLUMN "其他手术操作Ⅰ助38",
    DROP COLUMN "其他手术操作术者8",
    DROP COLUMN "其他手术操作Ⅰ助5",
    DROP COLUMN "其他手术操作日期18",
    DROP COLUMN "其他手术操作日期37",
    DROP COLUMN "其他手术操作名称20",
    DROP COLUMN "其他手术操作Ⅱ助28",
    DROP COLUMN "其他手术操作切口愈合等级35",
    DROP COLUMN "出院其他诊断编码12",
    DROP COLUMN "出院其他诊断入院病情4",
    DROP COLUMN "其他手术操作日期19",
    DROP COLUMN "其他手术操作名称25",
    DROP COLUMN "出院其他诊断入院病情10",
    DROP COLUMN "其他手术操作名称5",
    DROP COLUMN "其他手术操作Ⅰ助3",
    DROP COLUMN "其他手术操作编码40",
    DROP COLUMN "其他手术麻醉分级19",
    DROP COLUMN "其他手术麻醉分级35",
    DROP COLUMN "其他手术操作术者36",
    DROP COLUMN "其他手术操作编码10",
    DROP COLUMN "其他手术操作级别29",
    DROP COLUMN "其他手术操作Ⅱ助27",
    DROP COLUMN "其他手术操作切口愈合等级38",
    DROP COLUMN "其他手术持续时间13",
    DROP COLUMN "其他手术操作Ⅰ助6",
    DROP COLUMN "其他手术操作切口愈合等级39",
    DROP COLUMN "2.一般治疗操作费",
    DROP COLUMN "其他手术操作Ⅰ助37",
    DROP COLUMN "其他手术操作级别39",
    DROP COLUMN "出院其他诊断入院病情7",
    DROP COLUMN "其他手术操作Ⅱ助9",
    DROP COLUMN "其他手术操作名称31",
    DROP COLUMN "出院其他诊断入院病情33",
    DROP COLUMN "其他手术操作级别31",
    DROP COLUMN "其他手术操作Ⅰ助8",
    DROP COLUMN "其他手术操作术者5",
    DROP COLUMN "出院其他诊断名称4",
    DROP COLUMN "其他手术操作Ⅱ助21",
    DROP COLUMN "其他手术麻醉分级38",
    DROP COLUMN "其他手术操作术者12",
    DROP COLUMN "出院其他诊断入院病情17",
    DROP COLUMN "其他手术操作级别19",
    DROP COLUMN "其他手术操作切口愈合等级3",
    DROP COLUMN "其他手术操作麻醉方式32",
    DROP COLUMN "其他手术操作级别27",
    DROP COLUMN "其他手术操作Ⅰ助18",
    DROP COLUMN "其他手术操作切口愈合等级10",
    DROP COLUMN "其他手术操作麻醉医师14",
    DROP COLUMN "其他手术操作切口愈合等级4",
    DROP COLUMN "其他诊断出院情况1",
    DROP COLUMN "其他手术操作Ⅱ助6",
    DROP COLUMN "其他手术操作切口愈合等级6",
    DROP COLUMN "出院其他诊断入院病情38",
    DROP COLUMN "其他手术操作麻醉医师17",
    DROP COLUMN "其他手术持续时间19",
    DROP COLUMN "其他手术操作编码24",
    DROP COLUMN "其他手术操作名称32",
    DROP COLUMN "出院其他诊断编码35",
    DROP COLUMN "其他诊断出院情况32",
    DROP COLUMN "其他手术操作切口愈合等级22",
    DROP COLUMN "其他诊断出院情况18",
    DROP COLUMN "其他手术操作级别35",
    DROP COLUMN "其他手术操作Ⅱ助19",
    DROP COLUMN "其中：麻醉费",
    DROP COLUMN "其他手术操作名称14",
    DROP COLUMN "其他手术操作切口愈合等级37",
    DROP COLUMN "其他手术操作麻醉医师2",
    DROP COLUMN "其他手术操作术者7",
    DROP COLUMN "出院其他诊断名称26",
    DROP COLUMN "其他手术操作麻醉医师12",
    DROP COLUMN "其他手术操作术者2",
    DROP COLUMN "出院其他诊断入院病情16",
    DROP COLUMN "其他手术操作Ⅰ助20",
    DROP COLUMN "其他诊断出院情况5",
    DROP COLUMN "其他手术操作名称37",
    DROP COLUMN "其他手术操作日期15",
    DROP COLUMN "其他手术操作切口愈合等级21",
    DROP COLUMN "出院其他诊断编码37",
    DROP COLUMN "其他手术操作级别21",
    DROP COLUMN "15.中草药费",
    DROP COLUMN "其他手术操作术者14",
    DROP COLUMN "其他手术操作切口愈合等级34",
    DROP COLUMN "其他手术操作级别36",
    DROP COLUMN "20.细胞因子类制品费",
    DROP COLUMN "出院其他诊断名称12",
    DROP COLUMN "出院其他诊断入院病情32",
    DROP COLUMN "其他手术操作麻醉方式12",
    DROP COLUMN "其他手术操作编码25",
    DROP COLUMN "其他手术操作Ⅱ助3",
    DROP COLUMN "其他手术操作级别22",
    DROP COLUMN "出院其他诊断名称23",
    DROP COLUMN "出院其他诊断编码27",
    DROP COLUMN "其他手术持续时间30",
    DROP COLUMN "其他手术操作Ⅱ助2",
    DROP COLUMN "其他诊断出院情况34",
    DROP COLUMN "其他手术操作切口愈合等级19",
    DROP COLUMN "其他手术操作日期11",
    DROP COLUMN "其他手术操作Ⅱ助16",
    DROP COLUMN "其他手术操作Ⅱ助32",
    DROP COLUMN "其他手术操作Ⅱ助36",
    DROP COLUMN "其他手术操作切口愈合等级23",
    DROP COLUMN "其他手术操作麻醉医师22",
    DROP COLUMN "其他手术操作麻醉医师36",
    DROP COLUMN "其他手术操作麻醉医师35",
    DROP COLUMN "其他手术操作级别4",
    DROP COLUMN "出院其他诊断入院病情37",
    DROP COLUMN "出院其他诊断编码25",
    DROP COLUMN "其他手术持续时间8",
    DROP COLUMN "其他手术操作编码32",
    DROP COLUMN "其他手术操作名称35",
    DROP COLUMN "其他手术麻醉分级27",
    DROP COLUMN "其他手术操作切口愈合等级30",
    DROP COLUMN "其他手术麻醉分级14",
    DROP COLUMN "其他手术麻醉分级22",
    DROP COLUMN "出院其他诊断名称29",
    DROP COLUMN "出院其他诊断名称38",
    DROP COLUMN "其他手术操作Ⅰ助12",
    DROP COLUMN "出院其他诊断入院病情13",
    DROP COLUMN "出院其他诊断名称16",
    DROP COLUMN "其他手术麻醉分级20",
    DROP COLUMN "其他手术操作日期5",
    DROP COLUMN "其他手术操作Ⅰ助30",
    DROP COLUMN "其他手术操作切口愈合等级33",
    DROP COLUMN "13.西药费",
    DROP COLUMN "出院其他诊断编码16",
    DROP COLUMN "其他手术操作Ⅱ助4",
    DROP COLUMN "其他手术操作级别20",
    DROP COLUMN "其他手术操作Ⅰ助24",
    DROP COLUMN "其他诊断出院情况28",
    DROP COLUMN "其他手术操作日期25",
    DROP COLUMN "其他手术持续时间5",
    DROP COLUMN "出院其他诊断编码6",
    DROP COLUMN "其他手术持续时间27",
    DROP COLUMN "其他手术操作术者10",
    DROP COLUMN "主要手术操作名称",
    DROP COLUMN "其他手术操作麻醉医师7",
    DROP COLUMN "其他手术操作Ⅱ助34",
    DROP COLUMN "其他手术操作编码38",
    DROP COLUMN "其他诊断出院情况7",
    DROP COLUMN "其他手术操作名称12",
    DROP COLUMN "出院其他诊断名称35",
    DROP COLUMN "出院其他诊断入院病情35",
    DROP COLUMN "其他手术操作日期21",
    DROP COLUMN "其他手术操作级别34",
    DROP COLUMN "其他手术操作麻醉医师11",
    DROP COLUMN "其他手术操作名称18",
    DROP COLUMN "其他手术操作麻醉医师25",
    DROP COLUMN "其他手术操作级别9",
    DROP COLUMN "其他手术操作编码36",
    DROP COLUMN "出院其他诊断编码11",
    DROP COLUMN "其他手术操作Ⅱ助35",
    DROP COLUMN "其他手术操作麻醉方式9",
    DROP COLUMN "出院其他诊断编码28",
    DROP COLUMN "其他手术操作编码26",
    DROP COLUMN "出院其他诊断名称7",
    DROP COLUMN "出院其他诊断名称10",
    DROP COLUMN "其他诊断出院情况12",
    DROP COLUMN "其他手术操作麻醉方式26",
    DROP COLUMN "出院其他诊断入院病情15",
    DROP COLUMN "出院其他诊断编码30",
    DROP COLUMN "其他手术操作编码31",
    DROP COLUMN "其他手术操作名称10",
    DROP COLUMN "出院其他诊断名称33",
    DROP COLUMN "出院其他诊断入院病情25",
    DROP COLUMN "其他手术操作术者1",
    DROP COLUMN "其他手术操作日期20",
    DROP COLUMN "出院其他诊断入院病情36",
    DROP COLUMN "其他手术操作级别13",
    DROP COLUMN "主要手术操作麻醉医师",
    DROP COLUMN "出院其他诊断入院病情27",
    DROP COLUMN "其他诊断出院情况31",
    DROP COLUMN "其他诊断出院情况40",
    DROP COLUMN "其他手术操作术者22",
    DROP COLUMN "其他手术操作麻醉医师32",
    DROP COLUMN "其他手术操作麻醉医师5",
    DROP COLUMN "其他手术操作Ⅱ助23",
    DROP COLUMN "出院其他诊断入院病情24",
    DROP COLUMN "其他手术操作编码29",
    DROP COLUMN "其他手术操作名称2",
    DROP COLUMN "其他手术操作术者13",
    DROP COLUMN "16.血费",
    DROP COLUMN "其他手术操作切口愈合等级11",
    DROP COLUMN "其中：临床物理治疗费",
    DROP COLUMN "其他手术麻醉分级30",
    DROP COLUMN "其他手术操作日期17",
    DROP COLUMN "其他手术麻醉分级15",
    DROP COLUMN "其他手术操作术者3",
    DROP COLUMN "其他手术操作Ⅰ助22",
    DROP COLUMN "其他手术麻醉分级25",
    DROP COLUMN "其他手术操作级别7",
    DROP COLUMN "出院其他诊断入院病情2",
    DROP COLUMN "其他诊断出院情况14",
    DROP COLUMN "其他手术操作级别23";
