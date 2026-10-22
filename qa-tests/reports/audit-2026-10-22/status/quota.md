# quota 复核状态台账（2026-10-22 复核阶段）

> 复核方式：`services/quota/**` git 工作区无改动（与审计时逐行一致）；`packages/shared-python` 已修 SHR-008/032（sqlbind 未使用实参 BindingError→warning）、SHR-006（事务连接复用/池超时）、SHR-009/013 等。live 仅执行 GET/SELECT；写路径按当前代码静态判定。
> 环境事实：quota 后端 8003 运行中（已加载共享包新代码）；drg 库事实表仍为空（t_drg_perf_ind=0 行、quota.t_quota_qc_ind=0 行），`drg.t_drg_cn_catalog`/`t_drg_cn_drg` 在库中存在但迁移链无建表语句。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | 24 | 001 002 003 004 005 006 007 008 009 010 011 012 014 015 016 018 021 022 023 024 025 026 028 029 |
| 已修✅(共享层) | 0 | —（002 的 500 症状被共享层消除，但根因仍成立，计入未修） |
| 未确认 | 2 | 027 030 |
| 延后-产品 | 3 | 017 019 020 |
| 延后-迁移 | 1 | 013 |
| 延后-其他批 | 0 | — |

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句）|
|---|---|---|---|---|
| QUOTA-001 | P0 | 单病种 system_name 筛选必 500 | 未修 | live GET `single-diseases?system_name=内科` → 500 `(1064 ... near ''内科' OFFSET 15')`。共享层 SHR-032 降级 unused-arg 后 total_sql 侥幸通过（两实参同值），但 medical_analytics_service.py:1606 重复 append 使主查询 `LIMIT $2`（:1611）绑定到 '内科' → 由 BindingError 变 MySQL 语法错，仍必 500 |
| QUOTA-002 | P0 | guokao 带 month_key 必 500（共用 $1） | 未修 | live GET `guokao?month_key=2023-01` → 200（500 症状已由共享层 sqlbind warning 化消除）。但 medical_analytics_service.py:704 `month_key = $1` 与 :748-749 `REGEXP $1` 仍共用 $1，实参 [LOW_RISK_KEYWORDS, month_key] 中 $2 无引用 → 有数据时 PF014 低风险统计按 `month_key='<关键词正则>'` 过滤恒 0 行，缺陷实质仍成立且转为静默错值 |
| QUOTA-003 | P0 | 导出契约不匹配、失败静默 | 未修 | 后端 medical_analytics.py:226-230 仍 `success({"total","items"})` 包装；前端 medicalAnalytics.ts:390 `request.get<MedicalRecordItem[]>('/medical-analytics/records/export')` 按裸数组消费，MedicalRecords.vue:259 `data.length` + :260 `catch {}` 静默。live GET records/export → 200 `{"total":0,"items":[]}` 证实包装仍在 |
| QUOTA-004 | P0 | PUT 部门部分更新必 500 + 泄漏 DB 错误 | 未修 | 静态：DepartmentUpdate 全 Optional（schemas/department.py:26-33），DEPARTMENT_UPDATE 固定全列 SET（sql/departments.py:55-60），department_service.py:78-83 直传 None → `dept_name cannot be null` 仍必发。信息泄漏 live 佐证：本次复核任一 500 响应 msg 均含 MySQL 原文（如 QUOTA-001 的 1064 全文） |
| QUOTA-005 | P1 | 单病种三筛选参数整段失效 | 未修 | 生效定义仍是 medical_analytics_service.py:1559（覆盖 975 完整版）：keyword 形参 0 处使用、`show_only_with_cases` 与前端 SingleDisease.vue:190 `only_with_cases` 名字断裂、:1638-1640 分页后 Python 过滤致 total 与页错位——与审计时逐行一致 |
| QUOTA-006 | P1 | targets 不传 dept_id 必 500 | 未修 | 静态：metrics_service.py:305-319 直插 `req.dept_id`（None→NULL），V1__mysql_baseline.sql:244 `report_dept_id BIGINT NOT NULL` → 1048 仍必发；无"全院"哨兵分支（consume 已用 dept_id=0 表全院，可对齐） |
| QUOTA-007 | P1 | 指标数据同键可重复插入 | 未修 | 静态：create_metric_data（metrics_service.py:230-239）纯 INSERT 无 upsert；V1 :222-237 `t_quota_metric_data` 仅 PRIMARY KEY(id) 无唯一键；dashboard ROW_NUMBER（:371）仅按 report_period 排序、同键无 tie-break → 取值不确定仍成立 |
| QUOTA-008 | P1 | 费用控制环比月 dt-30 天 + prev 分支缺模板 | 未修 | medical_analytics_service.py:1991-1992 `prev_dt = dt - timedelta(days=30)` 原样保留（跨月跳位）；prev 模板子集不同步问题无代码变更。live 环境事实表为空无法数据复现，判静态成立 |
| QUOTA-009 | P1 | quality alerts 过滤在分页后 + P90 全表口径 | 未修 | medical_analytics_service.py:1440-1442 total 不含 alert_type、:1445 P90 全表计算、:1466-1482 items 分页后 Python 过滤——结构原样。live GET 返回 200 但环境空表，无法数据复现，静态成立 |
| QUOTA-010 | P1 | PH assessment 硬编码模拟历史趋势 | 未修 | assessment_service.py:109-116 `# 模拟历史趋势` 四点伪走势仍在，无任何"演示数据"标注。live GET 该接口返回 200（前端如实渲染） |
| QUOTA-011 | P1 | dept 父子成环无检测（A↔B 互指） | 未修 | department_service.py:73-74 仅阻断 `parent_id == dept_id`，无祖先链/后代检测；_build_tree:163-174 成环节点既不入根也不挂父 → 静默丢节点，逻辑原样（PUT 写路径禁做，静态判定） |
| QUOTA-012 | P1 | record_qc 接受不存在 dept + inner-join 错位 | 未修 | create_case（record_qc_service.py:243-256）无 dept 存在性校验；list_cases 计数 :172 不 join，明细 :204 `JOIN department`（INNER）→ total>len(items) 结构仍在（静态，写路径禁做） |
| QUOTA-013 | P2 | V3 缺 t_drg_cn_catalog 建表 → fresh install 500 | 延后-迁移 | V1/V3 grep 均无 `t_drg_cn_catalog` 建表（迁移链缺口原样）；live 库中该表存在（手工建）故当前 active 分支可用。修复归属：补 V4 建表+seed，属迁移批 |
| QUOTA-014 | P2 | create/update metric 丢弃 direction/description/data_source | 未修 | metrics_service.py:110-119 INSERT 列不含 definition/calculation_formula/data_source/direction；:133-149 UPDATE 虽 COALESCE($5-$7) target/warning 但传参硬编码 `None, None, None`（:148）→ target_value 等仍不可更新（静态） |
| QUOTA-015 | P2 | qc_date 任意字符串 500 + 泄漏 1292 | 未修 | api/v1/record_qc.py:31 `qc_date: str = Field(...)` 无日期 validator，record_qc_service.py:255 原样入库；DB 错误原文透出仍成立（本次复核 live 500 响应均带 mysql 原文）（静态） |
| QUOTA-016 | P2 | depts get/update/delete 无 org_id 过滤（IDOR） | 未修 | sql/departments.py:29-34/55-60/62-65 DEPARTMENT_GET/UPDATE/SOFT_DELETE WHERE 仅 id+is_deleted，仅 DEPARTMENT_ALL(:10) 带 org_id——与审计一致，跨机构读写删通道仍在（静态） |
| QUOTA-017 | P2 | dept_stats 与 overview 分母口径不一致 | 延后-产品 | medical_analytics_service.py:631-632 level4/minimal_rate 分母 discharges，:800-804（guokao）分母 surgeries，两处口径仍不一致。统一取哪种口径属产品口径决策，归属：产品口径 |
| QUOTA-018 | P2 | _calc_period_stats/HQMS AVG(a+b) NULL 连带剔除等口径缺陷 | 未修 | :1941-1945 材料费 `AVG(CASE..+CASE..)` 任一 NULL → 该行剔除原样；:2345-2347 HQMS `AVG(三费相加)` 原样；avg/avg 与 sum/sum 混用未声明。代码可修（COALESCE/口径注释），归属：本单元（口径终值需产品确认） |
| QUOTA-019 | P2 | quality 死模块：qc_ind 无 seed、无管理入口 | 延后-产品 | live SELECT `quota.t_quota_qc_ind` = 0 行（仍无 seed）；api/v1/quality.py 仅 GET indicators/data/trends + POST data（:54，指标缺失时业务 404 路径不变）。需产品定"管界指标 CRUD 或基线 seed"，归属：产品口径（seed 部分转迁移批） |
| QUOTA-020 | P2 | homepage_qc 死模块：无写接口/seed | 延后-产品 | api/v1/homepage_qc.py 仅 GET /stats、/cases（:16/:26），无任何注入途径，与审计一致。页面去留/数据来源属产品决策，归属：产品口径 |
| QUOTA-021 | P2 | configure list 响应缺 definition/calculation_formula/created_at | 未修 | metrics_service.py:31-61 list_metrics SELECT 与返回 DTO 仍无这三字段（get_metric :64-97 有）；前端 api/metrics.ts:23-26 interface 仍声明 definition/calculation_formula/created_at → UI 空白仍成立（静态） |
| QUOTA-022 | P3 | /openapi.json 与 /docs 无认证 | 未修 | live：`GET http://127.0.0.1:8003/docs` → 200、`GET /openapi.json` → 200（未带 token）；应用构建处未禁用 docs（注意前缀 `/api/v1/quota/openapi.json` 为 404，实际暴露在根路径） |
| QUOTA-023 | P3 | metric data create 忽略 period_end | 未修 | metrics_service.py:228 仅 `period_start.strftime("%Y%m")`，req.period_end 除 :217 校验外不落库；INSERT(:232-236) 无 period_end 列——原样 |
| QUOTA-024 | P3 | consume upsert 重置 is_deleted=0 复活软删行 | 未修 | sql/consume.py:144、:168 两处 `ON DUPLICATE KEY UPDATE ... is_deleted=0` 原样——软删行仍会被跑批复活（静态，禁写） |
| QUOTA-025 | P3 | guokao detail 分布统计全量病例；PF010/PF014 monthly 恒 null | 未修 | medical_analytics_service.py:930-938 dept_distribution `COUNT(*) FROM medical_record_fact GROUP BY dept` 不带指标口径；:911-926 monthly 分支无 low_risk_death_rate/single_disease_rate → PF010/PF014 value 恒 None——原样（静态） |
| QUOTA-026 | P3 | quality trends p90 None → high_cost 恒 0 | 未修 | :1517-1518 p90 可为 None，:1528 `total_cost > $1` 绑定 NULL → CASE 恒不成立 → 计数 0，原样（静态；live 空表不可复现） |
| QUOTA-027 | P3 | depts create/update user_context 与审计写入不同事务 | 未确认 | 与现状不符：department_service.py:58-67/:76-84 已将 `db.set_user_context(conn,…)` 与业务写放在同一 `db.transaction()` 的同一 conn 上；共享层 database.py:327 set_user_context 就在传入 Session 执行。审计所指"不同事务"未能对应当前代码，需审计方澄清具体泄漏点后定级 |
| QUOTA-028 | P3 | HQMS HAVING COUNT(*)>0 冗余 | 未修 | medical_analytics_service.py:2355 `HAVING COUNT(*) > 0` 原样（GROUP BY 组必非空，恒真冗余） |
| QUOTA-029 | P3 | drg group 取 cc_mcc_type 但未 SELECT → disease_type 恒空 | 未修 | :2162 `r.get("cc_mcc_type")`，active 分支 SELECT(:2112-2117) 无该列（inactive 分支 :2130-2134 亦无）→ disease_type 恒 ""，原样（静态） |
| QUOTA-030 | P3 | avg_score 维度统计分母含 None 指标数 | 未确认 | 审计定位"metrics_service.py 维度统计段"：当前 metrics_service.py 无维度统计/avg_score 段；最相近为 assessment sql/assessment.py:56-71 `AVG(s.score)`（LEFT JOIN）——MySQL AVG 本身忽略 NULL，行膨胀仅在 ph_score 一对多时出现，与描述不完全吻合。需审计方给出确切行号后复核 |

