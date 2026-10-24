# bern-drg 复核状态台账（2026-10-22 复核阶段 → 2026-10-23 B6 修复轮次）

> **复核阶段基线（2026-10-22，只读）**：git 工作区 `services/bern-drg` 当时无任何改动；live 环境 http://127.0.0.1:8006，token 取自 :8001 `cooperation/auth/login`（user_admin）。当时 drg 库 `t_drg_mr / v_drg_mr_wide / medical_record_fact / t_drg_anomaly / t_drg_cn_catalog / t_drg_group` 全部 0 行，数据驱动型缺陷无法 live 复现，一律按当前代码静态判定。
> **B6 修复轮次（2026-10-23）改变了上面全部前提**：探针灌数后逐条 live 复验，状态见下方"汇总"与"逐条状态表"；本文件保留复核基线段落仅作溯源。
> 共享层复核结论不变：`packages/shared-python` 已修项（sqlbind、连接池/事务、JWT claims、Redis 降级）当时不落在本 23 条根因路径上，无一条可判"已修✅(共享层)"；本轮 BERNDRG-029 的 LIKE 转义正是**复用** B1 落地的共享 `LIKE_ESCAPE_SQL`/`like_contains` 契约。

## B6 修复轮次（2026-10-23，本单元未修清零）

harness **`.logs/qa/b6_verify.mjs` 87/87 PASS · 0 FAIL · 1 登记待修（BERNDRG-030）**（本批末尾在不重新灌数的前提下复跑一次仍 87/87）；`.logs/qa/b6_anchor_gate.mjs`（本批台账 file:line 自审闸门）**36/36 可解析 · 0 FAIL**；单元 `qa-tests/unit` 93 passed；`qa-tests/schema_check.py` ERROR=0 / KNOWN-VIOLATION=5 / WARN=0（exit 0）；bern-drg 前端 `vue-tsc --noEmit` exit=0。零 DDL、无迁移版本变更。逐条断言与实测值见 `fix-log/bern-drg-fix.md`。**M1 迁移批后（2026-10-24）**：`V5` 重建视图剔除软删病案，harness `scope()` 默认改存活口径并重写 014b/030 为"全量≠存活"判别式，**88/88 PASS · 0 登记待修**。

**工具形态（用户定案）**：B6 起新 harness 全部用 **Node** 写（`.logs/qa/b6_*.mjs`），`mysql2` 进 devDependencies 做真表独立重算；`.logs/qa/b5_*` Python harness 保留复用、不移植。三件套：`b6_lib.mjs`（登录/调用/重算工具）、`b6_seed.mjs`（先回收再灌，可重复执行）、`b6_verify.mjs`（87 条断言）。

**探针集**：`drg` 库 `QAB6` 前缀 + id 段 9600xx/9601xx/9602xx —— 病案 14 行（`t_drg_mr` 基表，视图不可写）、科室字典 2 行、异常 9 行、病组快照 6 行（三个 `analysis_period`）、费用分项/手术/诊断若干；`t_drg_cn_drg` 现行目录 674 行（真实 seed，`t_drg_cn_catalog` 遗留表保持 0 行以证伪 022）。故意形状：`los='8天'/''/'10.5'`、`cost='abc'/''`（001/006/014）、`出院时间='2025-03-25'` 非法日期（016f）、`病案号='QAB6%X1'/'QAB6_Y1'` 与 `dx_name='QAB6%_百分号用例'`（029 转义判别力）、`record_id=999999` 悬空（024）、软删病例 960010（030）。回收靠 `b6_seed.mjs` 的"先 DELETE 再 INSERT"，可重复执行；`public.audit_log` 只核对增量、不删行（当前 max id 7713）。

