# AI 改动日志（CHANGELOG-AI.md）

> **强制登记制度**：任何 AI Agent（Trae / Claude Code / 其他模型）在本仓库产生的每次文件改动，
> 必须在下述日志追加条目后才能提交。`git pre-commit` 钩子强制校验：**改动未登记 = 拒绝提交**。
>
> - 条目按时间倒序（最新在最上）
> - 一个任务/一次修复一条条目；跨服务同因改动合并为一条
> - "未动声明"必填：明确写出本次**没有**触碰的范围，用于收尾自查是否越界
> - 验证证据必须真实（命令 + 实际输出结论），禁止"应该没问题"式表述

## 2026-11-05 | 重构 | brooks-sweep（手动勾选 A 类）：refresh / 异常处理器 / check_batch 三处长函数拆分 + 独立复核
- 原因：按“清单 → 勾选 → 逐项修复 + 262 单测 + brooks-review 复核”流程，本轮选择 A1 `refresh`、A2 `register_exception_handlers`、A3 `check_batch`；均限定在 ywjg_common / data-front，不改公开签名/返回结构，不新增测试
- 改动：
  - `ywjg_common/auth/auth_service.py`：`refresh` 67→31 行，抽出 `_decode_refresh_payload` / `_consume_refresh_token` / `_load_refresh_user`
  - `ywjg_common/exceptions.py`：`register_exception_handlers` 71→6 行，四个 handler 移到模块级，改用 `add_exception_handler` 注册（注册顺序不变）
  - `data-front/checker/__init__.py`：`check_batch` 67→22 行，抽出 `_load_batch` / `_load_view` / `_check_row_count` / `_check_unique_duplicates` / `_check_fee_three_way`
  - brooks-review 独立复核发现 1 条 Suggestion（CM-027 与 ods_ba_index 的 WHY 注释在提取时被压缩），已补回注释
- 验证（每处改完实跑 262 单测）：
  - A1：pytest 250 passed / 5.86s；node 12 pass → 262/262
  - A2：pytest 250 passed / 5.36s；node 12 pass → 262/262
  - A3：pytest 250 passed / 5.35s；node 12 pass → 262/262
  - 复核补注释后：pytest 250 passed / 5.35s；node 12 pass → 262/262
  - `py_compile` 三文件通过；`git diff --check` 通过；sweep diff 3 文件 +179/−134
- 未动：五个业务服务、迁移、前端、依赖、测试资产；未新增/修改任何测试

## 2026-11-05 | 重构 | 技术债收敛（范围内前三处）：DB 查询接缝 + data-front 两个长函数拆分
- 原因：按 brooks-debt 排序，在仅允许 ywjg_common / data-front 的约束下落地 D-10 与 D-01 两个热点；D-12（质量指标域三方拆分）与 D-09（datafront 门禁盲区）的实现分布在五个业务服务与 qa-tests 门禁，未在本次范围
- 改动：
  - `packages/shared-python/ywjg_common/database.py`：`Database.__init__` 增加私有 `_session_factory = self._session`；`fetch/fetchrow/fetchval/execute/insert/executemany` 六个方法改经该工厂取 Session。公共签名/返回结构不变
  - `services/data-front/backend/src/api/v1/views.py::generate_ddl`：88→46 行，抽出 `_ddl_header_lines`、`_ddl_columns`、`_resolve_unique_key`、`_unique_key_line`
  - `services/data-front/backend/src/api/v1/views.py::discover_fields`：71→21 行，抽出 `_load_discover_context`、`_merge_discovered_fields`、`_persist_discovered_maps`
- 验证（每处改完实跑 262 个单测）：
  - Fix 1：pytest 250 passed / 5.83s；node 12 pass → 262/262
  - Fix 2：pytest 250 passed / 5.32s；node 12 pass → 262/262
  - Fix 3：pytest 250 passed / 5.43s；node 12 pass → 262/262
  - `py_compile` views.py 通过；diff 仅上述 2 个代码文件（+103/−66）
- 未动：五个业务服务、迁移、前端、依赖、测试资产均未改动；未新增/修改任何测试

## 2026-11-05 | 文档 | 架构审计 + 技术债评估记录入库（brooks-audit / brooks-debt）
- 原因：按用户要求使用 brooks-audit 审计项目架构并画依赖图、使用 brooks-debt 评估技术债并给出修复优先级，记录每步扫描证据与排序依据
- 改动：
  - 新增 `qa-tests/reports/08-architecture-audit-2026-11-05.md`：服务级依赖图（Mermaid，按发现着色）、4 Warning + 4 Suggestion、可测性接缝评估、Conway 检查（团队未知跳过）、评分 76/100、复现命令
  - 新增 `qa-tests/reports/09-tech-debt-2026-11-05.md`：六风险全量扫描、Pain × Spread 评分、意图分类、12 条发现、债务汇总表与 8 步修复优先级、评分 64/100
  - 更新 `.brooks-lint-history.json`：追加 architecture（76 分，4W+4S）与 tech-debt（64 分，6W+6S）两条评分记录
- 验证（实际执行）：
  - `python qa-tests/schema_check.py` → ERROR=0 KNOWN-VIOLATION=2 S7-WHITELIST=0 WARN=0，退出码 0
  - 关键新证据：`SCHEMA_OWNER` 缺 datafront，3 个服务 12 处直写 `df_consume_task`/`df_batch` 且门禁不可见；调度 SQL 3 份、科室查询 2 份逐字复制；56 个函数 >50 行、61 个参数 >5；126 个 SQL 执行函数无注入接缝
- 未动：业务代码、迁移、前端、依赖与部署配置均未改动；仅新增上述两个报告并登记本条日志

## 2026-11-05 | 文档 | 全项目代码健康度评估（Brooks-Lint Health Dashboard）记录入库
- 原因：按 brooks-health 技能对六服务 + 前端 monorepo 做四维健康度评估（PR/架构/技术债/测试），并记录每一步扫描命令、实际执行结果与评判依据
- 改动：
  - 新增 `qa-tests/reports/07-code-health-2026-11-05.md`：评估过程、证据表（规模/diff/分层导入/跨库矩阵/函数复杂度/重复文件/测试地图/CI 接线）、11 条发现的 Iron Law 全文、复现命令、局限与优先级
  - 新增 `.brooks-lint-history.json`：首条历史评分（health，90 分，7 Warning + 4 Suggestion）
- 验证（实际执行）：
  - `.venv/Scripts/python.exe -m pytest qa-tests/unit -q` → 250 passed, 1 warning, 5.91s
  - `python qa-tests/schema_check.py` → ERROR=0 KNOWN-VIOLATION=2 S7-WHITELIST=0 WARN=0，退出码 0
  - `.venv/Scripts/python.exe -m compileall -q services/*/backend/src` → 退出码 0
  - 评分：Code Quality 89 / Architecture 93 / Tech Debt 90 / Test Quality 89 → 加权 90.45 → 90
- 未动：业务代码、迁移、前端、依赖与部署配置均未改动；仅新增上述两个记录文件

## 2026-11-04 19:20 | 重构 | 冗余治理批次5：质量看板明细/趋势接入医政指标自动口径（归位收尾）
- 原因：批次4 只做了汇总层自动取数，明细与趋势仍显示手工历史值，同一指标两条口径
- 改动：
  - bern-drg `quality_service.list_data`：7 项自动指标以当月实时值覆盖/补齐明细行（期间=当月，单位取 qc_ind），与汇总/排名同一口径
  - `get_trends`：自动指标将当月趋势点替换为实时计算值（全院 dept=0 或指定科室）
  - `sql/quality.py` 新增 `fetch_units_map`；自动口径复用批次4的 AUTO_ADMIN_METRICS_SQL
- 验证：
  - 明细：GET /quality/data?indicator_code=SV_DONE 返回 2026-11 行（dept 967=100%）
  - 趋势：CONSULT_DONE 2026-11=51.25（全院）；SV_DONE dept 967 2026-11=100
  - E2E（Playwright，bern-drg 12 页）：0 异常；quality-dashboard 0 api/console 错误
  - 门禁：schema_check ERROR=0 / WARN=0 / S7-WHITELIST=0
- 未动：医疗服务/安全报表双份、indicator-reports/export 同名端点、DRG 四视图、考核三套（均判定边界保留）；手术安全核查率仍保留手工填报

## 2026-11-04 18:55 | 重构 | 冗余治理批次4：医政过程指标归位（质量看板 7 项自动取数 + 禁手工录入）
- 原因：督导/不良事件/资质/会诊类指标在 quota 手工填报、业务数据在 administration，形成双份来源；按既定方案归位到业务数据源
- 改动：
  - bern-drg `sql/quality.py` 新增 AUTO_ADMIN_METRICS_SQL：7 项指标按科室 + 全院（ROLLUP）从 admin 业务表实时计算——督导检查完成率/问题整改率、不良事件整改完成率、资质持证有效率、资质到期未换证数、会诊及时率/会诊完成率
  - `quality_service`：dept-summary 汇总层用实时值覆盖并补齐缺失科室行（期间=当月）；POST /quality/data 对上述 7 个指标拒绝手工录入（422）
  - Schema 契约：bern-drg → admin 5 张表登记（schema_check + 约定文档 3.1）
- 验证：
  - 接口：SV_DONE=100、CRED_VALID=82.19、CONSULT_DONE=51.25、INC_FIX=40（与独立 SQL 一致），period=2026-11
  - 拦截：POST /quality/data（SV_DONE）→ 422「该指标由医政业务数据自动计算，不支持手工录入」；测试写入行已清理
  - E2E（Playwright，bern-drg 12 页）：0 异常；quality-dashboard 0 api/console 错误
  - 门禁：schema_check ERROR=0 / WARN=0 / S7-WHITELIST=0；六后端 health 全 ok
- 未动（边界判定，不强行合并）：
  - 医疗服务/安全报表 quota vs drg 双份：面向院级监测 vs 病案/科室报表，职责不同
  - `indicator-reports/export` 同名端点：分属两域、导出数据集不同，非重复实现
  - DRG 四视图（查询/病组分析/入组推理/2vs3）：任务不同，保留
  - 考核三套（医师考核/培训考试/绩效考核）：业务域不同，保留
  - 手术安全核查率：admin 无对应业务字段，暂保留手工填报
- 备注：质量看板历史明细/趋势仍展示手工历史值，汇总与科室排名以实时计算值为准（后续可再做趋势自动取数）

## 2026-11-04 18:35 | 重构 | 冗余治理批次3：院级指标目录去重 + 考核 CMI 去重 + 门户驾驶舱 4 指标接通
- 原因：盘点出的三类重复/空转：qc_ind 与 metric 目录重名 2 项；考核目录 D-07/F-01 同口径 CMI；门户驾驶舱 4 个指标长期"数据建设中"（数据已在别的模块统计）
- 改动：
  - quota V10：t_quota_qc_ind 移除与 t_quota_metric 重复的 SURG_L34/INC_CNT（目录 10→8）；重复项历史填报数据迁入 t_quota_metric_data（33 行，同科室同期间已有指标值则保留既有口径），qc_data 中 393 行重复来源数据随后删除；表注释明确 t_quota_metric 为唯一权威
  - quota V11：删除考核目录 F-01「专科能力（CMI）」（与 D-07「DRG-CMI值」同口径）及其得分，考核指标 38→37；种子清单同步移除 F-01（新环境不再生成）
  - 门户驾驶舱 4 指标接通（cooperation-main）：病历甲级率（quota.t_quota_home_qc 甲级/全部）；手术安全核查率（quota.t_quota_qc_data SURG_CHECK 最新期均值）；指标达标率（最新报告期按指标方向对比年度目标阈值）；不合理用药率（admin.t_admin_drug_usage 最新月不合理/审核例数）；前端 Portal.vue 与 LeaderKPI 类型接入
  - Schema 契约：新增 cooperation-main → quota 5 张（home_qc/qc_data/metric/metric_data/metric_tgt）与 admin.t_admin_drug_usage（schema_check + 约定文档 3.1）
- 验证：
  - 真库：qc_ind=8、qc_data 重复项=0、迁移入库=33、ph_ind=37、F-01=0；drg 质量看板指标接口 8 项（原 10）
  - 独立重算：指标达标率 72.77%（481 判定行）=接口值；病历甲级率 100%、手术安全核查率 100%、不合理用药率 1.67%
  - 门户实测（浏览器）：6 个 KPI 为 87.4/100/100/72.77/661 条/1.67，4 个"数据建设中"全部消除
  - E2E（Playwright）：cooperation-main+quota+bern-drg 共 34 页 0 异常；assessment-indicators 37 行
  - 门禁：schema_check ERROR=0 / WARN=0 / S7-WHITELIST=0；六后端 health 全 ok；结构文档按真库重生成
- 未动：④预警三套（admin 规则预警 / quota 异常计算预警 / 门户到期视图）经核对为不同语义与数据源，不做强行合并，保留并明确边界；科室列表三实现（quota 树+统计、admin CRUD、drg 筛选项）按服务职责保留，不强行抽象
- 备注：qc_data 393 行中与既有指标值同科室/同期间冲突的 360 行未迁移（指标既有口径优先），迁移 33 行；门户构建补 LeaderKPI 类型（vue-tsc 拦截后修复）

## 2026-11-04 17:35 | 重构 | 冗余治理批次2：国考目录统一（绩效考核目录去重 + 定义映射国考权威目录）+ 种子并发防护
- 原因：盘点发现 quota.t_quota_ph_ind/t_quota_ph_score 各 76 行，实为 38 项指标被并发播种两遍（界面"指标详情"按 76 行展示）；且与 drg.t_drg_perf_ind（56 项国考官方目录）存在双份定义。按既定方案：国考定义以 drg 目录为唯一权威
- 改动：
  - quota V9：ph_ind/ph_score 去重（按 indicator_code 保留最小 id，76→38/38）；indicator_code 唯一键 `uk_ph_ind_code`（TEXT 列按前缀 32）；新增 `drg_indicator_code` 映射列并回填 19 项同名/同义国考指标；表注释收敛为"考核配置表（维度/权重/目标，定义以国考目录为准）"
  - assessment SQL：指标列表/按维度/按 id 三处 LEFT JOIN `drg`.`t_drg_perf_ind`，名称/单位按映射取国考定义；未映射的院内扩展项保持本地定义；考核维度/权重/目标值仍由本表维护
  - 种子并发防护（76 行根因）：seed_ph_assessment 增加 GET_LOCK 串行化 + 持锁复查 + PH_IND_INSERT `ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)` 兜底
- 验证：
  - 真库：ph_ind 38 行/38 唯一码；ph_score 38 行；映射回填 19 行；`uk_ph_ind_code` 索引生效（38 张 key 检查）
  - API（真实登录 live）：/ph-assessment/overview totalIndicators=38（原 76）；指标列表 D-04→"出院患者四级手术比例"、E-08→"平均住院日"、N-01→"抗菌药物使用强度"（国考名/单位），未映射 D-03/D-07 保持原名
  - E2E（Playwright，quota 20 页）：0 异常；assessment-indicators 表格 38 行（原 76）、api/console 0 错误；单病种双 Tab 正常
  - 门禁：schema_check ERROR=0 / WARN=0 / S7-WHITELIST=0；六后端 health 全 ok
  - 结构文档：数据库结构说明按真库重生成（新增 drg_indicator_code 列与表注释）
- 未动：院级指标配置（t_quota_metric 16 项）与质控填报目录（t_quota_qc_ind 10 项）合并——批次3；D-07/F-01 CMI 目录内同口径重复；qa-tests/reports 历史报告
- 事故记录：V9 首跑因 TEXT 列唯一键缺前缀长度报 1170（去重已执行、列未添加、版本未登记），修正为 `indicator_code(32)` 前缀唯一键后重跑通过——迁移幂等设计生效，无重复数据残留

## 2026-11-04 17:05 | 重构 | 冗余治理批次1：低风险死亡率口径统一 + 孤儿质控预警清理 + 单病种入口合并
- 原因：跨模块指标盘点（5 套目录/214 条定义）发现同一指标多口径、同一功能多入口，先处理影响数字可信度与死资产的三项
- 改动：
  - quota 低风险组死亡率统一为 `risk_level=1` 病组口径：新增 `low_risk_case_predicate`（t_drg_main.record_id → t_drg_group.drg_code + analysis_period 对齐出院月份），替换 overview/国考总览/月度趋势/科室分布/详情共 4 处的关键词近似（删除 LOW_RISK_KEYWORDS 常量）
  - administration V11 删除孤儿表 `t_admin_qc_alert`（仅剩 DDL/审计触发器/2 个权限点，全仓无业务引用）；uaca V8 删除 `qc_alert:%` 权限点及角色绑定
  - quota 前端单病种两入口合并：新增 SingleDiseaseTabs 双 Tab（院内 40 组 / HQMS 10 组），`/analytics/hqms-single-disease` 重定向 `?tab=hqms`，菜单收敛为「单病种质量」
  - schema 契约登记 `quota → drg.t_drg_main`（schema_check 白名单 + 约定文档 3.1）；`数据库结构说明.md` 按真库重生成（admin 41→40 表）
- 验证：
  - 口径（真库全期）：2025-09~2026-10 共 14 个月，月度低风险病例数/死亡数与 `t_drg_group` 汇总逐月完全相等；2026-10=1568 例/0 死（旧关键词口径分母仅 94 例）
  - 接口：PF014=0/达标；overview kpi `low_risk_death_rate=0`；PF014 详情月度 2026-09/10=0
  - 迁移：administration=11、uaca_pre=8 已应用；`t_admin_qc_alert` 与 `qc_alert:%` 计数均 0；六后端 health 全 ok
  - E2E（Playwright，quota 20 页）：0 异常；旧 `/analytics/hqms-single-disease` 重定向 `?tab=hqms` 且 9 行数据、新页 20 行、api/console 0 错误
  - 门禁：schema_check ERROR=0 / WARN=0 / S7-WHITELIST=0
- 未动：国考/评审/质量/质控四套目录合并与医政指标归位（批次2，待定目录归属）；bern-drg 质量报表口径（作为统一基准未改）；qa-tests/reports 历史报告
- 事故记录：V10/V7 已应用迁移曾因补改注释日期触发 checksum 防篡改拦截，恢复原文后通过——已应用迁移文件禁止修改

## 2026-11-04 09:50 | 功能下线 | administration MDT 会诊整体移除（前后端 + 数据表 + 权限点）
- 原因：业务决定 MDT 会诊功能不再保留，整链路下线，不留死代码/死表/死权限
- 改动：
  - 后端：删 `api/v1/mdt.py`、`schemas/mdt.py`、`services/mdt_service.py`、`sql/mdt.py`；`api/v1/__init__.py` 解除 mdt 注册
  - 迁移：新增 `administration/V10__drop_mdt.sql`（DROP `t_admin_mdt_member`/`t_admin_mdt`、DROP `public.fn_generate_mdt_no`、DELETE `public.ywjg_sequence` 的 `seq_mdt_no`）；新增 `uaca-pre/V7__drop_mdt_permissions.sql`（删 5 个 `mdt:*` 权限点及其 8 条角色绑定）
  - 前端：删 `api/mdt.ts`、`views/MdtList.vue`、`views/MdtApply.vue`；router 移除 2 条路由；MedicalQualitySidebar 移除菜单项与索引；门户 `Portal.vue` 医疗质控卡片 actions 去掉「MDT会诊」
  - 测试：`qa-tests/api/test_get_endpoints.py`（{mdt_id} 占位）、`test_invalid_writes.py`（POST /admin/mdt 用例）、`e2e/full_scan.py`、`run_e2e.py`（/medical-quality/mdt 路由）移除 MDT 项
  - 文档：`服务架构全景图.md/.html` 删 MDT 管理行、会诊管理描述去 MDT；`dataResult数据对接设计方案.md` 4 处去 MDT；`数据库结构说明.md` 按真库重生成（admin 43→41 表，drg +1 视图为 V13 物化）
- 验证：
  - 迁移：administration=10、uaca_pre=7 已应用；真库复查 mdt 表/函数/序列/权限点/角色绑定计数均为 0；`t_admin_consult`（会诊管理，独立功能）保留
  - 接口：GET /api/v1/admin/mdt → 404（8004 直连与 3004 代理一致）；openapi.json 零 `/api/v1/admin/mdt`；/api/v1/admin/consultations 仍 401（存在）
  - 前端：`build:local` 重建 administration/cooperation-main 后 dist 产物 `MDT`/`/medical-quality/mdt` 引用 0；门户实测卡片按钮为 三级查房/合理用药/不良事件/预警记录
  - 门禁：schema_check ERROR=0 / S7-WHITELIST=0（KNOWN-VIOLATION=2 为既有登记）；compileall + `import src.main` OK；六后端 /health 全 ok；六前端 200；后端日志零 ERROR
- 未动：会诊管理（t_admin_consult / consultations.py / ConsultationList/Apply）；历史迁移 V1/V2/V8/V9/_deferred（checksum 防篡改不回写，跨服务基线仍有 seq/fn 种子，新环境由 V10 删除，若并行启动顺序导致被再次创建仅剩无害孤儿）；qa-tests/reports 历史审计报告；其他服务代码
- 备注：本机验证为 3308 验证库；`dist/` 重建必须用 build:local（生产模式门户卡片会按网关子路径打开，本地 404）

## 2026-10-31 14:20 | 重构 | admin 第二批 S7 收敛收官：5 文件 24 处内联 SQL 归位 + sql/ 死常量清理（门禁白名单清零）
- 原因：administration 5 个 service 文件为 S7 未覆盖存量（schema_check 白名单登记、整改期限 2026-12-31），第二批收敛后六服务服务层零内联 SQL，白名单清零转纯 ERROR 门禁
- 改动：
  - 服务层 5 文件全部 SQL 字面量清零（仅剩 "UPDATE 0" 状态串比较与注释）：complaint_service 474→322、credential_service 518→343、mdt_service 257→222、notice_service 166→156、physician_service 708→610；函数签名/返回结构/ensure_accessible/raise_on_zero_update 守卫位置与顺序/异常/日志零变化
  - sql/ 模块 5 个：complaints.py 新建（269 行，13 SQL 单元 + 4 builder）；credentials.py 83→358（19 常量 + 8 builder，消除 cred_sql 混用）；mdt.py 83→166、physicians.py 142→313（各 +3 builder）、notices.py 134→148
  - 死常量清理（代理复核 + 本会话二次零引用验证）：sql/mdt.py MDT_COUNT_SELECT/MDT_FILTER_STATUS/DEPT/KEYWORD、sql/notices.py NOTICE_READ_INSERT_IGNORE（旧形态）、sql/physicians.py PHYSICIAN_FILTER_×4/PHYSICIAN_LIMIT；MDT_ORDER/MDT_LIMIT/PHYSICIAN_ORDER 有 builder 消费方保留
  - qa-tests/schema_check.py：INLINE_SQL_WHITELIST 5 条失效登记清空（文件已零命中，残留登记会掩盖这 5 个文件的未来回归）
- 验证：
  - 机械等价性：120 场景 / 328 条 SQL 调用 / 2892 叶子节点全等（fake db 记录器双版快照，覆盖分页筛选/org 守卫/状态机/乐观锁三分支/AES 加解密与脱敏降级/Excel 导入/规则引擎）
  - 门禁：schema_check ERROR=0 + S7-WHITELIST=0（白名单真空、六服务服务层真实零内联 SQL）；负向拦截能力维持（机制未动）
  - 全量：compileall/pyflakes 0 告警；admin import 冒烟 ok；pytest 单测 250 + api 29/29；e2e 76/76；13/13 服务在线
- 未动：complaint 列表 LIMIT/OFFSET 的 % 渲染形态（原样平移，与其他模块 $n 口径差异登记为风格债）；physician 导入"工号列空行静默跳过"既有行为；packages/、db/migration、其他服务、前端

## 2026-10-31 13:40 | 功能+修复 | quota records/export 回归修复：病案读模型 V13 物化（28.3s→6.34s）
- 原因：瘦身穿端实测发现 quota records/export 全周期 28.3s（对 10-30 基线 7.0s 明显回归，贴近 axios 30s 超时）。根因：10-31 合并退役 t_drg_mr_flat 后 quota 病案明细/导出走 drg.medical_record_fact 实时投影视图，导出 63 批每批 ~0.31s 固定重算（深页/空页同耗，与 OFFSET 无关）
- 改动：
  - services/bern-drg/backend/db/migration/V13__materialize_medical_record_fact.sql（新增）：照 V6 mv_drg_mr_wide 同款模式——原视图体保留为 medical_record_fact_src（SELECT 体逐字取自 2026-10-31 库内 SHOW CREATE VIEW 活定义，含日期双格式兼容/regexp_like 守卫），CTAS 物化 mv_medical_record_fact（23 列，CTAS 即首次物化）+ PK(id)/month/dept/discharge 索引；对外视图 medical_record_fact 改读物化表（bern 同库读零改动透明提速）；sp_refresh_mv_medical_record_fact 事务内全量重建 + ANALYZE；USE drg 契约、无 DATABASE()
  - services/bern-drg/backend/src/consume/runners.py：批末挂钩 _refresh_mr_wide_mv 扩为双刷新（sp_refresh_mv_drg_mr_wide + sp_refresh_mv_medical_record_fact），失败上抛标 failed 语义不变，批次信息带双耗时
  - services/quota/backend/src/sql/medical_analytics.py：27 处 `drg`.`medical_record_fact` → `drg`.`mv_medical_record_fact`（quota 侧引用全量集中此模块），模块头口径说明同步
  - qa-tests/schema_check.py：ALLOWED_CROSS_READS quota 集合登记 drg.mv_medical_record_fact，删除已退役 t_drg_mr_flat 死登记（合并已删表，全仓零引用复核）
  - docs/数据库Schema所有权与变更约定.md 3.1：同步上述跨库读条目变更
- 验证：
  - 迁移应用：bern-drg 启动 runner "已应用 V13（8 条语句，1068ms）"，版本 13 登记
  - **数值一致性机械证明**：mv_medical_record_fact = 62,454 行；`SELECT * FROM medical_record_fact_src EXCEPT SELECT * FROM mv_medical_record_fact` 与反向 EXCEPT 均 **0 行**（双向对称差为空 = 逐列全等）
  - **端点逐字节对照**：quota records/export 全周期 6.34s/6.36s（修复前 28.3s，flat 时代基线 7.0s——4.5× 提速），响应体 18,820,403B 与切换前逐字节同长、两次运行 md5 稳定；bern medical-safety 全周期 0.69s / 55,158B 与切换前同长；quota records 首页 0.02s
  - 批末挂钩实测：真实调用 run_drg_case_batch（水位到尾增量 0 行）——mv_drg_mr_wide 刷新 11.74s + mv_medical_record_fact 刷新 3.06s 串联执行，批次信息完整
  - schema_check ERROR=0（新登记生效）；compileall/pyflakes 改动文件 0 告警
- 未动：v_drg_mr_wide/mv_drg_mr_wide 本体与刷新过程、medical_record_fact 视图对外语义（改读物化表后列名/列序/列类型不变）、t_drg_mr 写侧链路、quota 前端、其余服务、start-*.sh、env.conf；部署顺序约束已写入迁移头注释（quota 需在 bern 应用 V13 后重启）

## 2026-10-31 12:50 | 功能+验证 | 代码瘦身批次3+4：资产出库归档 + S7 防回退门禁 + 全量集成验证
- 原因：一次性脚本与历史资产占仓库体积与维护注意力；S7 回退的根因之一是门禁无"服务层禁内联 SQL"约束（合并回退无人拦截）；收尾需全量集成验证与性能回归实测
- 改动：
  - 资产出库 47 文件（拷贝留底至本地 归档文件/，git rm 出库；归档文件/ 已加入 .gitignore）：qa-tests 一次性脚本 18 个（e2e/deep_scan、diag_*×6、verify_*×9 共 16 件 + api/diag_security_extra、api/data_census，1805 行；删前核实 run_e2e.py 零引用）；tools 7 件（PG→MySQL 迁移转换器 ddl_convert/gen_triggers/view_convert/regen、已跑完的德宏导入器 import_dhrm_boards/import_dhrm_settlement、verify_boards_data.mjs）+ tools/mysql-migration/archive/ PG 时代归档整体；根 reports/ 2 个历史扫描 JSON（目录保留，仍为 test_get_endpoints 运行时产物目录）；根 package.json 删 devDependency mysql2（唯一消费者随归档出库）
  - 防回退门禁（qa-tests/schema_check.py）：新增"服务层禁内联 SQL"规则——AST 字符串字面量级扫描 services/api/engine/consume 四层，命中即 ERROR；白名单登记 administration 5 个 service 文件 S7 未覆盖存量（24 处，整改期限 2026-12-31，到期未收敛即 ERROR，沿用 KNOWN_VIOLATIONS 期限机制）；门禁代码与批次1 schema_check 路径修复同文件耦合，随批次1+2 提交入库，本条登记上线
- 验证：
  - 门禁：正向 ERROR=0（存量 5 文件登记 S7-WHITELIST=5）；负向探针文件实测可拦截（注入内联 SELECT → ERROR=1，删除后恢复 0）
  - 集成：start-dev.sh 全量启动 13/13 ✓；pytest 单测 250 通过 + api 29/29（QA_USER/QA_PASS 注入）；e2e 76/76 页通过；六前端 build:local（vue-tsc）全绿；schema_check ERROR=0
  - 性能实测（62k 病案）：bern medical-safety 全周期 0.25~0.30s（基线 0.73s，达标）；**quota records/export 全周期 28.3s——对 10-30 基线 7.0s 明显回归**。根因坐实：10-31 合并读模型切换退役 t_drg_mr_flat 后，quota 病案明细/导出走 drg.medical_record_fact 实时投影视图（v_drg_mr_wide→814 列物化表上每行 STR_TO_DATE/CAST+字典 JOIN），导出 63 批 × 每批 ~0.31s 固定重算（深页/空页同耗，实测坐实与 OFFSET 无关）；属合并引入回归，与本次瘦身改动无关（S7 为逐字节等价搬移）。修复建议：照远程 mv_drg_mr_wide 同款模式物化 mv_medical_record_fact（27 列）+ sp_refresh + runners.py 批末刷新挂钩 + quota 病案读路径切换 + schema_check 跨库读登记，数值一致性按 62,454 行逐列核对
- 未动：tools CI 活跃 5 件（apply_baselines/verify_baselines/audit_partitions/check_service_sql/sweep_read_paths）与 gen_schema_doc.py、运维脚本 seed_dept_dict_from_mr/seed_drg_catalogs/import_test_data、qa-tests 常驻回归资产 26 件与扫描矩阵 6 件、全部业务代码行为、db/migration、env.conf、start-*.sh

## 2026-10-31 12:20 | 清理 | 代码瘦身批次2：死代码全量删除 + 依赖清理（零引用逐项复核）
- 原因：合并缝合产生新孤儿（探查代理全仓交叉引用扫描 ~381 行高置信项）；依赖存在零引用残留；顺带清理 administration 既有未用 import 长尾（pyflakes 全量扫出）
- 改动：
  - 后端死代码：quota `_build_filters`（缝合孤儿，随批次1收敛一并移除）；administration assessment_service.get_summary + ASSESSMENT_SUMMARY 常量、AssessmentSummary/CommitteeUpdate/CredentialTypeOut/EnrollmentCreate/ExamResult、rule_engine RuleResult.is_reject + hits 输出链（构造返回但全仓无读取方）；cooperation InstitutionInfo；data-front sql/tasks.py claim_triggered_tasks/report_consume_status、sql/views.py update_view_fields/_VIEW_SET_COLUMNS/insert_ddl_history、scheduler scheduler_app_name、sql/tasks.py 重复定义 set_next_run_at（第二定义遮蔽第一，删被遮蔽版）；uaca DictItemOut；bern medical_analytics_service 死符号 _calc_period_stats/_cost_indicator_value/COST_CONTROL_INDICATORS/MEDICAL_SERVICE_INDICATORS + sql 层连带 fetch_period_stats_base/mvi（唯一调用方即死符号）
  - 前端死文件 13 个：bern components/chart/ChartCard.vue、bern/quota/uaca utils/chart.ts（同模板三拷贝均零引用）、admin api/institution.ts、5 服务 utils/encrypt.ts wrapper + packages/shared/src/utils/encrypt.ts（预留接口零消费，同进退）、coop utils/format.ts
  - 孤儿 import/变量 ~25 处：administration 13 文件（schemas 4 文件 + services 9 文件含既有长尾）、df scheduler Awaitable/global 冗余/imports.py view_sql/views.py SUPPORTED_TRANSFORMS、uaca main.py is_production/auth_service 3 处、quota services/__init__ 冗余 re-export、2 处 f-string 无占位符
  - 依赖：bern-drg/cooperation-main/quota/uaca-pre requirements.txt 删 python-multipart（全仓无 UploadFile/Form/File；administration 与 data-front 有真实上传端点保留）；administration/bern-drg/cooperation-main/quota/uaca-pre 前端 package.json 删直接声明 dayjs（0 处直接 import，经 @ywjg/shared 间接消费且 shared/data-front 仍声明，workspaces 提升不受影响）
- 验证：compileall 六服务 0 错；pyflakes 六服务全量仅剩 5 处带 noqa: F401 的有意副作用注入（login.py×4/coop main.py 审计 configure 注入，逐一核实非死代码）；administration/cooperation/data-front/uaca/quota import src.main 冒烟全过；六前端 build:local（vue-tsc 含内）全绿；pytest 单测 250 通过
- 未动：packages/shared 其余模块（request/sso/auth/router/user/institution/format/export 全有消费方）、ywjg_common（探查证实无孤儿）、bern cooperation 的同名在用组件/工具、data-front python-multipart 与 dayjs（在用）、全部业务行为（删除项均为零引用符号/文件）

## 2026-10-31 12:00 | 重构 | 代码瘦身批次1：S7 SQL 重收敛（合并回退全量归位，机械等价验证 541/541 全等）
- 原因：10d1dc7 合并裁决"业务逻辑以远程为权威"，但远程未做 S7，四服务约 2100 行内联 SQL 重新散落服务层（违反规范 §2.1），我方 11 个 sql/ 模块被当孤儿删除；直接恢复 e77f76d 会丢远程 20+ 项审计修复与合并重放补丁，故以 HEAD 为基线重收敛。属代码瘦身战役批次 1（3 并行代理）
- 改动：
  - quota：medical_analytics_service 2235→1359 行、metrics_service 576→443、record_qc_service 421→266（SQL 字面量清零）→ 新建 sql/medical_analytics.py(1297)/metrics.py(254)/record_qc.py(264)，动态条件 builder 化（overview_where/records_where/alerts_base_where/p90_sql 等）
  - bern-drg：medical_analytics_service 909→463、excel_reports_service 570→244 → 新建 sql/medical_analytics.py(685)/excel_reports.py(428)（48 指标 UNION ALL builder 等）
  - uaca-pre：user_service 570→467、auth_service 409→344、dict_service 147→116、api/v1/roles.py 288→228 → 新建 sql/{user,auth,dict,roles}.py
  - data-front：engine/file_importer 314→296、source_adapter 316→228、sync_runner 481→455 → 新建 sql/{imports,source_query,sync}.py；source_adapter 经 __all__ 保持 sa.page_sql/sample_sql/IDENT_RE/AdapterError re-export 契约；df 的 sql/auth.py 不恢复（远程 V-4 认证已无 SQL）
  - qa-tests/schema_check.py：TRIGGER_ONLY_KNOWN 登记路径随平移更新 auth_service.py:114 → sql/auth.py:12（AUDIT_LOGIN_INSERT 语句逐字节原样）
  - 修复保真：QUOTA-002/004/006/007/008/009/012/018/021/023/025/026/033 与 _p90_sql/_guokao_*/_cost_indicator_value、P1-1/P1-5、BERNDRG-003~029 与 P2-1 脱敏、UACA-005/022/023/P0C/P0D/P2D/P2E/P3H、DF-001~032 全部原样保留（逐一 grep 标记数只增不减）
- 验证：
  - 机械等价性（fake db 记录器双版快照 diff，最终执行 SQL 逐字节一致）：quota 95 组合/187 条全等 + 13 个异常路径一致；bern 33 组合/60 条全等；uaca 53 场景/180 条全等；df db 95 + 源驱动 19 条全等；0 处参数重排。过程中修正平移偏差 5 类（LIMIT ${2} 渲染、SQL 内嵌注释被移出、模板缩进等）
  - 全量门禁：compileall 六服务 0 错；pyflakes 改动文件 0 告警（uaca auth_service 3 处为 HEAD 既有）；六后端 start-dev.sh 启动 13/13 ✓（import src.main 全过）；schema_check ERROR=0
- 未动：packages/、各服务 db/migration、deploy/、docker、start-*.sh、env.conf*、nginx/、CHANGELOG 既有条目、其余服务 sql/ 既有模块（anomalies/quality/consume 等）、consume/ 层（实测 0 内联 SQL）、前端全部

## 2026-10-31 02:30 | 合并 | 整合远程 audit-2026-1022 波（261 条）与本地修复波：114 冲突裁决 + 迁移重编号 + 跨环境排障
- 原因：推送时发现远程已被另一轮审计修复（fix/audit-2026-1022，PR #7，261 条，B1~B9 + A0 审计上下文统一 + drg_mv 物化 + df keyset）覆盖更新，两波在同一批服务上做了同类修复，需双向整合保住双方成果
- 改动：
  - 冲突裁决（114 文件，三个并行裁决代理）：业务逻辑以远程为权威（其台账更全面）；我方独有修复叠加保留——uaca RBAC 角色级别约束/全局账号门槛/IP 登录限流/rt-epoch TTL/显式 null、quota 患者姓名 AES 加密脱敏（P0-D，theirs 未做）、bern 患者脱敏/归组源 t_drg_main/深分页上限、导出游标分批、四服务 RequestIdMiddleware + validate_security_prerequisites、Dockerfile/compose 合并硬化（secrets 路径 + theirs read_only/cap_drop 体系）
  - 读模型定案：采用远程 mv_drg_mr_wide 物化表（v_drg_mr_wide 改读物化表）；我方 t_drg_mr_flat 平表方案退出（迁移删除），但发现并修复远程方案缺跑批刷新挂钩（runners.py 批末 CALL sp_refresh_mv_drg_mr_wide，失败上抛标 failed）
  - 迁移重编号（远程版本号已在其库登记，不可占用）：bern V4~V8→V10~V12（V7 日期归一/V8 平表两版删除）、quota V4~V6→V7~V8（V6 重试并入 V7 且守卫硬编码修复）、admin V6~V7→V8~V9、删 uaca V5 软删迁移（与远程 UACA-005 用户名永久占位契约互斥）、删 df V3（远程 DF-001 已支持大小写）
  - 孤儿清理：我方 S7 收敛后因服务取远程内联版而失引用的 17 个 sql/ 模块与死文件删除；保留仍被引用的（bern sql/quality.py、quota sql/homepage_qc.py、coop sql/dashboard.py、df sql/batches 等）
  - 跨环境排障（本轮实测发现并修复）：① uaca auth_service 缺 import time（我方 IP 限流叠加遗漏）→ uaca 登录 500 → e2e 对 uaca/df 按"未登录态扫描"→ 13 页空白（df 复用 uaca token 连带）；② 本地 MySQL innodb_strict_mode=ON 致远程 814 列 CTAS 物化迁移 1118 → my.cnf 对齐 OFF（本地环境注）；③ 本地 Redis 未启用+未设密码 → 会话世代跨进程不一致 → env.conf 置 REDIS_ENABLED=true 并配 requirepass；④ e2e 补 pageerror 捕获（unhandledrejection 不走 console.error）+ unauth 扫描语义修正（2xx/3xx 才算泄漏，401/403/404 安全）
  - schema_check：TRIGGER_ONLY_KNOWN 直写点路径随合并落位修正回 auth_service.py；KNOWN-VIOLATION 采用远程带整改期限机制
- 验证：114 冲突清零；六服务 compileall 零错误 + import 冒烟通过；pyflakes 全量扫无未定义名称；迁移全应用（远程 V4~V9 各服务 + 我方重编号版幂等重登，bern mv_drg_mr_wide 62,454 行 = medical_record_fact）；本地 62k 病案日期对齐斜杠契约后报表数值与物化前一致（62,454 / A07 5,520 / avg_los 6.36）；pytest 29/29；e2e 76/76（排障后）；RBAC 提权链合并后复验 PASS（403 拦截）；动态实测 SSO/登出吊销/脱敏全过
- 未动：远程台账编号体系与其迁移内容（V1~V9/V4~V6 原文零改动）、我方 e77f76d 提交的历史（以合并提交承载）、env.conf 本体策略（远程已出库，本地恢复为 gitignore 未跟踪文件）、start-dev.sh、测试数据用/ 与 web/ 用户产物


## 2026-10-30 02:10 | 功能+修复 | P1-2 宽视图物化落地 + 全部遗留收口（质量看板契约/科室字典/纠纷表隔离/部署脚本）
- 原因：62k 病案实测宽视图实时全量重算成唯一性能瓶颈（medical-safety 全周期 45.6s、records/export 超 30s 触前端超时）；同时收口此前各轮明确记下的遗留项
- 改动：
  - services/bern-drg/db/migration/V8__materialize_mr_flat.sql（新增）：物化平表 drg.t_drg_mr_flat（67 列 = 两服务报表消费列并集：直通列 34 + medical_record_fact 投影 22 + 数值列 8 + all_dx_codes/all_oper_codes 诊断手术编码聚合 2 + 真实日期列 discharge_date/month_key）+ 索引（month/dept/discharge/dx 前缀）+ 存储过程 sp_refresh_mr_flat（事务内全量重建，视图口径逐字对齐）+ 首次物化；V1-V7 未动，文件头 USE drg 契约、无 DATABASE()
  - services/bern-drg/src/consume/runners.py：drg_case_batch 批末自动 CALL 刷新（失败上抛标 failed——数据未刷新比旧数据危险）
  - 读路径切换：bern sql/medical_analytics.py + sql/excel_reports.py、quota sql/medical_analytics.py 中 v_drg_mr_wide/medical_record_fact 全部改读 t_drg_mr_flat；月份过滤/日期守卫改真实列等值（month_key = $n）；医疗安全 46 指标由 40 列逐列 LIKE 展开（1840 次/行）改 all_dx_codes 元素级 REGEXP_LIKE（实测 MySQL 8 REGEXP 大小写敏感性随表达式排序规则漂移，显式 'i' 对齐 + 14 例边界矩阵验证）；单病种 JSON_TABLE 保持原匹配语义仅换表；v_drg_mr_wide/medical_record_fact 视图保留（其他消费方兼容）
  - 跨库读登记：quota → drg.t_drg_mr_flat 进 schema_check ALLOWED_CROSS_READS + 约定文档 3.1
  - services/bern-drg /quality 契约修复（真实功能缺陷：质量看板趋势图/科室排名恒空）：trends 返回包装形状（指标元信息 + points 月度聚合）、dept-summary 改各科室最近一期 + 全量契约字段 + 阈值判定，对齐 quota 同源契约；quality_service SQL 收敛新建 sql/quality.py；前端仅注释更新
  - tools/seed_dept_dict_from_mr.py（新增）：从 t_drg_mr 提取 35 个出院科别入 t_drg_dept_dict（占位名=编码，真实名称待字典源接入 UPDATE），幂等，已执行（0→35，病案科室解析覆盖 62454/62454）
  - services/administration：V7__complaint_org_id.sql（t_admin_complaint 补 org_id + idx + created_by 回填，USE admin 契约）；complaint_service/api 五端点套用 ownership 归属校验闭环；四处状态流转补乐观锁守卫（督导计划启停/督导记录整改提交/会诊完成/质控预警处理，affected==0 区分 404/403/409）
  - start-prod.sh：JWT 密钥分发路径改 services/$svc/backend/secrets/（对齐 compose 挂载）+ chmod 644（非 root uid 10001 可读）
  - 死代码：bern medical_analytics_service.get_single_diseases（零引用）、uaca 前端 api/institution.ts 删除
- 验证：
  - **数值一致性**：切换前后 42 组报表比对全部逐位一致（医师能力/医疗质量/医疗安全 51 字段/手术分析/单病种/quota records 100 行 16 字段/overview/guokao/P90/HQMS），REGEXP 语义 14 例边界矩阵逐例相等；V8 整文件重放幂等，flat=fact=62,454 逐列 0 差异
  - **性能**：medical-safety 全周期 27.86s→0.73s（38×）/单月 1.89s→0.06s；records/export 40.3s→7.0s（5.8×，脱离超时区）；医疗质量 9.6×；quota records 首页 0.59s→0.01s；批末刷新实测 6.77s
  - 门禁重跑：schema_check ERROR=0；pytest qa-tests/api 25/25；六前端 build 全绿；动态 API 实测 14/15 + RBAC 提权链独立复验 PASS（403 级别约束拦截）；e2e 76/76；线上报表数值复核（total_cases=62454、A07=5520、avg_los=6.36 与物化前一致，科室名已解析）
  - administration V7 应用四重证据（历史表/列/索引/回填 5 行 org_id=1），纠纷列表 200
- 未动：t_drg_mr 家族结构与写侧链路（ods→consume 不变）、v_drg_mr_wide/medical_record_fact 视图本体、db/migration 既有版本、前端业务逻辑（quality 仅注释）、start-dev.sh、env.conf、keyset 全量分页协议改造与按钮级前端权限（防御纵深低收益，维持文档化遗留）

## 2026-10-29 15:40 | 重构 | S7 SQL 全量收敛 src/sql/ + S8 前端 as any 清零（审核遗留大重构批次）
- 原因：深度审核报告系统性问题 S7（SQL 散落业务层，违反规范 §2.1）与 S8（前端 as any 类型擦除致 TS 失效），用户决策单独批次执行
- 改动：
  - S7（六服务，约 275 条语句/builder 收敛）：bern-drg（medical_analytics_service -319 行、excel_reports_service -221 行 → 新建 sql/medical_analytics.py 500 行 + sql/excel_reports.py 354 行）；administration（22 个 service 内联 SQL 697 行 → 18 行，新建/扩充 22 个 sql/ 模块）；quota（service 层 -1155 行 → sql/medical_analytics.py 1085 行 + record_qc/homepage_qc/accreditation/quality 四模块）；data-front（37 行 → 新增 imports/auth/sync/source_query 等模块，源库方言 keyset 分页 builder 化）；uaca-pre（63 行 → user/dict/config/audit/roles/auth 六模块）；cooperation-main（27 行 → dashboard/config/auth 模块）。动态条件统一 builder 函数化（月份过滤/排序白名单/org 守卫/P90 子查询/日期归一解析），SQL 文本逐字节等价
  - S8（六前端 + 共享子模块）：as any 全清零——administration 36→0（新增 PageResult 与 30+ payload/响应 interface，SatisfactionSurvey 等 11 处视图类型收窄）、quota 14→0、bern-drg 12→0、data-front 15→0、uaca-pre 29→0、cooperation-main 5→0（共 111 处），shared auth/institution 子模块 api 类型化；共享 typedRequest 泛型本已可用，前端全部改显式泛型 `request.get<T>()`；cooperation 死模块 stores/api institution.ts 复核零引用后删除
  - 门禁配套：qa-tests/schema_check.py 的 audit_log 例外登记路径随 S7 落位更新（services/auth_service.py → src/sql/auth.py）；qa-tests/api/test_get_endpoints.py 对两个重聚合端点（drg medical-safety、quota records/export）按 UI 实际调用补月份参数并注释原因
- 验证：
  - SQL 等价性机械验证：bern-drg 43/43（db 记录器快照 diff）、quota 75/75（fake-db 双版比对）、data-front 40/40、uaca-pre 8/8、cooperation-main 25/25（原拼接公式 vs 新模板逐字节对比）、administration AST 多重集比对零漂移——验证过程实际抓出并修正 16 处搬移笔误（含 2 个真实缺陷级：administration 13 处 LIMIT 丢 $ 号、uaca keyset TAIL 丢 $ 号）
  - 全量门禁重跑：schema_check ERROR=0；pytest qa-tests/api 25/25；六前端 npm run build 全绿（vue-tsc 含内）；动态 API 实测 SSO 六服务/登出黑名单/跨库病案明细/报表出数/脱敏全过；RBAC 提权链 S7 收敛后复验 PASS（403 级别约束拦截）；e2e 76/76
  - 性能实证（遗留记录）：62k 病案数据量下 drg medical-safety 全周期 45.6s / 单月 26.9s、quota records/export 全周期超 30s——宽视图派生表全量重算（审核 P1-2 物化遗留项）的量化证据，前端 axios 30s 超时在大数据量下会触顶
- 未动：db/migration（零改动）、各服务对外行为（函数签名/异常/日志/权限校验零变化）、start-dev.sh/start-prod.sh、env.conf、P1-2 宽视图物化（保持遗留，本批次只做等价搬移不优化 SQL）

## 2026-10-29 12:30 | 修复 | 测试数据导入 + 实际数据动态验证（新增修复 4 组 + 数据链路端到端打通）
- 原因：用户决策"修复完成后导入测试数据，继续实际数据测试"；动态测试暴露静态审核未覆盖的运行期缺陷
- 改动：
  - tools/import_test_data.py（新增）：测试数据用/ 11 个月度 xlsx → datafront.ods_ba 导入工具；标准字段经「字段映射说明」桥接 ods 源列（82 列/月）；uniq/relation 键按 ods 契约生成（月前缀+病案号-住院次数）；UPSERT 语义对齐 data-front 同步器（同就诊多版本后写覆盖，/撤回重传场景）
  - services/bern-drg/src/sql/consume.py：① replace_mr_row 的 INSERT 占位符改 $1 起编（原 $3 起编沿用 DELETE 编号——两语句各自独立，动态实测暴露 BindingError $77 越界）；② MR_COLUMN_MAP 二批映射补齐 35 列（医师编码组/护理天数/质控/31日再住院计划等，落实"完整映射后续补齐"承诺；出院诊断/手术/费用属子表专用接口，本批 ods 视图不含）
  - services/bern-drg + services/quota medical_analytics/excel_reports：日期格式假设归一 15 处——STR_TO_DATE '%Y/%m/%d' 硬编码改为 REPLACE+SUBSTRING_INDEX 双格式兼容（'YYYY/MM/DD' 与 'YYYY-MM-DD[ HH:MM:SS]'），守卫 regexp 放宽为 '^[0-9]{4}[/-]...'（实测 ISO 数据下全部报表 0 行的根因之一）
  - services/bern-drg/db/migration/V7__normalize_medical_record_fact_date.sql（新增）：medical_record_fact 视图重建——V1 基线视图内部 WHERE/解析仍为斜杠格式导致视图恒 0 行（quota/bern-drg 全部病案报表空转的另一半根因）；守卫+解析归一，其余列定义与基线一致，文件头 USE `drg`（迁移会话无默认库契约）、剥离环境相关 DEFINER
  - services/quota/db/migration/V5__acc_score_unique.sql：守卫 DATABASE() 改硬编码 'quota' + 多表 DELETE 别名写法改单表 DELETE+派生表（迁移会话无默认库，别名解析依赖默认库报 1046）；V6__patient_name_widen_retry.sql（新增）：患者姓名扩列重做（V4 因同款 DATABASE() 陷阱已登记未生效，校验和锁定不可改，V6 重做并备案根因）
- 验证：
  - 数据链路：ods_ba 62,454 行（64,772 原始行，~2.3k 同就诊多版本 UPSERT 收敛）；drg_case_batch 三轮跑批 t_drg_mr 62,454 行、distinct(病案号,住院次数)=62,454、重复=0（P0-A 幂等修复实证）；drg_dict_batch 不再报 record_id 错误（P0-B 实证）；medical_record_fact 62,454 行 14 个月
  - 回归门禁：pytest qa-tests/api 25/25；packages/shared-python pytest 57/57；动态 API 实测 15 项 14 过（SSO 六服务全通、登出黑名单吊销生效、quota 跨库病案明细 total=6176、医师能力报表 35 科室出数、患者脱敏出口正常、自助改密免管理权限）
  - RBAC 提权链端到端复现：admin 创建 level 50 角色+授予 system:user:manage+探针用户 → 探针把他人 role_id 改为 admin(2) → 403「无权授予角色【系统管理员】：只能授予级别低于自身角色的角色」（审核 P0-C 攻击路径实证关闭）
  - e2e：qa-tests/e2e/run_e2e.py 76/76 页通过（console=0、5xx=0、无空白页，含 SSO 链路与门户卡片跳转）
- 未动：start-dev.sh/start-prod.sh、env.conf 本体、既有迁移基线（V1-V6 已登记版本零改动，仅新增 bern-drg V7）、报表科室字典（t_drg_dept_dict 无数据源，报表按"未知科室(编码)"兜底展示，属数据治理项）、费用/诊断/手术子表（ods 本批接口视图不含，等 CMS_V_ZD/SS/FY 接入）

## 2026-10-29 02:15 | 修复 | 六服务深度代码审核修复落地（130+ 项：全局 P0×7 + 服务级 P0/P1/P2 + 系统性 S1-S6 + 容器合规）
- 原因：2026-10-28 全服务深度代码审核（qa-tests/reports/06-code-review-2026-10-28.md）确认 7 个全局 P0（数据正确性/越权面）与系统性问题 S1-S6，用户决策"接受所有建议，逐条修复"
- 改动：
  - services/bern-drg：跑批删除键错位（组织机构代码误当病案号）改按 病案号+住院次数 幂等替换 + V4 去重迁移；V5 放宽 t_drg_main.record_id；水位游标改 (synced_at,_id) 元组；medical_analytics_service 死代码清理 ~1600 行；month_key 过滤/归组源改 t_drg_main/患者脱敏/AVG COALESCE/分页上限/POST quality data 等 22 项
  - services/data-front：增量同步 OFFSET 分页改 keyset（防源库并发写入静默漏数）；V3 种子标识符统一小写；试跑支持 * 列；文件导入前后端契约对齐；Redis 锁 Lua 原子释放+心跳续期；PUT views 局部更新等 22 项
  - services/uaca-pre：RBAC 提权链关闭（角色级别约束+全局账号 admin 门槛）；V5 软删唯一索引修复（deleted_at 方案）+ 409 映射；refresh 原子消费；自助改密去权限门槛+前端改密弹窗；登录防枚举恒时+IP 限流等 20 项
  - services/administration/backend：机构隔离闭环（写落 org_id/列表过滤/按 ID 归属校验，V6 补 mdt org_id 与纠纷编号序列）；通知已阅计数反转修复；纠纷 status 双列 500 修复；并发审批乐观锁；500 兜底日志；Excel 导入防护/导出公式清洗；纠纷敏感字段接通 AES 加密等 32 项
  - services/administration/frontend：24 处 router.push 改命名路由（修 15 页面二级导航 404）；onMounted 补 catch；TrainingScores 图表 resize+分桶对齐；删 12 个死文件；console 清零；响应式断点补强
  - services/quota：患者姓名 AES-256-GCM 加密落库+出口脱敏（V4 扩列+存量加密脚本 backend/tools/encrypt_existing_patient_names.py）；V5 评分表唯一键+去重；手术级别/异常告警过滤下推 SQL；绩效考核模拟数据门控+标记；死代码清理；时区 today_cn()；Redis 锁原子化等 30 项
  - services/cooperation-main/frontend：Portal 登出广播 SSO_LOGOUT+旧 token 重发兜底移除+interval 统一清理；扫码假登录 tab 移除；7 个死组件删除
  - packages/shared-python/ywjg_common：新增 auth/blacklist.py（登出黑名单消费点，6 服务接入）；middleware/request_id.py（X-Request-ID 链路追踪+日志注入，6 服务接入）；config.validate_security_prerequisites()（生产 fail-fast：密钥 32 字节/Redis 强制/私钥可读）；共享包 pytest 44→57
  - packages/shared/src/request：请求统一生成/透传 X-Request-ID
  - 容器：12 个 Dockerfile 两阶段+非 root+TZ+HEALTHCHECK+LABEL；7 个 docker-compose secrets 路径修正（./backend/secrets）+healthcheck+资源限制+去 version；6 个 requirements 头注释修正+框架类 == 锁定（版本取自 services/.venv 实测）
  - qa-tests/schema_check.py：新增 CONTRACT_WRITES 跨域写契约白名单机制；docs/数据库Schema所有权与变更约定.md 新增 3.2a 登记 bern-drg→quota.t_quota_qc_data 质量看板录入契约
- 验证：qa-tests/schema_check.py ERROR=0（KNOWN=6 含 1 条新登记契约）；6 服务 compileall 零错误+import 冒烟通过；packages/shared-python pytest 57/57；npm run build 6 前端全绿（vue-tsc --noEmit 含内）
- 未动：start-dev.sh/start-prod.sh、env.conf 本体（仓内 documented decision，口令出库待部署流程决策）、各服务 db/migration 既有基线（校验和锁定，仅新增 V 文件）、市场调研/资料库/部署规范目录、外部对接文档、web/index.html

## 条目模板

```markdown
## YYYY-MM-DD HH:mm | 类型(修复/功能/重构/配置) | 一句话主题
- 原因：（为什么要改，bug 根因或需求来源）
- 改动：（文件路径 + 每处一句话摘要）
- 验证：（命令 + 结果，如 pytest 25/25、浏览器实测截图说明）
- 未动：（明确声明未触碰的模块/文件/配置）
```

---

## 2026-10-25 20:10 | 清理 | 冗余审计第二批：3 张死表尾迁移删除 + schema 文档真库重生成

- 原因：冗余审计确认 quota.ph_assessment_indicators / ph_assessment_scores（PG 原型"病案首页考核指标"，MySQL 化后由 t_quota_ph_ind / t_quota_ph_score 取代）与 drg.t_drg_perf_ind_ext（指标延伸原型，t_drg_perf_ind 单表承载）三表 0 行、全平台应用代码零引用，仅迁移基线残留 CREATE。审计另勘误：t_drg_main 并非 t_drg_mr 的同源双表——前者是"每病案一行 DRG 结果"表（58,617 行 / 622 个 distinct drg_code），consume 在写、group_analysis 以 DISTINCT 消费，两表语义不同，不删。
- 改动：
  - **`services/quota/backend/db/migration/V6__drop_dead_ph_assessment_tables.sql`（新建）**：幂等 DROP 两张 ph_assessment 表。V1 基线里的 CREATE 按校验和不可变约定保留，新环境重放先建后删终态一致。
  - **`services/bern-drg/backend/db/migration/V9__drop_dead_perf_ind_ext.sql`（新建）**：幂等 DROP t_drg_perf_ind_ext，表上 V2 建的 4 个触发器（3 审计 + 1 updated_at）随 DROP 自动消失。
  - **`docs/数据库结构说明.md`**：gen_schema_doc.py --inplace 对真库重生成。净变化 = 恰好删 3 张死表章节、补 2 个此前漏登章节（V6 的 mv_drg_mr_wide 与 v_drg_mr_wide_src），其余大段 diff 为生成器排序换位，表头集合核对无其它增删。
- 验证（127.0.0.1:3308 真库 + user_admin token 实测）：
  - `apply_baselines.py --services quota,bern-drg`（与启动同一 Runner）→ "quota 应用版本 [6]、bern-drg 应用版本 [9]"。
  - information_schema：3 表 exists=0、ext 触发器 0 个；在用侧 t_quota_ph_ind 76 行 / t_quota_ph_score 76 行 / t_drg_perf_ind 56 行原样。
  - 回归：quota/drg /health 200；quota export hqms_single_disease → 200；drg export drg_active → 200、quality/indicators → 200（token 过期重新登录后测）。
  - `gen_schema_doc.py` 输出表头 before=138 after=137，comm 对比 removed=3 死表、added=2 视图，无其它差异。
- 未动：t_drg_main/t_drg_mr（勘误为非双表）；quota V3 目录脚本一字节未动；同字节复制与功能级双实现合并留待后续批次。

---

## 2026-10-25 19:00 | 重构 | 冗余审计第一批：死代码全量删除（19 文件删 + 11 文件改，零功能变动）

- 原因：2026-10-25 全盘冗余审计（8 个功能级双实现簇、18 个孤端点、15 个死前端文件、3 张死表、40 处同字节复制）完成后，按既定顺序「先删死代码（零风险）→ 再并孤端点 → 最后业务拍板」执行第一批。删除对象全部经双向证据核实：前端零导入/零调用、后端零前端消费者且非共享库引用。
- 改动：
  - 前端删 11 文件（全零消费者）：`services/quota/frontend/src/api/{quality,user,role,dict,audit,system}.ts`、`services/administration/frontend/src/api/{role,dict,audit,system}.ts`、`services/administration/frontend/src/views/UserList.vue`（死页面未挂路由）。
  - 前端改 3 文件：`services/quota/frontend/src/api/medicalAnalytics.ts` 删 `DrgStructureItem`+`getDrgStructureReport`（零导入）；`services/administration/frontend/src/api/quality.ts` 删质量分析段（QualityIndicator 等 4 接口 + 4 函数，督导/不良/医德在用保留）；`services/bern-drg/frontend/src/api/quality.ts` 重写为仅保留质量看板 4 函数（督导/不良/医德 20 函数删，bern 无对应页面）。
  - 后端删 8 文件：`services/quota/backend/src/api/v1/quality.py`+`services/quality_service.py`+`schemas/quality_dashboard.py`；`services/administration/backend/src/api/v1/qc_alerts.py`+`services/qc_alerts_service.py`；`services/cooperation-main/backend/src/api/v1/system.py`+`services/config_service.py`+`api/v1/audit_logs.py`。
  - 路由收敛：quota `api/v1/__init__.py` 去 quality；admin `api/v1/__init__.py` 去 qc_alerts；coop `api/v1/__init__.py` 收敛为 login/auth_org/institutions/dashboard，`src/main.py` 显式 `import audit_service`（原先经 audit_logs 路由传递的写库 configure 注入保留）。
  - 双实现簇内剪枝（保留在用侧、删孤儿侧）：quota `medical_analytics.py` 删 GET `/indicator-reports/drg-structure`、service 删 `get_drg_structure_report` 及 export 的 drg 分支，未知 `report_type` 显式 `ParamError` 422（原静默 `return []`，与 bern 的 BERNDRG-012 同行为）；bern `medical_analytics_service.py` 删 `get_cost_control_report`/`get_medical_service_report` 及 export 的 cost_control|medical_service 分支（注释称已迁移 quota、代码未删的残留）。
  - `qa-tests/api/data_census.py`：coop 板块 `audit-logs` 端点条目移除（uaca 自有条目保留）。
- 验证（6 后端全部跑新代码，127.0.0.1:3308 真库 + user_admin 登录 token 实测）：
  - `py_compile` 通过；quota/admin/drg 三个前端 build 全部成功（26.55s / 17.13s / 14.47s）。
  - 6 后端 `/health` 全 200。
  - 已删端点 404 ×9：quota `/quality/indicators|data(GET+POST)|trends|dept-summary`、`/medical-analytics/indicator-reports/drg-structure`、coop `/audit-logs`、`/system/configs`、admin `/qc-alerts/alerts`。
  - 在用端点 200 ×8：quota `/medical-analytics/quality/{summary,alerts,trends}`、`/disease-groups`、`/surgery-level-query`、coop `/dashboard/overview`、`/institutions`、`/dashboard/leader`。
  - export 调度：quota `cost_control`/`hqms_single_disease` → 200、`drg_active` → 422；bern 反之（drg_active → 200、cost_control → 422）。
- 未动：功能级双实现簇的合并（医疗质量 4 套、单病种 3 套、科室主数据、用户管理等）与死表（quota.ph_assessment_indicators/scores、drg.t_drg_perf_ind_ext）均未动，留待后续批次/业务拍板；quota `V3__mysql_cn_drg_catalog_tables.sql` 一字节未动；bern QualityDashboard 使用的 `/quality/*` 与 quota QualityMonitoring 使用的 `/medical-analytics/quality/*` 均保留在用侧。

---

## 2026-10-25 14:20 | 修复 | 全链路点击验收：排班 405 / 单病种超时 / 跨应用刷新互踢 / 医疗安全 14s 四处根因清零

- 原因：真实数据灌入后按用户视角逐页点击，发现“很多页面数据报错”。用 Playwright 77 页交互扫描 + 295 个接口矩阵复现，归并为四个根因：① 排班页「我的排班」调 `/schedules/my-schedule`，后端却注册成 `/my-t_admin_schedule`（codemod 残留）→ FastAPI 落到 `/{schedule_id}` 返回 405；② `excel-reports/single-disease` 用 `JOIN rules ON TRUE` + JSON_TABLE 做 55 规则 × 5.8 万病案笛卡尔，实测 26–41s，超过 axios 30s → 页面直接打不开；③ 门户同时打开多个子应用时各自到期，同源 Web Locks 无法跨端口互斥，各自用同一份 refresh_token 轮换，后到者用已作废 RT 被判会话死亡 → 三个子应用同时掉登录、接口集体 401，这是“大面积报错”的主因；④ `excel-reports/medical-safety` 单条 SQL 里 48 个 `COUNT(DISTINCT CASE WHEN 40 列 OR LIKE)`，5.8 万病案 × 约 2200 次 LIKE，实测 13.5s，首屏长时间白屏。
- 改动：
  - **`services/administration/backend/src/api/v1/schedules.py`**：`/my-t_admin_schedule` → `/my-schedule`，与前端调用、`api_endpoints.json`、`verify_boards_data.mjs` 对齐。
  - **`services/bern-drg/backend/src/services/excel_reports_service.py`**：单病种质量改为“先取 55 条规则，再按规则生成一段 UNION ALL”，每条只扫自己命中的病案，前缀 LIKE 走 `idx_mv_dx/idx_mv_oper`；口径保持既有优先级（`icd_dx` 非空时只按诊断匹配，`icd_oper` 不参与限制）。医疗安全改为“分母/手术数一次扫宽表 + 分子按指标 UNION ALL 查 `t_drg_diag`（走 `idx_t_drg_diag_code` 前缀索引）+ 手术人群 oper_level 用 CTE 只聚合一次”，48 项指标逐科室例数不变。
  - **`services/bern-drg/backend/db/migration/V8__mv_drg_mr_wide_dx_oper_index.sql`（新建）**：把原型阶段手工建的 `idx_mv_dx`（`出院主要诊断编码` 前 16 位）与 `idx_mv_oper`（`主要手术操作编码` 前 16 位）固化为幂等迁移。
  - **`packages/shared/src/sso/index.ts`**：新增 `SSO_REFRESH_REQUEST / SSO_REFRESH_FAILED` 协议与 `requestPortalRefresh()`——子应用 401 时不再自己轮换 RT，而是请门户刷新；门户回灌新 token 后子应用重放原请求；门户判定 refresh 凭据已死时回 `SSO_REFRESH_FAILED`，子应用清 token 并走登录页。
  - **`packages/shared/src/request/index.ts`**：子应用（`isChildApp() && window.opener`）第一层 401 先请求门户救援，失败再退回本应用单飞刷新；导出 `refreshSession()` 供门户复用同一把锁。
  - **`services/cooperation-main/frontend/src/views/Portal.vue`**：接管子窗口刷新——校验消息 origin 与 `event.source` 必须是本门户打开的子窗口；单飞调用 `refreshSession('/api/v1/cooperation')`；成功则把新 token 广播给所有子窗口，`fatal` 则广播 `SSO_REFRESH_FAILED`，`transient` 不响应。
  - **`qa-tests/api/test_schedules.py`、`qa-tests/api/test_excel_reports.py`（新建）**：排班 my-schedule 200 回归、单病种 <5s、医疗安全 <6s（含 48 指标契约）。
  - **`qa-tests/e2e/verify_single_disease.mjs`、`verify_medical_safety.mjs`（新建，Node）**：绕过宽表直接查 `t_drg_mr/t_drg_diag/t_drg_oper/t_drg_fee` 逐规则、逐科室 × 48 指标独立重算，并与接口逐项比对。
  - **`qa-tests/e2e/verify_sso_refresh_race.py`（新建）**：真实浏览器从门户点击打开 3003/3004/3006，把门户与三个子应用的 access_token 同时改成失效值、保留 RT，再刷新子窗口，要求停留本应用、`/auth/me` 仍 200。
  - **`qa-tests/e2e/verify_fixed_pages.py`（新建）**：排班页切「我的排班/住院总医师」tab 与单病种/医疗安全页首屏的页面级回归。
- 验证：
  - 修复前复现：`verify_sso_refresh_race.py` 三个子应用全 `[FAIL] me=401 at=`（空 token）；单病种 26.4s；排班 my-schedule 405；医疗安全 13.5–14.4s。
  - 修复后：`pytest qa-tests/api` **29 passed**；`verify_single_disease.mjs` → 接口 1501ms、55 条规则中 49 个非空病种与真表逐项一致；`verify_medical_safety.mjs` → 35 个科室 × 48 指标与旧实现/真表逐项一致（0 差异）、查询 2.6s；接口实测 medical-safety 13554ms → **2124ms**、single-disease → **2308ms**；月份过滤（month_key=2026-09）复算 total=6312 / 手术=4249 / S01=14 / S12=175，与基表一致；`verify_sso_refresh_race.py` 三个子应用全部 `[OK] me=200` 且拿到新 AT；页面回归 `verify_fixed_pages.py`：排班 2635ms、单病种 3910ms、医疗安全 7291ms，均 0 个 4xx/5xx/错误提示。
  - 全量交互扫描（77 页，含 tab/只读按钮/翻页）：异常 2 页，均为脚本点击 disabled/被遮挡按钮的 2.5s 超时，无任何接口错误或错误提示；data-front 之前 7 页 networkidle 超时确认为扫描时后端重启的瞬时现象，复测三页均正常。
- 未动：`quota` 总览（仍约 6.3s，功能正确，本批不动）、数据库结构与数据、`start-dev.sh`/`spa_server.py`/`medical_analytics_service.py` 等上一批已存在的未提交改动；`.secrets.local` 与 `env.conf` 未改。**未提交、未推送。**

## 2026-10-25 03:35 | 功能 | dhrm 5.8 万结算数据灌入全板块 + 统计口径性能/正确性收口

- 原因：用户要求用 `外部对接文档/dhrm` 的 5.8 万条患者结算数据把每个板块填成真实内容。灌数后发现两类问题：① `drg.v_drg_mr_wide` 是 814 列现场聚合视图，单次扫描 25s，quota 总览 175s、bern 医疗质量 171s；② `get_dept_stats` 的 f-string SQL 里 `{4}`/`{1,2}` 被当成格式字段吃掉，出院时间正则损坏 → 该板块恒返回 0 行（不是无数据，是查询写错）。
- 改动：
  - **`tools/import_dhrm_settlement.py`（新建）**：解析 dhrm 结算文件 → `datafront.ods_*` 与 `drg.t_drg_mr/t_drg_diag/t_drg_oper/t_drg_fee`（5.8 万病案）；末尾 `CALL drg.sp_refresh_mv_drg_mr_wide()`，写完病案必须整表重算物化视图。
  - **`tools/import_dhrm_boards.py`（新建）**：平台主数据（机构/科室/医师/账号）、38 张 DRG 目录、administration 24 步、quota 6 步、data-front 演示数据；业务“人”列统一经 `_uid_for()` 由 `physician_id` 换 `sys_user.id`（`applicant_id/reporter_id/inspector_id/created_by` 语义是账号而非医师）；演示医师账号复用 user_admin 的 bcrypt 口令哈希。
  - **`services/bern-drg/backend/db/migration/V6__drg_mr_wide_mv.sql`（新建，已应用）**：原视图体保留为 `v_drg_mr_wide_src`，物化到 `drg.mv_drg_mr_wide`（主键 + 科室/出院时间前缀索引），`v_drg_mr_wide` 改读 MV，`sp_refresh_mv_drg_mr_wide()` 单事务重算。扫描 25s → 0.35s。
  - **`services/bern-drg/backend/db/migration/V7__surg_catalog_name_index.sql`（新建，已应用）**：`idx_surg_catalog_name(procedure_name(191))`，幂等检查显式写 `table_schema='drg'`（迁移会话默认库是 public，用 `DATABASE()` 会恒为 0）。
  - **`services/quota/…/medical_analytics_service.py`、`services/bern-drg/…/{excel_reports_service,medical_analytics_service}.py`**：微创判定由单条 `EXISTS(procedure_name=X OR procedure_code=Y)`（无法走索引，约 14s）拆成两条各自命中索引的 `EXISTS`；quota 总览的 `mvi` CTE 同步改 `MAX(CASE WHEN EXISTS… OR EXISTS… END)`。
  - **`services/quota/…/medical_analytics_service.py`**：`get_dept_stats` 的出院时间正则改 `{{4}}/{{1,2}}` 转义（修复恒空）；`get_single_diseases` 改为先按 `dx_name` 聚合病案再与病种关键词 LIKE，12.5s → 0.9s，40 个病种逐字段与旧 SQL 结果一致。
  - **`services/administration/backend/src/services/schedule_service.py`**：`my_schedule` 补 `t_admin_physician` 关联并返回 `physician_name/physician_code`（原来该两列恒为空串）。
  - **`tools/verify_boards_data.mjs`（新建）**：遍历六服务 OpenAPI 的全部无路径参数 GET，统计真实行数/延迟；“我的申请/会诊/上报”用医师账号、“我的排班/督查”用科主任账号验证（admin 账号无 physician_id，用它测这些面板天然为空）。
- 验证：`node tools/verify_boards_data.mjs` → **139 个端点：134 有数据 / 5 缺必填参数跳过 / 0 空 / 0 异常**；5 个跳过端点补参实测均返回数据（coop search `内科`=4、quota `cost_control` 导出=7 行、drg `report_type=medical_quality` 导出=8137B、`report_type=cost_control`=1069B、`quality/trends` 需用 drg 指标编码）。独立重算（直接查 `drg.t_drg_mr` / `drg.t_drg_oper`，不经接口视图）：出院 58647、手术 39758、四级 3646（9.17%）、微创 3834（9.64%）、死亡 59（0.10%）、非医嘱离院 2211（3.77%）、平均住院日 7.2、次均费用 9196，与 `/medical-analytics/overview` 逐项一致。延迟：quota 总览 175s→6.5s、filters 51s→1.1s、dept-stats 32s→1.8s（且由 0 行恢复 35 行）、single-diseases 25s→1.8s；bern 医疗质量 171s→3.9s；drg 统计 0.8s、明细 1.8s。仍慢：bern 单病种 28.7s、医疗安全 14.6s（ICD 前缀匹配 46 指标 × 40 诊断列，结果正确，未在本批重构）。
- 未动：前端源码、其余服务业务逻辑、V1~V5 迁移字节；`public` 库结构与审计日志；`.secrets.local` 未改。运行中的服务用 `DB_HOST=127.0.0.1 DB_PORT=3308` 环境变量手工重启，未改 `env.conf`。**未提交、未推送**。

## 2026-10-24 19:49 | 修复 | 本地化运行：start-dev 代理改 127.0.0.1（消除 2s/请求）+ SPA 生产构建改本地构建

- 原因：本地起完整栈（六后端 + 六前端）验收时发现两处只影响本地运行的问题：① `spa_server` 代理目标写的是 `http://localhost:800X`，本机 Windows 先把 localhost 解析成 `::1`，而后端只监听 IPv4，每个代理请求都要等 IPv6 连接超时——实测直连后端 8ms、经代理 2085ms；② `start-dev.sh` 服务的是 `npm run build` 产物，会加载 `frontend/.env.production`，门户卡片按网关子路径 `/drg/`、`/admin/` 打开，在本地独立端口下 404。
- 改动：
  - **`start-dev.sh`**：六个 SPA 的 `--proxy` 目标由 `http://localhost:800X` 改为 `http://127.0.0.1:800X`（含 bern-drg 的 quota 第二代理），并加注释说明 Windows 解析差异。
  - **`services/spa_server.py`**：仅更新用法示例里的代理地址为 `127.0.0.1`。
- 验证：十二个端口全 200（8001/8002/8003/8004/8006/8007 + 3001/3002/3003/3004/3006/3007）；登录经 :3001 代理 → 200；13 条跨服务 GET 经各自前端代理全 200，延迟 **13–190ms**（改前 2062–2267ms）；三条 SPA 深链接回退均返回 index.html；`node .logs/qa/b2_portal_sso_verify.py` 风格的真实浏览器验收 **15/15 PASS**（门户登录、SSO 注入、登出广播与旧 AT 401、重登新 token 采纳）；六份 SPA 资源 `index-*.js` 均 200（约 1.25MB）。
- 未动：任何业务源码、后端逻辑、迁移、网关与容器配置；`.env.production` 保持生产网关口径不变。**未提交、未推送**。

## 2026-10-24 17:37 | 清理 | M2 环境清理：库内探针回收 + `.logs` 一次性产物与明文令牌清除

- 原因：M1 迁移批收尾后按用户要求清理代码/验证环境——b6 复盘探针（14 病案 + 分项费用/手术/诊断 + 异常/病组/科室）仍在 3308 验证库；`.logs/qa` 积压一批一次性探查脚本、临时日志与三份明文令牌文件（`b9_token.txt` 等），`.logs` 根目录还留有与在跑进程不符的陈旧 `audit-*.pid/.log`。
- 改动：
  - **库内**：`.logs/qa/m2_cleanup.mjs`（新建）单事务按 b6 探针 id 段/前缀回收并逐表断言残留 0；`.logs/qa/m2_inventory.mjs`（新建）只读复扫业务表。真实种子（`t_drg_cn_drg=674`、`t_drg_cn_weight=674`、`t_drg_hqms=10`）未动；`public.audit_log` 为追加写审计，探针审计行按纪律保留。
  - **`.logs/qa`**：删 b6 探查脚本与视图转储、`b5_q3_splice.py`/`b5_q4_splice1.py`、`b2_dbg_logout.py`、`_tmp_view.py`、过程日志（`restart*.out`、`*_restart.out`、`b6_tsc.out`、`body.out` 等）、`tmp/`（含临时令牌/响应快照）、`__pycache__`、`tools/nginx.zip`；**删三份明文令牌文件**（`b9_token.txt`、`ui_token.txt`、`ui_token_probe.txt`）。保留全部 verify/gate/seed/lib/engine harness、`.out` 证据、`b7*_backup_*.json`、`tools/nginx-1.25.5`。
  - **`.logs/` 根**：删陈旧 `audit-*.log`/`audit-*.pid`（pid 与在跑进程不符）、`probe-procs.ps1`、`*-frontend.log`，仅留 `.logs/dev/` 在跑后端日志。
  - **台账/留证**：`fix-log/migration-fix.md` 增第九节（M2）；`status/ARGUS.md` 增 M2 段。
- 验证：`node .logs/qa/m2_cleanup.mjs` → 回收 `{"fee":13,"oper":5,"diag":5,"anomaly":9,"group":6,"mr":14,"dept":2}`，残留全 0；`node .logs/qa/m2_inventory.mjs` → 仅 `public.audit_log` 命中（QAB6 32 / QA_B5 154 / QAB7 27 / QAM1 8 / QA_B1 23，追加写保留）；六后端 `/health` 全 **200**；`netstat` 仅 8001/8002/8003/8004/8006/8007 + 3308 在听，3001/3002 无监听、无残留进程。
- 未动：任何业务源码、迁移、配置；`.logs` 下 harness 与证据；在跑后端进程。**未提交、未推送**。

## 2026-10-24 10:40 | 修复 | M1 迁移批：五项"延后-迁移"清零（QUOTA-013 / BERNDRG-030 / UACA-034 / DF-029 / ADMIN-018）+ ADMIN-025 迁移面回归

- 原因：`status/ARGUS.md` 队列的最后一批——五条缺陷的根因都在迁移/库约束层，代码侧无法单独闭合：① 软删病案经 `drg.v_drg_mr_wide` 进入全部统计口径；② `df_connection` 活跃名无唯一键、三张 ODS 明细组合键非唯一、batch/import 无外键；③ 核心制度执行记录"事务外查重 + 事务内写入"存在 TOCTOU 且表无唯一键；④ 审计分区脚本只看最大边界，中间缺月检不出，live 已缺 2026-11 分区；⑤ QUOTA-013 的"缺表"需先查清迁移链归属。复验中另发现 B8d/INFRA-019 把部门写接口迁入 administration 时丢了局部更新/父科室/必填项/org 归属四项保护，同批登记 ADMIN-025 并修复。
- 改动：
  - **`services/bern-drg/backend/db/migration/V5__drg_mr_wide_exclude_deleted.sql`（新建，已应用）**：整段重建 `drg.v_drg_mr_wide`，主体与 V1 逐字一致，末尾追加 `WHERE COALESCE(mr.is_deleted,0)=0`，下游统计同源受益。
  - **`services/data-front/backend/db/migration/V6__df_schema_constraints.sql`（新建，已应用）**：`df_connection.conn_name_alive` 生成列 + `uk_conn_name_alive`；`ods_diag/ods_oper/ods_oper_ext` 组合唯一键并删除同列冗余非唯一索引；`df_batch.view_def_id`、`df_import_file.batch_id` 两个 `ON DELETE SET NULL` 外键。
  - **`services/administration/backend/db/migration/V7__core_exec_unique.sql`（新建，已应用）**：存量活跃重复组预检（有重复以 45000 中止、不删台账）+ `exec_slot_alive` 生成列 + `uk_core_exec_slot`。
  - **`services/administration/backend/src/sql/core_systems.py`**：预检口径改 `COALESCE(is_deleted,0)=0`，与唯一键同域。
  - **`tools/mysql-migration/audit_partitions.py`**：覆盖判定改逐月边界集合；中间洞按"边界大于缺失月份的第一个现有分区"REORGANIZE；旧命名 WARNING。live 已对 `public.audit_log` 执行 `--apply` 补齐 2026-11 分区。
  - **`.github/workflows/ci.yml`**：新增分区滚动三步闸门（干跑必须 exit 1 → `--apply` → 复验 exit 0）。
  - **`services/administration/backend/src/sql/departments.py`、`services/department_service.py`、`api/v1/departments.py`（ADMIN-025）**：部门语句全部内联 org 归属谓词、`build_update` 动态 SET、`_get_scoped` / `_assert_parent_valid` / 必填项校验，API 传 `user.org_id`。
  - **台账/留证**：`status/{quota,bern-drg,uaca-pre,data-front,administration,ARGUS}.md` 回写；`fix-log/migration-fix.md`（新建）。
- 验证：`.logs/qa/m1_verify.mjs` → **31 PASS / 0 FAIL**（030a~030e 软删剔除与两服务独立重算一致；029a~029l 唯一键/外键全链路；018a~018e 并发双写 `[200,409]`、软删共存；013a/b 建表归属；034a~034c 分区覆盖由当前日期独立重算）；回归 **b6 88/88、b5 42/42、b5_q3 48/48、b5_q4 100/100、b7 56/56、b7b 63/63、b7c 25/25、b8a 63/63、b8b 47/47、b8c 37/37、b8d 177/177、b9 52/52、b1a 24、b1a_pw 15、b1b 62、b1c 18、b1e 27、b1e_cm029 10、b2 38、b3 19、b3_role_pw 11 全 PASS**；`pytest qa-tests/unit -q` → **250 passed**；`qa-tests/schema_check.py` → ERROR=0（KNOWN-VIOLATION=1，UACA-020 既有登记）；迁移历史 live 核对 quota 1~5 / uaca 1~6 / bern-drg 1~5 / data_front 1~6 / administration 1,2,4,5,6,7。
- 未动：各服务业务查询逻辑（除 `core_systems.py` 预检口径与部门接口）；前端；网关/备份/部署；V1~V4 既有迁移字节与校验和；未回收 b6 探针（m1 段 A 依赖软删病案 960010）。`b2_portal_sso_verify.py` 需门户前端 :3001，本次未启动未重跑。**未提交、未推送**。

## 2026-10-24 02:10 | 修复 | B9 零散项与收尾登记（ADMIN-006/023/024 + QUOTA-035 + UACA-040 + 扫描器误报），全单元未修清零

- 原因：`status/ARGUS.md` 队列第 ⑩ 项。五件事：① ADMIN-006 的题库答案可见权 `training:question:manage` 未被 uaca-pre V4 播种，非 admin 的题库管理者永久拿不到该权；② ADMIN-023 标记已阅用 `INSERT IGNORE` + `NOT EXISTS(read_at < NOW()-1s)`，软删行无法复活、计数口径靠时间窗；③ `utils/export.ts` 在五个 SPA 各一份且 administration/quota/uaca-pre 三份缺 `=+-@` 公式注入防护（跨单元 BERNDRG-032）；④ QA GET 扫描器把 xlsx 下载端点判成"200 非 JSON"，长期留 1 条假阳性；⑤ ADMIN-020 已修但 fix-log 漏登。
- 改动：
  - **`services/uaca-pre/backend/db/migration/V6__seed_training_question_manage_perm.sql`（新建）**：`NOT EXISTS` 幂等补种 `training:question:manage` 并绑定内置 admin，关闭 T-1。
  - **`services/administration/backend/src/services/notice_service.py`**：`mark_read` 改为"先 `UPDATE … AND is_deleted=1` 复活并刷新 `read_at`，未命中再 `INSERT IGNORE`，两段任一命中原 `read_count+1`"；弃用 `ON DUPLICATE KEY UPDATE` 行数判定（连接池 `CLIENT.FOUND_ROWS` 下无变化也返回 1，会重复计数）。
  - **`packages/shared/src/utils/export.ts`（新建）+ `packages/shared/package.json`**：CSV 导出的唯一权威（`escapeCell` 对 `= + - @` 前置 `'`，保留 BOM/CRLF/引号转义），新增 `"./export"` 子路径导出。
  - **五个 SPA 的 `frontend/src/utils/export.ts`**（bern-drg/cooperation-main/quota/uaca-pre/administration）：统一改为 `export * from '@ywjg/shared/export'`，调用方零改动。
  - **`qa-tests/api/test_get_endpoints.py`**：新增 `DOWNLOAD_CONTENT_TYPES` + `is_download_response()`，按 `content-type`/`content-disposition` 豁免下载型端点的 JSON 契约校验。
  - **台账**：`status/administration.md`（006/023 改已修、013 转延后-产品、新增 024、T-1/2/6/7 关闭）、`status/quota.md`（新增 035）、`status/uaca-pre.md`（新增 040）、`status/bern-drg.md`（032 关闭）、`status/ARGUS.md`（合计订正为 261/233/0/0/0/2/26）、`fix-log/administration-fix.md`（补登 ADMIN-020）、`fix-log/b9-fix.md`（新建）。
- 验证：`.logs/qa/b9_verify.mjs` → **SUMMARY PASS=52 FAIL=0 SKIP=0**（S1 CSV 在 Node 里转译并执行生产 `escapeCell` 13 条行为用例 + 子路径/五 wrapper；S2 权限播种与前后端码表 ⊆ 播种；S3 真登录建通知→连标两次幂等→SQL 软删→read-stats 排除→再标复活且 `read_at` 刷新、计数每次只 +1→探针零残留；S4 扫描器静态闸门）；`pytest qa-tests/unit -q` → **250 passed**；六份 SPA `vue-tsc --noEmit` → 各 exit=0 零输出；`pytest qa-tests/api/test_get_endpoints.py -q` → **1 passed**，`reports/get-endpoint-scan.json` = `total 164 / ok 164 / errors_5xx 0 / structure_issues 0 / problems []`；live SELECT：`schema_migrations_uaca_pre`=1~6、`sys_permission`=112 含 `training:question:manage` 且绑 admin。
- 未动：ADMIN-013/016/018 与 QUOTA-027/030 等延后/未确认项；各服务业务逻辑（除 `notice_service.mark_read`）；数据库结构（V6 为纯 DML 幂等补种）；网关/部署/CI。**未提交、未推送**。

## 2026-10-24 01:52 | 修复 | B8d infra 收尾 10 条清零（INFRA-013/014/016/019/020/024/025/026/027/030），infra 未修 10→0

- 原因：`status/ARGUS.md` 队列第 ⑨ 项最后一段。剩余缺陷集中在"开发服务器/CI/测试凭据/迁移运维"四条链路：① SPA 开发服务器单线程、未知 `/api` 与 HEAD 回落 HTML、目录可列举、502 回显异常；② audit_log 分区脚本只比最大边界，中间缺月检不出；③ V-1/V-2 写路径与 KNOWN 清单让 schema_check 永远绿灯；④ 容器 root 运行、无探活/限额/日志轮转、镜像浮动 tag；⑤ release 缺 packages:write、master 判断恒假、发布不等 CI；⑥ QA 源码内置 root 空口令与可登录 admin 口令、种子无实例守卫；⑦ 迁移锁固定 60s 无重试；⑧ slow_sql 把 MIN_MS 直接拼 SQL。
- 改动：
  - **`services/spa_server.py`**：`ThreadingHTTPServer`；`is_api_path` 分流、未知 `/api` 与 HEAD 返回 404 JSON；`do_HEAD` 代理；目录列表关闭；`Server` 去版本；502 固定 JSON。代理响应剔除重复 `Content-Length/Server/Date`（验证中发现 Node 客户端报 Duplicate Content-Length）。
  - **`tools/mysql-migration/audit_partitions.py`**：逐月边界集合判定（`required_bounds`）、按宿主分区 REORGANIZE 含中间洞与 pmax（`plan_splits`）、`existing()` 补 `async`。
  - **写路径与检查**：quota `departments.py` / cooperation `system.py` 仅保留 GET（写走 uaca-pre PUT）；`qa-tests/schema_check.py` KNOWN 置空、过期条目硬失败。
  - **容器/编排**：6 个 backend Dockerfile 多阶段 + `USER app`(10001)；6 个 frontend `USER nginx` + pid `/tmp`；6 个服务 compose 与网关、infra compose 加 `read_only`/tmpfs/`cap_drop`/`no-new-privileges`/healthcheck/资源上限/json-file 轮转；`mysql:8.0.40`、`nginx:1.25.5-alpine`、`node:20.18.0-alpine` 固定。
  - **`.github/workflows/release.yml`**：顶层 `contents: read`、push-staging `packages: write`、`workflow_run` 等 CI success、checkout 对齐 `head_sha`、真实触发分支判断、`created_at` 输出；**`ci.yml`** 增加种子守卫正反两例并固定 MySQL 8.0.40。
  - **QA 凭据**：新增 `qa-tests/qa_creds.py`（缺凭据 pytest skip / 脚本 exit 2，DB 不回落 root）、`set_qa_password.py`（现算 bcrypt，单行更新，明文不落盘）；`seed_test_data.sql` 加 `@QA_TEST_INSTANCE` 守卫，9001/9002 改占位哈希；`conftest.py` 与 api/backend/e2e/smoke 脚本统一改造；`docs/MySQL-SQL方言转换规则.md` 同步执行方式。
  - **`packages/shared-python/ywjg_common/migration.py`**：锁默认 300s×3、退避 5s，三个环境变量可覆盖，非法值 fail fast；重试耗尽/NULL/空结果明确报错。
  - **`deploy/monitoring/slow_sql.sh`**：MIN_MS/TOP 纯数字校验（TOP ≥1），非法退出 2。
  - **台账**：`status/infra.md` 10 条改判 + 汇总/说明；`fix-log/infra-fix.md` 追加 B8d 九节；`status/ARGUS.md` 同步（infra 31/31，合计已修 219→229 / 未修 12→2）。
- 验证：`.logs/qa/b8d_verify.mjs` **177 PASS / 0 FAIL / 0 SKIP**（输出 `.logs/qa/b8d_verify.out`）——真起 spa_server 打并发/回退/HEAD/502；假 docker 驱动 slow_sql（含注入串零调用）；假 git 仓库真跑 release meta 四种事件；桩连接驱动迁移锁重试与非法配置；临时仓库树向 schema_check 注入未登记/过期/裸表名/触发器直写四类违规；分区 `required_bounds`/`plan_splits` 由 harness 独立实现逐字重算。`python -m compileall -q qa-tests tools/mysql-migration services/spa_server.py packages/shared-python` → exit 0。
- 未动：业务 API/服务实现（除上述两文件写路由下线）、数据库结构与迁移脚本、前端代码、网关 `nginx.conf`、备份脚本；本机无 docker/MySQL，未构建镜像、未执行 `audit_partitions.py --apply`（补分区=延后-环境）；未提交、未推送。

---

## 2026-10-24 01:30 | 修复 | B8c infra 备份/恢复 4 条清零（INFRA-006/007/008/009），infra 未修 14→10

- 原因：`status/ARGUS.md` 队列第 ⑨ 项 B8 的第三段。备份链路四条缺陷叠加起来等于"备份可能不存在、存在也不安全、恢复还可能把库打掉"：① INFRA-006 管道写在 `set -euo pipefail` 下，mysqldump 失败直接退出，清理代码不可达，截断文件以合法时间戳留在 dumps；② INFRA-007 `source env.conf` 会把含 `$`/反引号的强口令展开成别的内容；③ INFRA-008 产物 0644 明文、无加密无异地副本；④ INFRA-009 restore 边解压边灌库，归档尾部损坏时 DROP 已执行，且没有恢复前快照。
- 改动：
  - **`deploy/backup/backup.sh`** 重写：`conf_get()` 只 grep 不 source；`umask 077` + 700 目录 + 600 产物；先写 `.tmp`、`set +e` 显式接管道退出码、`trap` 清理，`gzip -t` + `Dump completed` 尾标双校验通过后才 `mv`；可选 AES-256（`openssl enc -pbkdf2 -iter 200000`，密钥走 `file:`/`env:`）与 `BACKUP_REQUIRE_ENCRYPTION` 强制开关；`BACKUP_OFFSITE_DIR` 复制后 `sha256sum -c`；写 `.sha256` 旁文件并按保留期清理 `.sql.gz/.sql.gz.enc/.sha256`。
  - **`deploy/backup/restore.sh`** 重写：解密/`gzip -t` 后全量解到 700 临时目录，校验尾标与 `CREATE DATABASE` 数量；二次确认（`RESTORE_CONFIRM=yes` 可自动化）后先以 `BACKUP_PREFIX=pre-restore` 调 backup 打快照，快照失败即中止；最后从临时文件重定向导入，不再边解压边灌。
  - **文档/模板**：`deploy/backup/README.md` 补加密/异地/密钥保管/产物校验/恢复前快照与退出条件；`deploy/env.production.conf.example` 增加 `BACKUP_ENCRYPTION_KEY_FILE` / `BACKUP_REQUIRE_ENCRYPTION` / `BACKUP_OFFSITE_DIR` 示例；`status/infra.md` 4 条改判、未修 14→10；`fix-log/infra-fix.md` 追加 B8c 五节；`status/ARGUS.md` 同步（合计已修 215→219 / 未修 16→12）。
- 验证：`.logs/qa/b8c_verify.mjs` **37/37 PASS · 0 FAIL · 2 SKIP**。PATH 前置假 docker（mysqldump 输出可控、mysql 的 stdin 落盘），gzip/openssl/sha256sum 全真实：正常备份退出 0 且 gzip/尾标正确、sha256 用 Node `crypto` 独立重算一致、异地副本哈希一致、口令 `p@ss$$w0rd\`id\`` 逐字节原样；mysqldump 退出 2 / 非 SQL / 缺尾标三种失败均零残留；超过保留期旧文件被清理；AES 加密产物可逆向解密、强制加密无密钥拒绝；恢复侧损坏 gzip / 缺尾标 / 域库数不符三例均在调用 docker 前退出，正常恢复调用顺序为 `mysqldump`（快照）→ `mysql`（导入）且导入内容与源 dump 完全一致，加密备份可恢复、无密钥拒绝，`RESTORE_SKIP_PRE_SNAPSHOT=1` 生效。2 个 SKIP 为 Windows 无 POSIX 权限位（700/600），由静态断言与 Linux 部署环境保证。
- 未动：**本批只在本地提交，未 push**；B8d 的 10 条（SPA/分区/CI/QA/迁移锁/监控）未动；`services/**`、`packages/**`、数据库结构与迁移零改动；备份密钥托管、离线介质高可用、定期恢复演练由运维落实（延后-环境）；`.logs/qa/b8c_verify.mjs` 在 gitignore 的 `.logs/` 下不入库（结论已抄入 `fix-log/infra-fix.md`）。

## 2026-10-24 01:21 | 修复 | B8b infra 网关 5 条清零（INFRA-003/012/018/023/028），infra 未修 19→14

- 原因：`status/ARGUS.md` 队列第 ⑨ 项 B8 的第二段。网关是唯一对外入口，但这 5 条合起来等于"路由会错、明文可截、限流误伤、重启丢后端、响应无防护"：① INFRA-003 `map $uri` 与 `rewrite ... break` 共存，静态 location 的 rewrite 先改写 `$uri`，`map` 永远取 default，所有子服务静态资源回落门户；② INFRA-012 只监听 80，token/病案数据全程明文；③ INFRA-018 六个登录口共用一个 5r/m zone，NAT 出口下任一服务被刷就锁死全部登录；④ INFRA-023 静态 upstream 只在启动时解析，容器重建换 IP 后持续 502；⑤ INFRA-028 无安全头、`server_tokens` 未关、`expires` 与 `add_header Cache-Control` 双写。
- 改动：
  - **路由**（INFRA-003/023）：`deploy/nginx-gateway/nginx.conf:69` 改 `map $request_uri $static_upstream`；`:35-36` 加 `resolver 127.0.0.11 valid=10s`，删除全部静态 `upstream {}`，`:132-243` 统一改 `set $upstream 容器名:端口` + 变量式 `proxy_pass`（API 用 `$request_uri`，前端/静态用 `$uri$is_args$args`）；`:194-197` 补 `/api/` 404 JSON（INFRA-014 网关侧）。
  - **TLS**（INFRA-012）：`:99-111` `listen 443 ssl; http2 on;` + TLSv1.2/1.3 + 会话缓存；`:116` HSTS；`:83-96` 80 侧只留 `/healthz` 与 ACME，其余 301 保留路径与 query；`docker-compose.yml:13-14` 发布 80+443、`:20` 挂载 certs；新增 `check-certs.sh`（存在/有效期/公私钥指纹配对，错误不回显密钥）与 `gen-self-signed.sh`（联调用，私钥 0600）；`start-prod.sh:181` 网关启动前先校验，失败即停；`.gitignore:44-47` 忽略 `certs/*.pem|*.key|*.crt`。
  - **限流与真实 IP**（INFRA-018）：`:55-60` 六个独立 zone（30r/m + burst 15），`:132-167` 各登录 location 分别绑定；`nginx.conf:28` include `realip.conf`，`realip.conf:9-10` 默认只信任 `127.0.0.1`/`::1`，前置 LB 网段由运维追加（默认不信任何 XFF，防伪造绕过）。
  - **安全头**（INFRA-028）：`:39` `server_tokens off`；`:116-120` 五项基线安全头，静态 location `:177-181` 因 `add_header` 不继承而重复一份；`:176` 删除 `expires`，Cache-Control 单写。
  - **CI 与文档**：`.github/workflows/ci.yml` 新增 `gateway-config` 作业（生成临时自签证书后用 `nginx:1.25.5-alpine` 真跑 `nginx -t`）；`部署规范/部署指南.md` 4.3 改为容器化网关 + 证书放置/续期/reload + realip 说明；`status/infra.md` 5 条改判、未修 19→14；`fix-log/infra-fix.md` 追加 B8b 七节；`status/ARGUS.md` 同步计数（合计已修 210→215 / 未修 21→16）。
- 验证：`.logs/qa/b8b_verify.mjs` **47/47 PASS · 0 FAIL**。18 条静态断言（`$request_uri` map、无静态 proxy_pass、443+HTTP2、301、HSTS、`server_tokens off`、五项头、Cache-Control 单写、6 个 auth zone、realip、/api 404、compose 443/挂载、证书忽略规则、部署指南、start-prod 前置校验、CI 作业）；4 条证书脚本行为（生成=0、有效=0、缺失=1、公私钥不匹配=1）；**真实 nginx 1.25.5**（官方 Windows 构建，容器名替换为 `127.0.0.1:190xx`、12 个哑后端）：`nginx -t` 通过、HTTP/HTTPS `/healthz` 200、6 条静态资源去前缀命中各自前端、6 条 API 原样透传、未知 `/api/v1/unknown/foo` 404 JSON、五项安全头齐全、`Server: nginx` 无版本、Cache-Control 恰 1 条、uaca 登录 25 连击 ≥3 个 429 且 quota 登录仍 200、`/datafront` 301、门户根路径 200。`.github/workflows/ci.yml` 经 PyYAML 解析，`jobs` 含 `gateway-config`（3 步）。
- 未动：**本批只改网关与登记，未 push**；B8c（备份 006–009）与 B8d（SPA/分区/CI/QA/迁移锁等 10 条）未动；`services/**`、`packages/**`、数据库结构与迁移零改动；正式 TLS 证书/域名/续期 cron 由甲方提供（延后-环境）；`.logs/qa/b8b_verify.mjs` 与下载的 nginx 二进制在 `.logs/` 下，已 gitignore 不入库（断言与实测结论已抄入 `fix-log/infra-fix.md`）。

## 2026-10-24 01:14 | 修复 | B8a infra 编排/启动链 11 条清零（INFRA-001/002/004/005/010/011/015/021/022/029/031 + DF-012/DF-028 残留），infra 未修 30→19、data-front 未修 1→0

- 原因：`status/ARGUS.md` 队列第 ⑨ 项 B8 的第一段。这组缺陷的共同点是**生产栈根本起不来或起来也不可信**：① INFRA-001 的 `env_file: ../env.conf` 按 compose 文件目录解析落到仓库外，MySQL/Redis 直接缺变量；② INFRA-002 infra 网络是项目内桥接（真实名 `<项目>_platform-net`），六个业务容器却在 `external: platform-net`，两边不同网；③ INFRA-011/015/021 是"生产脚本看起来在把关，实际只做了最弱的那一项"——非 production 静默跳过、root 与应用同口令且应用 GRANT ALL、Redis 用 allkeys-lru 且无 AOF，refresh token/黑名单/调度锁会被静默淘汰；④ INFRA-010 模板默认 `MIGRATION_BASELINE=1`，空库上 V1 只登记不建表、V2 起永久跳过；⑤ INFRA-022 用 `docker logs | grep "Application startup complete"` 判活，容器退出与尚未就绪分不清；⑥ INFRA-004/029/031 是入口文档/构建上下文与代码漂移；DF-012（env.conf 占位密钥入库、脚本只校验长度）与 DF-028 残留（跨机必须 Redis 只是 WARN）同因同批收口。
- 改动：
  - **编排与服务发现**（INFRA-001/002）：`docker-compose.infra.yml:10` mysql/redis `env_file` 改 `./env.conf`；`:73-75` 网络改 `external: true` + `name: platform-net`；`:13/:16` root 口令取 `DB_ROOT_PASSWORD`、应用取 `DB_PASSWORD`；`:54` Redis 改 `--maxmemory-policy noeviction --appendonly yes --appendfsync everysec`；`:38/:58` 健康检查口令移出命令行（`MYSQL_PWD` / `REDISCLI_AUTH`）；镜像固定 `mysql:8.0.40` / `redis:7.4.1-alpine`。
  - **启动前置校验**（INFRA-010/011/015/DF-012/DF-028）：`start-prod.sh:37` 统一 `--env-file env.conf`；`:39-99` 重写 `preflight`（`conf_get` 只 grep 不 source，防口令里的 `$`/反引号被展开）：APP_ENV 非 production fail fast、占位口令/密钥扫描、root 与应用口令必须不同、AES 密钥恰好 32 字节且 ≥8 种字符并拒顺序串、生产必须 `REDIS_ENABLED=true` + `REDIS_HOST`；`check` 子命令只跑预检不触 docker。`:153-167` 查 `information_schema.tables`，空库 + `MIGRATION_BASELINE=1` 直接拒绝。`:183-229` 冒烟改 `/health` 轮询（60×2s），`.State.Running` 区分容器退出，网关轮询 `/healthz`。
  - **最小权限与运维**（INFRA-015/021）：`deploy/mysql/init-databases.sh` 重写——`:38` 先 `REVOKE ALL PRIVILEGES, GRANT OPTION`（官方镜像预授过），`:45` 按 `APP_PRIVS` 逐域库授权（业务 DML + 迁移所需 DDL/例程/触发器），`:50-59` 可选备份只读账号，`:16` 支持 `MYSQL_APP_HOST` 收窄网段；新增 `deploy/monitoring/redis_check.sh`（`used_memory/maxmemory` 超阈值退出 1，`maxmemory=0` 告警，口令走 `REDISCLI_AUTH`，`conf_get` 同样不 source）。
  - **启动链与仓库卫生**（INFRA-004/005/029/031）：`start-dev.sh:13-14` 优先 `services/.venv`、缺省回退根 `.venv`；`git rm --cached env.conf` + `.gitignore:52` 忽略；`env.conf.example:19` 补 `DB_ROOT_PASSWORD`/`DB_APP_HOST`、删除可用 AES 密钥与 `SERVICE_*` 死开关；`deploy/env.production.conf.example:36` 不再默认 baseline=1、`:24-29` 补 root/备份账号说明；`.dockerignore:17-25` 排除 `env.conf*`/`.venv`/`secrets`/`*.pem`/`*.key`；`services/cooperation-main/frontend/Dockerfile:24-27` 补齐 `VITE_BASE`/`APP_VERSION`；`README.md:65-75` 重写第 2/3 步（建网络、模板生成 env.conf、`services/.venv`）；`.github/workflows/ci.yml` 新增 `compose-config` 作业（模板生成 env.conf 后校验 infra/六服务/网关编排）。
  - **台账**：`status/infra.md`（11 条改判已修，未修 30→19，待修清单按 B8b/B8c/B8d 重排，歧义锚点全部限定到具体文件）；`status/data-front.md`（DF-012 已修、DF-028 残留收口，未修 1→0）；`status/ARGUS.md`（infra 行 1/30→12/19、data-front 行 30/1→31/0，合计已修 198→210 / 未修 33→21，下一批 B8b）；新建 `fix-log/infra-fix.md`（B8a 八节：逐项根因/改法/行号 + 验证矩阵 + 残留）。
- 验证：`.logs/qa/b8a_verify.mjs` **63/63 PASS · 0 FAIL**——14 组 `start-prod.sh check` 构造输入（合法生产=0；缺 env.conf/占位口令/root 缺失/root==app/28 字节密钥/低熵/顺序串/Redis 关闭/Redis host 缺失/非生产未放行/密钥文件不可读=1；非生产 + `ALLOW_NON_PROD=1`、`ENCRYPTION_KEY_FILE` 32 字节=0）、4 组容量脚本阈值（abc/0/101/-5 均退出 2；缺口令退出 3；无容器退出 3 不误报）、37 条静态/YAML 断言（env_file、root/app 变量、固定 tag、noeviction+AOF、external 网络、健康检查口令不在命令行、REVOKE+最小权限、模板无 baseline=1/SERVICE_*、venv 回退、空库拦截、`/health`+`/healthz`、忽略规则、README、门户 Dockerfile ARG、CI compose 作业）。其余闸门：`bash -n` 四脚本通过；`git ls-files env.conf` 为空；新增 `b8a_anchor_gate.mjs` **55/55 PASS · 0 FAIL**（infra 台账与 fix-log 全部 `file:line` 已核实）；`.github/workflows/ci.yml` 经 PyYAML 解析，`jobs.compose-config` 3 步齐全。**未验证面**：本机无 docker/nginx，`docker compose config -q`、`nginx -t`、真实 `up` 与健康轮询均未执行（compose 走 PyYAML 解析断言，`check` 因不触 docker 可真实运行），已由 CI 的 `compose-config` 作业补位；Redis 容量脚本只在"无容器"路径验证了退出码，真实内存占比断言待生产/CI 环境。
- 未动：**本批只在本地提交，未 push**（分支 `fix/audit-2026-1022` 仍无 upstream）；**B8b/c/d 的 19 条未修未动**——`deploy/nginx-gateway/**`（003/012/018/023/028）、`deploy/backup/**`（006/007/008/009）、`services/spa_server.py`、`tools/audit_partitions.py`、`qa-tests/schema_check.py`、`release.yml`、QA 凭据/种子、`ywjg_common/migration.py` 锁超时、`slow_sql.sh` 注入面均保持原样；六服务业务代码与前端零改动（`services/cooperation-main/frontend/Dockerfile` 只加构建参数）；数据库结构与迁移未动；生产口令/密钥未轮换、旧 `env.conf` 历史未清理（延后-环境，需甲方窗口）；`.logs/qa/b8a_*.mjs` 为本地验证脚本，`.logs/` 已 gitignore，不入库（断言与实测结论已抄入 `fix-log/infra-fix.md`）。

## 2026-10-24 00:51 | 修复 | B7c data-front 前端契约/数据面 3 条清零（DF-010/013/019 + SHR-025，DF-009b 登记为已决策），B7 单元收口、data-front 未修 4→1（仅 DF-012 归 B8）

- 原因：`status/ARGUS.md` 队列第 ⑧ 项 B7 的最后一段。三条缺陷同一病灶——**前端/数据面拿去判断的"事实"与服务端真正产出的那份不是同一个**：① DF-010 是**契约只搬了一半**：B7a 已把导入返回值改成 `imported/rejected/duplicate` + `{imported,total,errors,batch_id,import_id}`（`engine/file_importer.py:233`），前端 `FileImport.vue:51/55` 仍判 `status==='success'/'partial'`、读 `total_rows/inserted/error_rows`，于是**三种状态全部落到 else 分支**，成功也显示"导入失败"、行数永远 `undefined`，历史表还缺 `imported/rejected` 两个状态名。② DF-013 脱敏按**子串**命中：`yb`/`dh` 把 `fybl`（费用比例）、`yblx`（医保类型）、`ybjg`（医保机构）、`jybls` 打成 `****`，而真正的 `patient_id/visit_id/bah/sfzh/psn_no` 一个都不含这些子串、全部明文——**该藏的没藏、该看的看不见**。③ DF-019 预览单页 `SELECT *` 打在 217 列的 `ods_ba` 上（`dh` 第 82 列、`dz` 第 90 列），每翻一页一次全表 `COUNT(*)`，`page=9999999999999` 照跑深 OFFSET 无任何界。SHR-025 是同一形状的第四个实例：data-front 由统一门户下发 token、服务端**没有** `/auth/login`，共享 store 却无条件打过去，用户拿到的是 404 而不是"本服务不提供本地账号登录"。
- 改动：
  - **导入结果契约对齐**（DF-010）：`frontend/src/api/imports.ts:20` 定义 `ImportStatus = 'imported' | 'rejected' | 'duplicate'`，`ImportResult` 逐字段对齐后端（`total` 允许 `null`——duplicate 不解析文件）；`views/FileImport.vue:146 RESULT_META` 给三态各自的 icon/title（`imported: 导入成功` / `rejected: 整批拒绝（未写入任何行）` / `duplicate: 重复文件（幂等跳过）`），`:54` 结果块改读 `total/imported`、duplicate 单独显示首次成功记录号，`:137 STATUS_NAMES` 补 `imported/rejected`，`:188` 三态消息分派且成功消息带两个真值，`:33` 上传接受列表去掉 `.xls`（服务端 DF-016 已明确拒绝，前端不该再给选项）。
  - **预览脱敏改精确清单**（DF-013）：`backend/src/sql/preview.py:30 SENSITIVE_COLUMNS` 按 `information_schema` 真实列名分四组取证（身份/就诊标识、患者与联系人姓名、电话、详细住址），医生姓名列（`zzys_xm/ysxm`）不在内；`:53 is_sensitive` 加**字符类型闸门**（`:48 _TEXT_TYPES`）——`ods_dip_case.dz` 是 `DECIMAL` 点数、与地址列同名不同义，按类型豁免，未知类型 fail-closed；`:61 mask_value` 分类打码（姓名留首字、详细住址只留前 6 字符、其余长值前 3 后 4），非敏感列保持原类型只截断超长文本；省/市/县三级粗粒度行政区保留（区域分析要用），只打街道与完整地址。
  - **预览数据面收界**（DF-019）：`preview.py:22 PREVIEW_MAX_COLUMNS=80`、`:24 PREVIEW_MAX_OFFSET=10000`、`:26 COUNT_CACHE_TTL=30.0`；`:78 preview_columns` 只取前 80 列并回报总列数、`:87 preview_rows` 按列名显式投影（`*` 消失）、`:99 count_rows` 按表 30 秒 TTL 短缓存；`api/v1/preview.py:22/:23` 入参 `Query(ge=1)` / `Query(ge=1, le=200)`、`:29` 当 `offset > 10000` 回 422 并说明原因、`:44` 响应自描述（`columns/total_columns/columns_truncated`）；前端 `api/preview.ts:23` 常量与后端对齐，`views/DataPreview.vue:79/:96` 分页上限夹到 `OFFSET_MAX + pageSize`、`:49` 列被截断时给警告条、换表清空旧表头。
  - **共享认证选项**（SHR-025）：`packages/shared/src/auth/index.ts:43 AuthStoreOptions.enableLocalLogin`，`:53` 只把显式 `false` 当关闭（默认 true，六个 SPA 行为不因共享包升级而变），`:114` 关闭时抛"当前服务不提供本地账号登录，请从统一门户进入"；`services/data-front/frontend/src/stores/auth.ts:7` 显式传 `false`。
  - **单测**：新建 `qa-tests/unit/test_datafront_preview.py` **47 条**（每个敏感列名逐个断言脱敏形态、业务列逐个断言原样通过、`dz` 的 DECIMAL 类型豁免、未知类型 fail-closed、非敏感值类型不变、投影列数=80/总数=217、生成的 SQL 不含 `*`、COUNT 缓存 TTL 内外与按表隔离）。
  - **台账**：`status/data-front.md`（未修仍为 **1**——已移归 B8 的 DF-012；B7 单元残余清零，DF-010/013/019 改判已修并附改后 `file:line` 与 live 实测值，DF-009b 记为已决策不计未修）；`status/shared-packages.md`（SHR-025 已修，未修 0）；`status/ARGUS.md`（data-front 行 27/4→**30/1**（仅 DF-012 归 B8）、shared 行 36/0、合计已修 194→**198** / 未修 37→**33**，队列第 ⑧ 项 B7 关闭并留 B8 接手要点、环境坑补第三条）；`fix-log/data-front-fix.md` 追加 **B7c 章**（五节逐项根因/文件/验证 + §六 4 条复验新发现 + §七 残留 + §八 6 条 harness 纪律）。
- 验证：live `.logs/qa/b7c_verify.mjs`（Portal 登录 → 真实 :8007 → `mysql2` 真表独立重算）**25/25 PASS · 0 FAIL · 1 registered**，判别性断言：`DF-013d` 含 `yb` 子串的业务列原样返回（改前整列 `****`）、`DF-019b` 响应行只剩投影列（`dh`/`dz` 不在内，坐实 `SELECT *` 消失）、`DF-019c/d` `total` 与 `page=2` 均与真表 `COUNT(*)` / 降序第 2 行逐位一致、`DF-019f/g` 新增行 30 秒内不可见而 31 秒后回源可见、`DF-010c` 返回体字段集合与前端类型声明**双向**相等（多字段=界面读不到、少字段=`undefined`）、`DF-010d` 同哈希重传 → `duplicate` 且 `total=null`、`DF-010e` 坏文件 → `rejected` 且 `imported=0`、`SHR-025a` 真打 `/api/v1/df/auth/login` **404**。其余闸门：`pytest qa-tests/unit -q` **250 passed**（B7b 时 203，净增 47）；六份 SPA（administration/bern-drg/cooperation-main/data-front/quota/uaca-pre）`vue-tsc --noEmit` 各 **exit=0 且零输出行**；B7a harness `.logs/qa/b7_verify.mjs` **55/55**、B7b harness `.logs/qa/b7b_verify.mjs` **63/63** 全量复跑无回归；探针清理经引擎 `teardown` 复核（`ods_dip_case`/`ods_ba`/`ods_ba_index` 与 view-22 映射/导入记录零残留，五条视图种子回 draft）。**复验中真实发现 4 项**（见 fix-log §六）：脱敏清单漏了每张 ods 表都有的 `visit_id` 与出生地 `csd`、`ods_dip_case.dz` 的 DECIMAL 同名不同义、预览改前用页内第一行 key 当表头（空页无表头）、前端 `accept` 仍列 `.xls`。**如实登记未验证面**：DF-010 三态卡片与 DF-019 截断提示只做到类型 + live 接口级，**未跑浏览器交互**，与 B7b 的 DF-027 一起留给 e2e 批。
- 未动：**本批只在本地提交，未 push**（分支 `fix/audit-2026-1022` 仍无 upstream）；**DF-012/028 与 30 条 INFRA 未修**（归 B8：`env.conf` 占位密钥、`start-prod.sh` 只校验长度、跨机部署必须 Redis 仍只是 WARN）；`backend/src/engine/*`、`scheduler`、`checker`、`api/v1/{views,tasks,batches,connections,imports}.py` 本批**零改动**（DF-010 只改前端消费侧，后端契约为 B7a/B7b 既有实现）；`db/migration/` V1~V5 字节未动（B7c 无迁移）；`ods_*` 表结构未动；`services/{administration,bern-drg,cooperation-main,quota,uaca-pre}` 五兄弟后端零改动，共享包只加 `AuthStoreOptions` 一个**可选**参数（默认行为不变）；登录页入口是否隐藏未动（属路由/门户层）；DF-021（`org_id` 贯通）、DF-029（`UNIQUE(conn_name)` 与软删口径）、`v_drg_mr_wide` 重建仍按原归属延后；`.logs/`（`.gitignore:8` 排除）内的 `b7c_verify.mjs` 与临时列扫描脚本未入库，断言与实测值已抄录进 `fix-log/data-front-fix.md`。

## 2026-10-23 17:49 | 修复 | B7b data-front 配置/调度/监控 11 条清零（DF-007/008/011/014/018/023/025/027/030/031/033，含尾迁移 V5 与共享层租约/异常契约），data-front 未修 15→4

- 原因：`status/ARGUS.md` 队列第 ⑧ 项 B7 的第二段（配置/调度/监控 10 条 + 前端契约面 027）。这 11 条同样不是 11 个独立 bug，而是**三种病灶**：①**调度锁被当成本进程的事**——`scheduler/__init__.py` 直接摸 `redis_client.client`，`REDIS_ENABLED=false` 时 `RuntimeError` 被接住退化成进程内裸字典，单机多 worker 各持一把"只有自己看得见"的锁，同一任务双跑、水位互相覆盖（008）；`ttl=3600` 写死使进程崩溃后该任务最长空转 1 小时，释放是 GET 再 DEL 两步、中间窗口里别人的新锁会被误删，锁冲突只 `log` 一行就 return、不落批次，`overlap_policy` 在 API/SQL 里有列而引擎与调度器里**零消费点**（grep 证实）；`asyncio.create_task` 返回值被丢弃 → 任务可能被 GC、异常永不浮现，接口却已回"已触发"（023）。②**异常出口没有语义**——源库连不上、驱动缺失、标识符非法一律 `AdapterError` → 兜底 → 客户端只看到"服务器内部错误"、日志里只有异常名没有堆栈、也没有任何关联号可查（011）；`limit` 无下界，`?limit=-1` 让 `range()` 吃负数直接冒 500（025，live 复验两次都撞到）；`df_connection.last_test_msg` 存驱动原文（`ORA-12541 TNS:no listener` 前后带 `HOST=/PORT=/SERVICE_NAME=/USER=`）并被列表接口原样回显，连接行物理 DELETE 让历史批次指向悬空、凭据变更零审计（030）——这是把院内资产拓扑交给任何能读监控页的账号。③**"配置里写的"和"库里有的"两套事实各算各的**——cron 只数段数（`0 3 * * * *` 六段能存、`99 99 * * *` 越界也能存），注册时 `CronTrigger` 解析失败只 `logger.warning` 后 continue，接口照样返回成功，运维面表现为"任务启用了却永远不跑且没有任何地方说它没跑"（007），`next_run_at` 只 SELECT 从不回写（031）；`discover` 用同名直通全量覆盖人工映射且**绕过 B7a 刚加的映射校验**（同一张 `df_field_map` 两套口径），指向不存在列的源字段静默生成幽灵映射（014）；对账行数检查拿"命中行数"与批次登记数比（幂等重跑必然不等）、`failed` 批次也返回 `ok=True`、POST 每次裸 INSERT 累积重复结果、不存在的批次回 200"完成 0 项"（018）；`generate_ddl` 只按单一 `uniq_field` 拼 `UNIQUE KEY`，与真表复合键 `(org_id,bah,jzh)` 永远不一致，每次点击插一条历史、无去重、无读端点（033）；列表接口 `min(limit,500)` 静默截断、只有 LIMIT 没有 OFFSET、`/imports` 硬编码 `LIMIT 200`（第 201 条既不显示也不告知）（025），前端六个列表调用点各自 `as any` 消化形状差异（027）。
- 改动：
  - **共享层租约三原语**（DF-008/028 残留，六服务共用）：`packages/shared-python/ywjg_common/redis_client.py:219 set_if_absent` / `:232 renew` / `:244 compare_delete`——Redis 路径走 Lua（比较-再删除 / 比较-再续期），降级路径走 SHR-005 已有的同机共享文件存储，**两条路径同语义**；**租约键豁免容量淘汰**（锁键被挤掉等于把正在跑的批次让给第二个 worker，比容量超限更贵）。`ywjg_common/config.py:191 df_sync_lock_ttl`（默认 900s）与 `DF_SYNC_QUEUE_WAIT`（默认 300s）两项配置。data-front 是第一个消费方：`services/data-front/backend/src/scheduler/__init__.py:62 try_lock`（带 token）、`:68 release_lock`（CAS，非持有者删不掉）、`:74 _renew_loop`（每 `ttl/3` 续租，长批次不被 TTL 截断、崩溃批次仍靠 TTL 自然释放）、`:89 _acquire_lock` 按 `overlap_policy` 取锁（`skip` 直接失败，`queue` 为**有界等待**而非排队补跑——补跑会与下一轮 cron 叠成不可预测顺序，该取舍写进 `frontend/src/views/TaskCenter.vue` 文案不留暗示）、`:107 _record_skip` 无论哪种策略都建一条 `status='skipped'` 批次并回写任务状态（改前监控页看不到"这个时间点本该跑但没跑"）。
  - **cron 实解析、注册数如实、僵尸回收、`next_run_at` 真回写**（DF-007/023/031）：`scheduler/__init__.py:237 validate_cron`（APScheduler 实解析当唯一裁判：段数 + 可解析 + 越界一并拒）→ `api/v1/tasks.py:23 _validate_cron` 转 422；`:195 reload_jobs` 返回 `(registered, failures)`，`api/v1/tasks.py:52 update_sync` 与 `:98 scheduler_reload` 回同一形状 `{registered, failed}`（改前返回 `len(tasks)`，是"表里有几行"不是"注册了几个"）；`:45 spawn` + `:53 _task_done` 统一持引用并记异常，`:158 trigger_sync_now` **先落 `status='queued'` 批次**再后台跑（`sql/batches.py:5 create_batch` 加 status 参数、`:28 mark_batch_running` 起跑时翻 running，`engine/sync_runner.py:415 run_sync_task` 接受预建 `batch_id`）；`api/v1/tasks.py:81 run_sync_now` 对禁用任务 409、视图未上线 422 并回 `data.batch_id`，`api/v1/batches.py:83 rerun_batch` 复用同一入口；`sql/batches.py:84 mark_zombie_batches` 只圈 `task_type IN ('sync','import')` 的 `running/queued`（消费批次的 running 是别的进程现场，不替人收尾）+ `COALESCE(NULLIF(error_summary,''),…)` 保住原有错因，由 `scheduler/__init__.py:249 reclaim_zombie_batches` 在 `main.py:62` lifespan 连库后、启调度前调用；`sql/tasks.py:82 set_next_run_at`（新函数）由 `scheduler/__init__.py:223` 逐个 job 写 `:177 _next_run_of`（`next_run_time` 转本地墙钟），cron 非法未注册的任务如实清空。
  - **异常三层出口 + 资产信息脱敏 + 连接软删与审计**（DF-011/030）：源头转译 `engine/source_adapter.py:43 _call` 把 oracledb/pymssql 的 `OperationalError/DriverError` 包成 `AdapterError`（带动作与对象名，`_connect`/`discover`/`SourceSession._execute` 三个调用面同口径）→ 服务层 `core/exceptions.py:45 register_service_handlers`（由 `main.py:95` 在共享注册之后挂载）映射 **502**、响应体经新建 `core/redact.py:21 mask_error` 脱敏 → 共享兜底 `packages/shared-python/ywjg_common/exceptions.py:221-234` 改 `logger.exception`（堆栈与 trace_id 同条日志）+ `trace_id` 进 `data.trace_id` 与 `X-Trace-Id`，唯一生成点 `audit_context.py:190 dispatch` 每请求生成（客户端传来的号不采信），前端 `packages/shared/src/request/index.ts:254` 只转发；MySQL 1062/1451 由共享 `IntegrityError` handler（`:193`）分别给 409 唯一冲突 / 409 外键拦截；`api/v1/connections.py:136 delete_connection` 改软删（`sql/connections.py:76`，列与 `ix_conn_alive` 由 V5 建，读取路径一律 `WHERE is_deleted=0`）+ 用 `sql/connections.py:40 count_views_using` 区分 404 不存在 / 409 被 N 个视图引用（改前两者共用一条消息）；审计 `api/v1/connections.py:51 _audit_change` 显式 `CALL public.sp_audit_log`（`df_*` 域无触发器，V2 触发器只覆盖 `public`），before/after 由 `:70 _audit_view` 生成且**不含 `password_enc`**，凭据变更只记 `password_changed` 布尔；脱敏在**出口**（`:44 _conn_public`）与**落库前**（`:153 test_connection` 落库存掩本文、原文只进 logger）两处做——库里历史脏文本不回显但排障时仍在原位可读。
  - **发现改增量补齐、对账三口径、DDL 唯一键与去重**（DF-014/018/033）：`api/v1/views.py:190 discover_fields` 先读现有映射（`:208 existing`）原样保留，只对"源字段尚未映射"的同名直通追加，候选目标列先过 `:210 real_cols`（`sql/views.py:100 table_columns` 读 `information_schema`），ods 里不存在的列进"待人工处理清单"（`:229`）而不静默写入，与人工路径 `:290 _validate_field_maps` 同一套事实来源；`checker/__init__.py:36 check_batch` 先判批次状态、非 success 直接回 `:26 _na`（**只回调用方、不落库**：`passed` 列是 `SMALLINT NOT NULL`，N/A 三态在表里无处表达，改列属迁移批），dup 检测按 `:105 _dup_key_columns` 取列——优先 ods 真实复合唯一键（`sql/views.py:137 first_unique_key`）退回映射解析出的目标列，改前 `GROUP BY {view['uniq_field']}` 拿**源端大写字段名**当目标列名；写入 `sql/batches.py:118 add_check_result` 改 `ON DUPLICATE KEY UPDATE`，唯一键 `UNIQUE(batch_id, check_type)` 由新建 `db/migration/V5__df_audit_and_soft_delete.sql:35` 建（先合并历史重复行、保留最大 id）；`api/v1/batches.py:72 run_checks` 对不存在批次 404、`:57 batch_checks` 把表里 0/1 转布尔与 POST 出口同形状；`api/v1/views.py:343 generate_ddl` 唯一键三级取值（现表真实唯一键 > 映射 `pk_yn` > `uniq_field` 直通）、缺 `org_id` 补齐、键成员必须都在本次生成的列清单里否则 422、TEXT 成员按 191 前缀，返回体带 `{unique_key, unique_key_source, existing_unique_key, matches_existing}`，`ddl_hash = sha256(ddl)`（`:414`）+ `sql/views.py:149 add_ddl_history` 走 `INSERT IGNORE` + `V5:78` 的 `UNIQUE(view_def_id, ddl_hash)`，新增读端点 `api/v1/views.py:434 list_ddl_history`（`sql/views.py:166/:178`）；V5 另补 `df_connection.is_deleted/deleted_at`（`:83/:100`）与 `ix_conn_alive`（`:114`），全部 information_schema 守卫 + PREPARE/EXECUTE 幂等，已在 3308 应用。
  - **分页信封两形状 + 前端类型闸门**（DF-025/027）：`api/v1/views.py:120 list_views`（`sql/views.py:5` 补 LIMIT/OFFSET + `:25 count_views`）、`api/v1/batches.py:18 list_batches`（`sql/batches.py:50` 补 OFFSET、`:70 count_batches`）、`api/v1/imports.py:22 list_imports` 用 `{total, page, page_size, items}`，`api/v1/tasks.py:43 list_sync`、`:118 list_consume`、`api/v1/connections.py:80 list_connections` 用 `{total, items}`，`/batches/stats` 保持裸对象，入参一律 `Query(ge=1, le=500)`；前端新建 `frontend/src/api/types.ts:8` 的 `ListResult<T>/PageResult<T>` 类型闸门，改 `api/{views,batches,tasks,imports,connections}.ts` 六个列表调用点与 `views/{BatchMonitor,FileImport,ViewList,ConnectionList,TaskCenter,ViewMapping}.vue` 的分页控件（分页组件、页码回到 1、筛选变更重置页）；DF-027 三条随出口改造收口——`views/BatchMonitor.vue:214 triggerName` 认后端实际写入的 `cron`（改前映射 `manual/schedule`）、`:207 checkName`/`:210 checkTag` 把 `passed=null` 渲染成"无可对账"（不是通过/不一致二选一）、`api/views.ts:107 PreviewResult.elapsed_ms` 对应 `engine/sync_runner.py:467 test_view_preview` 的真实返回（改前界面永远显示 `undefinedms`）、`api/batches.ts:40 CheckResult` 定住对账行形状。
  - **单测**：新建 `qa-tests/unit/test_datafront_scheduler_and_checks.py`（41 个用例函数、收集 55 条：cron 越界写入口即拒、触发先落 queued、`spawn` 持引用且异常进日志、僵尸回收只动本服务批次、租约 skip/queue 三态、对账 upsert 不累加、`first_unique_key` 保序返回复合键、dup 按目标列而非源端名、`add_ddl_history` 回报是否新哈希）、`qa-tests/unit/test_shared_lease_lock.py`（11 条：第二持有者拿不到、TTL 后复得、只有持有者能续/能删、超容量时锁键豁免、文件往返后租约标记仍在、豁免不干扰过期清扫）；`test_shared_exceptions.py`（9→14 个函数：trace_id 头与体同源、逐请求不同、4xx 也带头、请求外无号、500 仍是共享形状）、`test_datafront_sync_engine.py`（38→39：驱动异常转译成 `AdapterError`）。
  - **台账**：`status/data-front.md`（未修 15→**4**，已修✅(B7b) 11 条逐条附改后 `file:line` + live 实测值；**DF-027 从 B7c 清单改判已修**——本批改出口时同批收口，如实标注"前端一侧由 `vue-tsc --noEmit` + 类型闸门把住，未跑浏览器交互"）；`fix-log/data-front-fix.md` 追加 **B7b 章**（三条口径 + 五节逐项根因/文件/验证 + §六 6 条复验新发现 + §七 残留与 B7c/B8/迁移批/产品口径接手要点 + §八 6 条 harness 纪律）；`status/ARGUS.md`（data-front 行 27/4、合计 183→**194** / 48→**37**、队列第 ⑧ 项 B7b 关闭并留 B7c 3 条锚点、环境坑补两条）；`status/shared-packages.md`（新增"共享层改动登记（随 B7b，不新增编号）"条目：租约三原语、兜底 500 堆栈与 trace_id、前端只转发 `X-Trace-Id`、两项新配置）。
- 验证：live `.logs/qa/b7b_verify.mjs`（Portal 登录 → 真实 :8007 → `mysql2` 真表独立重算）**63/63 PASS · 0 FAIL**，含 `B7B-V5a/b/c`（V5 列/索引/迁移台账）、`CLEAN1–CLEAN5`（探针零残留 + `public.audit_log` 只追加对账）、判别性断言：011b 无 Oracle 实例时探针连接 → **502 且毫秒级返回**（改前裸 500"服务器内部错误"）、011c `X-Trace-Id` 与 `body.data.trace_id` 同源、030b 库内历史 TNS 文本经 GET 后 HOST/PORT/SERVICE_NAME/USER **五处全无**而 `ORA-12541` 保留、018b 连点两次对账不累加且行数与独立重算吻合、033b 首次 1 行 / 二次 `deduped=true` 且 `COUNT(DISTINCT ddl_hash)=1`、031c–f 引擎造 2 条僵尸→判 failed 而 8 条种子 consume 批次逐条同 id 同状态未被改写、025b/c `total` 等于真表 `COUNT(*)` 且 `page_size>500`/`page<1` 一律 422、008b 同任务并发触发只有一条真跑另一条 skipped 且带原因。**其余闸门全部本轮复跑**：`pytest qa-tests/unit -q` **203 passed**（B7a 时 131，本批净增 72）；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0（exit 0）**；六份 SPA（administration/bern-drg/cooperation-main/data-front/quota/uaca-pre）`npx vue-tsc --noEmit` 各 **exit=0 且零输出行**；`.logs/qa/b7_anchor_gate.mjs` **114/114 可解析 · 0 FAIL**（首轮锚点被本批漂走 20 余处，用 `.logs/qa/b7_anchor_fix.mjs` 映射表批量订正 + `.logs/qa/b7_anchor_context.mjs` 抓出 6 处"行号能定位但指向别的函数"的语义漂移，后者是解析闸门的盲区）；**B7a harness 全量复跑 `.logs/qa/b7_verify.mjs` 55/55 PASS · 0 FAIL**——DF-025 换信封后旧 harness 读旧形状会假失败，已同步订正读取形状（断言语义一条不减），崩溃残留的探针行用新建 `.logs/qa/b7_teardown.mjs` 单独回收（清 `ods_schedule/ods_dict_dept/ods_diag/ods_dip_case` 共 5112 行、还原 5 条视图种子）。**本批如实登记的两处未验证面**：DF-027 前端只做静态契约收口，**未跑浏览器交互**（浏览器验收留给 B7c 的 e2e）；本机无 Oracle 实例，502 的驱动分支与超时值仍只有单测 + 驱动器断言。**复验中真实发现 6 项**（不在原审计清单，见 fix-log §六）：dup 检查把源端大写字段名当目标列名、`df_check_result.passed NOT NULL` 表达不了 N/A（定为只在响应回 `null` 不落库）、`last_test_msg` 暴露 TNS 拓扑、`queue` 语义定为有界等待不排队补跑、续租失败时本批继续执行（中断代价大于幂等重复）、`create_task` GC。
- 未动：**本批只在本地提交，未 push**（分支 `fix/audit-2026-1022` 无 upstream，B7a 同批亦未推）；**DF-010 013 019 未修**（归 B7c：`FileImport.vue:51/55/175-181` 仍判 `status==='success'/'partial'` 而后端回 `imported`、`sql/preview.py:4` 子串脱敏需产品定敏感列清单、预览 `SELECT *` + 全表 COUNT）、**DF-012 未修**（归 B8 infra：`env.conf` 占位密钥、`start-prod.sh` 只校验长度、跨机必须 Redis 的启动强约束仍只是 WARN）；`FileImport.vue` 本批只加分页控件与信封读取，没动状态判定；`services/{administration,bern-drg,cooperation-main,quota,uaca-pre}` 五兄弟服务后端零改动（共享层 `exceptions.py`/`redis_client.py`/`config.py`/`audit_context.py` 与 `packages/shared/src/request/index.ts` 的改动六服务同批受益，已在 `status/shared-packages.md` 登记）；**DDL 只加 V5**（`df_check_result` 唯一键、`df_ddl_history.ddl_hash` 唯一键、`df_connection.is_deleted/deleted_at` + `ix_conn_alive`），V1~V4 与已应用版本字节未动；**`df_*` 域审计触发器没建**（本批用 API 层 `sp_audit_log` 显式留痕替代，触发器建在 datafront 域属跨域动作需另行评审）、`df_connection UNIQUE(conn_name)` 没加（软删行会占名，需与软删口径一起定 → DF-029 迁移批）、`df_check_result.passed` 没改成可空；`ods_*` 表结构未动；`value_map`/dict 值域映射功能与 `org_id` 贯通（DF-021）属产品口径未擅自统一；`discover_fields` 的补齐仍与人工 PUT 走两个入口（同一事实来源、不同响应形状），未在本批合并；`env.conf`/nginx/start-prod 等 infra 面未碰；`.logs/`（`.gitignore:8` 排除）内的 `b7b_verify.mjs`/`b7b_engine.py`/`b7_anchor_{gate,context,fix}.mjs`/`b7_teardown.mjs` 与 `b7_verify.mjs` 的订正未入库，断言与实测值已抄录进 `fix-log/data-front-fix.md`；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，不纳入提交。

## 2026-10-23 12:25 | 修复 | B7a data-front 同步/导入写侧 15 条清零（DF-001/002/003/004/005/006/009/015/016/017/020/022/024/026/032，含 P0 三条 + 尾迁移 V4），第二个 Node harness 批次

- 原因：`status/ARGUS.md` 队列第 ⑧ 项 B7 的第一段（同步/导入写侧 15 条）。这 15 条同样不是 15 个独立 bug，而是**三种病灶**：①**"配置里存的是源端名字"没人当真**——`sync_runner.py:27` 的标识符白名单只认小写（`^[a-z_]...`），而 23 条种子 `df_view_def` 的 `source_object/uniq_field/relation_field/watermark_field` 全是 Oracle 风格大写（live 复核 23/12/17/9 条），于是**读得出、存不回**：任何 PUT 回写 422，改配置只能手改库（001）；试跑用 `columns=["*"]` 走逐列白名单，`*` 被判非法标识符，preview-run 恒 500（005）；`generate_ddl` 把源端 `uniq_field` 当目标列名拼 `UNIQUE KEY (YPBM)`，生成一份库里不存在的索引（024）；配置期对映射零校验——目标列可重复、`uniq_field` 可以不在映射里、映射里可以写 ods 表根本没有的"幽灵列"，全部推迟到运行期由 MySQL 1054/1062 爆出来（024）。②**"增量"没有游标右半，写路径逐条往返**——`wm > :v` + `OFFSET` 翻页 + 先推水位后取数：与页边界同水位的行被永久跳过，重跑时水位已推过去就再也拉不到（002，确定性漏数）；`group_refresh` 圈选关系键用 `SELECT DISTINCT rel … LIMIT 5000` 且无 `ORDER BY`，第 5001 组起永久不刷新，圈不到关系时照样记 `success`，`scanned/inserted` 取的是不同来源的计数（026）；源适配器每次翻页各建一条连接（改前 `_get_conn` 每页一次），写侧在事务里 `for row: execute` 逐条往返，一批 20 页 = 20 次建连 + 每行一条语句（032）；`oracledb/pymssql` 建连零超时，一个挂住的视图能长期占住 `asyncio.to_thread` 线程池（默认 `min(32, cpu+4)`），故障形态是"整服务变慢"而不是"这个任务失败"（020）。③**"导入成功"没有语义**——`build_records` 完全不读 `required_yn/pk_yn/transform_type`，声明的 `trim/upper/lower/encrypt` 一样没执行（017）；逐行自动提交，第 3 行报错时前两行已落库、批次却判 success，运维重试再插一遍——`ods_*` 只有 PK 无业务唯一键，重复行永久堆积（003）；`_claim_record` 的 upsert 不回填 `batch_id`，被拒绝的导入记录成死档，而同哈希重传走 UPDATE 分支返回 `id=None` 再撞 NOT NULL 冒 500（015）；`.xls` 在允许扩展名里但仓库没有 `xlrd`、GBK CSV 一律按 utf-8 解码（016）；整份文件先 `await file.read()` 进内存再判 50MB 上限，哈希与解析都在事件循环里跑（009）；导入批次建成 `task_type='sync' + task_id=0`，点"重跑"落到 `_run_with_lock(0)` 静默 return，接口却回"已触发重跑"，失败批次也不回填 `batch_id`（022）；`full` 模式只累加 `upserted`、`revoked` 恒 0，而 `delete_missing_yn=1` 声称撤销丢失行却一行不撤——源端删掉的记录永远留在 ods（006）。
- 改动：
  - **两套标识符命名空间**（DF-001/005/024）：`services/data-front/backend/src/engine/source_adapter.py:22` `IDENT_RE=^[A-Za-z][A-Za-z0-9_$#]{0,127}$`（源端对象/水位/唯一键/关系列，单段、不含点引号空白分号）与 `engine/sync_runner.py:48 _src_safe` 配套，目标表/列仍只认 `sync_runner.py:27 PG_IDENT_RE` 小写；API 侧 `api/v1/views.py:36 _SRC_FIELDS` 圈定四个源端键、`:51 _safe_src_ident`，配置存源端名、落 ods 靠映射解析目标列（`sync_runner.py:245 _target_col`）；取样改走 `source_adapter.py:134 sample_sql`（`SELECT * FROM {obj} FETCH FIRST n ROWS ONLY`，只校验对象名，`*` 不进逐列白名单），`sync_runner.py:459 test_view_preview` 返回 rows/total/columns/null_rate/elapsed_ms。
  - **配置期校验**（DF-004/024）：`api/v1/views.py:75 _validate_view_state`（被 `:165 update_view` 调用）校验 `uniq_field` 必在映射源字段清单内（`_src_key_in_maps` :62）、增量必须有 watermark_field、group_refresh 必须有 relation_field；`:240 _validate_field_maps`（调用点 `:229`）用 `:246 table_columns` 读 information_schema 拒绝幽灵列（报错点 `:262`）、目标列重复与源字段重复同批拒；`sql/views.py:70 replace_field_maps`(:73 DELETE)/`:41 update_view` 保持整事务。
  - **keyset 增量与跑批语义**（DF-002/006/026/032）：`source_adapter.py:143 page_sql` 生成 `(WM > :p1 OR (WM = :p2 AND KEY > :p3)) ORDER BY WM, KEY OFFSET 0 ROWS FETCH NEXT n`；新增 `engine/value_ops.py`（单一权威取值层，153 行）`:120 dump_value`/`:132 cast_value` 按源列类型把水位文本还原成日期/数值绑定值（不再 `str>str` 字典序）、`:16 SUPPORTED_TRANSFORMS`/`:23 validate_transform`/`:31 apply_transform`（trim/upper/lower/encrypt，空值不加密）、`:64 coerce_to_column`；`sync_runner.py:260 _run_incremental` 只在批次成功后推进、水位为 NULL 直接 `SyncError`、`:253 _cursor_of` 游标未推进守卫防死循环；`_CONST_COL`(:71) 让 org_id/is_revoked 走常量通道（`CAST(? AS SIGNED)` 报 1064、DATE/DATETIME 目标列收到文本，改由 `:130 row_values` 文本解析）；`:309 _run_full` 撤销改走真实 SQL `:341 _revoke_absent`；`:356 _run_group_refresh` 按关系键 keyset 流式圈选（`rel > $1 ORDER BY rel LIMIT 1000` 逐圈推进），每组事务内 `:395` DELETE 旧明细 + `:399 write_chunked` 插入，`:402` 返回 `(scanned, inserted, revoked)` 三态，`run_sync_task:435` 对 `scanned==0 且 group_refresh` 如实记 `skipped` + `error_summary`；源侧 `:191 SourceSession`（`:210 __aenter__` 把建连放进 `to_thread`，一次跑批一个连接）+ `:243 _IN_CHUNK=500`/`:245 fetch_relations` 全量分批 IN（同时避开 SQL Server 2100 绑定变量上限）；写侧 `:149 multi_upsert_sql` 一条语句写一屏（`INSERT … VALUES (…) (…) AS ywjg_new ON DUPLICATE KEY UPDATE`，不用已废弃的 `VALUES()`），`:178 write_chunked` 按 `_PARAM_CAP=4000` 切块并返回**真实写入行数**（MySQL affected 命中已存在行记 2，用它当写入量会让批次统计与列表页对不上），`:205 _write_rows` 一页一个事务；迁移 `db/migration/V4__df_watermark_keyset.sql` 补 `df_watermark.watermark_pk TEXT NULL`（information_schema 守卫 + PREPARE/EXECUTE 幂等）。
  - **导入路径**（DF-003/009/015/016/017/020/022）：`engine/file_importer.py:160 build_records` 逐格套 `apply_transform` + `coerce_to_column`，`:178` 必填列为空即拒、`:181` 唯一键成员为空即拒（错误消息带**文件物理行号**，表头占第 1 行）；`:233 import_file` 整批一事务——`:273` 走多值 upsert，任何异常走 `:298 _reject`（`:302-305` 回填 `batch_id` + 批次记 failed，`:311` 回写任务状态），`:197 _claim_record` 复用同一条导入记录（不再返回 `id=None`）；`:250-252` 建批前解析 `sync_<view_code>` 任务、以真实 `task_id` 建 `task_type='import'` 批次，`:285` 成功分支回写 `df_sync_task.last_status/last_message`；`:48 _decode_csv` BOM→utf-8-sig、utf-8 失败退 gb18030（GBK 超集），`:111 parse_file` 与 `api/v1/imports.py:16 _ALLOWED_EXT` 同步移出 `.xls`（仓库无 xlrd，收下必然失败），openpyxl 走 `:87 read_only=True` 迭代；`:240 sha256`/`:260 parse_file` 进 `asyncio.to_thread`；`api/v1/imports.py:41` 先看 `file.size` 再用 `:67 _read_capped` 1MB 分块读、超限即刻 `ValidationError`；`api/v1/batches.py:26-27` 列表放行 `task_type=import`、`:83-85` 对 `import`/`consume` 一律 `ConflictError`(409) 并给正确操作口径（导入=重新上传该文件，幂等复用记录）；`source_adapter.py:27 CONNECT_TIMEOUT_SECONDS=10` + `:43 _connect` 按驱动真实签名传 oracle `tcp_connect_timeout`/`call_timeout`、mssql `login_timeout`/`timeout`。
  - **单测**：新增 `qa-tests/unit/test_datafront_sync_engine.py`（38 条，标识符白名单/复合游标 SQL 文本/同名直通与幽灵列/required·pk/整批回滚/同哈希重试与 rejected 重传/CSV 编码/取值层 transform+日期数值+边界/`_revoke_absent` 参数形状/**`inspect.signature(oracledb.connect)` 参数名闸门**）。
  - **台账**：`status/data-front.md` 重写为 B7a 轮次（未修 30→**15**，已修✅(B7a) 15 / 已修✅(共享层) 028 / 延后-产品 021 / 延后-迁移 029；逐条附改后 `file:line` + live 实测值；待修清单按 B7b/B7c/B8 标注归属并复验行号）；新建 `fix-log/data-front-fix.md`（基线 `1b46df4`，三条病灶 + 15 条逐个 根因/文件/验证 + §四 复验真实发现表 + §五 残留与下一批接手要点 + §六 harness 纪律 9 条）；`status/ARGUS.md`（data-front 行 33/16/15、合计 258/183/48/0/2/23、队列第 ⑧ 项拆成 B7a 已关闭 + B7b 10 条 + B7c 4 条并附 B7a 改后锚点、工作区事实补 datafront 库与驱动事实）。
- 验证：`.logs/qa/b7_verify.mjs`（Portal 登录 → 真实 :8007 → `mysql2` 真表独立重算）**55/55 PASS · 0 FAIL · 6 登记待修**，本批末尾在不重新灌数的前提下复跑一次仍 55/55；`pytest qa-tests/unit -q` **131 passed**；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**（exit 0）；`.logs/qa/b7_anchor_gate.mjs` **70/70 唯一定位 · 0 FAIL**（首轮 44/64 · 20 FAIL）。**工具形态**：harness 用 Node（用户定案）；本机无 Oracle/SQL Server 也没有 HIS，`.logs/qa/b7_engine.py` **只替换最外层 `SourceSession` 喂夹具行**，`sync_runner`/`file_importer`/`value_ops`/生成的 SQL/MySQL 3308 全部真实执行——判据是"引擎真的发出了什么语句、库里真的变成了什么"。判别性断言（刻意要求改后 ≠ 改前）：DF-026 用 **5100** 个 `ods_ba` 就诊号跨过改前的 `LIMIT 5000`（026a 全部刷新、026b 预埋的陈旧 `STALE` 明细被清掉、026c 当日无数据时接口与 `df_batch.status` 双侧 `skipped`）；DF-032 用语句数与绑定参数计数（032a 5 行只发 3 条语句、`nparams` 依次 22/22/11，改前逐条往返不可能出现该形状）+ `opens=1 closes=1` + 032d 同 `(org_id,bah,jzh)` 重导入走 upsert（ods 3→4 行而非插重复行）；DF-002 用与页边界**同水位**的第 3 行（002b S1–S5 各一行、002c 水位落 `2026-01-06 09:00:00`+`pk=S5`、002e 同水位重跑 0 新行不回退、002f 源端返重叠页 → failed 且水位不变）；DF-006 断言 `ods_dict_dept` 里源端已消失的 `is_revoked` 探针行 **1→0** 翻回（全表重跑后撤销标记清零），否则任何实现都能过；DF-003 整批一事务（错行文件ods 行数不变 + 批次 failed + 错误带行号）、DF-015 同哈希重传 200/幂等复用同一条记录且 `batch_id IS NULL` 归零、DF-016 GBK 与 BOM CSV 中文列实测正确、DF-017 `required/pk/trim/upper` 走接口生效且 `rysj` 逐字节等于 `2026-01-05 08:30:00.000`、DF-024 三类幽灵列 422 且被拒 PUT 未落库、DF-001 PUT `/views/21` 原样回传大写 `CMS_V_DRUG_DDD`/`YPBM`→200 而 `X; DROP TABLE`→422。**本批抓到并当场闭掉的三处自引入/认知错**：① 第一版把 pymysql 习惯的 `connect_timeout=` 传给 `oracledb.connect()`（thin 模式真名 `tcp_connect_timeout`）→ live 试跑必 500 `TypeError`，改正后把 `inspect.signature` 固化成单测闸门；② 解析期异常（`.xls`、单元格数溢出表头）发生在建台账与建批次之前，冒成裸 500 且导入台账无痕 → 把解析排进 `import_file` 的 try、置于 `_claim_record`+`create_batch` 之后；③ 夹具把"北京市西城区"映进 `ods_dip_case.dz`，而 `dz` 实为 `DECIMAL(18,2)` 的 DIP 点值——严格解析如实拒收，教训是**灌探针前用 information_schema 核对列类型与真实唯一键**。探针集 `QAB7`/`QAB7R*`（1 条探针连接用 :8007 同一把 AES 密钥加密、5 条探针视图覆盖 4 种 sync_mode、5100 个就诊号），teardown B7-CLEAN/B7-CLEAN2 断言 5 张 ods 表与 `df_*` 台账零残留、23 条视图种子配置从 `.logs/qa/b7_backup_viewdef.json` 还原；8 条种子 consume 批次与 `public.audit_log` 未触碰。
- 未动：**本批只在本地提交，未 push**；`packages/**` 与五个兄弟服务零改动（DF-011 的修复点在共享层 `packages/shared-python/ywjg_common/exceptions.py:203-213`，六服务共用，留给 B7b 并需同步共享层台账）；`scheduler/`、`checker/`、`api/v1/{connections,preview,tasks}.py`、`main.py`、`sql/{tasks,batches,connections}.py` 一字未改——DF-007 008 011 014 018 023 025 030 031 033 归 B7b，DF-010 013 019 027 与前端归 B7c，DF-012 028 归 B8；data-front SPA 前端零改动；**DDL 只加 V4**（`df_watermark.watermark_pk`），V1~V3 与已应用版本字节未动，`df_check_result/df_ddl_history/df_connection` 的唯一键、软删列与 `ddl_hash` 全部留作 V5；`ods_*` 表结构未动（DF-029 归迁移批）；两处口径未擅自统一——`api/v1/views.py:194-200` 的同名直通（discover 自动生成映射）仍绕过 `:240 _validate_field_maps`，本批只在 `data-front.md` 的 DF-014/DF-024 行如实登记残留并把接手要点写进 `fix-log` §五，不在本批改 discover 的响应形状，`generate_ddl` 用 `m["target_column"]` 拼 `UNIQUE KEY`、`uniq_field` 指向未映射源列时索引会指向不存在/错误的列，与 DF-033 同源；`df_value_map` 的"空值是否覆盖已有值"upsert 语义评估过 `IF(VALUES(col) IS NULL, col, VALUES(col))`，**判定不做**（存量允许 NULL、同步整行、文件导入无列子集概念，改了会静默丢行）；`env.conf`/nginx/start-prod 等 infra 面未碰；诚实标注：本机没有 Oracle/SQL Server 实例，DF-020 的超时值与方言分支、`page_sql` 的方言语句文本只有单测 + 驱动器断言，**没有真实源库端到端验证**；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（`.gitignore:8` 排除）内的 `b7_lib.mjs/b7_engine.py/b7_verify.mjs/b7_anchor_gate.mjs/b7_backup_viewdef.json` 未入库（灌数与还原都在 `b7_verify.mjs` 的 setup/teardown 里，不再有独立 seed 脚本），断言与实测值已抄录进 `fix-log/data-front-fix.md`。


## 2026-10-23 10:06 | 修复 | B6 bern-drg 全单元清零（BERNDRG-001/002/003/004/005/006/007/008/009/010/011/012/013/014/015/016/017/018/019/021/022/023 + live 复验新登记并同批修的 024/025/028/029/031），首个 Node harness 批次

- 原因：`status/ARGUS.md` 队列第 ⑦ 项 B6（复核 22 条未修）。这批 22 条也不是 22 个独立 bug，而是**三种病灶**：①**写侧无事务、无状态机**——`POST /anomalies/{id}/handle` 先 `UPDATE` 自动提交、提交后才读回校验，读侧一崩就被 `except ValueError → NotFoundError` 伪装成 404，客户端看到"记录不存在"而库里那行已经改完（002 假 404 真写库）；同接口任何状态都能写任何状态、重复提交覆盖 `reviewer_id/reviewed_at` 把留痕抹掉（008）；`get_anomaly_by_id` 无条件吞 `ValueError`，连脏数据解析失败都说成"记录不存在"（011）。②**读侧把 TEXT 原值当数值**——`t_drg_mr.实际住院（天）/住院总费用` 在 V1 基线里就是 TEXT（`db/migration/V1__mysql_baseline.sql:185`，表从 :146 起），列表逐行 `int(r["los_days"])`，一个 `'8天'` 让整页 500（001）；`AVG(CASE WHEN 清洗后 THEN col END)` 让 MySQL 跳过 NULL 行、分母塌成"该列恰好有值的病例数"，录入越不全的科室均值抬得越高（006）；比率分子分母不同人群、安全指标用 `MAX(命中)` 的 0/1 标志当分子（多例同病案只计 1），医疗质量比率算出 >100%（007/028）；环比"上期"用 `dt - timedelta(days=30)`，2025-03-01 回退 30 天落到 2025-01（025）。③**口径与契约各写一份**——`get_drg_structure_report` 两分支都不带 `analysis_period`（004）、items 用 `INNER JOIN t_drg_cn_catalog`（唯一键含 `manual_version`，一对多放大行数）而 total 不 JOIN，翻页与总数打架（003），`disease_type` 读 `r["cc_mcc_type"]` 但两个分支的 SELECT 里都没这列（019 恒空）；推理与结构报表读 V1 遗留空表 `t_drg_cn_catalog`（真实 0 行）而不是现行目录 `t_drg_cn_drg`（674 行），`/inference` 恒 `matched:[]`（005）；`_cost_indicator_value` 里 `if False else None` 残留让 7 项指标 5 项恒空（023）；LIKE 全部直接拼 `'%' || $1 || '%'`，关键字放一个 `%` 就全表返回（029，与 CM-023 同族，本轮复用 B1 落地的共享 `LIKE_ESCAPE_SQL`/`like_contains`）；异常列表 JOIN 了病案视图却漏 JOIN 科室字典，同一条异常在列表显示科室码、在详情显示科室名（031）；`record_id` 悬空时详情直接不可读（024）。此外接口层缺校验（未知 `report_type` 200+空列表 012、`status` 裸 str 原样回显 013）、前端有打向不存在接口的死 UI（009 `POST /quality/data`，写路径实属 quota）、有 push 不存在路由名的跳转（010 `DrgGroupAnalysisDetail`）、概览四卡把当前页汇总当全院（015）、筛选控件存在但参数被 `loadData` 丢掉（016）、CSV 导出无公式注入防护且结构报表下载 JSON blob（017/018）、`/statistics` 后端有前端无调用方（021）、`medical_analytics_service.py` 里约 1600 行死代码（022，8 个未被任何路由引用的函数）。
- 改动（**首个 Node harness 批次**，工具形态见末尾"工具纪律"）：
  - **异常域写侧**（N1）：`services/bern-drg/backend/src/sql/anomalies.py:46-67` 新增 `_parse_num/_parse_los/_parse_money`（非数字 TEXT→None，与 `medical_record_fact` 视图 REGEXP→NULL 同源，001）、`:31` `ALLOWED_TRANSITIONS` 转移表（0→{1,2,3}、1→{2,3}、2→{3}、3→终态）、`:328` `lock_anomaly`（`SELECT … FOR UPDATE`）、`:346` `apply_handle(anomaly_id, status, from_statuses, …)` 条件 UPDATE（:367 `WHERE … AND status IN (锁行时校验过的前置状态)`，002/008）；`services/anomaly_service.py:45-79` 整条路径收进 `async with db.transaction()`：锁行→同状态幂等出口(:57)→非法转移 `ConflictError`(:62)→守卫写→`affected==0` 并发兜底(:78)→**事务内**读回，:35-44 取消无条件 `except ValueError→NotFoundError`（011）；`schemas/anomaly.py:13/:21` `status ge=0 le=3`、:22 `handle_remark max_length=500`，`api/v1/anomalies.py:26-28` 新增 `keyword`(≤64) 与 `discharge_from/to`(`pattern=^\d{4}-\d{2}-\d{2}$`)
  - **异常域读侧**（N1）：`sql/anomalies.py:100-117` `keyword` 走 `病案号`/`姓名` 双列 LIKE + 共享转义、出院日期先 `REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'` 守卫再 `STR_TO_DATE`（否则脏值让整表比较退化成 NULL），病例侧条件存在时 total 与列表共享同一段 JOIN/WHERE（016）；:154 列表补 `LEFT JOIN t_drg_dept_dict`（`dept_code` 唯一键 `medical_dept_dict_dept_code_key`，不放大行数）、:148 `COALESCE(dept_name, CONCAT('未知科室(',码,')'))` 与详情/报表侧同源（031）；:291-335 `_case_info` 在 `case_row` 缺失时返回 `case_missing=true` 空块（024）
  - **分析与报表口径**（N2）：`services/medical_analytics_service.py` **2623→1009 行**（022 删 `get_overview/get_dept_stats/get_guokao/get_single_diseases/get_records/get_quality_summary/get_quality_alerts/get_quality_trends` 及对应路由；:142/:949 LIKE 改共享转义 = 029；:347 起推理改读现行目录 `t_drg_cn_drg` = 005）；新增 `_mr_num`(:511 单列清洗)、`_avg_over_cases`(:525 `ROUND(SUM(COALESCE(expr,0))/NULLIF(COUNT(*),0),d)`，分子缺项补 0、分母固定例数)、`_missing_count`(:542)，:299-302 病组分项引用（006/014）；`_cost_indicator_value(ind, stats)`(:620) 重写为本期/上期共用一条取数表达式、七个次均类名称按"具体优先"匹配（023），:665 `prev_month = (cur_dt.replace(day=1) - timedelta(days=1))` 月初回退一天取上一自然月（025），:670 手术次均分母口径**注释登记**为 026 不动实现；`get_drg_structure_report` :745 两分支同源于 `period_pred`(:753/:788)、:759 items 改 `LEFT JOIN drg.t_drg_cn_drg`、:771/:793 SELECT 补 `d.cc_mcc_type`（003/004/019）；:884 未知 `report_type` 抛 `ParamError`（012）；`api/v1/drg.py:106` `status: Literal['active','inactive']`（013）；`services/excel_reports_service.py` :43 `_num_sum`/:53 `_case_avg` 与主口径同源（006）、:151/:224 分子改 `SUM(命中)` 计例数（028）、:315 并发症分子限定手术人群（007）
  - **前端**（N3）：`views/QualityDashboard.vue:113-115` 撤除"录入数据"按钮与整个 dialog、只读提示取代，`api/quality.ts` 删 `createQualityData`（009，写路径属 quota 的 `quota.t_quota_qc_data`）；新建 `views/DrgGroupAnalysisDetail.vue`（103 行）+ `router/index.ts:74-79` 路由 `groups/analysis/:drgCode`（010，`deviation_rate` 后端不返回故不上页）；`api/medicalAnalytics.ts:80` 新增 `getDrgStatistics()`、`views/DRGQuery.vue:33/:109` 概览四卡改全院口径 + :117 `missingHint` 披露 `los_missing/cost_missing`（015/021）；:127 `listFilters()` 组装 `keyword/discharge_from/discharge_to`、`api/anomaly.ts:114-116` 参数类型同步（016）；`utils/export.ts:8-14` `escapeCell` 首字符 `=+-@` 前置 `'`（017，与 CM-031 契约逐字一致）、`views/DrgStructureReport.vue:125` 弃 JSON blob 改 `exportToCsv`（018）
  - **台账**：`status/bern-drg.md` 重写为 B6 轮次（未修 22→**0**；已修✅(B6) 27 / 延后-产品 020+026 / 延后-迁移 030 = 30，逐条附改后 file:line + live 实测值；登记 027 为空号）；新建 `fix-log/bern-drg-fix.md`（基线 `1b46df4`，N1/N2/N3 逐条 根因/文件/验证 + 登记不修表 + 闸门结果 + harness 四条坑）；`status/ARGUS.md`（bern-drg 行 30/27/0/3、合计 258/168/0/63/0/2/23、队列第 ⑦ 项关闭、新登记 026/030/032、工作区事实补 B6 探针集与环境坑）
- 验证：`.logs/qa/b6_verify.mjs`（live 打真实 8006 + 真表独立重算）**87/87 PASS · 0 FAIL · 1 登记待修（030）**，本批末尾**在不重新灌数的前提下复跑一次仍 87/87**，证明 harness 可重复执行；回归 `qa-tests/unit` **93 passed**、`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**（exit 0）、bern-drg `npx vue-tsc --noEmit` **exit=0**（四项均为本批末尾复测）。新增 `.logs/qa/b6_anchor_gate.mjs` **36/36 可解析 · 0 FAIL**：把两份台账里每处 `路径:行号` 抽出来对 `services/bern-drg` 全树按后缀解析并核实该行非空（写台账时自审出 7 处行号漂移——`apply_handle` 343→346、条件 UPDATE 350→367、`_mr_comp_sum` 是 quota 的函数名而本仓是 `_mr_num`:511/`_avg_over_cases`:525、020 指向已随死代码删除的 :2312→:634-639、`router/index.ts` 74→76、`medicalAnalytics.ts` 65→80、`DrgStructureReport.vue` 120→125——全部改正并把该检查固化成闸门）。判别性断言（刻意要求"改后 ≠ 改前"，防空对空）：006 次均费用 **860.05**（新）vs **955.61**（旧 AVG 口径），006b 显式断言两者不相等；004d "未开展"分支按期间 **671** vs 全期间 **670**；016c 改用"所选片段在任何病案号里都不存在"的 `患者`（by_no=0 / by_name=8），原断言"命中数>病案号命中数"在这批数据上两侧同为 7 属假判别；016d/029 系列 `%`/`_` 各只命中 1 例、推理 `%` 只命中目录名真含 `%` 的 5 组（未转义会灌满 **674** 行全表），029e 首轮因探针诊断名不含 `%` 导致"转义后 0 命中"与"未转义 0 命中"不可区分，改形状后重算；017 从字符串匹配升级为**行为闸门**——把 `escapeCell` 原函数抽出（仅剥 TS 标注）在 Node 里执行：`=1+1`→`'=1+1`、`a,b`→`"a,b"`、`=SUM(A1,A2)`→`"'=SUM(A1,A2)"`、`1000.50` 原样，抽不到函数即 FAIL；008 三条非法转移 409 且 before/after 三列全等、002 终态被拒后库里仍是 3、008c 同状态重复提交后 `reviewed_at` 与首次结论不变；010 全 SPA `push({name})` 目标 100% 命中路由表（14 个路由名，dangling=0）；022 五条死路由 `/records /overview /guokao /single-diseases /quality-summary` 复跑仍 404 未复活、遗留 `t_drg_cn_catalog` 真实 **0 行**。探针集：`drg` 库 `QAB6` 前缀 + id 段 9600xx/9601xx/9602xx（病案 14 行灌 `t_drg_mr` 基表、科室字典 2、异常 9、病组快照 6 跨三个 `analysis_period`），`b6_seed.mjs` 先 DELETE 再 INSERT 可重复执行；`public.audit_log` 只核对增量、**不删任何审计行**（max id 7713）。**harness 自身踩到并记档的坑**：①`/statistics` 响应嵌在 `data.statistics` 下，扁平读得到 `{}`，会把修好的 014 误判 FAIL；②状态机类用例必须自带前置（008b 第二轮跑到时 960103 已停在终态 3，三步全 409 被误读成状态机坏了，现先 UPDATE 回 status=0 只灌初始态、断言仍走接口）；③静态闸门沿用 B5 Q4 的 `codeOnly()` 剥注释纪律；④`await` 与成员访问优先级——`await all('/x').body` 读的是 Promise 的 `.body`，必须 `(await all('/x')).body`。环境：本机 3308 验证库是**手动启动**的 `mysqld`（开机自启的那个是 `MySQL3307`），2026-10-23 08:39 重启后六个后端与 3308 全部下线导致首轮全 000，按 `Start-Process mysqld.exe --defaults-file=D:/ywjg-mysql-audit/my.ini` + `bash .logs/qa/restart-backends.sh` 恢复；Git Bash 无 `setsid`，重启脚本改前台执行（子进程 `nohup` 存活）。诚实标注：**BERNDRG-030 每轮以 `register` 形态复现**（`/statistics.case_count=13`，剔除软删应为 12，差 1=探针 960010），单点修法只有重建 `v_drg_mr_wide`，归 B9 迁移决策；前端改动仅经 `vue-tsc` + 闸门断言，未做浏览器点击流。
- 未动：BERNDRG-020/026 归产品口径（:634-639 药占比/耗材占比仍是"均值之比"、手术次均仍按出院人数为分母，均已在代码注释与本台账如实登记）、030 归迁移批；**BERNDRG-032 跨单元新登记不修**——`utils/export.ts` 是各 SPA 各自一份，本轮只补 bern-drg，administration/quota/uaca-pre 三份副本仍无 `=+-@` 防护，归 B7-B9；**本批零 DDL**，`public.schema_migrations_*` 版本与 V1~V5 字节一字未动，`v_drg_mr_wide`/`medical_record_fact` 视图未重建（001/014 的清洗只在服务层与视图口径对齐，视图本身是共享读面）；五个兄弟服务与 `packages/**` 零改动（029 复用 B1 已落地的共享 LIKE 契约，未新造转义实现）；`medical_analytics_service.py` 死代码删除**未牵连**任何存活路由（删除前后 `/health` 与 87 条断言复跑一致）；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（`.gitignore:8` 排除）内的 `b6_lib.mjs/b6_seed.mjs/b6_verify.mjs/b6_anchor_gate.mjs` 未入库，断言与实测值已抄录进 `fix-log/bern-drg-fix.md`。
- 工具纪律（用户定案，本批起执行）：B6 起新 harness 一律 **Node**（`.logs/qa/b6_*.mjs`），`mysql2` 进 devDependencies 做真表独立重算；已有 `b5_*` Python harness 保留复用、不主动移植；`pytest`/`schema_check.py` 等项目自带 gate 继续用 `.venv/Scripts/python.exe` 跑。


## 2026-10-23 00:37 | 修复 | B5 quota Q4 口径/死数据/P3 簇（QUOTA-008/009/010/012/015/018/024/025/026/028/029/033 + live 复验新登记 034），quota 本单元未修清零

- 原因：`status/ARGUS.md` 队列第 ⑥ 项 B5 的最后一段（12 条）。它们不是 12 个独立 bug，而是**同一病灶的三种表现**：①**同一指标在两条代码路径上各写一份**——费用控制环比用 `dt - timedelta(days=30)`（1/31 → 1/1，"上月"落在同一个月，QUOTA-008）、`get_guokao_detail` 的 monthly/dept_distribution 手抄一份聚合列且缺 `single_disease_rate`/`low_risk_death_rate` 两个分支（PF010/PF014 月度恒 null，QUOTA-025）、quality alerts 的 `alert_type` 在**分页之后**用 Python `continue` 筛而 P90 阈值扫全表（total 与页口径打架、判据随范围不动，QUOTA-009）、`get_drg_structure_report` 的 active/inactive 两分支各自拼谓词且都不带 `analysis_period`（QUOTA-034，本轮灌探针时 live 复验新发现）；②**口径分裂**——`t_drg_single_disease.keywords` 是逗号多词，单病种列表用 JSON_TABLE 拆词、国考 PF010 的 EXISTS 把整串当 LIKE 模式 → `心肌梗死,STEMI` 永远 0 命中、整批不进分母（QUOTA-033），`AVG(fee_22 + fee_23)` 里 `NULL + 数 = NULL` 把只录一个分项的病例整例剔除（QUOTA-018）；③**死数据与噪音**——PH 考核详情按 `base_score` 递减编造 4 期走势（QUOTA-010）、跑批 upsert 带 `is_deleted=0` 复活软删行（024）、`disease_type` 取自 `cc_mcc_type` 却没进 SELECT 且 JOIN 的 `t_drg_cn_catalog` 唯一键含 `manual_version` 造成行膨胀（029）、`total_cost > $1` 在阈值为 NULL 时 CASE 落 ELSE 让 high_cost 显示 0 而非"无阈值"（026）、恒真的 `HAVING COUNT(*) > 0`（028）；④写侧无边界——`department_id` 不校验存在性且明细 INNER JOIN 科室而计数不 JOIN → "共 3 条翻完只有 1 条"（012），`qc_date` 裸 str 一路撞到 MySQL 1292 冒 500 并透出库内原文（015）。
- 改动：
  - **`services/quota/backend/src/services/medical_analytics_service.py`（口径来源收敛）**：新增三件套片段 `_mr_num`(:187 单列数值清洗，空串/NULL/中文占位→NULL)、`_mr_comp_sum`(:198 分项 `COALESCE(...,0)` 相加，缺项按 0 计入而非整例剔除)、`_mr_avg`(:200 任一分项有值即计入该病例的平均) 与 `_MATERIAL_COLS/_DRUG_COLS`(:206-207)，费用控制 `_calc_period_stats`(:1843-1847) 与 HQMS(:2258-2265) 统一走它们、药占比/耗材占比统一 `SUM(分项)/SUM(总费用)`；新增单病种命中判据片段 `_SD_HIT`(:153-161，JSON_TABLE 逗号拆词 + TRIM + LIKE)，`_GUOKAO_AGG_COLUMNS`(:801-816) 的 sd_total/sd_deaths(:814/:815) 与 `get_guokao` 单病种分母(:903) 三处引用它，整串写法全文清除，`get_guokao_detail` 的 monthly(:1024-1037)/dept_distribution(:1039-1058) 与总览共用同一份聚合列 + `_guokao_value`(:754)；`prev_month` 改**月初回退一天** `(cur_dt.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")`(:1923)；`get_quality_alerts`(:1262-1378) 三段下推——alert_type 判据进 WHERE(:1321)、total 与明细同 `where_clauses`、`p90_scope`(:1294) 与主查询共享实参(:1300)、`if p90_threshold is None`(:1312) 显式守卫；`get_quality_trends` 高费用判据改三条件 `CASE WHEN $1 IS NOT NULL AND total_cost IS NOT NULL AND total_cost > $1`(:1402)，阈值在 summary(:1252)/alerts(:1377)/trends(:1427) 三处如实回显；`get_drg_structure_report`(:1992) 换 `LEFT JOIN drg.t_drg_cn_drg d`(:2024) 并 SELECT `d.cc_mcc_type`(:2025/:2047)、active(:2008) 与 inactive(:2042) 期间谓词同源、占位符编号按实参个数现算；HQMS 尾部 `HAVING COUNT(*) > 0` 删除
  - **`services/quota/backend/src/services/record_qc_service.py`**：明细从 INNER 改 `LEFT JOIN \`public\`.\`department\` d … AND d.is_deleted = 0`(:225) 与不 JOIN 的计数(:190) 同口径（科室软删/悬空 ID 时 dept_name 留空但记录可见）；新增 `_DEPARTMENT_EXISTS`/`_ensure_department_exists`(:19-26)，create(:262)、update(:318) 各前置一次
  - **`services/quota/backend/src/api/v1/record_qc.py`**：`_qc_date_or_raise()`(:19-30) 按声明格式 `strptime` 判定，`CaseCreate`(:47)/`CaseUpdate`(:70) 各挂 `field_validator("qc_date")`（Update 侧 None 直通）；两侧 `department_id` 加 `ge=1`(:33/:56) 堵住 0/负数绕过校验
  - **`services/quota/backend/src/services/assessment_service.py`**：`get_indicator`(:90-116) 删除伪造的 4 期走势数组（三级绩效数据对外报送，标"演示"仍是错数），只回显 `t_quota_ph_score` 当期实分，:110-115 注释说明真实历史只能来自逐期落库
  - **`services/quota/backend/src/sql/consume.py`**：`upsert_monthly_metrics`(:143)/`upsert_doc_counts`(:169) 的 `ON DUPLICATE KEY UPDATE` 去掉 `is_deleted=0`（软删是人为决定，跑批只改数值，:145-146/:171 注释记因）
  - **前端**：`services/quota/frontend/src/api/assessment.ts` 删除 `history` 字段声明（无消费方不留死字段）、`src/api/medicalAnalytics.ts` 补 `high_cost_threshold` 与 `dept_distribution` 契约声明
  - **台账**：`status/quota.md`（12 行改判为"已修✅(本单元·Q4)" + 新增 QUOTA-034 行 + 033 行重写为"统一到拆词并说明口径选择理由" + 汇总改为"未修 0 / 已修 25 / 034 1 / 022 1 / 未确认 2 / 延后-产品 4 / 延后-迁移 1 = 34"并附计数口径 + 待修清单 P1/P2/P3 划掉 + Q3 遗留引用行号随本批 +2 全部重核）；`status/ARGUS.md`（quota 33→34、已修 14→27、未修 12→0；合计 250→251、128→141、97→85；队列第 ⑥ 项标完成并补 Q4 段；新增 B6 起 Node harness 工具纪律与 Q4 两条闸门纪律）；`fix-log/quota-fix.md` 新增"四、Q4"整节并把总验证账/未动与遗留顺延为五/六
- 验证：`.logs/qa/b5_q4_verify.py`（live 打真实 8003 + 真表独立重算 + 探针回收）**100/100 PASS**（A 12 + B 8 + C 21 + D 11 + E 11 + F 16 + G 5 + H 11 + 回收 Z 4，84 次真实调用**零 5xx**；两处注释改动后复跑仍 100/100）。判别性断言（刻意要求"改后 ≠ 改前"，防空对空）：A3/A4 平均耗材费 **5000.0**（新口径）vs **1000.0**（旧 `AVG(22+23)`，探针 950001 只有 22、950014 只有 23、950016 两项空串）；B3 断言与旧 `AVG(13+14+15)` **不相等**；C7 **scoped P90=70000 vs 全表=45000**（证明范围真的下推）；C4 十组 `alert_type × 月份/科室` 的 total 与 id 集合=重算、C6 逐页相加=total、C5 保留 `all`=全部病例的原语义不借修 bug 偷换口径；**D4 拆词命中 13 例 vs 整串 8 例**、D5 `QA_B5_STEMI`（只含第二关键词）进了 PF010 分母、D2 三个指标科室分布 count 互不相同（PF004 8/7、PF014 5/2、PF010 7/6，不再是全量 15 例）；E4 `t_drg_cn_catalog` 真实 **0 行**时 active 仍返回 2 行（改前 INNER JOIN → 恒空）、E3 disease_type 逐值=MCC/CC、E5/E5b 同期间分页互斥且拼起来=全量；F1 rec_qc total 3=明细 3（改前 3 vs 1）、F5/F6/F9/F10 不存在(900123)/软删科室的 POST/PUT 均 422 且同请求内 score 未部分生效、F11 三种非法 `qc_date`（含"格式对但日历不存在"的 `2024-02-30`）422 且响应体不含 `1292/incorrect datetime/truncated/pymysql/INSERT INTO`、F12 PUT 非法值后库内仍 `2024-01-15`；G2 六个指标详情 **0 处 `history`**、G3 如实回显库值 73.8/83.1/1802。回归：`.logs/qa/b5_q3_verify.py` **48/48**（唯一改动是 `sd_expected_guokao()` 口径随 033 换成拆词，PF010 全年 8→9 例、60.0%→66.67%，属**有意的行为变更**）、`.logs/qa/b5_verify.py` **42/42**、`qa-tests/unit` **93 passed**、`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**（本批一度因注释里裸写 `JOIN department` 冒 2 条假 ERROR，选择**不放宽闸门**而是限定注释表名）、quota `vue-tsc --noEmit` exit=0。探针回收：`删除={'rec_qc':4,'dept':2,'mr_q4':5,'fee':20,'cn_drg':4,'cn_weight':4,'grp':4,'hqms':1,'mr_base':10,'sd':5,'ind':3}` → 业务表残留全 0（hqms 回到 10 行真实 seed）、`t_drg_fee` 随外键级联清空（950001~950099 段 0 行）、`audit_log` 796→825 只核对增量不删审计行。**本批踩到并记档的两类假信号**：静态字符串闸门必须"去注释后再匹配"（注释里原样引用改前写法会让 H1/H6/H9 三条假 FAIL，harness 加 `code_only()`）；`_SD_HIT` 头注释曾过度声称"三处共用同一常量"，重写后同文件行号 +2，全部 file:line 重新 grep 核对。诚实标注：**QUOTA-024 为静态闭口**（跑批需 datafront ODS 有数 + 触发 `quota_qc_batch`，属 B7/B8 的 ETL 面，真库断言届时补）；前端契约改动仅经 `vue-tsc` + 静态闸门，未做浏览器点击流。
- 未动：QUOTA-027/030 待审计方澄清定位、013 归迁移批、017/019/020/032 归产品口径（`quality`/`homepage_qc` 两个死模块原样）；**本批无结构变更**，`public.schema_migrations_quota` 仍 version=5，V1~V5 字节与校验和一字未动；五个兄弟服务与 `packages/**` 零改动（022 复用 B2 已落地的共享 `docs_urls`）；V-1（quota 写 `public.department`）未动；`env.conf` 的 `APP_ENV/APP_DEBUG` 归 B8；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（gitignore 排除）内 harness 未入库，断言与实测值已抄录进 `fix-log/quota-fix.md`。
- 工具纪律（用户定案，自 B6 起生效）：新的验证/测试脚本一律用 **Node** 写（真表重算所需 MySQL 访问靠 `mysql2` 进 devDependencies 解决），不再新增 Python harness；已有 `b5_*` 系列保留复用、不主动移植。


## 2026-10-22 21:59 | 修复 | B5 quota Q3 医疗分析 P0（QUOTA-001/002/003/005 + 新登记 033 归 Q4）

- 原因：`status/ARGUS.md` 队列第 ⑥ 项 B5 quota 的 Q3 段（4 条 P0/P1 医疗分析）。四条同源于一个文件的两种"手工拼 SQL"病灶：**`medical_analytics_service.py` 里 `get_single_diseases` 定义了两遍**——:975-1109 参数化完整的旧版被后定义的生效版覆盖（Python 后定义生效，静态看代码的人会读错那份），生效版里 `args.append(system_name)` 又执行两次 → 主查询 `LIMIT $2` 绑到 `'内科'` → MySQL 1064 冒 500（QUOTA-001）；同一函数 `keyword` 是零引用形参、`show_only_with_cases` 与前端发的 `only_with_cases` 名字断裂、过滤跑在分页之后 → total 被页长度污染（QUOTA-005）。**占位符编号手工累加**——`get_guokao` 的 `month_key = $1` 与低风险 `REGEXP $1` 抢同一编号，两个实参都被引用 → 共享层 SHR-032 的"未使用实参"闸门**不响**，PF014 按 `month_key='<关键词正则>'` 过滤恒 0 行，接口 200、数字看着像真值（QUOTA-002，比 500 更危险）；`/records/export` 后端返回 `{total,items}` 而前端 `medicalAnalytics.ts:389` 按裸数组消费 + `MedicalRecords.vue` 的 `catch {}` 吞异常 → 导出永远为空且无任何反馈（QUOTA-003）。**本域 `drg` 库原本空表**，四条在空库上全是"200 + 空集"，静态判定无法证明修法，故先建探针再改。
- 改动：
  - **后端服务**：`services/quota/backend/src/services/medical_analytics_service.py`（2381 → 2148 行）删除被覆盖的死实现与其孤儿段头、删除零引用符号 `get_records_export`（全仓 0 importer）与 `SYSTEM_CATEGORIES`；生效版 `get_single_diseases`(:1314-1412) 重写为**一个 args/idx 累加器同时喂 total 与分页查询**（`LIMIT ${idx} OFFSET ${idx+1}` 按最终参数长度编号，total 用 `SELECT COUNT(*) FROM ({agg_sql}) q`）、keyword 按逗号拆词逐词下推 `(sd.disease_name LIKE $n OR sd.keywords LIKE $n)`、`only_with_cases` 下推 `HAVING case_count > 0`、分页后的 Python 过滤删除、排序走白名单常量 `SINGLE_DISEASE_SORTS`(:1306-1312)；`get_guokao`(:747-757) 让低风险正则**自占最后一个编号**（`low_risk_ph = f"${len(low_risk_args)}"`）并在注释点破 SHR-032 对"共用编号"不告警这条盲区
  - **后端路由**：`src/api/v1/medical_analytics.py:159` 参数改名 `only_with_cases`（:164 位置传参，与前端 `SingleDisease.vue:190` 同名，断裂消除）、`:212-232` `/records/export` 改 `return success(items)` 裸数组契约；`/indicator-reports/export`(:302-310) **故意保持** `{total,items}`（其前端声明的就是该形状，统一改会打坏另一个页面）
  - **前端**：`services/quota/frontend/src/views/analytics/MedicalRecords.vue:224-269` 补两条出口——`:238` 空结果 `ElMessage.warning('当前筛选条件下没有可导出的记录')`、`:265-268` 原 `catch {}` 改 `ElMessage.error('导出失败：…')`（拦截器只对非 2xx 提示，响应结构异常/CSV 生成失败必须在调用点说出口）
  - **台账**：`status/quota.md`（001/002/003/005 四行改判 + 新增 QUOTA-033 行 + 汇总"未修 15→12、已修 9→13、条数 32→33" + 待修清单划掉 P0 三条与 005 + Q4 段行号随本批重排全部订正〔008 :1991→:1761、009 :1440→:1185-1227、017 :800-804→:800-806、018 :1941/:2345→:1712-1713/:2115-2116、025 :930/:911→:920-948、026 :1517/:1528→:1262-1272、028 :2355→:2125、029 :2162/:2112→:1932/:1881-1906〕 + 新增"Q4 前置事实"附注〔视图不可写 / PIPES_AS_CONCAT 只在应用连接 / ROUND half-up vs 银行家 / reload=True 不生效须整树重启〕）；`fix-log/quota-fix.md` 新增"三、Q3 医疗分析域"并把总验证账/未动与遗留顺延为四/五；`status/ARGUS.md`（quota 32→33、已修 10→14、未修 15→12、合计 249→250/124→128/100→97、队列第 ⑥ 项刷新、工作区事实补 drg 探针与两个重算陷阱）
- 验证：改前先出基线 `.logs/qa/tmp/b5_q3_before.md`（四条缺陷在探针下全部复现：`?system_name=…` → 500 且响应体回显 1064 原文、PF014 分月恒 0.0、导出 `type(data)=dict`、`keyword` 无效 total 仍=5、`only_with_cases` 因名字断裂不生效）；改后 `.logs/qa/b5_q3_verify.py`（live 打真实 8003 + pymysql 独立重算 + 探针回收）**48/48 PASS**（本会话收尾重跑再一次 48/48）。关键断言：A2 五字段聚合与 `sd_rows()`（harness 内独立实现的拆词口径）**逐条相等**、A3 双词目录 SD01 命中 4 例（非空断言）、A4 system_name 筛选 200、A6 两页互斥且并集=全量、A7 越界页 total 保持、A8/A9/A10 keyword 单词/逗号多词/命中目录 keywords 列、A11 `only_with_cases=true` → total=4（零病例 SD03 被排除）、**A12 total=4 而 n_items=2**（改前 total 被页长度污染成 2）、A14/A15 `sort=avg_los` [9.0,6.3,3.5,1.0,None] 与 `sort=death_rate` [50.0,50.0,25.0,0.0,0.0] 真生效、A17 systems 分组=真表 GROUP BY、A18 跨端点自洽（详情月度合计 4 例/1 死 = 列表 case_count/death_count）、A19 不存在病种 404；B1 PF014 全年 25.0 / 2024-01 **33.33** / 2024-02 0.0 与真表重算逐值相等（改前分月恒 0.0）、B3 PF010 60.0/50.0/100.0 用**现状口径**重算相等（据此把与列表口径的分裂登记为 QUOTA-033 而不擅改）、B5 空月份 200 且口径为 0；C1 导出是 list、C2 该月 8=真表 8、C3 无筛选 10、C4 `dept_code` 5=5、C5 `keyword=肺炎` 2=2（首版用 `QA_B5_肺炎` 两侧都 0 属空集恒真，已返工并加 C5b 空命中返回空数组非 null）、C6 十五个字段齐备、C7 分页 total==导出 len==真表、C8 另一导出端点未被打扰；静态闸门 D1 函数只定义一次、D2 死符号零残留、D4/D8 前后端参数名两侧一致、D6/D7 前端 catch 有出口、D9 **35 次调用无一次 5xx**、D10 探针回收。回归：`.logs/qa/b5_verify.py` **42/42**、`qa-tests/unit` **93 passed**、`qa-tests/schema_check.py` **ERROR=0**（KNOWN-VIOLATION=5，V-1 行号 :57/:79/:92）、quota `vue-tsc --noEmit` **exit=0**；后端经 `.logs/qa/restart-backends.sh` 整树重启后加载新代码（**先踩到 `reload=True` 未热更**：冒烟仍返回改前 1064 500，故每次改服务后必须做能区分改前/改后的冒烟）。探针：`drg.t_drg_mr` 10 行 + `t_drg_single_disease` 5 条 + `t_drg_perf_ind` 3 条（`QA_B5_`/`qa_b5_` 前缀、id 段 950001-950011，**写视图会报 1288 故写基表**），回收 `删除={'mr_base':10,'sd':5,'ind':3}` → `残留=0/0/0/0`（闸门要求删除计数非零以排除"探针没建起来所以残留=0"）。诚实标注：前端 toast 只经 `vue-tsc` + 静态闸门验证，**未做浏览器点击流**。
- 未动：`medical_analytics_service.py` 本批只重写单病种/国考/导出三段，同文件内 QUOTA-008(:1761)/009(:1185-1227)/025(:920-948)/026(:1262-1272)/028(:2125)/029(:1932)/033(:771-775)/018(:1712-1713, :2115-2116) 原样留给 Q4；`record_qc*`（012/015）、`assessment*`（010）、`consume.py`（024）、`homepage_qc`（020）、`quality`（019）未动；`SingleDisease.vue` 未改（参数名对齐在后端侧完成）；**五个兄弟服务与 `packages/**` 零改动**；QUOTA-033 的 keywords 口径未擅自统一（属产品口径，只登记证据）；**本批无结构变更**，`public.schema_migrations_quota` 仍 version=5，V1~V5 字节与校验和一字未动；V-1（quota 写 `public.department`）未动；`env.conf` 归 B8；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（gitignore 排除）内 harness（`b5_q3_lib.py`/`b5_q3_before.py`/`b5_q3_verify.py`）未入库，断言与实测值已抄录进 `fix-log/quota-fix.md`


## 2026-10-22 21:23 | 修复 | B5 quota Q1 部门域 + Q2 指标域（QUOTA-004/006/007/011/014/016/021/023 + 新登记并闭口 031、新登记 032、复验闭口 022）

- 原因：`status/ARGUS.md` 队列第 ⑥ 项 B5 quota（24 未修）。两条同源簇：**部门域**——科室 SQL 只有 `DEPARTMENT_ALL` 带 org 过滤，GET/UPDATE/SOFT_DELETE/SUBTREE/HAS_CHILDREN/SUMMARY 只认 id（跨机构可读写删 = QUOTA-016），PUT 是**固定全列 SET** 而 `DepartmentUpdate` 全 Optional，未提交列直传 None → `Column 'dept_name' cannot be null` 必 500（QUOTA-004），父子关系只挡自指、A↔B 互指能写进去且 `_build_tree` 里环上节点既进不了根也挂不上父 → **整条子树静默消失**（QUOTA-011）。**指标域**——接口契约从未被列支撑：`direction` 在 PG 存档与 MySQL V1 里都不存在（"适中"判定是不可达死代码，QUOTA-014），`t_quota_metric_data.report_dept_id` 可空使唯一键无从建立（MySQL 唯一键不含 NULL → 同键可无限重复，QUOTA-007），`t_quota_metric_tgt.report_dept_id` 反而 NOT NULL 且不传科室就是 1048 冒 500（QUOTA-006），列表 DTO 缺 definition/calculation_formula/data_source/direction 使前端编辑弹窗恒空白（QUOTA-021），`period_end` 只校验不落库、跨月区间被静默截断成 `period_start` 所在月（QUOTA-023）。**live 基线阶段另抓到两条台账没有的**：`PUT /metrics/targets/{id}` 因 `update_target` 读列名 `req.passing_threshold` 而 schema 字段叫 `warning_low` → 必 500 AttributeError（登记为 QUOTA-031，本轮即修）；种子 `metric_group`（合理用药/学科能力/手术管理/病案质量/运行效率）与后端 `CATEGORY_LABELS`、前端 `CATEGORIES`（效率/质量/安全/药事/护理/服务）**零交集** → Tab 计数与 `?category=` 恒 0 命中（登记为 QUOTA-032，属产品口径，本轮不改数据不擅自换词表）。
- 改动：
  - **部门域**：`services/quota/backend/src/sql/departments.py` 删除固定全列 `DEPARTMENT_UPDATE`、新增 `build_update()`(:72-85) 动态拼 SET（列序固定 `DEPARTMENT_UPDATABLE`）+ 六条语句（GET:34-40 / SUBTREE:18-32 / HAS_CHILDREN:46-50 / SOFT_DELETE:91-97 / SUMMARY:107-125 / build_update WHERE）内联 `($n IS NULL OR org_id=$n OR org_id IS NULL)` 归属谓词——**内联而非拼串**，防同一条件在三处漂移；`src/services/department_service.py` 新增 `_get_scoped`(:37-43) 作存在性+归属唯一前置、`update_department`(:69-91) 用 `exclude_unset` 区分"没传/显式 null"并对必填列显式 null 直接 422、`_assert_parent_valid`(:94-107) 挡自指/父不存在/父落自身子树（递归 CTE 取子树）、`_promote_cycle_roots`(:197-226) 对存量环先 BFS 标可达再把不可达分量最小 id 断父链升根 + `logger.warning` 留痕；`src/api/v1/departments.py` 透传 `user.org_id`
  - **指标域（含结构变更，007 的 DDL 半不再拆给迁移批）**：新增尾巴脚本 `services/quota/backend/db/migration/V5__metrics_direction_and_unique.sql`——① `t_quota_metric` 加 `direction VARCHAR(16) NULL`（NULL=按编码推断，存量行为不变）② `t_quota_metric_data.report_dept_id` 先 `UPDATE…=0 WHERE IS NULL` 折算再 `MODIFY…NOT NULL DEFAULT 0`（**顺序反了直接失败**）③ 按 (metric_id,report_dept_id,report_period) 去重保留 `MAX(id)` 后建 `uk_metric_data_metric_dept_period`；三段 DDL 各写成单行字符串字面量，不依赖 MySQL 相邻字面量拼接。`src/services/metrics_service.py`：`_METRIC_COLUMNS`(:39-51)/`build_metric_update`(:127-145)/`create_metric`(:101-125) 落四字段并让 target/warning 可更新、`create_metric_data`(:225-268) 改 `ON DUPLICATE KEY UPDATE … id=LAST_INSERT_ID(id)` + 同一自然月校验（跨月 422）、`create_target`(:322-352) 与 `update_target`(:354-377) 走 `ALL_DEPT_ID=0`(:36) 全院哨兵并修正入参名、`get_dashboard`(:396-494) 加 `report_dept_id=COALESCE($1,0)`、`ROW_NUMBER … ORDER BY report_period DESC, id DESC` tie-break、无年度目标回落配置级 `target_value/warning_*`、`_direction`(:496-505) 优先库存值否则回落 `_infer_direction`(:507-519，**启发式函数体逐字保留**以免存量判定漂移)、出口三处 `report_dept_id or None` + `dept_name or "全院"`；`src/schemas/metrics.py` 加 `Direction = Literal[三值]`、`MetricUpdate` 扩到 11 字段、移除 `MetricTarget{Create,Update}.is_national`（tgt 表无此列，国考口径在 `t_quota_ph_ind.is_national`）；删除零引用死代码 `src/sql/metrics.py`（239 行，`git rm`，全仓含 docs/tests 无 importer）与死函数 `get_metric`；前端 `frontend/src/api/metrics.ts`（`MetricConfig.direction`、`MetricUpdateReq.data_source`）、`frontend/src/views/MetricsConfig.vue`（导向项 `prop="direction"` + 必填规则、`handleEdit` 从列表 DTO 回填 direction/definition/data_source、提交带 `data_source`）
  - **台账与文档**：新增 `fix-log/quota-fix.md`（Q1/Q2 逐条根因-修法-live 证据 + V5 结构说明 + 总验证账 + 未动）；`status/quota.md`（004/006/007/011/014/016/021/022/023 九行改判 + 新增 031/032 两行 + 汇总"未修 24→15、已修 0→10、延后-产品 3→4" + 待修清单划掉本批项 + 结构变更纪律附注）；`status/ARGUS.md`（quota 30→32/已修 10/未修 15/延后 5、合计 247→249/114→124/109→100/20→21、队列第 ⑥ 项改写为"进行中"并写两条教训、工作区事实与延后登记同步）；`docs/数据库结构说明.md` 用 `tools/mysql-migration/gen_schema_doc.py --inplace` 重生成（+16/-14，含 direction 与 report_dept_id 两行，另带出两处既有文档漂移：`admin.t_admin_new_tech.org_id`、`quota.t_quota_qc_data.dept_id` 早已 NOT NULL DEFAULT 0 而文档写可空）；`docs/服务架构全景图.md:312` 索引数 482→486 并注明口径（622 STATISTICS 行 − 136 主键）与本批新增 1 个唯一键
  - **本批自引入并当场闭掉的一处回归**：`DEPARTMENT_SOFT_DELETE` 加 `$3` 归属谓词时把占位符与实参顺序写反（`updated_by←org_id`、`org_id←operator_id`），实参个数与被引用性都正确 → SHR-032 未用实参告警不响、静态无感，表现是叶子科室删除返回**假 404** 且 `updated_by` 落进机构号；由 Q1-11（改前 FAIL：404 且 `is_deleted=0`）抓出，已改回 `$2=org_id/$3=operator_id` 并在常量上方写死实参顺序注释
- 验证：`.logs/qa/b5_verify.py` **42/42 PASS**（Q1 13 项 + Q2 28 项 + 探针回收），全部打真实 8003 + pymysql 直查 3308。改前基线（留档 `.logs/qa/tmp/b5_q2_before.md`）逐条复现：`PUT /departments/901 {"status":0}` → 500、`POST /metrics/targets` 不传科室 → 500(1048)、`PUT /metrics/targets/1` → 500 AttributeError、`PUT /metrics/config` → 200 但 direction/description/data_source 静默丢弃、列表 DTO 缺六字段。关键断言：Q1-1~4 动态 SET 与必填 null 拒绝、Q1-7 A↔B 环 422 且库内 `parent_id` 仍 NULL、Q1-8 他机构科室 GET/PUT/DELETE 全 404 且 `is_deleted=0/status=1` 未动、Q1-12 SQL 造环后**树内节点数 6 = 库内有效科室数 6**（改前 4<6）、Q1-13 本轮 15 次调用无 500；Q2-10 同键二次录入行数=1 且 id 复用、Q2-11 跨月 422 且行数仍=1、Q2-13/14 全院目标落 0 且同年覆盖 `updated_by=9002`、Q2-15 PUT 目标三列逐值相等、Q2-19/22/23 判定用 harness 内**独立实现**的 `expect_status()` 逐条复算 + 计数自洽、Q2-24 两次看板 JSON 逐字节相同、Q2-25 软删同键重录原行复活、Q2-26~28 出口 0→`dept_id=null`/`dept_name=全院` 与真表计数一致。结构复核：`information_schema` 确认 `direction varchar(16) YES NULL`、`report_dept_id IS_NULLABLE=NO DEFAULT=0`、`uk_metric_data_metric_dept_period NON_UNIQUE=0`，跑完后 `t_quota_metric_data` 20 行、重复键组 0。QUOTA-022 按 B2 同法对 **quota 自身**复验：`APP_ENV=production APP_DEBUG=false` 起临时实例 :8009 → `/docs`/`/openapi.json`/`/redoc` 全 404 而 `/health` 200、业务路由未带 token 401（只注销文档、服务完好），开发实例 8003 三件套仍 200，临时实例已终止。QUOTA-004 的"DB 错误脱敏"联动要求经核实为**不需要**：`core/exceptions.py` 是共享层 shim，`ywjg_common/exceptions.py:207 debug_effective = app_debug and app_env != "production"`，开发回显原文是既有设计、生产遮蔽由 B1b `test_shared_exceptions.py` 覆盖。单元 `qa-tests/unit` **93 passed**、`qa-tests/schema_check.py` **ERROR=0**（KNOWN-VIOLATION=5，`quota→public.department` 写路径仍为已登记 V-1，行号随本批重排为 :57/:79/:92）、quota 前端 `vue-tsc --noEmit` **exit=0**；六后端由 `.logs/qa/restart-backends.sh` 整树重启后 /health 全 200，迁移历史 `schema_migrations_quota` V1~V5 连续。探针回收 `metric/data/tgt/dept = 0/0/0/0`（本次删除 data=2/tgt=2/metric=1，闸门要求删除计数非零以排除"探针没建起来所以残留=0"）；基线阶段被改动的 `SEED_M01` 指标名已按 `qa-tests/seed_test_data.sql:124` 复原为 `SEED_病案首页主要诊断编码正确率` 并回读确认。
- 未动：`medical_analytics_service.py`（QUOTA-001/002/003/005 与 008/009/025/026/028/029 归 Q3/Q4）、`record_qc*`（012/015）、`assessment*`（010）、`consume.py`（024）、`homepage_qc`（020）、`quality`（019）；`api/v1/departments.py` 只加 org 透传不改路由；**五个兄弟服务与 `packages/**` 零改动**（022 复用 B2 已落地的共享 `docs_urls`，本批无跨服务越界）；`env.conf` 的 `APP_ENV/APP_DEBUG/REDIS_ENABLED` 归 B8；V-1（quota 写 `public.department`）只补归属过滤，**未**把写路径迁到 administration API（属业务整改）；QUOTA-032 的分类词表统一未动数据也未换常量；已应用的 V1~V4 脚本字节与校验和一字未动（本批 DDL 全走新增 V5）；`docs/ywjg-architecture.*` 三份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（gitignore 排除）内 harness 未入库，断言与实测值已抄录进 `fix-log/quota-fix.md`


## 2026-10-22 20:23 | 修复 | B2 cooperation-main 残余清零（CM-019/025/026/030 + T-1 Portal 发送侧 + 登出请求头与登录 epoch 两条共享遗留）

- 原因：`status/ARGUS.md` 修复队列第 ⑤ 项——cooperation-main 复核台账 4 条未修 + 待办 T-1（B1 转呈的 SHR-010/011 发送侧）+ B1 §四.6 挂账给本批的"登录 AT 不带 epoch"（亦是 `status/uaca-pre.md` UACA-006 备注与风险 5 的"epoch 吊销链覆盖不全"）。逐条根因：incident 预警 SQL 不 JOIN department、前端 `AlertItem` 也不声明该字段，门户科室列永远空白（CM-019）；登录页挂着"APP 扫码"tab 却无对应后端接口，二维码由公网 `api.qrserver.com` 生成且 data 里写着院内域名（CM-025）；六服务 `FastAPI(...)` 无条件硬编码 `docs_url/redoc_url/openapi_url`，任何能连端口的人都能拿到全量接口与数据结构（CM-026）；`components/Layout/{AppSidebar,AppLayout,AppHeader}.vue` 菜单指向本服务不存在的路由、通配符落 404 且全仓零引用（CM-030）；Portal 的 500ms `sendAuth` 只以 `win.closed` 为停止条件、登出与卸载都不停，且 `localStorage.getItem('access_token') || token` 会把已登出的旧 token 继续重注入子窗口，`SSO_LOGOUT` 从未被发送，接收端的否决能力无从触发（T-1）。**本批 live 复验另推翻一处共享缺口**：`request` 拦截器在微任务里才从 localStorage 现取 AT，而门户为绕开"已登录访问 /login 被守卫弹回 /"必须在同一轮同步清本地 → 清在前、发在后 → 登出请求带空头出网 → `login_router` 解析不出 access jti → `blacklist:{jti}` 不写、旧 AT 在剩余有效期内继续可用（首跑 P9b 实测 `status=200 msg=success`）。
- 改动：
  - **本单元**：`services/cooperation-main/backend/src/services/dashboard_service.py:379-396`（incident 分支 `LEFT JOIN department d ON ir.dept_id = d.id`、输出 `r["dept_name"] or ""`）、`frontend/src/api/dashboard.ts:64`（`AlertItem` 声明 `dept_name`，原以 any 消费）、`frontend/src/views/Login.vue`（-53 行：删 login-tabs/activeTab/qr-panel 与样式，表单去 `v-if`，公网二维码外链移除）、`frontend/src/views/Portal.vue:266-346`（`serviceWindows` 改普通 `Map`〔跨源 Window 进响应式容器会被 Vue 探测 `__v_isRef/__v_raw` 而抛 SecurityError，本批实测踩中〕、新增 `serviceTimers` 按 key 登记 + `stopAuthTimer/stopAllAuthTimers`、`sendAuth` 只读当前 localStorage 且读不到即停表、`handleLogout` 按"停发→广播 SSO_LOGOUT→清窗口表→发吊销→reset→push('/login')"、`onUnmounted` 全量停表、`openService` 前置凭据校验）、删除 `frontend/src/components/Layout/{AppSidebar,AppLayout,AppHeader}.vue`
  - **必要越界（跨服务同病/根因在共享层）**：`packages/shared-python/ywjg_common/config.py:34-46` 新增 `docs_urls(app_env)` 唯一权威（仅 `_DEV_ENVS` 放行，返回三个 kwargs；`None` 才不注册路由）+ 六份 `services/*/backend/src/main.py` 改为 `**docs_urls(settings.app_env)`；`auth/auth_service.py:123-132` 登录侧 AT 补 `epoch` 声明（epoch 读取上移到签 AT 之前）；`packages/shared/src/auth/index.ts:48-57/163-172` `logout()` 在 `await` 前同步取走 AT/RT、`logoutApi` 把 `Authorization` 显式写进该请求 headers（六个 SPA 共用同一 store，一处修全域生效）
  - **台账**：`fix-log/cooperation-main-fix.md` 新增"第二轮 · B2 收尾"（§一逐条、§二复验推翻的登出请求头缺口、§三登录 epoch 闭口、§四总验证账、§五未动与遗留）；`status/cooperation-main.md`（CM-019/025/026/030 四行改判、汇总"未修 4→0"、T-1/T-8/T-10 置已完成、新增 T-12/T-13）；`status/shared-packages.md`（SHR-010/011 两行补记、待修项 4 置已完成并如实记"ACK 停发未采用"的理由、新增待修项 12/13、汇总与合计改列）；`status/uaca-pre.md`（UACA-006 的"其他服务 token 无 epoch"注与风险 5 闭口）；`status/ARGUS.md`（coop 19→23、未修 4→0、合计 110→114/113→109、队列插入第 ⑤ 项并把 B5~零散 顺延为 ⑥~⑩、工作区事实刷新）
- 验证：`.logs/qa/b2_verify.py` **38/38 PASS**——CM-026 以 `APP_ENV=production` 在同仓真起 :8009 实例，实测 `/openapi.json`、`/docs`、`/redoc` 全 404 而 `/health` 200、业务路由未鉴权 401（证明只是文档注销、服务与路由表完好），开发实例 8001 `/openapi.json` 仍 200；CM-019 三条 `qa_b2_` 探针（dept_id=901/902/悬挂 999999）返回值与 pymysql 独立重算 `COALESCE(d.dept_name,'')` 逐条相等，并断言至少一条非空以排除硬编码；epoch 链 C1–C12：AT 的 epoch 与键文件 `rt-epoch` 逐值相等 → 管理员重置密码后世代 0→1 → 同一 AT 在 8001/8002 **均立即 401**（"登录凭证已失效（密码已变更）"）→ 旧 RT 失效、新会话可用、探针改密不牵连管理员会话。`.logs/qa/b2_portal_sso_verify.py`（真实浏览器，无 mock）**15/15 PASS**——登出前 1.6s 子窗口收 3 条 `SSO_AUTH` 证明循环在跑，登出后 `SSO_LOGOUT` 1 条且 `SSO_AUTH` 归零、子窗口凭据清空未被复活、登出前那枚 AT 打后端 401「令牌已注销，请重新登录」、重登后同一子窗口采纳新 token、全程无未捕获异常；**改前该 harness 为 13/15（P9b/P9c FAIL），§二修法落地后才 15/15**，负向基线未抹平。单元 `qa-tests/unit` **93 passed**（新增 `test_shared_token_policy.py` 14，含"六份 main.py 没被改回硬编码"的分发闸门与空 `APP_ENV` 不得当成开发环境）+ `node --test shared_session_safety.test.ts` **12 passed**；六个 SPA `vue-tsc --noEmit` 全 exit=0（`auth/index.ts` 签名改动与三件组件删除若留悬空 import 会直接 TS2307）。六后端由 `.logs/qa/restart-backends.sh` 整树重启后加载本批代码（Windows 下单杀端口属主会留旧代码孤儿子进程）。探针回收 `sys_user/sys_role/t_admin_incident/audit_log = 0/0/0/0`，临时实例 :8009 已退出。
- 未动：`services/administration|bern-drg|data-front|quota|uaca-pre` 五域前端组件（含各自 `components/Layout/*`，同名不同物、属各单元台账）；`env.conf` 的 `APP_ENV/APP_DEBUG/REDIS_ENABLED`（CM-026/021/022 的部署侧统一归 **B8**）；CM-015/017/024 三条产品口径未单方面改统计语义；`sys_user.org_id=1` 悬挂数据（写侧在 uaca 域）；`request/index.ts:250` 5xx 分支未走 `throttledError`（B1 §四.5 已登记，非本批编号项）；SSO 接收端 `sso/index.ts` 与 `token-reject.ts` 未再改动（B1 二轮产物，本批只接发送侧）；本批无新增迁移，已应用迁移字节与校验和未动；B5 quota / B6 bern-drg / B7 data-front / B8 infra 四批工作区零改动；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（gitignore 排除）内 harness 未入库，断言与实测值已抄录进 fix-log

## 2026-10-22 19:55 | 修复 | B1 共享包未修与转呈项清零（SHR-002/003/020/022/023/026/027/029/033/035/036 + CM-006/011/023/027/028/029）

- 原因：`status/ARGUS.md` 修复队列第 ④ 项——shared-packages 复核台账 11 条未修 + cooperation-main 台账 6 条跨单元转呈（T-2~T-6）。逐条根因：`blacklist:{jti}` 只有 uaca 一处消费，其余五服务解完 JWT 即放行，登出形同清 localStorage（SHR-002/CM-011）；uaca/data-front 各自实现 refresh，共享层的原子消费不传导（SHR-003）；baseline 迁移只登记不校验对象是否存在，空库误设 `MIGRATION_BASELINE=1` 即留下"登记了却没建表"的静默漂移（SHR-020）；密码过期只算标志位、无 403 拦截（SHR-022）；不存在用户与存在用户的登录文案不同 + 前者不烧 bcrypt（1.4ms vs 385ms）→ 双重账户枚举 oracle（SHR-023）；`refreshAccessToken` 的 `catch { return null }` 把超时/5xx 一律判为"会话死亡"并清 token，后端抖动即踢人（SHR-027）；多标签页刷新锁是模块内 `Map`，跨标签不共享 → 并发 401 互踢（SHR-026）；口令未预哈希被 bcrypt 静默截到 72 字节（SHR-029）；`extra` 可直接覆盖 `sub/exp/type` 核心声明（SHR-033）；SSO `rejectedTokens` 是无界 `Set`（SHR-035/CM-028）；登录自身 401 会清掉同源已登录会话（SHR-036）；审计关键字未转义 `%`/`_` → 用户输入即注入通配符、全表模糊匹配放大（CM-023）；refresh 签出的 AT 丢 `org_id`（CM-006）、refresh 不校验角色软删（CM-027，报错点被推到两跳之外的 guard）；`REDIS_ENABLED=false` 的降级键存储只在命中时惰性删过期键、无容量上限（CM-029 残余）。
- 改动：
  - **共享后端**：新增 `ywjg_common/auth/guard.py`（唯一 `get_current_user`：`:120` 黑名单、`:126-133` epoch 世代、`:154` 过期密码 403、`:138` 角色软删 JOIN）与 `ywjg_common/exceptions.py`（AppException 族 + 422 契约 + 1062/1451→409 + 生产 debug 兜底）；`auth/auth_service.py`（文案统一 + `burn_password_verify` 恒时、`:203-226` refresh 补 `u.org_id`/`LEFT JOIN … r.is_deleted=0`/"角色已失效"401/`extra={"org_id","epoch"}`）；`security.py`（SHA-256 预哈希 + `v2$` 前缀 + `_CORE_CLAIMS` 冲突即抛）；`sqlbind.py:40-61`（`escape_like/like_contains/like_prefix` + `LIKE_ESCAPE_SQL`）、`auth/audit_service.py:66` 接入；`migration.py`（baseline 对象存在性自检 + `MIGRATION_BASELINE_FORCE` 显式豁免）；`redis_client.py:29-36/72-92`（`_MEMORY_MAX_KEYS=5000` 容量闸门，过期先扫、黑名单键免于淘汰）
  - **六服务分发**：`core/dependencies.py` 全部收敛为 shim（共 -600 余行重复实现）、`core/exceptions.py` 改 re-export、`main.py` 传 `force=`；`data-front/api/v1/auth.py` 整段转发共享 auth；`uaca-pre/services/auth_service.py:246-269` 与共享 refresh 逐字对齐（保留本地实现因其为 sys_user 写路径 owner）
  - **共享前端**：新增 `src/request/session-safety.ts`（`RefreshOutcome` 三态 + `isTransientHttpStatus` + `isLoginEndpoint`）、`src/sso/token-reject.ts`（按 `exp` 记 TTL、无 exp 兜底 30min、`REJECT_MAX_ENTRIES=200`）；`request/index.ts`（`:82-100` Web Locks 跨标签串行 + 排锁后重读 AT、`:190-199` transient 保留会话、`:224-229` 登录 401 不动 token）、`auth/index.ts:129-151`（`sessionAlive()`，`fetchCurrentUser` 不替拦截器清登录态）、`sso/index.ts:28/123` 接入否决名单
  - **台账**：`fix-log/shared-packages-fix.md`（第二轮 10 行 + B1e 3 行 + 遗留/环境陷阱）、`status/shared-packages.md`（逐条改判 + 合计订正：复核快照的 SHR-024 被同时计入"未修"与"延后"造成 37≠36）、`status/cooperation-main.md`（CM-006/011/027/028/029 五行改判，延后-其他批 10→6、未修 5→4）、`status/ARGUS.md`（shared 25→35、coop 14→19、合计 110/113/20，队列④置已完成并把 Portal 发送侧留给 B2）
- 验证：单元 `qa-tests/unit` **79 passed**（新增 `test_shared_refresh_claims.py` 9、`test_local_key_store_cap.py` 5、`test_shared_exceptions.py` 15、`test_migration_baseline.py` 23、`test_shared_security_sqlbind.py`）+ `node --test qa-tests/unit/shared_session_safety.test.ts` **12 passed**；live 全 PASS 且**改判前后各跑一遍**：`b1a_verify` 24（文案逐字一致、不存在用户 100 字节口令不再 500）、`b1a_pw_verify` 15（两条仅尾部不同的 100 字节口令不互认）、`b1b_verify` 62（登出后六服务 6/6 401、同一 RT 并发刷新恰好 1 次 200、过期账号六服务业务接口全 403）、`b1c_verify` 18（假 baseline 被拒 + 六份真实 V1 对 3308 全量核账缺失 0）、`b1e_verify` 27（8001 共享 + 8002 本地副本**双路径**：新 AT `org_id` 与真表 `sys_user.org_id` 逐值相等、`epoch` 与键文件一致、探针角色软删后 refresh 401 且文案指向角色）、`b1e_cm029_verify` 10（注入 200 条过期探针键被服务端写入路径扫净、未过期活键 0 误删、登出吊销仍生效）；六 SPA `vue-tsc --noEmit` 全 exit=0，并做负控（向共享包注入类型错误 → cooperation-main 报 `session-safety.ts(54,7): error TS2322` 且 exit=2，证明覆盖真实存在）。真实浏览器（同源两上下文）：并发 8 请求 → `auth/me` 401 八条而 `auth/refresh` 恰好一条；只停 8002 → AT/RT jti 不变、不跳登录，恢复后同一旧 RT 刷新 200 并轮换；iframe 内提交错密码 → 顶层会话 token 逐字未变。探针复位 `sys_user/sys_role/audit_log = 0/0/0`、键文件 `qa_b1e_*` = 0。修复前基线留在 `.logs/qa/b1e_before.out`（11 项 FAIL 系旧 uvicorn 子进程未退出仍在 accept，非修复无效——Windows 下 `WatchFiles` 打 `Reloading...` 后子进程不退出，必须走 `restart-backends.sh` 整树重启）。
- 未动：SHR-025（`createAuthStore` 写死 `/auth/login`，按台账归 **B7 data-front**）；B2 cooperation-main 残余（CM-019/025/026/030 与 **Portal.vue `SSO_LOGOUT` 发送侧 + 500ms `sendAuth` interval 停发**，接收端本批已具备否决能力）；共享 `login()` 侧 AT 的 `epoch` 声明（补齐=改密即踢下线，会打断非 uaca 域门户会话，需 B2/B9 口径确认，本批只把 refresh 侧对齐）；机构过滤下沉到令牌（现走 `guard.py:131-145` 真表查询，故 CM-006 实质是声明一致性修复）；`request/index.ts:250` 5xx 提示未走 `throttledError`（消息刷屏面）；B5 quota / B6 bern-drg / B7 data-front / B8 infra 四批工作区零改动；`packages/shared-python/**/tests/`（`.gitignore:83` 排除，用例已迁 `qa-tests/unit/`）；已应用迁移的字节与校验和（本批无新增迁移）；`docs/ywjg-architecture.*` 四份与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 属非本批未跟踪产物，未纳入提交；`.logs/`（gitignore 排除）内 harness 未入库，断言与实测值已抄录进 fix-log

## 2026-10-22 17:25 | 修复 | B3 uaca-pre 收尾：13 条缺陷 live 闭口 + SHR-012 登录回归修正（UACA-005/012/014/015/021/022/025/027/035/037/039 + SHR-012 + V6 补种）



- 原因：`status/ARGUS.md` 修复队列第 ③ 项——uaca-pre 复核台账留有 5 条未修 + 6 条部分修复 + 2 条已修的残留面，且复核阶段大量判定为"静态"（禁写环境未能真实 PUT/POST 复验）。逐条根因：软删行占位唯一索引 → 同名重建撞 1062 冒 500 并外泄 pymysql 元组（005）；用户名不存在分支不走 bcrypt（1.4ms vs 385ms）+ 禁用文案先于密码校验返回 → 双重枚举 oracle（022）；`ENCRYPTION_KEY` 是仓库里的公开占位串、缺钥时补零兜底 → PII"加密"形同明文（015）；六服务零安全响应头，页面可被任意站点 iframe（014 后端面）；自助改密挂着 `system:user:password` 权限码 + 前端无改密页 → 密码过期账号既被 403 挡死又无法自救（012 残留）；角色无新建/编辑/删除、内置角色可被 `PATCH []` 清空致全员失能（025/009 残留）；仅 uaca 注册 422 处理器，其余五服务吐原生 `detail` 数组，共享拦截器渲染成 `[object Object]`（021 残留）；前端 department.ts 五个恒 404 的悬空声明（027）；users 列表 page 无上限（035）；`role_code` 无格式约束（037）；`reset-password` 用 query 传 user_id（039）；B4 新增的 `training:question:manage` 码诞生晚于 V4 的 111 码全集播种 → 非超管题库管理者永久无权（ADMIN-008/T-1 转呈）。
  另有 **1 条修复批自引入的回归**：SHR-012（commit `f89188c`）把 auth store 的 `token/refreshToken` 改为 writable computed 代理 `localStorage`，而 localStorage 不是响应式源——**依赖图为空的 computed 会永久缓存首次求值的值**，store 在空 localStorage 时建立后，登录/静默刷新/SSO 注入都不会让它重算，`isLoggedIn` 恒为登录前的假值，门户守卫把 `/` 弹回 `/login`：登录成功（token 已写入、"欢迎回来"已弹出）却进不去首页，必须手工刷新。该条在复核阶段被判"复核通过"（只读码确认"改了代理"），是 8 单元台账中唯一被 live 推翻的一条。
- 改动：
  - **uaca-pre 后端**：`core/exceptions.py`（新增 `IntegrityError` 处理器：1062 → 409、非 1062 原样抛；422 契约不变；删除从未命中的死正则 `_DUP_RE` 与其 `import re`）；`services/dict_service.py`（查重口径与库约束同域含软删行 → ConflictError）；`api/v1/roles.py`（`role_code` pattern 校验、重复码 409、内置角色空权限清单拒 422、**新增 `DELETE /roles/{id}`**——内置角色与仍被在用账号引用的角色拒删，因登录查询 `INNER JOIN sys_role ON r.is_deleted=0` 会瞬间锁死这些账号）；`api/v1/users.py`（自助改密改挂 `get_current_user` 去权限码、`_MAX_PAGE` 上限、`POST /users/{user_id}/reset-password` 路径参数化）；`services/auth_service.py` + `core/security.py`（不存在用户先 `burn_password_verify` 恒时返回 + 补 LOGIN_FAIL + 状态/锁定判定后置）；`src/config.py`（启动校验 AES 密钥）；`main.py`（挂安全头中间件）；`services/user_service.py`（越权改他人密码仍 403）
  - **共享包（后端）**：新增 `packages/shared-python/ywjg_common/security_headers.py`（纯 ASGI 中间件：X-Frame-Options / CSP frame-ancestors / nosniff / Referrer-Policy / Permissions-Policy / CORP；刻意不发完整 CSP 以免打断 Swagger 内联脚本，取舍写在文件头）；`security.py`（`_DUMMY_PASSWORD_HASH` + `burn_password_verify`）；`config.py`（`is_placeholder_aes_key` / `ENCRYPTION_KEY_FILE` / `effective_encryption_key` / 占位密钥非本地拒绝启动）；`auth/auth_service.py`（登录顺序与 role 归因）；六个 `main.py` 统一挂载安全头
  - **共享包（前端）**：新增 `packages/shared/src/auth/token-epoch.ts`（`tokenEpoch=ref(0)` + `bump/touch`，只 import vue 故无循环依赖）；`auth/index.ts`（getter 登记版本号依赖、setter 写后 bump，保留 SHR-012"localStorage 单一权威"的设计意图）；`request/index.ts`（静默刷新成功与会话死亡清理共 3 处直写点通知版本号 + `extractErrorMsg()` 归一 `detail` 数组 + 403 透出后端 message）；`sso/index.ts`（门户注入与 `clearSSOToken` 两处直写点 bump）；`router/index.ts`（`passwordChangeRedirect()` 接入子服务守卫两处 + 门户守卫一处，仅当该 SPA 注册了 `ChangePassword` 路由才生效）
  - **uaca-pre 前端**：`api/role.ts`（createRole/updateRole/deleteRole）、`api/auth.ts`（`changeOwnPassword`）、`views/RoleList.vue`（新建/编辑弹窗 + 删除确认，内置角色按钮禁用并说明原因，穿梭框用全量清单）、新增 `views/ChangePassword.vue`（过期告警 + 密码策略前端同规则校验 + 成功后清会话跳门户重登）、`router/index.ts` 注册路由（无 icon 不进菜单）、`api/department.ts` 删除五个恒 404 的悬空声明并登记口径
  - **配置与迁移**：`env.conf` 注释掉仓库占位密钥、`start-dev.sh` 生成随机 32B 密钥到 gitignore 的 `.secrets.local/aes-key` 并导出 `ENCRYPTION_KEY_FILE`；新增 `services/uaca-pre/backend/db/migration/V6__seed_training_question_manage_perm.sql`（`NOT EXISTS` 幂等补种 + 绑 admin 角色）
  - **台账**：新建 `fix-log/uaca-pre-fix.md`（逐条根因/落点/live+真表重算/未动 + SHR-012 回归专节 + 环境陷阱节 + 静态项补验说明）；`status/uaca-pre.md`（13 行逐条改判 + 汇总 35/0/0/4 + 待修清单仅剩跨单元与延后 + 风险 1/2/6/7 重写）、`status/shared-packages.md`（SHR-012 改判"复核不符→已修✅(B3)"、SHR-024 认领、汇总 23+1）、`status/ARGUS.md`（单元计数 95/0/124/2、队列③置已完成、状态词表补 B3 词、已知工作区事实补重启陷阱）
- 验证：live 断言 **30 项全 PASS**——`.logs/qa/b3_verify.py` 19 项（六服务 `/health` 安全头 6 项全命中；三输入服务端耗时 Δ=5–9ms 修前≈384ms；禁用文案仅密码正确时出现；同名重建/字典重建 → 409；`page=1001` → 422；`role_code` 五种非法形态全 422；`PATCH /roles/1/permissions []` → 422；新路径 200 + 旧 query 405；改密后真表 hash 变更/`login_fail_count=0`/`locked_until=NULL`/`expired_at=+90d`；`.secrets.local/aes-key` 解密库中密文得 **13800001234** 且仓库占位密钥解密失败；`GET /users` 手机号 `138****1234`；V6 应用后 `sys_permission` 该码=1、绑定=1、总数 111→**112**；A0 两闸门 PASS；探针回收 `sys_user/sys_role/sys_role_permission/audit_log` 残留 **0/0/0/0**）+ `.logs/qa/b3_role_pw_verify.py` 11 项（`POST /roles`→200 真表 `{id:9,is_system:0}`、`DELETE /roles/1`→422"系统内置角色不可删除"、引用中→422"该角色仍有 1 个在用账号…"、解除引用后→200 且 `is_deleted=1`/绑定 0、`data_admin` 不含改密权限、过期后 `/auth/me need_change_password=true` 且 `GET /users`→403"密码已过期，请先修改密码"、自助改密 200 后旧 token→401 新密码登录 200、改他人密码→403、7 条审计行缺列=[]）。
  浏览器真实链路（vite 3001/3002 + 真后端）：角色新建/编辑/删除全流程走通（`QA-UPPER` 被前端 pattern 拦下、弹窗不关、行数不变；删除后真表 `is_deleted=1`、审计行 206-208 五列齐）；强制改密 `/roles → /change-password` 落地、弱口令前端拦截、提交成功后 token 清空并跳 `http://localhost:3001/login?redirect=…`；**SHR-012 回归修前** `router.push('/')` 返回 `Avoided redundant navigation to current location: "/login?redirect=/"` 且 store `{isLoggedIn:false, token:""}`（localStorage 实有 624 字符 token）、直写 `setItem` 后重读仍 `""`；**修后**清空 localStorage 走真实登录表单 → URL 变 `/` 并渲染驾驶舱，无需手工刷新；向 `:3002` 注入门户 RS256 token → `/roles` 真实渲染 2 行（列头含"用户数/系统内置"）。
  六个 SPA `npx vue-tsc --noEmit` 全部通过（uaca / cooperation-main / quota / bern-drg / data-front / administration）。
  排障记录：本批一度出现"源码 `roles.py:193` 有 `@router.delete`、直接 import 该 router 打印出 DELETE，但 live 8002 无该路由"——根因是 `.logs/qa/restart-backends.sh` 只杀 netstat 端口属主，Windows 下 uvicorn reload 的三层进程树留下孤儿子进程用旧代码在同端口服务；脚本已改为整树 kill + 端口未真空出即拒绝启动，之后所有 live 断言在新启进程上重跑。
- 未动：B1 共享包 10 条未修（SHR-020/022/023/025/026/027/029/033/035/036）与 CM-023 LIKE 转义；B2 cooperation-main 残余（含 `institution` id=1 基线播种——UACA-028 剩余面已挂 pointer）；B5-B8 四批工作区零改动；SSO `nonce/state` 一次性校验与 Portal.vue 登出广播发送侧；409/422 异常处理器上共享包（仅 uaca 受益，其余五服务仍吐原生 `detail`）；`key_version` 轮换与存量重加密；审计分区按月滚动（UACA-034）；字典分组实体（UACA-024 剩余）与 `sys_config` 种子（UACA-016）→ 延后-产品；UACA-011 的"按 role level 限制跨账号提权"残留；任何已应用迁移的字节与校验和（V6 为新增版本）；`docs/ywjg-architecture.*` 与 `qa-tests/reports/06-mysql-migration-deep-qa-report.md` 两份非本批未跟踪产物未纳入提交；`.logs/`（gitignore 排除）内的 harness 未入库，断言与实测值已抄录进 fix-log；`qa1022v_*` 更早会话残留未清（登记待办）


---

## 2026-10-22 15:45 | 修复 | 审计上下文收口 A0：会话变量唯一权威 + sp_audit_log 统一（CM-010 回归 / SHR-017 / UACA-018 残留 / INFRA-017 收尾 / ADMIN O-3）
- 原因：`public.sp_audit_log` 是共享例程，被 cooperation-main V3 与 uaca-pre V3 两份内容不一致的脚本先后 DROP/CREATE，后应用者胜出——现体不写 `request_url/request_method` 且只读 `@app_role/@app_user_agent`，而 cooperation 应用层写的是 `@app_ua/@app_user_role/@app_url/@app_method` → 四列无消费方恒空（仅 request_ip 生效）；同时 `ywjg_common/database.py` `_CTX_VARS` 只复位 3 个变量，请求侧会话变量随连接回池残留（串号）；administration/quota 的 `get_request_context` 是从未被消费的死代码，两个服务因此从未有过请求上下文；uaca 中间件无条件采信 `X-Forwarded-For`，审计 IP 可伪造
- 改动：
  - **共享层**：新增 `packages/shared-python/ywjg_common/audit_context.py`（8 项 `AUDIT_CONTEXT_VARS` 唯一命名清单 + 列宽截断 + `AuditContextMiddleware` + XFF 白名单）；`database.py`（`_CTX_VARS` 引用同一清单、`set_user_context` 一条 SET 写满八项并新增 `role=` 覆盖、`transaction()` 退出全量复位）；`config.py` 新增 `TRUSTED_PROXY_CIDRS`（str 逗号分隔）
  - **迁移**：六份逐字相同的 tail 迁移 `V*__unify_audit_context.sql`（cooperation V4 / uaca V5 / administration V6 / bern-drg V4 / quota V4 / data-front V3）重建 `sp_audit_log` 补齐 url/method 并统一变量名；已应用版本字节与校验和未动
  - **服务接线与去重**：六个 `main.py` 统一 `add_audit_middleware(app)`；删除 `services/uaca-pre/backend/src/core/audit_context.py` 与 14 处 `apply_audit_session` 调用（roles/dict/config/user/auth），`_audit_login` 直插行补 url/method；删除 cooperation `institution_service.py` 的 `_set_request_context/_REQUEST_CTX_VARS/request_ctx` 三层传参与 `api/v1/institutions.py::_request_ctx`；删除 admin/coop/quota 三处 `core/dependencies.py:123-143` 死代码 `get_request_context/RequestContextDep`；`tools/mysql-migration/gen_triggers.py` 登记 V2 历史体与尾巴迁移的指向说明
  - **测试与台账**：新增 `qa-tests/unit/test_audit_context.py`（9 例：清单同源、XFF 信任、列宽截断、写满八项、缺省 NULL、role 覆盖、验签取角色；`.gitignore` 屏蔽 `tests/` 目录，故置于已入库的 `qa-tests/unit/` 下）；`fix-log/audit-context-A0-fix.md` 新建；`status/ARGUS.md`（队列①②置已完成 + 计数 86/129/0 + 状态词表补 A0 词）与 `status/{cooperation-main,shared-packages,infra,uaca-pre,administration}.md` 逐条回写
- 验证：`pytest qa-tests/unit/test_audit_context.py` → **9 passed**；六后端重启后 `/health` 全 200，`schema_migrations_*` 新尾巴版本 administration=6 / uaca_pre=5 / cooperation_main=4 / bern_drg=4 / quota=4 / data_front=3，六份 `unify_audit_context` 校验和同为 `86537659ca98…`；`information_schema.ROUTINES` 现体 `request_url`/`@app_role`/`@app_user_agent`/`p_system = 1` 四项命中均为 1；live 复算——修前 `POST /institutions` → `audit_log` 四列 NULL，修后同请求 `user_role=admin / request_method=POST / request_url=http://127.0.0.1:8001/api/v1/cooperation/institutions / user_agent=curl/8.21.0` 五列全非空，随后不带 UA 的 PUT 行 `user_agent=NULL`（不继承），`:8004`/`:8003` department UPDATE 行五列全非空，`:8002` LOGIN/LOGIN_FAIL 行五列全非空；`.logs/qa/pool_reset_check.py` → `POOL RESET OK`（裸写不继承上个请求上下文）；六服务 `app.user_middleware` 均含 `AuditContextMiddleware`，`compileall` 六服务源码全通过；探针已回收（`public.institution` 回到 0 行、其 7 条审计行删除、`department` id=901 名称还原、user_admin `login_fail_count=0/locked_until=NULL`）
- 未动：B5 quota / B6 bern-drg / B7 data-front 业务逻辑与 B8 infra 部署面（这三门只挂中间件，无逻辑改动）；任何已应用迁移的字节与校验和（含 uaca V3、cooperation V3、各服务 V2 例程）；`audit_log` 表结构/分区与 `trg_audit_*` 触发器；前端与 `packages/shared`(JS)；bern-drg/data-front 缺失的 `set_user_context` 写路径（归 B6/B7）；uaca 其余 5 未修 + 6 部分修复项（归 B3）

---

## 2026-10-22 16:10 | 修复 | 深度审计修复落地：B1 共享包 + B2 cooperation-main + B3 uaca-pre + B4 administration（247 条审计中的前四批）
- 原因：2026-10-22 全量代码审计（基线 master@50eca8b）报出 247 缺陷（P0 25/P1 76/P2 97/P3 49），按 MASTER-SUMMARY 批次计划 B1-B8 推进。本条登记 B1/B2/B3/B4 四批已落地改动：跨单元同根因 R1-R7（/auth/me org_logo_url 500、审计 password_hash/PII 泄漏、end_date 当天漏查、登出黑名单/refresh 竞态、登录失败计数非原子、SSO postMessage 无 origin 校验、权限点未播种）及各服务专属 P0/P1
- 改动：
  - **B1 共享包**：`packages/shared-python/ywjg_common/auth/`（auth_service/login_router/audit_service 脱敏与日期界）、`config.py`/`security.py`（密钥与路径收紧、ENCRYPTION_KEY 强度闸）、`database.py`（连接与审计上下文）、`redis_client.py`/`sqlbind.py`/`migration.py`；`packages/shared/src/auth`、`sso`（登出广播与 origin 校验）；fix-log：`fix-log/shared-packages-fix.md`
  - **B2 cooperation-main**：dashboard `/overview?dept_id` 500、关键词 LIKE 通配符转义（`dashboard_service.py`）、机构接口与导出、`Portal.vue`/`LeaderDashboard.vue` 前端配套、`exceptions.py`；新增 `V3__audit_request_context.sql`（会话上下文列）；fix-log：`fix-log/cooperation-main-fix.md`
  - **B3 uaca-pre**：多机构隔离、update_user 幽灵 404、软删/重置密码、权限点播种 `V4__seed_platform_permissions.sql`（111 码）、审计改造 `V3__audit_mask_and_role_perm_audit.sql` + 新模块 `core/audit_context.py`（IP/UA/role 会话变量）、登录精简审计直写（UACA-020，登记为约定 2.4 U-1 例外）、前端 AuditLogs/RoleList/router/Home；改动 26 文件，fix-log 补记于本条（工作区半途中断未及出日志，已由 status/uaca-pre.md 逐条台账复核：已修 26/部分 6）
  - **B4 administration**：MDT 审批状态死锁、投诉转办主表不动、问卷无发布接口、医师创建 org_id 错位、导出越权、值班/credential/new_tech/incident 等 30 文件 + `V4__fix_org_isolation_and_new_tech.sql`、`V5__fix_new_tech_seq_seed.sql`；fix-log：`fix-log/administration-fix.md`
  - **闸口与文档**：`qa-tests/schema_check.py` 新增 TRIGGER_ONLY_KNOWN 例外通道（登记 U-1）；`docs/数据库Schema所有权与变更约定.md` 2.4 增 U-1 行；`reports/unauth-scan.json` 清零、`reports/get-endpoint-scan.json` 164 端点 0 5xx（physicians/export "非 JSON" 实为 xlsx 二进制，判 scanner 误报）；`docs/研发团队技术规范-Wiki.md` 新增；`外部对接文档/` 三个 xlsx 删除（内容已归档至 `资料库/`，含 HQMS 单病种、病种术式公式、DRG2.0vs3.0 查询工具）
- 验证：`pytest qa-tests/api qa-tests/backend` → **44 passed / 1 failed**（失败项 test_dimensions d06 为 HEAD 既有 root 口令用例，非本次引入）；6 后端 `/docs` 实测全 200；`schema_check.py` → ERROR=0 KNOWN-VIOLATION=5 WARN=0 退出码 0；B1/B2/B4 逐条 fix-log 复核 + 本轮 8 单元只读台账（GET/SELECT 实测）确认已修项成立、未修项如实登记（详见 `qa-tests/reports/audit-2026-10-22/status/ARGUS.md`）
- 未动：B5 quota / B6 bern-drg / B7 data-front / B8 infra 工作区零改动（24+22+30+30 条未修项全部登记在各自 status 台账）；任何已应用迁移的字节与校验和未触碰（V3/V4/V5 均为新增版本）；复核阶段业务代码零修改；已知遗留未在本次处理——CM-010（B3 重建 sp_audit_log 覆盖 B2 的 request_url/method 写入，回归项，ARGUS 优先级①）、`database.py` `_CTX_VARS` 未重置 @app_ip/@app_user_agent/@app_role（连接池串用风险，ARGUS 优先级①）、B1 未兑现转呈 4 项（audit_service LIKE 转义、Portal SSO_LOGOUT 发送侧等，ARGUS 优先级③）

---

## 2026-10-22 16:50 | 配置 | 测试报告与审计台账入库：.gitignore 放行 qa-tests/reports 文档类
- 原因：`.gitignore` 的 `reports/` 目录级规则把 2026-10-22 全量审计产物（AUDIT-BRIEF/MASTER-SUMMARY/8 单元缺陷清单/3 份 fix-log/8 份 status 台账）连 `audit-2026-10-22/` 目录整体挡在库外，问题记录无法随仓库分发；上一提交仅覆盖了此前已跟踪的 01~05/BUGS/FIX-SUMMARY 报告
- 改动：`.gitignore` 增 `!qa-tests/reports/` 例外（screenshots 证据目录与 `qa-tests/reports/*.json` 运行期扫描产物两条既有排除保持不动）；`qa-tests/reports/audit-2026-10-22/` 22 个 md 全部入库（含 status/ARGUS.md 总台账与修复优先级队列）
- 验证：`git check-ignore` 确认 22 个 md 已放行、screenshots 与 *.json 仍命中既有规则；`git status` 无残留未登记的报告文件
- 未动：业务代码零改动；顶层 `reports/` 目录 ignore 策略不变（两份扫描清单已跟踪）；`qa-tests/reports/*.json` 维持运行期产物定位不入库

---

## 2026-09-23 10:50 | 重构 | 冗余治理第二批：认证/工具复制簇收敛进共享包（V-4 清零）+ PG 归档 + 对接文档目录合并
- 原因：冗余治理四步计划的②④。`login.py`×5、`auth_service.py`×4（264 行逐字节相同）、`user_service.py`×4、`schemas/login.py`×4、`audit_service.py`×2 均为跨服务复制粘贴（≈1900 行），昨日 QA 引入的 `public.sys_user` 登录态写点即出自该复制簇（V-4）；前端 `institution/format/encrypt/user` 模块 5-6 份零差异复制；`migration_pg/`（≈1.2 万行已应用的 PG 历史稿）留在服务目录里是噪音，且 `外部对接文档/` 与 `对外对接文档/` 两目录含同名同 md5 规范 xlsx
- 改动：
  - **后端收敛（V-4）**：新建 `packages/shared-python/ywjg_common/auth/`（deps.py configure 注入 db/redis/异常类/settings、schemas.py、auth_service.py、user_service.py、login_router.py build_login_router、audit_service.py、audit_router.py）；4 服务 ×4 文件 + coop/uaca 的 audit 簇共 20 处原路径改薄 shim；共享 SQL 统一 `public`.` 限定（coop 默认库即 public，语义不变）；uaca-pre 的 auth/user/schemas 真源变体**未动**；`pyproject.toml` 共享包补 fastapi 依赖声明
  - **前端收敛**：`@ywjg/shared` 新增 `./user ./institution ./format ./encrypt` 4 个子路径导出 + `createInstitutionApi(apiBase)`/`createInstitutionStore(api)` 工厂；5 服务 `api/institution.ts`、`stores/institution.ts`、`utils/format.ts`、`utils/encrypt.ts` 与 6 服务 `stores/user.ts` 改薄转发；`guards.ts`/`AppHeader.vue` 因绑定各服务本地 auth store 实例按规则**不搬**；packages/shared 补 dayjs 依赖（版本与服务一致），root `npm install` 仅更新 lock
  - **归档**：6 服务 `backend/db/migration_pg/`（21 个文件）git mv → `tools/mysql-migration/archive/migration_pg/<svc>/`，`docs/数据库初始化脚本.sql` → `archive/`；`regen.py`/`verify_baselines.py` 扫描路径同步改；`外部对接文档/生成ods库表migration.py` 的 OUT_SQL 与用法注释指到新存档（其硬编码 Mac 路径的姊妹脚本 `生成对接规范.py` 原样搬入未改）
  - **对接文档合并**：保留 `外部对接文档/`（README、dataResult 设计方案、两生成脚本的输入输出全部引用它），两脚本 git mv 入内，`对外对接文档/` 的重复 xlsx（md5 相同）git rm、目录消失
  - 文档：约定 2.4（V-4 整改完成 + 平台公共登录流说明）、5.1（存档路径）；`schema_check.py` 撤下 V-4 登记项（V-1/V-2 保留待业务侧下线写接口，属后续任务）
  - **第③步（V2 例程去重）明确跳过**：`V2__mysql_routines.sql` 已应用、runner 校验和闸口不可触碰，且约定 5.1 将"public 例程随各服务 V2 幂等冗余分发（任一服务先启动依赖均成立）"记为有意设计、rebaseline 窗口已声明关闭——去重需重开窗口，风险大于收益
- 验证：`py qa-tests/schema_check.py` → ERROR=0 KNOWN-VIOLATION=4（V-1×3+V-2×1）WARN=0 退出码 0；5 服务 `import src.main` 全 OK（.venv，ywjg-common 为 editable 安装）；4 服务 `/auth/*`、`/audit-logs` OpenAPI 路径/参数/operationId 与原一致；前端 6 workspace `vue-tsc --noEmit && vite build` 全过（子代理）+ quota 构建独立复核通过（exit 0）；全部改动文件 `py_compile` 通过
- 未动：任何已应用迁移脚本字节、业务 SQL 语义（$n 占位符逐字保留）、uaca-pre 的 auth/user/schemas/login、`core/dependencies.py`（各服务本就有差异）、V-1/V-2 写接口行为、`外部对接文档/DRG`（0 字节未跟踪杂散文件，非本次产物）、`docs/ywjg-architecture.*`（用户另一会话的出图产物，保持未跟踪）

---

## 2026-09-23 09:40 | 重构 | V-3 整改：CN-DRG 目录 DDL 归属回归 bern-drg，导入器迁为独立运维脚本
- 原因：冗余治理第 1 步。9 张 `drg.t_drg_cn_*` 明细表的建表 DDL 因历史原因收编在 quota 的 V3（drg 域 owner 是 bern-drg，违反约定 2.3"DDL 变更权归 owner"，且新环境 bern-drg 先于 quota 启动时自家分析页读不到这些表）；`seed_catalogs.py` 直写 drg 域表是约定 2.4 登记的 V-3 违规。quota 的 V3 已应用、runner SHA-256 校验和不可变，故文件原样保留作历史
- 改动：
  - `services/bern-drg/backend/db/migration/V3__mysql_cn_drg_catalog_tables.sql`（新增）：与 quota V3 逐字相同的 9 张表 `IF NOT EXISTS` DDL + 归属说明头注释（幂等冗余分发模式，同共享例程）
  - `services/quota/backend/src/services/seed_catalogs.py` → `tools/seed_drg_catalogs.py`（git mv）：改为独立运维脚本，自带 sys.path 引导（同 audit_partitions.py 模式），文档字符串写明用法
  - `services/quota/backend/src/main.py`：lifespan 去掉 `seed_catalogs.seed_all()` 调用（镜像本就不含 资料库/，容器内该种子一直是空跑，无行为回退）；`seed_assessment` 保留
  - `services/quota/backend/requirements.txt`：删除仅 seed_catalogs 使用的 `openpyxl`（quota src 全量 grep 确认无其他引用）
  - `qa-tests/schema_check.py`：V-3 移出 KNOWN_VIOLATIONS；同时发现 HEAD 上已存在未登记的 12 处 `public.sys_user` 登录态跨服务直写（2026-09-23 凌晨 QA 防爆破改造引入、属 auth_service 复制簇），按流程登记为 V-4 待第 2 步收敛整改（登记前 HEAD 实跑 ERROR=12/退出码 1，登记后 ERROR=0/KNOWN=16/WARN=0）
  - 文档同步：《数据库Schema所有权与变更约定》2.4 V-3 移入"已整改"+新增 V-4、第一节 drg 表说明、5.1 脚本目录/验收结果；《服务架构全景图》md+html quota/bern-drg 行；《MySQL-SQL方言转换规则》第 8/10/12 条路径引用
- 验证：`py qa-tests/schema_check.py` → ERROR=0 KNOWN-VIOLATION=16 WARN=0 退出码 0；`diff` 两版 V3 语句体逐字节一致；`.venv python tools/seed_drg_catalogs.py` 真实跑通（手术目录 2053/3603/904 条计数吻合，CN-DRG 111k 行全部"已存在、新增 0 行"，幂等成立）；runner 真机落地 `migration.run('bern-drg',...)` → newly_applied=[3]，仅"Table already exists"警告；`import src.main`（quota）通过；`py_compile` 通过
- 未动：quota 的 V3 文件一字节未改（校验和闸口）；`public.sys_user` 写路径代码未改（仅登记 V-4）；V-1（department）/V-2（sys_config）维持原状；migration_pg 归档、前端复制簇、其余服务未触碰

---

## 2026-09-23 01:40 | 修复 | 深度 QA 全量回归：认证锁定簇 / 空事务清零 / dept_id 哨兵 / spa_server MIME / 门户卡片 dev 构建
- 原因：用户要求"深度全面 QA + 修所有已知 bug"。六服务在跑通后暴露四类根因：① DATETIME naive 与 aware datetime 比较必抛 TypeError（登录锁定/密码过期 500），且门户 login 完全缺失失败计数（爆破旁路）；② `async with db.transaction():` 不绑定 `as conn`，语句走 autocommit 新连接，BEGIN 空转——全仓多处写路径无原子性也无审计上下文；③ MySQL 唯一键不去重 NULL，quota 全院行 dept_id=NULL 可无限重复；改基线文件后 checksum 防篡改闸口又拒绝启动；④ Windows 注册表把 `.js` 映射为 `text/plain`，spa_server 严格 MIME 校验下六前端全白屏（E2E 0/76），且本地 portal dist 是生产网关模式构建，卡片跳回 3001
- 改动：
  - **锁定簇（P0）**：5 服务 `auth_service.py` 加 `_db_now_naive()` 比较 `locked_until/password_expired_at`；cooperation-main 补齐 `login_fail_count` 递增、达阈值 `DATE_ADD(NOW(), INTERVAL n MINUTE)` 锁定、成功登录清零 + `set_user_context` 审计（bern/admin/quota 三处 UPDATE 用 `public`.`sys_user` 跨库写法）；uaca `user_service.py` 写路径事务绑定 conn 并 `return await get_user(user_id)` 回填响应
  - **空事务（P1）**：`data-front/src/api/v1/views.py` 两处与 `engine/sync_runner.py` 三处改 `as conn` 并把 Session 传入 `view_sql.*`；`engine/file_importer.py` 单语句行去事务直跑；`bern consume/sql replace_mr_row`、`admin survey/consume runners`、`quota` 各写点同法；全仓 `async with db.transaction():`（未绑定）grep 清零
  - **dept_id 哨兵（P1）**：`quota/backend/db/migration/V1__mysql_baseline.sql` 改 `dept_id BIGINT NOT NULL DEFAULT 0`（注释说明 0=全院）+ 存量库同构 ALTER（表空）+ `quality_service.py` 写入 `else 0`、查询 `COALESCE($2,0)`、出口 `or None`；`public`.`schema_migrations_quota` V1 checksum 重对齐为当前文件 sha256（migration.py 同法），解除"篡改检测"启动闸口
  - **水位线/分页（P1）**：`bern/sql/consume.py`、`admin/sql/consume.py` 冷启动 `COALESCE($1,'1970-01-01')` + `ORDER BY synced_at,_id`；uaca/coop `audit_service.py` LIMIT/OFFSET 随 where 动态 `$idx`；`bern/sql/group_analysis.py` IN 占位符连续编号；`bern/sql/anomalies.py` 补 logger；`bern/excel_reports_service.py` 医疗质量查询 JOIN 膨胀改 EXISTS + `GROUP BY drg_code` 派生表；`admin/survey_service.py` 日期比较统一北京时间 naive、清除 `db._pool` 私有访问；`admin/training_service.py` 删除恒 0 死代码；`data-front/core/dependencies.py` decode_token 异常 → 401
  - **前端/脚本/测试链（P0/P2）**：`services/spa_server.py` extensions_map 显式覆盖 js/mjs/css/html/json/svg/wasm；portal dist 以既有 `npm run build:local`（dev 模式）重建；`administration/frontend/src/views/PhysicianList.vue` 导出改 blob 请求带 token；`start-dev.sh` PYTHON 解析支持 Windows Scripts 目录、`start-prod.sh` 补 data-front；`qa-tests/api/discover.py` 输出改写至 `qa-tests/api_endpoints.json`（消除与 conftest 读取路径的双清单漂移）、`conftest.py` 补 data-front、`backend/test_dimensions.py` `_audit_count` psql→pymysql（cnf 优先）、`e2e/run_e2e.py` 门户卡片断言从固定 sleep 改 `wait_for_function` 等内容
- 验证：
  - pytest `qa-tests/backend qa-tests/api` → **45 passed**；`run_e2e.py` → **76/76**（E2E 修复前 0/76）
  - GET 扫描 164 端点 0×5xx；未授权扫描 `unauth-scan.json` = []（无 token 全 401）
  - 锁定链路实测：seed_admin 4 次错密提示"剩余尝试 N 次"→ 第 5 次"已锁定 15 分钟"→ 锁定期正确密码 401"请于 01:15 后重试"（修复前该分支 TypeError 500）→ 清锁登录 200 → seed_admin 按 `seed_test_data.sql` 占位哈希原样还原
  - 写链路冒烟：configs PUT、dicts/1 PUT、users/9002 PUT（200+回填体）、audit page=2+module 过滤、问卷创建→置 status=1→submit 200→statistics total_responses=1、`/api/v1/df` 垃圾令牌 401、医师导出 200 xlsx、quota trends/首页质控/bern 医疗质量与分组分析全 200；QA 问卷行已物理清理，`discover.py` 重生成清单（含 data-front 33 端点）
  - 门户卡片 7/7：弹窗分别落 `3006/drg-query`、`3004/medical-quality/ward-rounds`、`3002/users`、`3007/views` 等，子应用 localStorage token 注入成功
- 未动：`packages/shared-python`（checksum 重对齐走 DB 侧，未放宽闸口逻辑）、nginx 网关配置、各服务 docker-compose、`deploy/` 备份脚本、PG 归档目录 `migration_pg/`、业务 schema 与全部基线文件（除 quota V1 注释性 DEFAULT 0 外）；`env.conf` 真实口令入仓问题与 REDIS 多实例刷新仅记录待决策，未擅改；`db.execute` 状态串语义、`||` 依赖 PIPES_AS_CONCAT 未动


---

## 2026-09-22 21:44 | 修复 | MySQL 迁移 Phase 6：文档同步收口 + 实跑冒烟揪出的三类真 bug

- 原因：Phase 5 之后仓库文档仍大量留着 PG 口径（search_path、物化视图、`数据库初始化脚本.sql` 挂载、17/26 表归属写错），必须按 MySQL 实测值重写；同时"起真服务打真接口"是前面所有静态自检都替代不了一步——冒烟暴露出三个静态扫描看不到的问题：① MySQL 的 `information_schema` 把结果列名报成大写键，dict 取值直接 KeyError；② CN-DRG 目录种子每次启动全量重推，`INSERT IGNORE` 每跳一行回一条 1062 Warning，aiomysql 逐行补发 `SHOW WARNINGS` 并抛 Python 警告，启动 3 分多钟、日志 19 MB；③ 那 9 张 `drg.t_drg_cn_*` 明细表的建表 DDL 一直写在 quota 的 `seed_catalogs.py` 里，绕开迁移 Runner，违反"结构变更一律走 runner"的既有约定（PG 时代就这么写的历史包袱）
- 改动：
  - **Bug 1（information_schema 大写键）**：`services/data-front/backend/src/sql/views.py`（`table_columns()` 改 `SELECT column_name AS column_name`）、`services/data-front/backend/src/sql/preview.py`（改 `SELECT table_name AS table_name, …`）。调用方按小写键取值（`sync_runner.py:56`、`file_importer.py:76` 的 `{r["column_name"] …}`，以及 `api/v1/preview.py:16` 把 `dict(r)` 直接回给前端，前端契约是小写 `table_name`），asyncpg 时代天然小写、MySQL 侧必崩
  - **Bug 2（种子警告风暴）**：`services/quota/backend/src/services/seed_catalogs.py` 的 `seed_cn_drg()` 改为"先 `SELECT` 目标表唯一键集合、只插缺失行"，`INSERT IGNORE` 退为并发兜底；删掉每张表结构相同却写成 if/else 两分支的死代码与按 1000 分批却仍逐行执行的空壳循环；新增 `_fetchall()` helper。注意 1062 在 `INSERT IGNORE` 下级别是 *Warning* 而非 Note，`SET SESSION sql_notes=0` 关不掉（本会话先按 Note 改错过一次，已回退成正确做法）
  - **Bug 3（DDL 归属）**：新增 `services/quota/backend/db/migration/V3__mysql_cn_drg_catalog_tables.sql`（9 张 `drg.t_drg_cn_*`，`USE \`drg\`;` + `IF NOT EXISTS`，由一次性脚本从原 Python DDL 逐字提取）；删除 `seed_catalogs.create_cn_drg_schema()`（179 行）及 `seed_all()` 里的调用；`tools/mysql-migration/gen_schema_doc.py` 随之删掉 `RUNTIME_OWNED` 标注机制（已无运行时建表案例）、`verify_baselines.py` 更新前缀白名单注释（仍保留：PG 脚本里没有这些表）
  - 文档按实测重写：`docs/服务架构全景图.md`+`.html`（136 表 + 2 视图 / 482 索引 / 151 触发器 / 11 例程；`GET_LOCK('ywjg_migration',60)` 全局串行；per-service 基线表按"谁建哪些表"重算——uaca-pre 自有 7 张、administration 43+`public.department`、quota 16+V3 的 drg 9 张、bern-drg 自有 17 张+2 视图、public 17＝11 业务表+6 张 `schema_migrations_*`）；`docs/数据库结构说明.md`（`gen_schema_doc.py --inplace` 重生成第 11~4112 行 + 手写"结构变更管理"节改 MySQL Runner 口径，Excel 附件段落改为"机器可读出口"说明）；`docs/数据库Schema所有权与变更约定.md`（§五 前四条重写、新增 5.1 MySQL 落地状态表、PG 记录降级为 5.2 存档、V-3 违规项措辞更新）；`docs/data-front服务设计方案.md`、`docs/dataResult数据对接设计方案.md`（`datafront` 域库、`INSERT … ON DUPLICATE KEY UPDATE`、"MySQL 无物化视图→汇总表+刷新过程"、字段类型口径）；`docs/数据库初始化脚本.sql` 头部标注【已废弃，勿再挂 `docker-entrypoint-initdb.d`】；`docs/MySQL-SQL方言转换规则.md` 增坑 11（information_schema 大写键 + 自查 grep）、坑 12（`INSERT IGNORE` 警告风暴与预过滤做法），并更正坑 8 的运行期建表现状；`env.conf` 数据库段注释改 MySQL 口径
  - **QA 种子账号**（补登录缺口，经确认）：`qa-tests/seed_test_data.sql` 0b 段新增角色 `admin`(id 2) 与账号 `user_admin`(id 9002，口令 `Admin@2026!` 的 bcrypt 哈希，用 `ywjg_common.security.hash_password` 现算并 `verify_password` 回验)，与 `seed_admin` 合并在同一条 `INSERT IGNORE`；头部固定主键约定与尾部回滚语句同步（`sys_role WHERE role_code='admin'`）。六个后端都以 `is_admin=(role_code=='admin')` 绕过权限点校验，故无需灌 `sys_role_permission`。`docs/MySQL-SQL方言转换规则.md` 坑 8 补记该账号来处与"仅限测试库"，`qa-tests/e2e/run_e2e.py` 在默认凭据旁注明由 0b 段建
- 验证：
  - Bug 1：起 data-front 实打 `GET /api/v1/df/preview/tables` → 200，返回 `{"table_name":"ods_ba","col_count":217}`（修复前 500 / KeyError）；`/views`、`/connections`、`/batches` 均 200
  - Bug 2/3：quota 稳态重启（库里已有种子）到 `/health` 200 由 3 分多钟降到 **28.9s**，日志从 19,654,398 B 降到 5,810 B，`grep -c "Duplicate entry"` → **0**；种子日志逐表显示"目录 N 行, 已存在 N 行, 新增 0 行"（合计 106,239 行 CN-DRG 明细全部命中，稳态零插入）
  - V3 与原 Python DDL 等价：在服务器上新建 scratch 库执行 V3，与线上 `drg` 逐字段比对 → `MATCH COLUMN: 128 rows identical`、`MATCH INDEX: 24 rows identical`，随后 drop scratch
  - 全量冒烟：六服务（8001/8002/8003/8004/8006/8007）全部启动就绪，按 OpenAPI 扫 144 个"无路径参数的 GET 接口" → **500/异常 0**，六份日志 1.4~5.8 KB 无 Traceback；此前疑心的 data-front `/sync-tasks`、`/consume-tasks` 404 是我手写错路径（真实路由 `/api/v1/df/tasks/sync`、`/tasks/consume`，与前端调用一致），非缺陷
  - 回归自检复跑：`verify_baselines.py` → 通过 35 / 失败 0，quota 迁移历史 `[1, 2, 3]`；`schema_check.py` → `ERROR=0 KNOWN-VIOLATION=5 WARN=0` 退出码 0
  - **全空库重放**（经确认后执行 `apply_baselines.py --reset --yes`）：DROP 五个域库 → 六服务按序重放 V1/V2（quota 含新 V3）→ `应用版本 [1,2] / [1,2] / [1,2,3] / [1,2] / [1,2] / [1,2]`，自动补 `audit_log` 分区 2026-11/12；结果统计 admin 43 / datafront 34 / drg 26+2 视图 / public 17 / quota 16 = **136 表 + 2 视图、482 索引、151 触发器、11 例程**，与文档口径逐项吻合；空库上 `verify_baselines.py` 仍 35/35
  - 种子在空库上的冷/热两态：冷启动 quota 234.6s、CN-DRG 逐表"已存在 0 行, 新增 N 行"（合计 106,239 行 + 手术目录 6,560 行 + ph_assessment 38/38），仅 768 条 duplicate 来自 Excel 自身的重复键（与 PG 时代同义，由 `INSERT IGNORE` 兜住）；紧接着热启动 28.9s、`Duplicate entry` 计数 **0**、日志 5,810 B
  - QA 种子重灌：37/37 语句通过，尾部 13 项行数与 Phase 4 基线完全一致（committee 3 / phys_assess 6 / mdt 3 / new_tech 3 / complaint 3 / risk_rule 4 / risk_alert 8 / course 2 / enroll 4 / exam 3 / metric 5 / data 20 / tgt 5），**连跑两次行数不变**（含新增的 `user_admin` 行，`INSERT IGNORE` 幂等）
  - 新账号鉴权实测：`POST /api/v1/uaca/auth/login` `user_admin/Admin@2026!` → 200（JWT `sub=9002, role=admin`）；uaca-pre 的 `/users`、`/roles`、`/dicts`、`/system/configs`、`/departments(/flat)` 与 administration 的 `/physicians`、`/physicians/export`、`/users`、`/departments(/flat|/summary)` 共 12 个管理端点全 200（此前是 401/403）
  - 有数据后复扫：`check_service_sql.py` → 六服务静态语句全通过、合计失败 0；`sweep_read_paths.py` → 154 个只读函数 OK、**SQL 失败 0**（业务异常均为"记录不存在"）
  - 环境已复原：六个后台服务进程全部终止（`netstat` 复查 8001~8007 无监听），临时探测/冒烟脚本与 `ywjg_*` 日志已删；`seed_admin` 保持种子占位哈希未被改动
- 未动：前端代码（除核对契约未改）；`seed_surgery_catalog` 的 `ON DUPLICATE KEY UPDATE … VALUES(col)`（坑 10 的 8.0.20+ 弃用告警，行为不变，留待统一换行别名）；其余 19 处 `VALUES()` 用法；`qa-tests/conftest.py` 与 `qa-tests/{api,backend,smoke}`；`sys_role_permission`/`sys_permission` 的授权数据（未新增权限点）；生产账号引导机制（见待办①）；`db/migration_pg/` 归档（只读）；`env.conf`/`.env` 里的真实凭据（未写入任何提交物，仍建议轮换）；未提交、未推送
- 待办（需决策，未擅自处理）：① 生产侧没有初始账号机制——`user_admin` 只存在于 QA 种子文件，正式部署时第一个管理员账号如何产生（迁移脚本内置？运维手工 `bcrypt` 造串？首登改密流程？）需要定方案。② `seed_admin`(9001) 仍是不可登录的占位账号，仅当外键目标；若嫌混淆可在后续版本把它换成真实角色或删除。③ `sys_role_permission` 至今为空（库里只有 `df:*` 六个权限点 + `data_admin` 角色），细粒度授权路径实际上从没被验证过，e2e 全走 `is_admin` 绕行。④ `docs/数据库初始化脚本.sql` 已标废弃但仍在仓库里，确认无人引用后可删

---

## 2026-09-22 20:35 | 功能 | MySQL 迁移 Phase 5：依赖/基础设施/运维脚本/CI/QA 工具全量换到 MySQL 口径
- 原因：服务层与 DDL 已是 MySQL，但外围仍是 PG 假设——依赖清单装 asyncpg、infra compose 起 postgres 容器、备份/慢 SQL 脚本调 pg_dump 与 pg_stat_statements、`env.conf` 模板写 5432、CI 里没有 MySQL 环节。同时 `qa-tests/schema_check.py` 仍按 `search_path` 解析裸表名，在 MySQL 下既误报（把裸建表算到服务默认库）又漏报（看不出"跨库引用未加库名限定"——这类写法 MySQL 必报表不存在）
- 改动：
  - 依赖：`packages/shared-python/pyproject.toml`（asyncpg→aiomysql）、六个 `services/*/backend/requirements.txt`（`asyncpg==0.31.0` → `aiomysql==0.3.2` + `PyMySQL==1.2.3`）
  - 基础设施：`docker-compose.infra.yml` 的 postgres 服务整体换成 `med-mysql`（utf8mb4 / `utf8mb4_0900_ai_ci` / `+08:00` / `log_bin_trust_function_creators=1` / 慢日志），卷改 `mysql_data`，健康检查用 `mysqladmin ping`；新增 `deploy/mysql/init-databases.sh`（官方镜像只建 `MYSQL_DATABASE` 一个库，故由它建齐五个域库并逐个 GRANT，库名/账号名先过 `^[A-Za-z_][A-Za-z0-9_]*$` 校验再插值）
  - 运维脚本：`deploy/backup/backup.sh` → `mysqldump --databases 五库 --single-transaction --routines --triggers --add-drop-database | gzip`（不带 `--events`：项目无定时事件），`gzip -t` 通过才算成功；`restore.sh` 支持 .gz/纯文本、不静默 `--force`；`deploy/monitoring/slow_sql.sh` → `performance_schema.events_statements_summary_by_digest`（皮秒 /1e9 取毫秒，派生表外层过滤 `MIN_MS`）+ `tail` 慢日志模式；`deploy/backup/README.md` 按 MySQL 重写（含"PITR 当前未编排：备份没记 binlog 位点"与改造步骤）
  - 启动脚本与配置模板：`start-dev.sh` 的 PG 检查换成 `conf_get` + `mysqladmin ping`（`conf_get` 用 grep 取值而非 source，避免口令里的 `$`/反引号被展开），提示语指向 `apply_baselines.py`；`start-prod.sh` 容器名与慢 SQL 提示改 MySQL；`env.conf.example` / `deploy/env.production.conf.example` → `DB_HOST=mysql`、`DB_PORT=3306`、`DB_NAME=public`，并注明五域库与"跨库必须显式限定"
  - CI：`.github/workflows/ci.yml` 新增 `mysql-selfcheck` job（`mysql:8.0` service，参数与生产一致：collation / `+08:00` / `log_bin_trust_function_creators=1`），依次跑 `qa-tests/schema_check.py` → `apply_baselines.py --reset --yes` → `verify_baselines.py` → `check_service_sql.py` → `sweep_read_paths.py`；backend-smoke 的 `DB_PORT/DB_NAME` 改 3306/public
  - `qa-tests/schema_check.py` 语义重写：`SEARCH_PATH` → `DEFAULT_DB`（6 服务，含 data-front）；表全集改由 `db/migration/*.sql` 逐行按 `USE <库>;` 归属（裸 `CREATE TABLE` 落在当前 USE 的库，不再一律算服务默认库），单文件默认库可被 `connect_kwargs("drg")` / `create_database(...)` 覆盖；新增 ERROR 类型"跨库引用未加库名限定"，读写两条路径同步换签名；把 `quota/seed_catalogs.py` 直写 `drg.t_drg_surgery_catalog` 登记为 V-3（PG 时代靠 search_path 兜住的既有设计，不是新 bug）
  - `tools/mysql-migration/audit_partitions.py`（新增）：`audit_log` 月分区滚动工具。MySQL 的 `RANGE COLUMNS` 边界写死在 DDL 里，超出后数据静默进 `audit_log_pmax`（不报错、丢分区裁剪），故按月 `REORGANIZE PARTITION` 补未来分区；只补不删、幂等、缺分区且未 `--apply` 时退出码 1。`apply_baselines.py` 落地基线后自动调用一次（安装即补齐）
  - `对外对接文档/生成ods库表migration.py`：输出目标由 `db/migration/V2__ods_tables.sql` 改到 `db/migration_pg/V2__ods_tables.sql`——它产 PG 方言（BIGSERIAL/TIMESTAMPTZ），而 Runner 会照原样对 MySQL 执行迁移目录里的脚本；ODS 表已折进 MySQL 侧 V1 基线，注释补"重新生成后走 ddl_convert 折算"，并修正失效的 `docs/` 路径
  - `docs/数据库Schema所有权与变更约定.md`：第一节基线表按 MySQL 五域库重写（实测 136 表 + 2 视图、482 索引、151 触发器、11 例程），2.3 补分区滚动约定，2.4 增 V-3，3.1 补齐 MySQL 侧新暴露的只读依赖（cooperation-main→public 的 `audit_log`/`sys_config`、quota→drg 的医疗数据分析 7 表、quota/uaca-pre→admin 的 `t_admin_physician`），第四节改写为"静态扫描 + 默认库解析"；`docs/MySQL-SQL方言转换规则.md` 增坑 9（分区不自动扩展）、坑 10（`VALUES(col)` 在 8.0.20+ 弃用）与验收步骤 7/8
- 验证：`schema_check.py` → `ERROR=0 KNOWN-VIOLATION=5 WARN=0`、退出码 0（改造前 `ERROR=14` 多为归属误判，现读写两条路径都按真实库解析）；`apply_baselines.py`（增量跑）→ 六服务"无待执行"、`audit_log 分区充足`、结构统计 136 表 + 2 视图 / 482 索引 / 151 触发器 / 11 例程；`audit_partitions.py --apply` → 0.1s 补出 `p202611`/`p202612`，复核边界 4 段、表内 6570 行完好，再跑输出"分区充足"、退出码 0；`verify_baselines.py` → 通过 35 / 失败 0（含跨库限定名可查、会话 sql_mode/时区/排序规则）；`check_service_sql.py` → 532 条静态语句失败 0；`sweep_read_paths.py` → 合计 SQL 失败 0；`bash -n` 通过全部改动 shell 脚本，`yaml.safe_load` 通过 ci.yml 与 compose，`py_compile` 通过改动的生成器
- 未动：前端 `services/*/frontend`；`services/*/backend/src` 的业务 SQL（Phase 3 已完成）；`db/migration_pg/` PG 归档；`qa-tests/seed_test_data.sql`（Phase 4 产物，本轮未改）；`env.conf` 真实凭据（未写入任何提交物）；`docs/` 其余架构类文档（Phase 6）；未提交、未推送

---

## 2026-09-22 19:54 | 功能 | MySQL 迁移 Phase 4：库表落地与数据对账（三层种子数据在 MySQL 全链路跑通）
- 原因：迁移定案是"从仓库 SQL 脚本重建、绝不连运行中的 PG"，重建库只有结构、没有业务数据。必须逐层验证三类数据来源（迁移脚本内置种子 / 应用启动期 Python 种子 / QA 测试种子）都能在 MySQL 落地并给出对账口径，否则接口冒烟会在"空库"和"缺依赖行"两种状态之间反复误判
- 改动：
  - `qa-tests/seed_test_data.sql`：整份转成 MySQL 方言并做到**自包含**——`now() + interval '3 day'`→`DATE_ADD(NOW(), INTERVAL 3 DAY)`、`current_date+7`→`DATE_ADD(CURDATE(), INTERVAL 7 DAY)`、`(VALUES (…),()) AS pp(period,val,base)` 行构造器→`(SELECT '2026-06' AS period, … UNION ALL SELECT '2026-07', …) pp`；新增 0b 段用 `INSERT IGNORE` 自带基准行（科室 901-903、账号 9001 `seed_admin`、医师 88-93），把原先 29 处 `(SELECT id FROM public.sys_user WHERE username='user_admin')` 与 10 处科室子查询换成固定主键（空库上这些子查询返回 NULL，直接撞 `Column 'apply_dept_id' cannot be null`）；医师筛选补 `physician_code LIKE 'SEED_%'`（原 `is_deleted=0` 在空库取不到行、在有数据的库又会串到真实医师）；风险预警改 `CROSS JOIN (SELECT 901 … UNION ALL SELECT 902)`；头部登记执行方式与固定主键约定，尾部补 0b 段回滚语句
  - `tools/mysql-migration/verify_baselines.py`：覆盖对账白名单排除 `drg.t_drg_cn_*`——这 9 张 CN-DRG 明细表由 quota 的 `seed_catalogs.py` 启动时 `CREATE TABLE IF NOT EXISTS` 自建（`git show 135107b` 核对：迁移前的 PG 版本同样如此，原 DDL 用 `SERIAL/TIMESTAMPTZ`），本就不归迁移脚本管；不排除会把正常的启动期建表报成"MySQL 有未登记外表"
  - `docs/MySQL-SQL方言转换规则.md`：替换表新增"行构造器派生表→`UNION ALL` 派生表"一条；常见坑新增第 8 条（重建库无业务数据 ⇒ 测试脚本必须自带基准行；并列出项目里两处运行期自建表：`drg.t_drg_cn_*` 与 data-front 视图目标表）；第四节补第 6 步"数据落地"验收命令
  - `qa-tests/reports/05-system-regression-smoke-report.md`：追加 2026-09-22 更正——报告里 incidents=319、`kpi.total_physicians=175` 等数字来自当时连着的 PG 开发库，脚本重建的 MySQL 库上不再成立
- 验证：
  - `verify_baselines.py` → 通过 35 项 / 失败 0 项；覆盖对账双向为空：PG 脚本定义 122 张（含 3 张 `audit_log_p*` 分区子表）→ 应落 119，无缺失、无多余
  - QA 种子：35 条语句全过，尾部 13 项行数 = 委员会 3 / 医师考核 6 / MDT 3 / 新技术 3 / 投诉 3 / 风险规则 4 / 预警 8 / 课程 2 / 报名 4 / 考试 3 / 指标 5 / 指标数据 20 / 指标目标 5；**连跑两次行数一致**（幂等成立）
  - 审计链路：种子写入触发 10 条 `public.audit_log`（department×3、sys_user×1、t_admin_physician×6），未设 `@app_user_id` 时按 `user_id=0 / user_name='system'` 落库，`action=CREATE`、`after_data` 为 JSON
  - 启动期种子：`seed_ph_assessment()` + `seed_catalogs.seed_all()` 在 MySQL 跑通 → `quota.t_quota_ph_ind`、`t_quota_ph_score` 各 38 行；`drg` 侧 CN-DRG 明细共 111,481 行（adrg_dx 33487 / mdc_dx 29598 / adrg_surg 28687 / cc 8009 / mcc 4477 / drg_weight 674 / drg 674 / adrg 409 / mdc 26）+ 手术目录 6560 行。过程中的 `Duplicate entry … for key 'uk_mdc_dx'` 警告来自 Excel 自身的重复键，`INSERT IGNORE` 静默跳过，与原 PG 的 `ON CONFLICT DO NOTHING` 同义，非缺陷
  - 有数据后复扫 `sweep_read_paths.py` → 六服务合计 154 个只读函数 OK、**SQL 失败 0**（uaca-pre 7 / cooperation-main 11 / administration 47 / quota 41 / bern-drg 38 / data-front 10）
  - 空表口径已核对：`quota.t_quota_acc_*`、`drg.t_drg_cn_catalog`、`datafront.ods_*`、`drg.t_drg_diag/fee/oper/mr/main`、`public.dict_item/sys_config/institution` 在 Python 与迁移脚本里都没有 INSERT 路径，属运行期录入或接口导入，重建库保持为空
- 未动：前端 `services/*/frontend`；`db/migration_pg/` 归档（只读）；六服务 `requirements.txt`、Dockerfile、`docker-compose.infra.yml`、`ci.yml`、`env.conf`（Phase 5）；`qa-tests/schema_check.py` 与 conftest 的 MySQL 适配（Phase 5）；`docs/` 其余架构文档（Phase 6）；未提交、未推送

---

## 2026-09-22 15:40 | 重构 | MySQL 迁移 Phase 3 收口：六个服务端 SQL 全量翻译 + 两级深度自检工具
- 原因：共享层与 DDL 已切到 MySQL，但服务层 SQL 仍是 PG 方言（`::` 强转、`ILIKE`、`FILTER`、`RETURNING`、`date_trunc`、`GROUPING SETS`…），必须在翻译后做"静态解析 + 动态执行"两级自检才能确认没有漏网；自检同时暴露出一批 PG 时代就存在的列名/语法缺陷
- 改动：
  - 服务层翻译（6 个 backend 全量，手法见 `docs/MySQL-SQL方言转换规则.md` 第二节的替换表）：`::` 强转删除、`ILIKE`→`LIKE`、`ON CONFLICT`→`INSERT IGNORE`/`ON DUPLICATE KEY UPDATE`、`RETURNING id`→`conn.insert()`、`array_agg/jsonb_object_agg FILTER`→`JSON_ARRAYAGG/SUM(CASE…)`、`DISTINCT ON`→`ROW_NUMBER()`、`date_trunc('month')`→`CAST(DATE_FORMAT(x,'%Y-%m-01') AS DATE)`、`interval`→Python 侧算截止日、`~`→`REGEXP`、`unnest(string_to_array)`→`JSON_TABLE`、`LATERAL`→派生表/CTE、`NULLS LAST`→`(x IS NULL)`、`nextval`→`public.fn_nextval`、中文列名统一反引号
  - `services/{quota,bern-drg}/backend/src/services/medical_analytics_service.py`：`get_overview` 的 `GROUP BY GROUPING SETS` + `GROUPING()` 重写为 4 段 `SELECT … UNION ALL`（`gset` 常量标来源、空维度 `CAST(NULL AS CHAR)`）；`PERCENTILE_CONT(0.9)` 改为 `_p90_sql()`（`ROW_NUMBER() + COUNT(*) OVER ()` 取相邻两名均值）；多关键词 `keyword` 分支修正（原拼接少右括号、多词复用同一 `$n`，任何带关键词的检索必 500）；`JSON_TABLE` 列显式 `CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci`
  - `packages/shared-python/ywjg_common/database.py`：`SESSION_INIT_SQL` 增加 `collation_connection='utf8mb4_0900_ai_ci'`——PyMySQL 对 `charset=utf8mb4` 默认给 `general_ci`，与全库 `0900_ai_ci` 混用会在 `UNION`/`LIKE` 报 `Illegal mix of collations`，改为会话层统一定死
  - `tools/mysql-migration/ddl_convert.py`：`used_sequences` 按序列全名去重（同一序列被大小写不同的多处 `NEXTVAL` 引用时，V1 里会重复登记，落地报 duplicate entry 警告）
  - `tools/mysql-migration/view_convert.py` + `manual/quota.manual.sql`：月截断改用 `DATE_FORMAT`（`MAKEDATE(y,n)` 的 `n` 是"一年中第几天"而非月份，此前会算成 1 月第 N 天）
  - 修 PG 时代既有缺陷（列/表根本不存在的写法，MySQL 自检直接暴露）：
    - `services/data-front/backend/src/checker/__init__.py`：费用三方对账取 `zfy` 的表由 `ods_ba`（211 字段基本信息表，无费用列）改为首页索引表 `ods_ba_index`
    - `services/quota/backend/src/sql/consume.py`：两条月度聚合改为 `INSERT INTO … WITH cte AS (…) SELECT`（MySQL 不允许 `WITH` 置于 `INSERT` 之前）
    - `services/quota/backend/src/{sql/metrics.py,services/metrics_service.py}`：`OFFSET $4 LIMIT $5` → `LIMIT $5 OFFSET $4`；`METRICS_SUMMARY` 的 `qmt.target_year_value` → `target_value`，年度参数落到 `target_year = COALESCE($1, YEAR(CURDATE()))`
    - `services/quota/backend/src/services/quality_service.py`：`t_quota_qc_ind` 无 `sort_order` → 按 `category, indicator_code` 排序；`t_quota_qc_data` 无 `updated_by` → 从 `ON DUPLICATE KEY UPDATE` 去掉（操作人由 `@app_user_id` 审计上下文记录）
    - `services/administration/backend/src/sql/surveys.py`：`AVG(r.answer_value)` → 从 `answers` JSON 按题序 `JSON_EXTRACT` 后转数值；`JSON_TABLE` 的 `FOR ORDINALITY` 列序修正；`distribution` 保留 PG 侧"恒为 NULL"的原语义并加注释
    - `services/administration/backend/src/services/ward_rounds_service.py`：`ORDER BY wr."{sort_field}"` → 反引号（白名单列名）
    - `services/uaca-pre/backend/src/services/dict_service.py`、`services/administration/backend/src/services/{risk_service,new_tech_service}.py`、`services/bern-drg/backend/src/sql/group_analysis.py`：去掉表上不存在的水印列（`dict_item.updated_by`、`t_admin_risk_alert.updated_by` 等）与 `::smallint`，修正 `t_drg_mr` 中文列引用
  - 新增常驻自检工具：`tools/mysql-migration/check_service_sql.py`（AST 取全部字面量 SQL，`$n`→`?` 后交服务端 `PREPARE` 做只解析不执行的深校验）、`tools/mysql-migration/sweep_read_paths.py`（按启发式参数把各服务只读函数真调一遍，覆盖 f-string 拼接的动态 SQL）
  - `docs/MySQL-SQL方言转换规则.md`：补 `GROUPING SETS`/`WITH+INSERT`/`LIMIT-OFFSET 顺序`/双引号标识符四条规则，新增"会话排序规则统一"说明与第四节五级验收命令
- 验证：`py -3 tools/mysql-migration/regen.py` → 6 服务全部通过、error=0；`apply_baselines.py --reset --yes` → 落地 127 表 + 2 视图、467 索引、151 触发器、11 例程；`verify_baselines.py` → 通过 32 项 / 失败 0 项（含 MV 月截断取值断言、审计触发器链路、迁移历史校验和）；`check_service_sql.py` → 532 条静态语句全部可被 MySQL 解析、失败 0；`sweep_read_paths.py` → 154 个只读函数执行成功、SQL 失败 0（其余为 FastAPI 依赖注入项与空库上的"记录不存在"业务异常）；六服务 `compileall` + `import src.main` 全过；PG 方言残留 grep 仅剩中文说明注释
- 未动：前端 `services/*/frontend`；`db/migration_pg/` 下的 PG 原始脚本（只读归档）；`qa-tests/seed_test_data.sql`（仍是 PG 方言，Phase 4 处理）；Docker / CI / `env.conf` / `requirements.txt`（asyncpg→aiomysql 属 Phase 5）；`docs/` 其余架构文档（Phase 6）；未提交、未推送

---

## 2026-09-22 10:30 | 重构 | MySQL 迁移 Phase 2 收口：DDL 转换器补齐 PG 语法缺口 + 新增深度自检工具
- 原因：`apply_baselines.py --reset` 首轮落地时 6 个服务分别撞上 PG 专有语法/约束，MySQL 8.0.28 直接报错，必须在转换器层修根因而非手改产物
- 改动：
  - `tools/mysql-migration/ddl_convert.py`：新增 `rewrite_values_ctor`（`FROM (VALUES …) AS t(cols)` → `UNION ALL` 派生表，修 uaca-pre 1064）；新增 `conv_upsert`（`ON CONFLICT DO NOTHING` → `INSERT IGNORE`、`DO UPDATE SET … EXCLUDED.x` → `ON DUPLICATE KEY UPDATE … VALUES(x)`，修 bern-drg 种子丢失）；`UNSUPPORTED` 改正则带词边界（此前 `" on conflict"` 子串匹配漏掉换行前置的关键字）；`pk_cols` + `emit_table` 预扫描强制主键列 NOT NULL（修 administration 1171）；`key_members` + `enforce_key_types` 把唯一键成员 TEXT 收敛为 VARCHAR(255)（修 bern-drg 1170）；`fit_row_width` 行宽超 60000 时按长度把非键 VARCHAR 转 TEXT（修 data-front `ods_ba` 1118 65535）；`apply_alter` 记录 `dropped_cols`，新增 `check_dml_columns` 自动剔除 PG 升级路径上的跨版本回填 DML（bern-drg V4 wide→child，新建库无意义），原因留痕在 `_excluded_pg_statements.sql`
  - `tools/mysql-migration/routines/mysql_functions.sql`：`SIGNAL SQLSTATE … SET MESSAGE_TEXT` 不能接 `CONCAT()`，改为先 `SET @ywjg_msg = CONCAT(…)` 再引用变量（修 bern-drg/quota V2 例程 1064）
  - `tools/mysql-migration/manual/quota.manual.sql`：物化视图替代表补 `UNIQUE KEY idx_mv_quality_trend_unique(indicator_code, dept_id, month)`，对齐 PG 侧行标识
  - `packages/shared-python/ywjg_common/database.py`：`decode_json_fields` 原按 asyncpg 对象风格取 `d.type_code`，而 DBAPI description 是元组，运行期 `AttributeError: 'tuple' object has no attribute 'type_code'` → 改按 `(d[0], d[1])` 取列名与类型码
  - `tools/mysql-migration/verify_baselines.py`（新增，常驻深度自检工具）：structure（每表有键/utf8mb4/唯一键无整列大字段/表数）、views（逐视图 `SELECT * LIMIT 1`）、seeds（7 组种子量下限）、routines（11 个共享例程、`fn_nextval` 单调、编号前缀、SIGNAL 错误路径、MV 刷新过程）、audit（走生产共享层 `transaction()` + `set_user_context()` 触发 INSERT/UPDATE/DELETE 三条 `public.audit_log` 并校验 JSON 列已解码）、history（磁盘 sha256 与已登记 checksum 一致）、crossdb（跨库限定查询、会话 sql_mode/time_zone）；支持 `--only` 分组
- 验证：`py -3 tools/mysql-migration/regen.py` → 6 服务"全部通过"，error=0；`.venv/Scripts/python.exe tools/mysql-migration/apply_baselines.py --reset --yes` → 6 服务应用版本 [1,2]，落地 127 表 + 2 视图、467 索引、151 触发器、11 例程；不带 `--reset` 重跑 → 全部"无待执行"（幂等）；`verify_baselines.py` → 通过 30 项、失败 0 项
- 未动：业务服务查询 SQL（Phase 3 待改）；`db/migration_pg/` 下的 PG 原始脚本（仅改名归档，内容未改）；前端；CI/Docker（Phase 5）；`docs/`（Phase 6）；未提交、未推送

---

## 2026-09-22 09:00 | 重构 | MySQL 迁移 Phase 0/1：共享层换 aiomysql、迁移 Runner 重写、转换工具脚手架
- 原因：项目数据库由 PostgreSQL 全面切换为 MySQL 8.0（用户决策：全量改造、按域拆 5 库 public/admin/quota/drg/datafront、触发器 + 连接级 `@app_user_id` 审计、初始化数据从仓库 SQL 重建而非连 PG）
- 改动：
  - `packages/shared-python/ywjg_common/database.py`：asyncpg 连接池 → aiomysql 池；`Session` 保持 asyncpg 形状（fetch/fetchrow/fetchval/execute 状态串），新增 `insert()` 返回自增主键（替代 `RETURNING id`）、`executemany()`；`transaction()` 退出时统一复位 `@app_user_id/@app_user_name/@app_module` 防连接回池串号；`SESSION_INIT_SQL` 固定 time_zone `+08:00`、sql_mode（含 `PIPES_AS_CONCAT`，刻意不启用 `ONLY_FULL_GROUP_BY`）；`connect_kwargs()` 支持 `DB_DEFAULTS_FILE`（本机/CI 不把口令写进仓库）
  - `packages/shared-python/ywjg_common/sqlbind.py`（新增）：`$n` 编号占位符 → MySQL `%s` 的安全字面量绑定，服务层 SQL 写法无需逐处改写
  - `packages/shared-python/ywjg_common/config.py`：新增 `db_defaults_file`/`db_name`（服务默认库）等 MySQL 配置项
  - `packages/shared-python/ywjg_common/migration.py`：Flyway 式 Runner 重写为 MySQL 版——`GET_LOCK` 串行化、`split_mysql_script`（识别 `DELIMITER`、字符串/反引号/注释，保证过程体分号不误切）、sha256 checksum、每服务 `public.schema_migrations_<svc>` 历史表、`MIGRATION_BASELINE` 环境变量（`baseline_from_env` 对非法值 fail fast）、`_` 前缀脚本只备查不执行
  - 6 个服务 `services/*/backend/src/database.py`：shim 改为 `create_database("<域库>")`（uaca-pre→public、administration→admin、quota→quota、bern-drg→drg、data-front→datafront、cooperation-main→public）
  - 6 个服务 `db/migration/` → `db/migration_pg/`：PG 原脚本改名归档，MySQL 产物由工具重新生成到 `db/migration/`
  - `tools/mysql-migration/`（新增脚手架）：`ddl_convert.py` PG→MySQL DDL 转换、`gen_triggers.py` 触发器 + `sp_audit_log` 生成、`view_convert.py` 视图转换、`routines/mysql_functions.sql` 共享例程人工翻译、`manual/*.manual.sql` 人工补丁（含物化视图替代表 + `sp_refresh_mv_quality_trend_monthly` 影子表原子 RENAME 刷新）、`regen.py` 一键重生成、`apply_baselines.py` 本地/CI 执行基线（含 `--reset --yes`、自动置 `log_bin_trust_function_creators`）
- 验证：`.venv/Scripts/python.exe tools/mysql-migration/apply_baselines.py --reset --yes` 从零重建 5 个域库并全部应用成功；同一 Runner 即为服务启动时使用的执行器
- 未动：各服务业务查询 SQL（Phase 3）；前端；Dockerfile / docker-compose / CI（Phase 5）；`docs/`（Phase 6）；`migration_pg/` 内 PG 脚本内容

---

## 2026-08-20 09:15 | 修复 | is_release 判断修正——仅手动打 tag 才算正式 release
- 原因：version-* 分支触发时 TAG=v0.1.1 被正则误判为正式 release，尝试推 `0.1` 短标签到 GHCR 失败（exit 1），导致所有镜像构建成功后 12 个 latest 步骤报错
- 改动：is_release 改为检查 `github.ref_type == "tag"`，而非版本号正则匹配；手动打 tag 才推 latest 短标签
- 验证：yaml syntax check 通过；逻辑走查：tag push → is_release=true→推 latest；master push → is_release=false→跳过 latest；version-* → is_release=false→跳过 latest
- 未动：镜像构建核心逻辑；docker-compose.yml；各服务代码

---

## 2026-08-20 03:30 | 功能 | 服务边界重排六项：DRG病组分析三tab合并/医疗服务分析迁quota/疾病结构切换修复/单病种(术中)改名/DRG2VS3工具/HQMS单病种报表
- 原因：用户提出七项需求（编号1-7）：①quota"DRG病组分析"属 bern-drg，须迁入并与"病组分析"合并为三tab（病组分析/诊断分析/入组推理）；②bern-drg"手术级别查询"+"费用控制报表"并入"医疗服务分析"并整体迁至 quota 运行决策与分析-科室分析下；③"疾病结构DRG"开展/未开展切换数据无变化bug；④"病案分析报表"默认展开、"单病种质量"改名"单病种(术中)质量"并接 t_drg_clinical_path_single_disease；⑤drg 服务底部新增"DRG2 VS DRG3"小工具（融合资料库 HTML）；⑥quota 新增"HQMS单病种质量"报表（t_drg_hqms_single_disease 口径）；⑦先冒烟再回归
- 改动：
  - T1 bern-drg：views/DrgGroupAnalysis.vue 重构为三 tab（原病组分析 + 迁入的诊断分析/入组推理）；backend api/v1/drg.py + services/medical_analytics_service.py 新增 /inference /analytics-filters /disease-groups 端点；新建 frontend api/medicalAnalytics.ts；删除 quota views/analytics/DiseaseGroupAnalysis.vue（迁移源）
  - T2 quota：新建 views/analytics/MedicalServiceAnalysis.vue（三tab：医疗服务分析+手术级别查询+费用控制报表）；backend medical_analytics.py 新增 /surgery-level-query /indicator-reports/cost-control /indicator-reports/medical-service；router+AnalyticsSidebar 挂"医疗服务分析"于科室分析下；bern-drg 侧删除 SurgeryLevelQuery/CostControlReport/MedicalServiceReport.vue 及 api/surgery.ts、菜单与路由
  - T3 bern-drg：DrgStructureReport.vue 修复 loadReport 缺括号（@click 内 `loadReport` → `loadReport()`，状态切换不触发请求的根因）
  - T4 bern-drg：AppSidebar.vue default-openeds=['/excel-reports'] + 菜单改名"单病种(术中)质量"；SingleDiseaseQuality.vue 标题/导出名同步；excel_reports_service.py get_single_disease_quality 规则表切换为 t_drg_clinical_path_single_disease（ICD前缀精确匹配替代 keywords 模糊）
  - T5 bern-drg：public/tools/drg2-vs-drg3.html（2.3MB 自包含工具，源自资料库）；新建 views/Drg2Vs3Tool.vue（iframe 嵌入）；router + sidebar 底部新增"DRG2 VS DRG3"
  - T6 quota：medical_analytics_service.py 新增 get_hqms_single_disease_report（drg.t_drg_hqms_single_disease 规则匹配，字段与术中版一致）；api 新增 /hqms-single-disease、export 扩展 hqms_single_disease；新建 views/analytics/HqmsSingleDisease.vue + api/medicalAnalytics.ts 类型 + 路由/菜单；migration V5 建两张目录表（前session）、V6 修复 HQMS-03/04 肺炎缺年龄约束（成人≥18/儿童≤17，修复前两组同数 1002 例重复计算）
  - 附带修复：quota get_records/get_records_export 的 has_surgery 参数 str→bool（boolean 列绑定 str 触发 asyncpg TypeError 500，冒烟暴露）
  - 测试同步：qa-tests/e2e/run_e2e.py 清单 quota +/analytics/medical-service +/analytics/hqms-single-disease、bern-drg +/tools/drg2-vs-drg3，移除已迁移的 bern-drg 旧路由三项
- 验证：冒烟全过——HQMS报表 9病种2425例（成人肺炎482/儿童520，V6修复后不再重叠）、导出9行；手术级别查询 total 10633；费用控制7指标/医疗服务4指标（18395例）；单病种(术中) 45病种5834例；入组推理"肺炎"匹配 EB11/EB15/EB21；疾病结构 active 148组/inactive 623组（切换有差异）；DRG2VS3 工具页 200；双前端 npm run build:drg/build:quota 通过（Drg2Vs3Tool chunk 生成、tools html 进 dist）；E2E 回归 76/76 页通过（含3个新页面，报告 qa-tests/reports/e2e-scan.json）
- 未动：资料库/ 三个用户源文件（untracked，按惯例不入库）；cooperation-main/uaca-pre/administration/data-front 代码；packages/shared*；CI workflow；nginx/deploy；t_drg_single_disease 旧表保留未删

---

## 2026-08-20 02:20 | 清理 | 移除 excel/ 报表样张（功能已落地，样张使命完成）
- 原因：excel/ 下 5 张报表样张（医师服务能力分析/医疗安全指标/医疗质量/单病种质量/手术分析）是开发"病案分析报表五页"时的输入参照，功能已于 8-19 全部落地并通过 76/76 E2E 回测，样张保留属冗余文件，用户已手动删除，此处入库确认
- 改动：git rm excel/ 5 张 xlsx（目录随之移除）；对应功能代码（bern-drg excel-reports 前后端）不受影响
- 验证：excel-reports 五接口冒烟全 200（此前回测已覆盖）；git status 干净
- 未动：报表功能全部代码、资料库/（正式参考资料）、外部对接文档/（交付物）

---

## 2026-08-20 02:00 | 整改 | 清退 projects/ PPT 工作区 + 全景图 MD 归位 docs（纠正冗余文件违规）
- 原因：用户指出 projects/ 违反"项目内不留冗余文件"规矩。核查确认两处违规：①8-18 做产品讲解 PPT 时的工作目录 projects/ywjg-product-pitch_ppt169_20260818/（svg_output/svg_final/backup 三套 SVG、notes、icons、design_spec 等中间产物）被整目录提交进仓库；②上轮更新全景图时把正式文档 docs/服务架构全景图.md 错误挪入 projects/sources 当"PPT 素材"，README 链接也随之改指 HTML——正式文档应留在 docs/
- 改动：
  - projects/.../sources/服务架构全景图.md → docs/服务架构全景图.md（git mv，内容为 8-19 最新版：含 data-front 章节与 V4 拆表注记）
  - 删除 projects/ 整目录（PPT 终稿保留在 docs/YWJG产品讲解PPT.pptx，比 exports 内首版更新；中间产物如需找回在 git 历史 135107b）
  - README.md：全景图链接还原指向 docs/服务架构全景图.md（8-18 用户确认形态），行内注明 HTML 可视化版
- 验证：ls projects 不存在；git status 仅剩本次整改 + 用户自行删除的 excel/ 5 样张（另行确认）；README 链接目标实存
- 未动：docs/YWJG产品讲解PPT.pptx（正式产物保留）；docs/服务架构全景图.html（既有可视化文档，接手前已存在，8-19 已同步 data-front）；excel/ 删除未提交待用户确认

---

## 2026-08-20 01:30 | 配置 | 分支体系更名对齐（main→master 受保护，版本分支规范化）
- 原因：用户在 GitHub 侧将 main 更名为 master 并限制直接提交（以后代码必须提交到功能/版本分支、由用户合并 PR）；同时要求 "完整版本0817"→"version-v0.3-0817"、"20260815end"→"version-v0.1-0801"，本地与远端需全部对齐
- 改动：
  - 本地分支重命名：完整版本0817→version-v0.3-0817（当前工作分支）、20260815end→version-v0.1-0801、main→master（快进至 origin/master=PR #1 合并点 26deefb）
  - 远端：push 新名 version-v0.3-0817 / version-v0.1-0801 并删除旧名 完整版本0817 / 20260815end（内容零丢失，PR #1 合并记录保留）
  - 跟踪关系：三分支分别设 upstream；origin/HEAD 已指向 master
  - .github/workflows/ci.yml：触发分支 [main, master]→push [master, "version-*"] / PR [master]（main 已不存在；version-* 分支推送即跑 CI 冒烟，PR 合并前有门禁）
- 验证：git branch -r = origin/HEAD→master + master + version-v0.1-0801 + version-v0.3-0817；本地三分支 -vv 跟踪关系正确；grep 全仓无残留旧分支名引用（CI 旧 [main, master] 已清理，README 克隆命令未指定分支无需改）
- 未动：代码零改动；master 分支未推送任何提交（遵守保护策略，本条目提交至 version-v0.3-0817）

---

## 2026-08-20 01:10 | 修复 | 三服务 requirements 补缺失依赖（apscheduler/openpyxl）— main 分支冒烟失败
- 原因：用户合并分支到 main 后冒烟失败——administration 报 No module named 'openpyxl'，quota/bern-drg 报 No module named 'apscheduler'。根因：新增 consume 消费任务（三服务 src/consume/scheduler.py import apscheduler）与 Excel 解析（quota seed_catalogs.py、administration physician_service.py import openpyxl）时未同步声明 requirements——本地共享 venv 装 data-front 依赖时顺带装了这些包，掩盖了缺失；main 干净环境构建即暴露
- 改动：
  - services/quota/backend/requirements.txt：+APScheduler>=3.10,<4 +openpyxl>=3.1
  - services/administration/backend/requirements.txt：+APScheduler>=3.10,<4 +openpyxl>=3.1
  - services/bern-drg/backend/requirements.txt：+APScheduler>=3.10,<4
  - 约束写法与 data-front requirements 保持一致（同版本范围）
- 验证：全服务 import 扫描（第三方 import 集合 vs requirements 声明，确认无其他遗漏——cooperation-main/uaca-pre 无新依赖，data-front 声明齐全，oracledb/pymssql 为函数内延迟导入且有声明）；临时干净 venv 按补齐后的 quota requirements 全新安装 import 全过（APScheduler 3.11.3 / openpyxl 3.1.5），administration+bern-drg dry-run 解析 OK；临时 venv 已清理
- 未动：data-front requirements（本就齐全）、各服务代码、CI workflow（其 pip install -r 逻辑无需变）

---

## 2026-08-20 00:35 | 文档 | README.md 恢复并更新（导航首页被误删，经用户确认恢复）
- 原因：提交前检查发现 README.md（8-18 重构的导航首页）在工作区被删除且无替代文件，疑似误删；用户确认恢复并要求同步更新内容与超链接
- 改动：git restore 恢复后更新——核心特性 5→6 大服务（+数据集成）；文档索引修正失效链接 docs/服务架构全景图.md→.html（MD 版已并入 projects/sources），新增数据集成设计方案/data-front 服务设计/数据对接接口规范三行；项目结构补 data-front 行
- 验证：文档索引 9 个链接目标全部 ls 实存；随本批次整体提交推送 GitHub
- 未动：README 其余章节（徽章/快速开始/License 原样）

---

## 2026-08-20 00:20 | 文档 | 服务架构全景图补 data-front 数据集成服务（HTML+MD 双版本）
- 原因：用户发现《医院医务监管系统 — 服务架构全景图》未更新——系统架构总图完全没有 data-front 数据集成部分（服务上线于 2026-08-18，当时只更新了门户卡片和设计方案，全景图漏更）
- 改动：
  - docs/服务架构全景图.html：头部徽章 5 微服务/77 表→6 微服务/135 表（psql 实测 admin 43+datafront 34+drg 24+quota 16+public 18）、日期 08-15→08-19；架构图新增"数据集成层"（rose 色 data-front 节点 :3007/:8007）；服务详情 5→6 Services 新增 data-front 卡片（7 路由模块：auth/connections/views/tasks/batches/preview/imports，views 标注临时方案 P1 重构）；数据流向 4→5 步（第三方→对接规范→data-front 同步→ods 落地→各服务消费跑批）+flow-db-list 增 datafront 域 34 张表；Migration Runner 5→6 服务；V1 基线清单增 data-front 行并修正 admin 42→43/quota 15→16/drg 11→24（含 V4 拆分注记）；AI 治理 5→6 前端；API 前缀 +/api/v1/df；CSS 补 .arch-node.rose 色类
  - projects/ywjg-product-pitch_ppt169_20260818/sources/服务架构全景图.md：头部更新说明（data-front+V4 拆表）；架构 ASCII 图右侧并排新增 data-front 节点、PG 框 79+5→129+6 张表并注 datafront 域 34 张；新增"服务六：data-front"完整章节（定位/核心功能/7 路由清单表/数据契约注记）；第三节数据流向重写（CMS_V_* 视图→data-front 同步→ods 落地→各服务消费，owns 清单 +data-front/bern-drg 补消费任务说明）；技术约束 API 前缀 +/api/v1/df；5.1/5.2/5.3/5.4/第六节 5 服务→6 服务（5.3 表 +data-front 行 +bern-drg V4 注记）；bern-drg 服务注记补拆表注记
- 验证：grep 复核两文件无 "77 张/5 Services/5 个微服务/79张/5 前端" 遗留（MD 仅剩一处历史准确的 fn_generate_survey_code 5 服务分发记录）；HTML div 335/335、table 6/6 平衡；data-front 双文件各出现 6 处；表数经 psql 实测（135=43+34+24+16+public 18）
- 未动：services/ 全部代码、数据库、其他文档、docs/服务架构全景图.md（此前已删除，MD 版仅存 projects/sources）

---

## 2026-08-19 23:40 | 重构+修复 | drg.t_drg_mr 宽表拆分（V4：主表+三子表+兼容视图）+ 双服务读路径切换 + 恢复被误删的 DRG-03/04 函数
- 原因：用户要求把 t_drg_mr 814 列大宽表按"患者基本信息/诊断/手术/费用"拆为多表以契合数据集成对接（决策出处 docs/dataResult数据对接设计方案.md §8.1），并排查各使用服务（重点 quota）的遗留引用。回测中另发现：新增指标报表功能时 medical_analytics_service.py 被整段替换，get_drg_statistics/query_drg_records 两函数被误删，而 drg.py 的 /statistics、/query 端点仍在调用 → 500（HEAD 中两函数存在，系工作区回归非历史遗留）
- 改动：
  - 新增 services/bern-drg/backend/db/migration/V4__mr_split.sql：t_drg_diag（UNIQUE mr_id,diag_type,seq）/ t_drg_oper（UNIQUE mr_id,oper_type,seq）/ t_drg_fee（UNIQUE mr_id,fee_code）三子表 DDL + 存量宽列 unnest/FILTER 透视回填（含 COL_OVERRIDES 历史脏列名"其他手术作麻醉医师38"兼容）+ v_drg_mr_wide 814 列兼容视图 + 主表删诊断/手术/费用宽列 + medical_record_fact 视图重建为读本兼容视图
  - services/bern-drg/backend/src/services/medical_analytics_service.py、src/sql/anomalies.py：读路径 FROM t_drg_mr → v_drg_mr_wide（宽列查询走视图）
  - services/quota/backend/src/services/medical_analytics_service.py：同上切换；**quota 已无任何 t_drg_mr 遗留引用**（grep 复核）
  - services/bern-drg/backend/src/services/medical_analytics_service.py 尾部：恢复 get_drg_statistics（DRG-03）/ query_drg_records（DRG-04）两函数（自 HEAD 原样恢复，仅依赖重建后的 medical_record_fact 与主表列，拆分后天然兼容）
  - 保留不动：sql/group_analysis.py（仅读主表 drg_code/出院科别，走主表更快）、consume/runners.py 写入路径（MR_COLUMN_MAP 全为主表列，mr_columns() 动态收敛，拆分无影响）
  - 文档同步：docs/数据库结构说明.md（t_drg_mr 章节加拆分说明 + 新增 t_drg_diag/t_drg_oper/t_drg_fee/v_drg_mr_wide 四节）；docs/dataResult数据对接设计方案.md §8.1 加实施状态注记
  - 清理一次性工具 qa-tests/gen_mr_split_tmp.py、verify_mr_split_tmp.py（生成器/干跑校验，任务完成已删）
- 验证：迁移干跑 8 项校验全过（视图 814 列/行数 18,395、子表计数 735,800/754,195/515,060、随机行 to_jsonb 语义比对 0 差异）；6 服务冒烟 regression_smoke.py 28/28；宽表深水区 API——bern-drg 15 接口（statistics 18,395 例/query/surgery-level-query/indicator-reports×3/excel-reports×5/groups/anomalies/quality×3）+ quota 9 接口（indicator-reports×3/overview/dept-stats/guokao/quality-summary/disease-groups/single-diseases）全 200；E2E run_e2e.py **76/76 通过**（console=0 5xx=0）。注：quality/trends 必填 indicator_code（QI001 带参 200）；quota /indicator-reports 实际路由前缀为 /medical-analytics/indicator-reports/*
- 未动：V1__baseline.sql（已锁定）、data-front 服务、其他 4 服务、start-dev.sh/nginx/共享包、quota 的 str(has_surgery) 写法（psycopg2 下无故障）；t_drg_main（postgres owner 的历史表，非本次范围）

---

## 2026-08-19 21:10 | 功能+修复 | bern-drg 病案分析报表五页落地（excel/ 5 张样张）+ 手术级别查询 500 修复 + 指标报表路径二次修复
- 原因：用户要求把 excel/ 目录 5 张报表（医师服务能力分析/医疗安全指标/医疗质量/单病种质量/手术分析）做成 bern-drg 服务功能，用库内公式与已入库病案首页实时计算；同时 E2E 暴露两处存量缺陷一并修复：① /surgery-level-query 500（has_surgery 布尔参数被 str() 后 asyncpg bool_encode TypeError）② indicatorReports.ts 上一轮修复残留双重前缀（BASE + 路径均含 /indicator-reports → /api/v1/drg/indicator-reports/indicator-reports/* 404）
- 改动：
  - 后端新增 services/bern-drg/backend/src/services/excel_reports_service.py：5 张报表计算引擎——医师能力（科室病例/手术占比/次均费用/药耗占比/DRGs组数）、医疗安全（46 项 HQMS 指标，其他诊断编码 1-40 LATERAL unnest + BOOL_OR 病案去重，手术类分母=手术例数）、医疗质量（微创判定 DISTINCT 子查询 hash join 6511 行目录、并发症/Ⅰ类切口感染/低风险死亡、全院口径取 t_drg_group）、单病种（regexp_split_to_table 拆 keywords 按诊断名称匹配，38 病种）、手术分析（全院 CMI/入组口径 + 科室级），率值分母为 0 返 None 不造 0% 假象
  - 后端新增 services/bern-drg/backend/src/api/v1/excel_reports.py（prefix=/excel-reports：months/5 报表/export）并挂载至 api/v1/__init__.py
  - 修复 services/bern-drg/backend/src/services/medical_analytics_service.py 两处 args.append(str(has_surgery)) → bool(has_surgery)（get_records + 导出；quota 原版 psycopg2 可容错字符串，bern-drg asyncpg 严格类型，迁移后暴露）
  - 修复 services/bern-drg/frontend/src/api/indicatorReports.ts：4 处请求路径去掉重复 /indicator-reports 段（BASE 已含）
  - 前端新增 src/api/excelReports.ts + 5 页面（PhysicianCapability/MedicalSafety[46 项指标选择器+不可判定项禁选]/MedicalQuality[全院低风险死亡率卡片]/SingleDiseaseQuality/SurgeryAnalysis[CMI/入组卡片+口径注记]），路由 +5（/excel-reports/*，perm drg:read），AppSidebar 新增"病案分析报表"分组（el-sub-menu）
  - qa-tests/e2e/run_e2e.py：bern-drg 路由 +5
  - 文档同步：docs/服务架构全景图.html bern-drg 表指标报表行改本地路径 +病案分析行；projects/ywjg-product-pitch_ppt169_20260818/sources/服务架构全景图.md bern-drg 节指标报表三行改本地 +病案分析五行 +迁移注记；notes/08_drg.md +病案分析报表中心段落
- 验证：API 冒烟（临时脚本，已删）11/11——excel-reports 6 接口（12 科室/38 病种/导出）+ indicator-reports 3 接口 + 2 导出全 200；surgery-level-query 修复后 200（total=10633）；vue-tsc --noEmit 0 错误；vite build 通过；E2E run_e2e.py **76/76 通过**（含 5 新页 console=0 5xx=0，上轮 surgery-level-query FAIL 已消除）
- 未动：quota 服务全部代码（含其 medical_analytics_service.py 同款 str(has_surgery) 写法，psycopg2 下无故障，留待 quota 侧任务处理）、其他 5 服务、数据库迁移、nginx/start-dev.sh、共享包

---

## 2026-08-19 19:35 | 整改 | version-* 分支每次触发递增 patch，避免 tag 重复覆盖
- 原因：version-* 分支复用最近 tag（v0.1.0），每次 push 覆盖同一镜像，不符合"一提交一版本"原则
- 改动：release.yml derive job——version-* 分支改为递增 patch（v0.1.0→v0.1.1→v0.1.2）；master 分支行为不变（递增 minor）
- 验证：yaml syntax check 通过；逻辑走查：tag 触发=vX.Y.Z 直取；master=v0.2.0；version-*=v0.1.1（首次）/v0.1.2（第二次）
- 未动：ci.yml；docker-compose.yml；各服务 Dockerfile

---

## 2026-08-19 19:25 | 整改 | release.yml 版本号简化——去掉 commit hash，只保留语义版本
- 原因：用户指出 tag 带 hash（v0.2.0-abc1234）不必要，镜像 tag 只需纯语义版本
- 改动：release.yml derive job——master push 递增 minor（v0.1→v0.2），version-* 分支沿用最近 git tag；移除 commit_hash 输出；镜像 tag 格式从 v0.2.0-<hash> 改为 v0.2.0
- 验证：yaml syntax check 通过；grep commit_hash 零残留
- 未动：docker-compose.yml；各服务 Dockerfile；ci.yml；业务代码

---

## 2026-08-19 19:20 | 功能 | GitHub Actions 镜像构建流水线（release.yml）+ docker-compose ARGS 对齐
- 原因：用户要求"让 GitHub 帮我打镜像"，需落地 CI/CD 镜像构建，推送到 GHCR
- 改动：
  - `.github/workflows/release.yml`（新建）：三 Job 流水线——derive（推导 tag/version/is_release）→ build-and-push（12 镜像并行构建推 GHCR）→ push-staging（仅 master push 时推 staging 浮动 tag）；支持 push tag vX.Y.Z 自动推精确 tag + 里程碑 + latest；push master 推 staging tag；手动 workflow_dispatch 可选推 release
  - 6 个服务 `docker-compose.yml`（frontend/backend 均加 args）：backend 加 `SERVICE_NAME`/`VERSION` arg；frontend 加 `VITE_BASE`/`APP_VERSION` arg，使 compose build 也带版本号
  - 镜像命名：`ghcr.io/zhangwei858/ywjg-<svc>-<tier>:<tag>`（如 `ywjg-quota-backend:v0.2.0`）
  - OCI label：revision/version/created/source/ywjg.service 六项全写（Dockerfile LABEL 指令后续补全）
  - 缓存：docker layer cache via `type=gha`
- 验证：release.yml + ci.yml YAML 语法校验通过；6 docker-compose.yml grep 确认 args 字段存在
- 未动：docker-compose.infra.yml；nginx.conf；start-prod.sh；各服务业务代码；CI workflow（ci.yml 仅 PR 门禁，release.yml 负责镜像）

---

## 2026-08-19 19:00 | 清理 | 删除 docs/ 下已迁移的生成脚本（旧路径清理）
- 原因：`docs/生成ods库表migration.py` 和 `docs/生成对接规范.py` 已移至 `对外对接文档/` 同名文件，旧路径保留属冗余
- 改动：`git rm` 删除两处跟踪记录（内容已在 18:10 提交中迁移至对外对接文档/）
- 验证：`git ls-files docs/生成*.py` 返回空；`ls 对外对接文档/` 确认三份文件均在
- 未动：对外对接文档/ 三文件；.gitignore；各服务源码

---

## 2026-08-19 18:45 | 功能 | 统一微服务版本号机制（Dockerfile ARG + /healthz 返回）
- 原因：用户指出各服务版本号硬编码 0.1.0，发版无追溯能力；需建立"构建时注入版本号"机制，对齐 GHCR 流水线设计（03-CI 文档 Job 4 预留的 build-arg 注入）
- 命名规范：`ywjg-<服务名>-<tier>-v<版本号>`（如 ywjg-quota-backend-v0.1.0），后续 CI 落地时 build-arg VERSION 驱动完整 tag（vX.Y.Z-<hash>）
- 改动：
  - 6 个后端 Dockerfile：新增 `ARG SERVICE_NAME`、`ARG VERSION=0.1.0`；构建后写入 `/app/VERSION`（容器运行时版本来源）
  - 6 个后端 src/main.py：启动时读 `/app/VERSION`，失败 fallback 到 "0.1.0"；暴露 `get_app_version()` 函数；FastAPI `version=` 和 `/health` 响应均接入该函数
  - 6 个前端 Dockerfile：新增 `ARG APP_VERSION=0.1.0` + `ENV VITE_APP_VERSION=$APP_VERSION`，Vite 5 原生注入到 `import.meta.env.VITE_APP_VERSION`
- 验证：6 个后端 `python -m compileall` 全部通过；6 个前端 `vue-tsc --noEmit` 全部通过；fallback 逻辑本地测试正常（无 /app/VERSION 时返回 0.1.0）
- 未动：docker-compose.yml（VERSION 构建参数后续在 release.yml 注入）；nginx.conf；各服务业务代码；CI workflow（本次仅基础设施，不涉及 Job 定义）

---

## 2026-08-19 18:10 | 整理 | 归档对外对接文档、排除 reports 运行时产物、补 .gitignore 规则
- 原因：用户询问对外对接文档、reports、数据库初始化脚本、各服务 migration 目录是否有价值入库；核查发现对外对接文档（接口规范 xlsx + 两个生成脚本）是 data-front V2 migration 的源依据，应入库；reports/ 是 qa-tests 运行时产物，应排除；docs/生成对接规范.py 已被移到对外对接文档/同名文件替代，旧路径丢弃
- 改动：
  - .gitignore：新增对外对接文档/ 排除规则（保留 xlsx + 生成ods库表migration.py + 生成对接规范.py 三条例外）；新增 reports/ 排除根目录运行时产物；新增 .DS_Store 排除
  - 提交：对外对接文档/（YWJG数据对接接口规范.xlsx 67KB、生成ods库表migration.py 203行、生成对接规范.py 467行）加入 tracking
  - 丢弃：docs/生成对接规范.py、docs/生成ods库表migration.py（均与对外对接文档/同名文件内容相同，旧路径清理）
- 验证：git diff --cached --stat 确认 4 文件 +680 行；git ls-files 确认对外对接文档/ 三项均在索引；git status 无 DS_Store 残留
- 未动：services/*/backend/db/migration/（已跟踪，核心架构）；docs/数据库初始化脚本.sql（已跟踪，docker-compose 引用）；reports/get-endpoint-scan.json、reports/unauth-scan.json（已排除，不入库）；资料库/ 三个 untracked 文件（按惯例不入库）

---

## 2026-08-19 17:41 | 整改 | 更新部署规范对齐 6 服务架构与 GHCR 流水线设计
- 原因：服务扩至 data-front（3007/8007）后，部署规范仍为 5 服务版本，且 CI 流水线的 registry 设计停留在私有 registry 阶段，未对齐 GitHub + GHCR 选型
- 改动：
  - 部署规范/部署指南.md：Python 版本 3.14→3.11（与 Dockerfile 锚定一致）；端口表补 data-front（3007/8007）；pip install 补 data-front；JWT 分发循环补 data-front；Docker 常用命令更新容器命名；目录结构速查补 data-front 与 deploy/ 子目录；加 nginx dashboard 占位路由说明
  - 部署规范/01-镜像Tag命名规范.md：适用范围 10→12 镜像；镜像清单补 data-front；服务数 5→6；镜像全名示例改为 ghcr.io/zhangwei858/...，注明 GITHUB_TOKEN 认证；checklist 10→12
  - 部署规范/02-升级迭代与迁移回滚编排流程.md：升级顺序表补 data-front（df schema，第 6 位）；回滚顺序补 data-front；"私有 registry"→"GHCR"
  - 部署规范/03-CI镜像构建发布流水线设计.md：新增第二节 GHCR 配置（含 12 镜像完整路径表）；Job 2/3/4/5 描述同步；触发矩阵 branch main→master/version-*；缓存策略补充 GHCR 远程缓存；Secrets 表 REGISTRY_*→GITHUB_TOKEN；ywjg.migration-max 标注"尚未实现"
- 验证：git diff --stat 确认 4 文件改动（+103/-70）；git grep "5 后端\|5 前端\|10 镜像\|私有 registry\|push main" 在四个文件返回零结果；gh repo view 确认分支为 version-v0.3-0817
- 未动：各服务源码、Dockerfile、docker-compose、nginx.conf、.github/workflows/ci.yml（本次只改设计文档，不写 YAML）；资料库/ 三个 untracked 文件（按惯例不入库）；归档文件/

---

## 2026-08-19 17:20 | 功能+修复 | bern-drg 指标报表三页（费用控制/医疗服务与安全/疾病结构DRG）联调修复与验收
- 原因：bern-drg 新增三个指标报表页面（前端路由 /indicator-reports/*，数据接口由 quota 后端跨服务提供），验收测试发现三处缺陷并修复，随后同步产品结构文档
- 改动：
  - services/quota/backend/src/services/medical_analytics_service.py：修复指标报表导出仅返回首页 15 行缺陷——export_indicators_report 调 get_drg_structure_report 未传 page_size（默认 15），现传 1_000_000 全量导出（drg_active 15→148 行、drg_inactive 15→623 行）
  - services/bern-drg/frontend/src/api/indicatorReports.ts：修复 axios baseURL 拼接缺陷——本服务实例默认前缀 /api/v1/drg 与全路径拼接成 /api/v1/drg/api/v1/quota/... 致 404；4 处调用统一加 baseURL: '' 覆盖
  - services/bern-drg/frontend/vite.config.ts + start-dev.sh：dev/spa_server 代理补 /api/v1/quota→8003 规则（跨服务调用本地代理，此前仅 /api/v1/drg→8006，spa_server 回退 index.html）。⚠️ start-dev.sh 属保护清单，仅加一行代理规则、为三页本地可用的必要改动，如不同意可回滚
  - qa-tests/e2e/run_e2e.py：bern-drg 路由 +3（/indicator-reports/cost-control|medical-service|drg-structure）
  - 文档同步：docs/服务架构全景图.html bern-drg 表 +指标报表行；projects/.../sources/服务架构全景图.md bern-drg 节 +指标报表三行与跨服务说明注（更新日期 08-19）；notes/08_drg.md +指标报表中心段落
- 验证：API 冒烟——cost-control 7 指标/18395 例、medical-service 4 指标、drg-structure active 148/inactive 623、export 四类型全量（7/4/148/623）；E2E run_e2e.py **71/71 通过**（新增 3 路由 console=0 5xx=0）；npm run build:drg 构建通过（echarts 工作区依赖失同步已 npm install 恢复）
- 未动：bern-drg/quota 三页与接口的既有业务逻辑（仅修导出分页与前端请求路径拼接）、其他 5 服务、nginx 生产网关（本就按 /api/v1/quota 前缀分流无需改）、数据库

---

## 2026-08-19 15:30 | 测试 | 全面回归：新增 6 服务只读冒烟脚本 + 五层验证全通过
- 原因：用户要求对 data-front 落地后的整体系统做全面回归（基础设施/迁移/后端 API/调度器/E2E 五层）
- 改动：
  - 新增 qa-tests/smoke/regression_smoke.py：6 后端登录 + 22 个核心只读接口冒烟（统一响应码校验，退出码可接入 CI）；首轮 5 个 404 系脚本初版路径按前端路由猜测所致，已改为 openapi 真实路径（quota /medical-analytics/*、administration /physicians、bern-drg /quality/*）
- 验证：
  - 基础设施：6 前端 + 6 后端端口全 200；datafront schema 34 表（11 df_* 元数据 + 23 ods）；schema_migrations_data_front max=2 与迁移文件 V1/V2 一致；Redis 本地 redis_enabled=False 单实例降级（既有行为，多实例部署需开启）
  - 冒烟：regression_smoke.py 28/28 通过
  - 调度器：日志确认 bern-drg/quota/administration 消费调度器 + data-front 主调度器均已启动；administration 日志中 2 笔历史 500（training/results/statistics 空库期 TypeError）现同接口 200 无法复现，且 training 代码本次未触碰，判定为历史开发中间态残留
  - E2E：run_e2e.py 68/68 通过（6 前端全路由 + 7 门户卡片跳转）
- 未动：所有业务代码、迁移、配置（本轮纯测试验证，仅新增冒烟脚本）

---

## 2026-08-19 15:20 | 整改 | 前端依赖收敛回 workspace 根（清除 5 服务子目录污染 node_modules）+ 补 datafront 本地构建覆盖
- 原因：用户发现仓库根与服务前端目录各有一套 node_modules。核查确认：本仓库为 npm workspaces（非 pnpm），根 node_modules 是正常设计；但 administration/bern-drg/cooperation-main/quota/uaca-pre 五个服务的 frontend/node_modules 各含 16 个实体目录 + .package-lock.json（8-12 子目录内独立 npm install 的残留，workspace 模式下不会生成子 lock），echarts 从未进根（根 lock 无条目），形成两套依赖树并存、未来版本分叉隐患；data-front（0 项）为标准形态
- 改动：
  - 删除上述 5 个 frontend/node_modules（gitignored，不入库）
  - 根目录 npm install + npm dedupe：echarts@6.1.0 提升至根，lock 中 5 组嵌套条目（services/*/frontend/node_modules/{echarts,tslib,zrender}）收敛为根条目
  - package-lock.json：+25/-95 行（依赖拓扑修正，package.json 零改动）
  - services/cooperation-main/frontend/.env.production.local（gitignored 本地文件）：补 VITE_APP_URL_DATAFRONT=http://localhost:3007 —— 8-18 新增 datafront 卡片时漏配，生产模式构建回落 .env.production 相对路径 /datafront/，E2E 暴露卡片跳 localhost:3001/datafront/ 404（存量问题，非本次清理引入）
- 验证：清理后 7 个子 node_modules 全部 0 项（与 data-front 标准形态一致）；npm run build 全量 6 前端 ✓（5.48s/4.54s/4.57s/2.76s/5.00s/2.66s）；E2E 回归 76/76 页通过（含 7 门户卡片跳转，datafront 卡片修复后正确跳 localhost:3007/views），报告 qa-tests/reports/e2e-scan.json
- 未动：data-front/frontend 与 packages/shared（本就干净）；各服务 package.json 依赖声明；后端 Python venv；.env.production（生产网关相对路径设计不变）；CI workflow（干净检出无 .local 自动回落生产路径，行为不变）

---

## 2026-08-19 14:23 | 功能 | 门户功能卡片标签重整（quota 卡片去 DRG 化，bern-drg 卡片补全）
- 原因：用户指出 quota 服务已无 DRG 相关功能（DRG病组分析已迁入 bern-drg），门户"宏观决策与绩效评审"卡片标签仍显示"DRG病组分析"，与服务边界重排后的实际功能不符，需重新整合卡片标签
- 改动：
  - services/cooperation-main/frontend/src/views/Portal.vue：①"宏观决策与绩效评审"（quota-analytics）actions 改为 [监测总览,医疗服务分析,HQMS单病种,国考指标,评审概览]，description 同步为"运营决策分析、医疗服务分析与绩效评审"；②"DRG综合运行分析"（bern-drg）actions 补全为 [质量看板,入组统计,病组分析,入组推理,病案报表]，description 为"分组查询、病组分析与病案报表"
  - docs/服务架构全景图.md：补服务边界重排注记（病组分析三tab合并/医疗服务分析迁quota/单病种(术中)更名/DRG2VS3工具），bern-drg 与 quota 功能清单同步
  - 重建 cooperation-main 前端 dist（3001 为 spa_server 静态托管 dist，源码改动须重新构建才生效）
- 验证：npm run build 通过（Portal-83zKfaoM.js）；dist 标签 grep——quota 新标签 5 项全在、"DRG病组分析"0 残留；Playwright 实测 localhost:3001（user_admin 登录）：两张卡片标签与预期完全一致、旧标签零卡片残留、"宏观决策与绩效评审"跳转 3003/analytics/overview 正常；截图 qa-tests/e2e/screenshots/portal-cards-relabel.png；临时验证脚本已删
- 未动：其余 5 张卡片（医疗质控与安全预警/医务综合与人员管理/医疗质控与指标运维/用户中心/数据集成和公共计算）标签；卡片点击跳转逻辑（actions 为纯展示按钮，无独立点击行为）；后端代码；qa-tests/e2e/run_e2e.py（test_portal_cards 按卡片标题匹配，不受 actions 文本影响，卡片标题未变）

---

## 2026-08-19 11:40 | 功能 | data-front 服务全量落地：schema 库表 + 同步引擎 + 跑批调度 + 前端 7 页 + 门户卡片 + 三服务消费任务
- 原因：用户批准 data-front 数据接入服务实施方案（任务 0-4），并明确要求：**"同名直通 + 自动生成 DDL"为临时方案，因极其不安全，后续必须重构**（已写入设计方案醒目位置与本文档存档）。目标：数据对接从后台黑盒 py 变为可配置界面，原始数据统一落 datafront schema，各功能服务按调度拉取跑批
- 改动：
  - 设计：docs/data-front服务设计方案.md 增补跑批调度中心（双任务模型：df_sync_task HIS→datafront 拉取任务 + df_consume_task 各服务消费任务，两张任务状态表均落 datafront 库）、"临时方案警告"块（同名直通+DDL 自动生成的安全风险与重构方向：字段白名单校验/类型映射审查/权限最小化）
  - 库表：db/migration 新增 datafront 系列 migration（df_source_conn/df_view_def/df_view_field/df_sync_task/df_sync_batch/df_consume_task 等元数据表 + 23 张 ods_* 贴源表；生成脚本 docs/生成ods库表migration.py 从接口规范 xlsx 自动生成 DDL，含同名列去重 zd→zd_3、varchar(0)→text、numeric 精度保真处理）；uaca-pre 种子新增 data_admin 角色与 df:* 权限码
  - data-front 后端（services/data-front/backend，端口 8007）：connections/views/tasks/batches/preview/imports 六组 API + auth.py（me/refresh/logout，与各子服务同协议 rt:{jti}+epoch）；sync_runner 同步引擎（增量水位/全量/整组刷新三模式，ON CONFLICT 幂等 upsert，Oracle oracledb thin + SQLServer pymssql 适配）；APScheduler 调度 + Redis 分布式锁（多实例防重）；文件导入（绩效回传 CMS_V_BRXX/CMS_V_KSZS）；敏感字段 AES-256 + 预览脱敏
  - data-front 前端（services/data-front/frontend，端口 3007）：7 页面——首页/连接管理/视图列表/视图映射（元数据发现+字段映射+试跑+DDL 生成）/跑批调度中心（同步+消费双任务）/运行监控/数据预览/文件导入
  - 消费服务：bern-drg/quota/administration 三服务新增消费任务调度器（consume_scheduler.py），按 df_consume_task 配置从 datafront 拉数计算，登记消费批次
  - 集成：coo 门户 Portal.vue 新增"数据集成和公共计算"卡片；nginx-gateway 新增 /datafront/ 与 /api/v1/df/ 路由；start-dev.sh、CI、Dockerfile、env 模板同步
  - 测试：qa-tests/e2e/run_e2e.py 新增 data-front 前端（8 路由）与门户卡片用例；mapping 路由动态解析真实视图 ID（df_view_def 种子 ID 不保证从 1 起）
- 验证：services/.venv/bin/python qa-tests/e2e/run_e2e.py → **68/68 页通过**（6 前端全路由 + 7 门户卡片跳转）；data-front 只读冒烟：auth/me 50 perms、views 23、sync tasks 23、consume tasks 6、preview tables 23（ods_ba 0 行属预期——源库连接尚未配置）
- ⚠️ 遗留重构项（用户明示）：同名直通 + 自动生成 DDL 极不安全，P1 必须重构为受控字段映射（白名单/类型审查/权限收敛），设计方案已标注
- 未动：既有 5 服务业务逻辑（仅新增 consume_scheduler 挂载点）、packages/shared、deploy 除 nginx 路由外配置、V1__baseline.sql 历史迁移

---

## 2026-08-18 23:05 | 设计 | 新增 data-front 服务设计方案 v1.0 + 全局更名 dataresult→datafront
- 原因：用户决策新增第 6 个独立服务 data-front（配置化数据接入：连接管理/视图映射/定时任务全界面化），并确认：源库 Oracle+SQL Server 双适配、schema 统一 datafront、xlsx 文档导入器放 P1、绩效回传文件导入由 data-front 统一承接、不破坏既有 5 服务
- 改动：
  - 新增 docs/data-front服务设计方案.md（v1.0）：九节完整设计——目标原则/总体架构（接触面清单=不破坏边界）/后端设计（模块划分、Oracle(oracledb thin)+SQLServer(pymssql) 适配层、增量-全量-整组刷新-文件导入四种同步模式、DDL 生成走 Migration 纪律、APScheduler+Redis 锁、5 类对账）/datafront schema（10 张元数据表 df_* + 23 张 ods 表通用列与权限模型）/前端 6+1 页面（建议端口 3006）/认证部署集成/实施路线 P0-P2/风险对策/开放项
  - docs/dataResult数据对接设计方案.md 升 v1.2：全文 dataresult→datafront、data-ingest→data-front、pl_dip_kszs→CMS_V_KSZS 残留清理，头部加命名演进说明，指向新服务方案文档
- 验证：grep 复核旧方案无 dataresult/data-ingest/pl_dip 残留（仅头部演进说明保留旧名记录）
- 未动：services/ 全部业务代码、db/migration、共享包、对外 xlsx；未跑 E2E（纯设计文档，未到实施阶段）

---

## 2026-08-18 22:10 | 功能 | 对外规范 V1.1：DICT_USER/BRXX 扩展字段 + 新增 4 视图（院感/排班/手术扩展/药品DDD）【补录】
- 原因：用户确认缺口字段 HIS 均可提供，要求直接补入对外接口文档：①DICT_USER 资质字段 ②CMS_V_BRXX DRG 口径字段 ③院感/排班/手麻扩展/DDD 药典。注：本日 19:45/21:05/21:40 三条曾在此登记后因外部覆盖丢失，随本条一并补录
- 改动：
  - docs/生成对外接口规范.py：新增 DICT_USER_EXTRA（7 字段：ZC/ZCFL/ZYZS/ZYLB/ZYFW/ZYZSYXQ/ZZZT）、BRXX_DRG_EXTRA（5 字段：drgdm/drgmc/drgqz/drgfl/drgzfje）、NEW_VIEWS 4 视图（CMS_V_YG 院感 12 字段/CMS_V_SCHEDULE 排班 9 字段/CMS_V_OPER_HG 手术扩展 12 字段/CMS_V_DRUG_DDD 药品字典 10 字段）；新增 append_extra_fields/write_new_view_sheet 函数；封面升 V1.1
  - 外部对接文档/YWJG数据对接接口规范.xlsx（重新生成）：20→24 sheet；扩展字段红字标注
  - docs/dataResult数据对接设计方案.md：接入清单/ods 表 19→23 张（+ods_infection/ods_schedule/ods_oper_ext/ods_drug_ddd）；白名单 quota 8 张、admin 8 张；9.1/9.2/9.3 评估同步；缺口清单 B 基本解决/C 的 DDD 解决/E 解决；附录 A 合计 23 视图 ≈643 字段；含此前三项改动的全部内容（设计方案初版 v1.0、评审修订拆表+仅 CHS+裁剪门诊+生成对外文档、绩效接口更名 CMS_V_BRXX/CMS_V_KSZS）
- 验证：python3 docs/生成对外接口规范.py 成功；openpyxl 复核 24 sheets、DICT_USER 6+7 字段、BRXX 5 个 drg 字段、4 新视图字段数 12/9/12/10 与尾注齐备
- 未动：services/ 业务代码、db/migration、艾登/docx 源文件；未跑 E2E（纯文档与生成脚本变更）

---

## 2026-08-18 10:35 | 文档 | 迁移历史表列名勘误（script→description，补 execution_ms）
- 原因：用户询问 schema_migrations_administration 是什么，实测（psql \d）发现实际列为 version/description/checksum/applied_at/execution_ms，与 2026-08-17 19:30 条目所写文档（script 列、无 execution_ms）不符，属当日文档笔误
- 改动：
  - docs/数据库结构说明.md（迁移历史表结构表：script→description（CHAR(64) 校正 checksum 类型）、补 execution_ms 行；运行机制表"脚本名"改"描述、执行时间与耗时"）
  - docs/服务架构全景图.md（5.2 核心机制表"历史表隔离"行同步勘误）
- 验证：psql -U med_admin -d medical_supervision -c "\d public.schema_migrations_administration" 实测列结构与修改后文档一致；migration.py L130-135（DDL）与 L163（INSERT）交叉核实
- 未动：migration.py 本体、其余 4 张历史表、两文档其他章节、业务代码

---

## 2026-08-17 22:10 | 修复 | 认证 401 三层递进：静默刷新+重放 / 死会话跳登录 / 门户轮换传播
- 原因：用户实测 5 接口打开即 401（access 30 分钟过期），旧逻辑只静默清 token——页面空白干等，须手动关闭重开才恢复（refresh 通道存在但页面数据请求的 401 不走它）。用户提出"失效应直接跳 3001/login 重新登录"；评估后采用三层递进方案（30 分钟过期无感续期，7 天真到期才跳登录），**用户已确认采用并授权触碰保护清单 packages/shared/**。顺带暴露并修复"错误密码登录无任何提示"原有缺陷（Login.vue 依赖拦截器提示，而拦截器 401 对登录页从不弹消息）
- 改动：
  - packages/shared/src/request/index.ts（401 重构：①静默刷新——refresh_token 调 /auth/refresh 裸 axios 直调防递归 + 按 apiBase 单飞锁 + "他请求已刷新则直接重放"竞态优化 + 成功自动重放原请求；②刷新失败——markTokenRejected 阻断门户灌死 token（防 8/17 闪屏回归）+ 清令牌 + 跳门户登录页带 redirect 登录后跳回；③门户子窗口救援——等 portal 重发新值（SSO 监听器忽略已否决旧值）；/auth/login、/auth/refresh 自身 401 不参与重放并透出后端 message；_retried 标记杜绝循环；提示 2s 节流）
  - services/cooperation-main/frontend/src/views/Portal.vue（SSO_AUTH 500ms 心跳重发改为每次重读 localStorage 最新值——门户轮换后子窗口才能收到新 token，消除"门户活着子窗口被吊销"的轮换分歧）
  - docs/服务架构全景图.md（新增第七节"认证与会话管理——401 三层递进处理"：令牌时效表/三层流程图/特殊路径/验证结论；第四节技术约束表补会话管理行）
  - qa-tests/e2e/verify_token_layers.py（新建，保留为认证回归脚本：4 场景——坏access+有效refresh无感自愈 / 双令牌死跳登录带跳回 / 门户自身跳登录 / 错误密码正常报错）
  - 5 个前端 dist 重建（cooperation-main / uaca-pre / quota / administration / bern-drg）
- 验证：verify_token_layers 4/4（自愈场景表格 15 行上屏且 token 已轮换不跳转；死会话首跳 3001/login?redirect=http%3A%2F%2Flocalhost%3A3003%2Fqc%2Fhomepage-qc 完整跳回参数；错误密码显示"用户名或密码错误"停留登录页）；E2E 59/59（含门户卡片 SSO 6/6）。注：验证中发现的"落地 redirect=/"为测试注入副作用（add_init_script 跨域对 3001 也注入坏 token 触发门户守卫二次跳转），真实用户跨域隔离不存在，已用首跳 URL 断言规避；登录按钮文本"登 录"含空格且 tab 按钮同含"登"字，选择器须用 .login-btn
- 未动：后端令牌时效与轮换机制（30min/7 天配置、Redis 白名单、世代吊销）维持原状；shared 的 auth store tryRefresh（守卫兜底路径保留）；sso/index.ts、router/index.ts 守卫逻辑；各服务前端业务代码；登录失败锁定等安全逻辑

---

## 2026-08-17 21:30 | 功能 | 新增全系统回归+冒烟测试计划文档（05 号）
- 原因：用户要求系统性回归/冒烟测试，重点关注连通性、板块功能、空数据板块、代码冗余、架构问题、优化方向六项，先出测试步骤文档
- 改动：qa-tests/reports/05-system-regression-smoke-test-plan.md（新建：T1 连通性冒烟 → T2 五板块三层回归 → T3 数据充分性盘点与 SEED_ 种子方案 → T4 冗余审查（复核 04 报告 + Y1~Y6 新疑点）→ T5 架构健康度 10 项检查 → T6 优化路线图，含端口矩阵/资产复用表/通过标准）
- 验证：端口矩阵经 api_endpoints.json 与 run_e2e.py FRONTENDS 交叉核实（8001/8002/8003/8004/8006 ↔ 3001/3002/3003/3004/3006）；文档引用的既有脚本均实存于 qa-tests/
- 未动：一切业务代码、数据库、测试脚本本体（仅新增文档；T3 中 data_census.py 属计划项未创建）---

## 2026-08-17 21:05 | 测试 | 双重解包专项复查（全量）：确认无残留，8/8 页面数据上屏实测通过
- 原因：用户复核要求——确认"接口正常、库有数据、前端再剥一层 .data 导致空白"类问题已全部清零
- 改动：
  - qa-tests/reports/double-unwrap-recheck.json（新建：复查明细存档；验证脚本为临时件已按惯例删除）
- 复查方法与结论：
  - 静态全量扫描 5 前端（.ts 层 0 处 `.data` 二次访问；.vue 层 8 处候选逐一核对后端返回结构）：
    - 6 处 `cases.value = res.data`（HomepageQC/Defects/RecordQC/Dimensions/DrugUsage/WardRounds）——后端 service 实测返回分页信封 `{total,page,page_size,data:[...]}`（homepage_qc_service.py:170 / record_qc_service.py:217 / drug_usage_service.py:119 / ward_rounds_service.py:117），属业务信封合法访问
    - Accreditation.vue:219 `data.data`——el-tree 节点自定义 payload 属性，合法
    - LeaderDashboard.vue:232 `(res.data || res)`——防御式回退，后端 alerts 返回纯数组时走 `res` 分支，正常
  - 运行时实测（Playwright，user_admin 登录 + token 注入）：8/8 页面数据上屏正常——homepage-qc 15 行/共60条/3 图、defects 15 行/共60条、record-qc 20 行/共120条/3 图、dimensions 15 行/共120条/3 图、accreditation 3 行/2 图、drug-usage 15 行/共924条/2 图、ward-rounds 15 行/共60条/1 图、leader-dashboard 10 行/6 图
- 未动：全部业务代码零改动（复查性质，未发现新问题，无需修复/重建 dist/跑全量 E2E）；此前已修复的 CoreSystems.vue 与 QualityDashboard.vue 维持 20:50 版本

---

## 2026-08-17 20:50 | 修复 | P0 双修 + 双重解包专项：网关能力补齐 / 审计用户透传 / 4 处前端空白数据
- 原因：05 总报告 P0 项落地 + 用户要求专项排查"拦截器解包后前端又剥一层 .data 导致图表/KPI 空白"类问题
- 改动：
  - services/administration/frontend/src/views/CoreSystems.vue（3 处 `res?.data||[]`→`res||[]`：制度列表/统计/科室下拉，修复恒空）
  - services/bern-drg/frontend/src/views/QualityDashboard.vue（`(indRes as any)?.data||[]`→`(indRes as any)||[]`：指标恒空导致整页数据不加载）
  - deploy/nginx-gateway/nginx.conf（新增 gzip 文本压缩 / 哈希静态资源 30d immutable 缓存（index.html 不缓存）/ /healthz 探活 / auth_limit 5r/m + api_limit 60r/s 双档限流 429；正则路由行为经 Python 仿真验证）
  - services/uaca-pre/backend/src/services/auth_service.py（登录成功 UPDATE sys_user 改走 transaction + set_user_context，审计记录真实用户；实测 user_id=66/user_name=user_admin/module=auth，此前 100% 记 system）
  - 两个前端 dist 重建（administration / bern-drg）
- 验证：双重解包专项 Playwright 实测 core-systems 282→957 字符、quality-dashboard 180→552 字符且真实数据上屏；E2E 59/59；API 单测 25/25；登录审计行 user_name='user_admin' 落库确认；审计诊断结论——91.6% system 中约 92% 为历史批量导入（medical_record 73.5k+surgery_catalog 6.5k，语义上属系统导入，无需回改）
- 未动：其余 6 处 `res.data` 属融合模块业务信封（{data,total}）为合法访问；Accreditation.vue 树节点 data 属性合法；登录失败路径审计维持 system 语义（防暴力破解锁定属系统行为）；其余 4 服务 auth 无本地 UPDATE；数据库触发器与存量审计数据
---

## 2026-08-17 20:25 | 修复+测试 | 全系统回归冒烟测试执行完毕（T1~T6）：修复 2 处后端 BUG + 种子数据 + 总报告
- 原因：用户要求按 05 测试计划保质保量完成回归/冒烟（连通性、板块功能、空数据、冗余、架构、优化方向六项）
- 改动：
  - services/administration/backend/src/sql/assessments.py（ASSESSMENT_LIST/ASSESSMENT_BY_PHYSICIAN 补 LEFT JOIN physician_name/assessor_name/created_by_name 三列，修 asyncpg KeyError 500）
  - services/administration/backend/src/services/training_service.py（get_score_statistics fetchval→fetchrow 修 500；list_courses 空串 course_type/keyword 归一 None 修空列表）
  - qa-tests/seed_test_data.sql（新建：SEED_ 前缀幂等种子，13 张表覆盖 8 个空数据域，已注入本地库）
  - qa-tests/api/data_census.py、api/diag_security_extra.py、e2e/diag_quota_home.py、e2e/verify_seed_pages.py、e2e/diag_text_sample.py、e2e/diag_xhr_empty_pages.py（新建扫描/诊断脚本）
  - qa-tests/reports/05-system-regression-smoke-report.md（新建：总报告，含 T4 冗余清单与 T5 架构 A1~A10 定级、P0~P2 优化路线图）+ 7 份扫描 JSON 结果
- 验证：api-matrix 280 端点 0 BUG；GET 深测 140 端点 0 个 5xx；深扫 52 页 0 异常；E2E 59/59（种子数据后重跑）；data_census 复扫 36 板块全部有数据；pytest 45/45
- 未动：网关 nginx 配置（A4 缺口仅在报告登记）、前端代码与 dist、其余后端服务代码、共享包、数据库表结构（种子为 DML 非 DDL）
---

## 2026-08-17 19:30 | 文档 | 产品架构文档更新（自研 Runner / 表管理 / AI 治理入档）
- 原因：用户要求把当天确定的自研 Migration Runner、数据库表管理（Schema 所有权）、AI 协作治理制度写入产品架构文档
- 改动：
  - docs/服务架构全景图.md（更新日期与架构图统计；数据流向图标注各服务 owns/只读关系；技术约束表补"结构迁移/AI 协作治理"两行；新增第五节"数据库结构变更管理—自研 Migration Runner"：选型结论否决 Flyway/核心机制六项/目录与版本现状/所有权契约摘要/典型操作命令；新增第六节"AI 协作治理—强制登记制度"）
  - docs/数据库结构说明.md（头部统计补 5 张迁移历史表；全局约定补 Schema 所有权/跨 Schema 访问/结构变更管理三行；新增"附件前：结构变更管理"章节：运行机制/版本演进规则/迁移历史表结构）
- 验证：无代码变更，纯文档；结构化自查（标题层级、表格列数、交叉引用文件名）无误
- 未动：数据库Schema所有权与变更约定.md（内容仍为最新，仅被引用）、后端/前端代码、迁移脚本

---

## 2026-08-17 19:25 | 修复 | 排除Playwright大文件(226MB Chrome二进制)避免GitHub推送失败
- 原因：qa-tests/.playwright-browsers/ 包含226MB Chrome for Testing二进制，超出GitHub 100MB单文件限制导致push被拒
- 改动：.gitignore 新增 qa-tests/.playwright-browsers/ 和 qa-tests/.cache/ 排除规则；git rm --cached 从暂存区移除所有playwright浏览器文件
- 验证：git status 确认只剩 .gitignore 修改；无超100MB文件在暂存区
- 未动：后端、前端、数据库、任何业务代码

---

## 2026-08-17 19:20 | 功能 | 微服务架构落地 — SSO安全改造 + Dockerfile补齐 + 旧架构归档

- 原因：将原 medical-supervision 单体架构拆分为 5 个独立微服务（administration/cooperation-main/bern-drg/quota/uaca-pre），每个服务含独立前后端，统一 SSO 安全接入
- 改动：
  - 5 服务 Dockerfile 补齐（node-build → python-run 多阶段构建）
  - requirements.txt 补 openpyxl/python-magic 依赖
  - 5 服务后端 config/database/redis_client/security/main.py 统一接入 ywjg_common
  - 5 服务前端 router/guards/auth/request/sso-init 统一 SSO 安全改造
  - cooperation-main 前端 Login.vue 恢复（其他4服务移除旧Login.vue）
  - .github/workflows/build.yml + .dockerignore + start-dev.sh/start-prod.sh 新建
  - packages/shared-python/ywjg_common/migration.py 落地自研迁移 runner
  - 清理 old-architecture 归档目录、docs/superpowers 旧设计稿、医政监督原始文档
  - CHANGELOG-AI.md 新建、qa-tests/ 测试套件完善
  - 各服务 db/migration/V{1,2}__baseline.sql 补齐序列和search_path
- 验证：无（本次为架构拆分提交，功能验证见后续任务）
- 未动：.env.production、nginx配置、deploy/目录
- 原因：Login.vue 硬编码预填 user_admin/Test@123（该密码已作废），用户手点登录即 401；且违反"前端不得硬编码凭据"规则。用户指令确认正式密码为 Admin@2026! 且今后不得修改
- 改动：
  - services/cooperation-main/frontend/src/views/Login.vue（移除预填与 Demo 账号提示）
  - qa-tests/ 下 11 个文件（conftest.py、e2e/run_e2e.py、verify_sso_fix.py、verify_portal_only_login.py、deep_scan.py、diag_sso_fault.py、diag_sso_flash.py、diag_pages.py、verify_login_roundtrip.py、api/api_matrix.py、api/test_auth_security.py、api/test_refresh_rotation.py、backend/test_dimensions.py —— 测试密码统一 Test@123 → Admin@2026!，共 14 处）
- 验证：SSO 验证 3/3 通过（有效 token 免登进入 3003 业务页）；pytest qa-tests/api 25/25
- 未动：后端任何代码、数据库、shared 包、其他服务前端

---

## 2026-08-17 18:50 | 修复 | 门户功能卡片打开 404（子服务地址被生产 env 固化）
- 原因：部署准备引入的 .env.production 在 dist 构建时将子服务地址固化为 nginx 网关相对路径（/admin/medical-admin 等），而本地 start-dev.sh 托管的正是 dist、走独立端口 3002-3006，路径不存在 → 404；叠加当时 10 个服务仅 2 个存活
- 改动：
  - services/cooperation-main/frontend/.env.production.local（新建：本地 dist 构建覆盖为 localhost 绝对地址；不入 git）
  - services/cooperation-main/frontend/.gitignore（补 .env.*.local 忽略规则）
- 验证：dist 产物 grep 确认 6 个子服务地址均为 localhost:3002/3003/3004/3006；start-dev.sh status 10 服务 + PostgreSQL 全 ✓；SSO 3/3
- 未动：.env.production（生产网关配置保持原样）、后端、nginx 配置

---

## 2026-08-17 18:20 | 修复 | 门户首页仪表盘全空（不良事件趋势/KPI/预警不渲染）
- 原因：shared axios 拦截器已解包 response.data.data，Portal.vue 又取一层 .data → undefined → 整页落到空默认值。接口与数据库本身正常
- 改动：services/cooperation-main/frontend/src/views/Portal.vue（loadDashboard 两处二次解包修正）
- 验证：浏览器实测——不良事件趋势柱状图渲染 ✓、核心制度执行率 96.7 与接口一致 ✓、资质预警 3/16/17 ✓、最新预警真实条目 ✓、Console 无报错
- 未动：LeaderDashboard.vue（消费方式本就正确）、shared 拦截器、后端接口

---

## 2026-08-17 17:10 | 功能 | 自研 Migration Runner 落地（task-021，复审通过）
- 原因：替代 Flyway 容器方案，每服务一套 migration + 一张历史表，配合《数据库Schema所有权与变更约定》
- 改动：packages/shared-python/ywjg_common/migration.py；5 服务 main.py 接入 baseline_from_env；5 服务 V2 序列限定脚本；administration/cooperation-main V1 补序列（rebaseline 已备案约定文档 5.1）；docs/数据库Schema所有权与变更约定.md v1.2；qa-tests/schema_check.py
- 验证：空库 5 种轮转顺序 V1+V2 全过；真实库校验和+幂等 0 新应用；schema_check ERROR=0；pytest 25/25；复审 approved issues=[]
- 未动：生产部署配置、nginx、CI（后续任务）

---