## 待修清单（P0→P3，修复归属）

**P0（本单元，quota）**
1. QUOTA-001 单病种 system_name 500：删 :1606 重复 append、total_sql 复用 `$1`、rows 查询占位符按最终 args 长度重排（现 `LIMIT $2` 绑到字符串）；删除 975-1109 死代码并让位完整实现（联动 QUOTA-005）。
2. QUOTA-002 guokao 占位符共用：:704 where 占位符改 `$2`（或 idx 递增拼接）——500 虽被共享层掩盖，现为静默错值，更危险。
3. QUOTA-003 导出契约：后端返回裸数组（或 CSV 流）+ 前端导出失败必须 toast（MedicalRecords.vue:260 空 catch）。
4. QUOTA-004 部门 PUT：动态 SET 或读旧值回填；联动：quota 全局异常处理器对 DB 错误脱敏（live 证实 500 msg 原文透出，同解 QUOTA-015 泄漏半）。

**P1（本单元，quota）**
- QUOTA-005 参数名/keyword/后置过滤三处对齐（与 001 一并重构）。
- QUOTA-006 create_target 全院哨兵 dept_id=0 分支（对齐 consume 既有口径）。
- QUOTA-007 唯一键 (metric_id, report_dept_id, report_period)：DDL 部分归属迁移批，upsert 逻辑归属本单元。
- QUOTA-008 prev 月改 %Y-%m 字符串递减 + 环比子集对齐全 metric 集。
- QUOTA-009 alert_type 过滤与 P90 子查询下推 SQL 层。
- QUOTA-010 删除模拟趋势或显式"演示数据"标注。
- QUOTA-011 update_department 祖先链环路检测。
- QUOTA-012 create 前 dept 存在性校验 + list 计数与明细同 JOIN 口径。