**harness 自身踩到并纠正的四条（不是代码缺陷，但会误导判定）**：
① `/statistics` 的响应嵌在 `data.statistics` 下，按扁平读得到 `{}`，会把修好的 014 判成 FAIL；
② 判别式必须"改前必错"：029e 首轮把探针诊断名写成不含 `%` 的文案，导致"转义后 0 命中"与"未转义 0 命中"无法区分——改为名字里放字面 `%` 并重算；016c 原断言 `关键字命中数 > 病案号命中数` 在这批数据上两侧同为 7，改成"所选片段在任何病案号里都不存在"（`by_no=0` vs `by_name=8`）才是真判别；
③ **状态机类用例必须自带前置**：`008b` 的合法链 0→1→2→3 在第二轮跑到时 960103 已被上一轮推到终态 3，三步全 409 被误读成状态机坏了——现在用例先 UPDATE 回 status=0（只是灌初始态，断言仍走接口）；
④ 静态闸门沿用 B5 Q4 纪律：`codeOnly()` 先剥 `<!-- -->`/`/* */`/`--`/`//` 行再匹配，避免"注释里引用改前写法"造成假 FAIL；BERNDRG-017 进一步升级为**行为闸门**——把 `utils/export.ts` 里的 `escapeCell` 原函数抽出来在 Node 里执行（只剥 TS 标注，不重写逻辑），抽不到函数即 FAIL，避免"字符串匹配过了但行为不对"。

**本轮 live 复验新登记并同批修掉**：BERNDRG-024（`record_id` 悬空时详情不可读）、025（环比"上期"用 `timedelta(days=30)`，3 月 1 日回退落到 1 月）、028（安全指标分子用 `MAX(命中)` 的 0/1 标志而非例数，多例同病案只计 1）、029（`%`/`_` 未转义当通配符，keyword 放一个 `%` 就全表返回）、031（异常列表科室列漏 JOIN 科室字典，列表显示科室码而详情显示科室名——本轮最后一轮 87/87 前补修）。
**新登记但本轮不修**：026（延后-产品，手术次均分母口径与 020 同族）、030（当时延后-迁移层，软删病案进入统计口径——**已由 M1 迁移批落地**，见 `V5__drg_mr_wide_exclude_deleted.sql`；`b6_verify.mjs` 随之改为存活口径后 88/88）。
**编号说明**：BERNDRG-027 为空号（登记过程中该现象最终并入 024/028 两条，编号未回收，保留备查）。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | **0** | — （本单元未修 22→0，残余清零） |
| 已修✅(B6) | **27** | 001 002 003 004 005 006 007 008 009 010 011 012 013 014 015 016 017 018 019 021 022 023 + 024 025 028 029 031（后 5 条为本轮 live 复验新登记并同批修） |
| 已修✅(M1·迁移批) | **1** | 030（`V5__drg_mr_wide_exclude_deleted.sql` 重建 `v_drg_mr_wide` 末尾加 `WHERE COALESCE(mr.is_deleted,0)=0`，live 030a~030e） |
| 延后-产品 | 2 | 020（cost_control 占比口径）、026（手术次均分母口径，与 020 同族） |
| 延后-迁移 | 0 | —（030 已由 M1 落地） |
| 合计 | **30** | 复核 23 条 + B6 新登记 7 条（024/025/026/028/029/030/031；027 空号）；M1 后 28 已修 + 2 延后-产品 |

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | B6 复核依据（改后落点 + live 实测）|
|---|---|---|---|---|
| BERNDRG-001 | P0 | 异常列表 int() 500 | 已修✅(B6) | `sql/anomalies.py:46-67` `_parse_num/_parse_los/_parse_money`：非数字 TEXT 按"缺失"（None），与 `medical_record_fact` 视图 REGEXP→NULL 同源。live：`GET /anomalies` 200（total=9），'8天'→`los_days:null`、'abc'→`total_cost:null`、'10.5'→10（整天口径）、'8'→8。001b/001c/001d 三条分别断言。 |
| BERNDRG-002 | P0 | handle 假 404 真写库 | 已修✅(B6) | `sql/anomalies.py:346` `apply_handle` 带前置状态约束的单条 UPDATE（:367 `WHERE … AND status IN (锁行时校验过的前置状态)`），读回在同一事务内；`services/anomaly_service.py:45-79` 锁行→校验→守卫写→读回全程 `async with db.transaction()`，不再"先写后校验"。live：终态 3 被拒后库里仍是 3（`db_status=3`），无"响应失败但数据已改"。 |
| BERNDRG-003 | P1 | drg-structure total/items 不一致 | 已修✅(B6) | `services/medical_analytics_service.py:759` items 的目录 JOIN 改 LEFT JOIN 且 total 与 items 共用同一 FROM/WHERE。live：`?month_key=2025-03` total=3=SQL 重算，page_size=1 时 total=3/items=1 同口径。 |
| BERNDRG-004 | P1 | drg-structure 忽略 month_key | 已修✅(B6) | :745 两分支都加 `g.analysis_period` 过滤（不再只回显）。live：004 total 与明细锁定 2025-03；004b 同一 DRG 不因多期快照重复；004c 不传时仍全期间 6 行（兼容）；004d "未开展"分支也按期间 671 vs 全期间 670。 |
| BERNDRG-005 | P1 | 推理语义映射永不命中 | 已修✅(B6) | :347 起改读现行目录 `t_drg_cn_drg`（旧 `t_drg_cn_catalog` 在 V1 基线里是遗留空表），MDC 码侧对齐。live：`/inference?diagnosis_name=肺炎` 返回 10 条且带 `mdc_code=MDCE`/`specialty=外科组`；005c 按 `diagnosis_code=J18.900` 反查同样命中。 |
| BERNDRG-006 | P1 | AVG 对 NULL 弃行、均值偏高 | 已修✅(B6) | :511 `_mr_num`（单列数值清洗，脏值→NULL 与视图同源）+ :525 `_avg_over_cases`（分子 `COALESCE(→0)`、分母固定 `COUNT(*)` 例数），:299-302 病组分项与 `excel_reports_service.py:43` `_num_sum`/:53 `_case_avg` 同一口径。live 与独立重算逐值相等：次均费用 860.05（旧 AVG 口径 955.61，差 9.56 证修复可观测）、次均耗材 16、科室例均住院日 3.55（缺失 2 例）、病组列表 5.9、病组详情 case_count=5/avg_los=5.9/avg_cost=1500（分母是例数不是有效值行数）。006a–006m 共 12 条。 |
| BERNDRG-007 | P1 | 医疗质量比率 >100% | 已修✅(B6) | `excel_reports_service.py:151/315` 分母取 surgeries 时分子同样只在手术人群内计数。live：007 非手术病例的 I26 不进分子（全部命中 3 → 手术人群命中 2）；007b 发生率 100（分子分母同集合）；007c 全院无 >100%；007d 并发症率 1/2=50%（未限定人群会算成 2/2）。 |
| BERNDRG-008 | P1 | handle 无状态机/幂等 | 已修✅(B6) | `sql/anomalies.py:31` `ALLOWED_TRANSITIONS` 转移表 + :346 `apply_handle` 条件 UPDATE；`services/anomaly_service.py:57` 同状态幂等出口（不落库，保留首次留痕）、:62 非法转移 409、:78 并发兜底。live：1→0、2→1、3→2 均 409 且 before/after 三列全等；008b 合法链 0→1→2→3 全程 200 且终态回退 409；008c 同状态重复提交幂等（首次结论不被覆盖，`reviewed_at` 不变）；008d `reviewer_id=9002`/`reviewed_at` 由后端落库。 |
| BERNDRG-009 | P1 | POST /quality/data 不存在但前端有录入 UI | 已修✅(B6) | 表归属查证后按"直接删除"处置：写路径属 quota（`quota.t_quota_qc_data`，`services/quota/backend/src/api/v1/quality.py` + `sql/consume.py` 跑批），bern-drg 侧只读。撤除 `frontend/src/views/QualityDashboard.vue:113` 的录入按钮与整个 dialog、删 `api/quality.ts` 的 `createQualityData`。live：POST /quality/data 仍 405；静态闸门确认死 UI 未复活。 |
| BERNDRG-010 | P1 | DrgGroupAnalysisDetail 路由不存在 | 已修✅(B6) | 新建 `frontend/src/views/DrgGroupAnalysisDetail.vue` + `router/index.ts:76` 路由（`groups/analysis/:drgCode`，perm `drg:read`）。闸门 010：全 SPA `push({name})` 目标 100% 命中路由表（14 个路由名，dangling=0）；010b：新页面确实调 `getGroupAnalysisDetail`（GET /groups/analysis/{drg_code}）。 |
| BERNDRG-011 | P1 | 脏数据错误伪装 404 | 已修✅(B6) | `services/anomaly_service.py:35-44` 取消无条件 `except ValueError→NotFoundError`，"不存在"由 SQL 层抛。live：脏文本病案详情 200（11）、不存在 id → 404（11b）、非数字 id → 422 且定位 `path.anomaly_id`（11c）、入参越界（status=9 / remark 501 字 / 缺必填）→ 422（11d）且库存状态未变（008e）。 |
| BERNDRG-012 | P2 | export report_type 无白名单 | 已修✅(B6) | `services/medical_analytics_service.py:884` 未知类型抛校验错误。live：`?report_type=nonsense` → 422 `未知报表类型: nonsense`（改前 200+空列表）。 |
| BERNDRG-013 | P2 | drg-structure status 无枚举校验 | 已修✅(B6) | `api/v1/drg.py:106` 改 `Literal['active','inactive']`。live：`?status=BDhack` → 422，`field: query.status`（改前 200 并原样回显）。 |
| BERNDRG-014 | P2 | 脏字符串费用静默置 NULL 计入病例数 | 已修✅(B6) | `medical_analytics_service.py:611/934` 输出 `los_missing`/`cost_missing`，均值分母仍含脏值行（视图口径同源）。live：014 `{los:2,cost:2}` 与重算相等；014d 平均住院日 3.73=Σ÷13 例；014e 总费用 10100.5 / 手术 5 / 死亡 2 逐值重算一致；014f `?year=2024` → 0 例（过滤真实生效，不是全量回显）。根因里的视图 REGEXP 侧保持不动（视图是共享读面）。 |
| BERNDRG-015 | P2 | 统计卡把当前页口径当全局 | 已修✅(B6) | `views/DRGQuery.vue:33` 概览块注释 + :109 `overviewStats` 四卡改走 `/drg/statistics` 全院口径 + 全院待处理异常计数，卡面标"（全院）"，:117 `missingHint` 显式披露缺失数并注明"概览为全院累计，不随筛选变化"。闸门 015/015b：概览块不再出现 `tableData`、`los_missing`/`cost_missing` 有出口。 |
| BERNDRG-016 | P2 | searchQuery/dateRange 参数无效 | 已修✅(B6) | 后端补齐：`sql/anomalies.py:100-117` `keyword`（病案号/姓名，走共享 `like_contains`）+ `discharge_from/to`（先 REGEXP 守卫再 `STR_TO_DATE`），`schemas/anomaly.py:15-17`、`api/v1/anomalies.py:26-28` 同步；前端 `views/DRGQuery.vue:127` 组装 `listFilters()`。live 7 条：016b 病案号命中 7=重算、016c 姓名命中 8（该片段在任何病案号里 0 命中）、016d `%` 转义只命中 `QAB6%X1` 1 例（未转义会放大到 8）、016e 区间含边界 2=重算、016f 非法日期被守卫排除（7 of 8）、016g `2025-3-6` → 422；闸门 016h 前端确实带三参。 |
| BERNDRG-017 | P2 | CSV 导出未防公式注入 | 已修✅(B6) | `frontend/src/utils/export.ts` `escapeCell` 首字符 `=+-@` 前置 `'`（与 CM-031 同契约）。行为闸门跑真函数：`=1+1`→`'=1+1`、`+1`/`-1`/`@cmd|x` 同样加护、`a,b`→`"a,b"`、`say "hi"`→`"say ""hi"""`、`1000.50` 不动、公式带逗号 → `"'=SUM(A1,A2)"`（守护字符在引号内）。 |
| BERNDRG-018 | P2 | DRG 结构导出为 JSON 文件 | 已修✅(B6) | `views/DrgStructureReport.vue:125` 改 `exportToCsv`（:79 导入；列取 items 键、空结果早退、文件名带期间与状态），不再下载 JSON blob。闸门：文件中无 `application/json`、有 `exportToCsv`。 |
| BERNDRG-019 | P2 | disease_type 恒空 | 已修✅(B6) | :762 两分支 SELECT 补 `cc_mcc_type`。live：三项 `disease_type` 均为"未按合并症并发症细分"（目录真实值，非空串）。 |
| BERNDRG-020 | P2 | cost_control 占比口径均值/均值 | 延后-产品 | 现状未变（`medical_analytics_service.py:634-639` 药占比/耗材占比 = `avg_drug_cost ÷ avg_cost`，即"均值之比"），需产品先定"逐例占比 vs 占比均值"；同族见 026。 |
| BERNDRG-021 | P2 | 后端 /statistics 前端无调用 | 已修✅(B6) | `api/medicalAnalytics.ts:80` 新增 `getDrgStatistics()` + `DrgStatistics` 类型（响应嵌在 `data.statistics` 下），DRGQuery 概览调用。闸门 021：`'/statistics'` 有调用方。 |
| BERNDRG-022 | P3 | medical_analytics_service 死代码 | 已修✅(B6) | 删除 `get_overview/get_dept_stats/get_guokao/get_single_diseases(重复定义)/get_records/get_quality_summary/get_quality_alerts/get_quality_trends` 及对应路由。live：遗留 `t_drg_cn_catalog` 仍 0 行且无查询依赖（结构报表读 `t_drg_cn_drg`）；`/records /overview /guokao /single-diseases /quality-summary` 五条路由全部 404，未复活。 |
| BERNDRG-023 | P3 | `if False else None` 残留 | 已修✅(B6) | :623 `_cost_indicator_value(ind, stats)` 重写，七项指标各有真实映射。live：次均药费 75=重算、药占比 8.72=75÷860.05×100。 |
| BERNDRG-024 | P2 | record_id 悬空时详情 500/不可读（B6 新登记） | 已修✅(B6) | `sql/anomalies.py:291` case_row 缺失时返回 `case_missing=true` 的空病例块。live：`/anomalies/960106`（record_id=999999）200 且 `case_info.case_missing=true`。 |
| BERNDRG-025 | P2 | 环比"上期"用 timedelta(days=30)（B6 新登记） | 已修✅(B6) | :662 改为"月初回退一天"取上一自然月。live：2025-03 的上期取到 2025-02（`previous_value=500` 与 2 月重算一致），环比 72.01=重算（改前会落到 2025-01）。 |
| BERNDRG-026 | P2 | 手术次均分母口径未定（B6 新登记） | 延后-产品 | :670 注释如实登记：当前按出院人数为分母（全院次均 60 vs 仅手术次均 200），与 020 同族，需产品定口径后再改；harness 以 `register` 形态持续暴露两个数值。 |
| BERNDRG-027 | — | 空号 | 不适用 | 登记过程中该现象最终并入 024/028，编号未回收，保留备查。 |
| BERNDRG-028 | P1 | 安全指标分子是 0/1 标志不是例数（B6 新登记） | 已修✅(B6) | `excel_reports_service.py:224` 分子改 `SUM(命中)` 计例数。live：命中 2 例（非手术人群另有 1 例不计），与分母 surgeries=2 同集合。 |
| BERNDRG-029 | P1 | LIKE 的 `%`/`_` 未转义当通配符（B6 新登记） | 已修✅(B6) | :142/:949 及 `sql/anomalies.py:102` 全部走共享 `LIKE_ESCAPE_SQL`/`like_contains`（CM-023 同族）。live 7 条：病案号 `%`/`_` 各只命中 1 例、正常前缀检索 10=重算未受影响、诊断编码前缀 `%` 只命中 `QAB6%Z`、病组关键词 `%` 只命中含 `%` 的诊断名、关键词 `_` 同样转义、推理关键词 `%` 只命中目录名真含 `%` 的 5 组（未转义会灌满 674 行全表）。 |
| BERNDRG-030 | P1 | 软删病案进入统计口径（B6 新登记） | 已修✅(M1·迁移批) | 新迁移 `db/migration/V5__drg_mr_wide_exclude_deleted.sql`（已应用，迁移台账第 5 版）整段重建 `drg.v_drg_mr_wide`：主体 SELECT 与 V1 逐字一致，仅末尾追加 `WHERE COALESCE(mr.is_deleted,0)=0`；下游 `medical_record_fact`、bern-drg 与 quota 全部统计口径同源受益。live（`.logs/qa/m1_verify.mjs`）：030a 软删探针 960010 在视图内 0 行；030b `medical_record_fact` 计数=基表活跃行 12（基表全量 14）；030c 修复可观测（差 2）；030d `:8006 /drg/statistics.case_count=12`=独立重算；030e `:8003` 总览出院人次=12。`.logs/qa/b6_verify.mjs` 同步把存活口径写进 `scope()` 后 **88/88 PASS**（014b/030 均断言"全量集合 ≠ 存活集合"，保留改前必错的判别力）。 |
| BERNDRG-031 | P2 | 异常列表科室列回显科室码（B6 新登记） | 已修✅(B6) | `sql/anomalies.py:154` 列表侧补 `LEFT JOIN t_drg_dept_dict`（`dept_code` 有唯一键，不会放大行数）、:148 `COALESCE(dept_name, CONCAT('未知科室(',码,')'))` 与详情/报表侧同源。live：列表 `dept_name='QAB6_测试内科'` 与详情一致、9 条里裸码泄漏 0。 |