**P2**
- QUOTA-014 metrics_service create/update 补齐 direction/description/data_source/target 字段（本单元）。
- QUOTA-015 qc_date Pydantic date 类型（本单元；脱敏并入 004 handler）。
- QUOTA-016 DEPARTMENT_GET/UPDATE/SOFT_DELETE 加 org_id 归属过滤（本单元）。
- QUOTA-018 NULL 处理与口径声明（本单元，口径终值待产品确认）。
- QUOTA-021 list_metrics DTO 补三字段或前端 interface 去除（本单元，契约二选一）。
- QUOTA-013 【延后-迁移】V4 建表 t_drg_cn_catalog/t_drg_cn_drg(+weight) 入迁移链 + fresh-install smoke。
- QUOTA-017/019/020 【延后-产品】分母口径统一、quality/homepage_qc 数据入口去留（019 seed 部分转迁移批）。

**P3**
- QUOTA-022 生产禁用 docs/openapi 或加认证（本单元）。
- QUOTA-023 period_end 落库或 schema 去除；QUOTA-024 upsert 不再重置 is_deleted；QUOTA-025 分布按指标口径+补 PF010/PF014 模板；QUOTA-026 p90 None 显式语义；QUOTA-028 删冗余 HAVING；QUOTA-029 SELECT 补 cc_mcc_type。（均本单元）
- QUOTA-027/030 【未确认】待审计方澄清定位后复判。

> 附注：共享层修复（SHR-006/032/009 等）消除了"unused-arg 直接 500"和"事务内二次取池连接自锁"两类放大症状，quota 无任何一条完全由共享层根治；反而 QUOTA-001/002 的错误由显式 500 转为语法错/静默错值，须在 B5 本单元修复，防止带病进入后续批次。