## 跨单元遗留（不在本单元关单）

- **BERNDRG-032（已关闭·B9）**：`utils/export.ts` 原为各 SPA 各自一份（共享包无 CSV helper），B6 只补了 bern-drg。B9 已收敛为共享实现 `packages/shared/src/utils/export.ts`（`escapeCell` 对 `=+-@` 前置 `'`，BOM/CRLF/引号转义），五个 SPA 的 wrapper 全部改为 `export * from '@ywjg/shared/export'`；bern-drg 自身行为闸门（B6 起执行真函数）在 B9 复核仍全 PASS。按"归属单元各计一条"的口径已分别登记为 **ADMIN-024 / QUOTA-035 / UACA-040**（bern-drg 本单元已在 017 计入，不重复计数）。
- 软删口径（030）已由 M1 迁移批在视图层收口（`V5__drg_mr_wide_exclude_deleted.sql`），随迁移台账第 5 版应用。

## 复核备注（历史，2026-10-22 复核阶段）

- 复核时 drg 库六表 0 行系环境无业务/同步数据所致；B6 用 `b6_seed.mjs` 前缀探针灌数后，001/002/006/014 类文本字段缺陷全部可 live 复现并逐条重算。
- 复核阶段 live 证据（当时）：anomalies 200/total=0、drg-structure 回显 period 与 `status=BDhack` 200、export 非法类型 200 空、inference 肺炎 matched:[]。
- 23 条无一由共享层修复覆盖；本轮 029 反过来把共享 LIKE 契约用上了。
