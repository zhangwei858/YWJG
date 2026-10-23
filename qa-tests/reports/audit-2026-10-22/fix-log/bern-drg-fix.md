# bern-drg 修复记录（2026-10-23 · B6 批）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ 1b46df4（B5 Q4 之后）
范围：`services/bern-drg/**`（后端 `sql/services/schemas/api` + 前端 `api/views/router/utils`）。**零 DDL、无迁移版本变更**；无跨服务越界（009 的写路径归属查证后只删本服务死 UI）。

## 本轮切分与总体结论

- **N1 异常域**：BERNDRG-001 / 002 / 008 / 011 + live 复验新登记 024 —— 同源于"`t_drg_mr` 的数值列是 TEXT 原值 + handle 路径没有事务与前置状态约束"。一个 `'8天'` 让整页 500，一次"先写后校验"让 404 与真实改库同时发生。
- **N2 分析 / 报表口径**：003 / 004 / 005 / 006 / 007 / 012 / 013 / 019 / 022 / 023 + 新登记 025 / 028 / 029 —— 同源于"同一指标在两条路径上各写一份 + 分母到底是谁没定义"：AVG 跳过 NULL 让均值虚高、安全指标分子用 0/1 标志、期间谓词只在一侧存在、推理读遗留空目录表。
- **N3 前端接线**：009 / 010 / 015 / 016 / 017 / 018 / 021 —— 同源于"控件与路由绑了但从未进过请求/请求表"：关键字与日期区间被丢弃、`push` 的路由名不存在、概览把当前页当全院、导出把 items 当 JSON 下载、CSV 无公式防护、录入 UI 对着不存在的 POST。
- **收尾**：live 复验新登记 031（异常列表科室列回显科室码）同批修掉。
- 闸门：**`.logs/qa/b6_verify.mjs` 87/87 PASS · 0 FAIL · 1 登记待修（030）**；`qa-tests/unit` **93 passed**；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**；bern-drg 前端 `vue-tsc --noEmit` **exit=0**。

**工具形态**：B6 起 harness 全部用 Node 写（用户定案）。三件套 `.logs/qa/b6_lib.mjs`（Portal 登录后调 :8006 + `dataOf`/`near`/`check`/`register`/`summary`）、`b6_seed.mjs`（先回收再灌，可重复执行）、`b6_verify.mjs`。真表独立重算靠 `mysql2`（新进 devDependencies）。

**探针集**（`QAB6` 前缀 + id 段 9600xx/9601xx/9602xx）：病案 14 行（视图不可写，落基表 `drg.t_drg_mr`）、科室字典 2 行、异常 9 行、病组快照 6 行（跨 3 个 `analysis_period`）、手术/诊断/费用分项若干；现行目录 `t_drg_cn_drg` 674 行保留真实 seed，遗留 `t_drg_cn_catalog` 保持 0 行用于证伪 022。故意形状见台账"探针集"段。`public.audit_log` 只核对增量不删行（本批结束时 max id 7713）。

---

## 一、N1 异常域

### BERNDRG-001 【P0】异常列表遇非数字 TEXT 直接 500 ✅
- 根因：`t_drg_mr.实际住院（天）`/`住院总费用` 是 TEXT（`db/migration/V1__mysql_baseline.sql:185`，表从 :146 起），列表逐行 `int(r["los_days"])`；一个 `'8天'` 就 `ValueError` 冒 500，整页不可用。
- 文件：`services/bern-drg/backend/src/sql/anomalies.py:46-67` 新增 `_parse_num`（`^-?\d+(\.\d+)?$` 才解析）+ `_parse_los`（'8.5'→整天 8）+ `_parse_money`，解析不出来按**缺失（None）**处理，与 `medical_record_fact` 视图的 REGEXP→NULL 口径保持一致；列表与详情共用。
- 验证（live + 真表重算）：001 `GET /anomalies` 200（total=9，改前是 500）；001b `'8天'` → `los_days=null`；001c `'abc'` → `total_cost=null`；001d `'8'`→8、`'10.5'`→10、费用 1000 数值照旧（证明不是"一律置空"糊过去）。

### BERNDRG-002 【P0】handle 假 404 真写库 ✅
- 根因：改前 UPDATE 自动提交，**提交之后**才调 `get_anomaly` 读回校验；读侧一崩（就是 001 那个 `ValueError`）经服务层 `except ValueError → NotFoundError` 变成 404 —— 客户端收到"记录不存在"，库里那行已经改完了。
- 文件：`services/anomaly_service.py:45-79` 整条路径包 `db.transaction()`：`lock_anomaly`（`SELECT … FOR UPDATE`）→ 状态机校验 → `apply_handle` 守卫写 → 事务内读回；`sql/anomalies.py:291-335` 病例缺失不再抛错（见 024）。
- 验证（live）：002 终态被拒后 `db_status=3`，"响应失败但数据已改"不再可能；008e 三个 422 越界请求库存状态仍为 1；008 三条非法转移 after 与 before 的 `status/review_comment/reviewer_id` 三列逐字段相等。

### BERNDRG-008 【P1】handle 无状态机、重复提交抹掉留痕 ✅
- 根因：`UPDATE … WHERE id=$4` 无前置状态约束，任何状态可写任何状态；重复提交覆盖 `reviewer_id/reviewed_at`。
- 文件：`sql/anomalies.py:31` `ALLOWED_TRANSITIONS`（0→{1,2,3}、1→{2,3}、2→{3}、3→终态）；`:346-371` `apply_handle(anomaly_id, status, from_statuses, …)` 条件 UPDATE 返回受影响行数，docstring 明确 `from_statuses` 是**前置状态集合**（传错会让合法转移恒 0 行、被误判成并发冲突）；服务层同状态走幂等出口（不落库）。
- 验证（live）：1→0、2→1、3→2 均 409 且库存三列未动；008b 合法链 0→1→2→3 每步 `http=200` 且库里跟着走、终态回退 409；008c 同状态重复提交 200 但 `review_comment` 仍是"QAB6_首次结论"、`reviewed_at` 时间戳不变；008d `reviewer_id=9002` 与 `reviewed_at` 由后端写入。

### BERNDRG-011 【P1】脏数据错误伪装成 404 ✅
- 根因：`anomaly_service` 无条件 `except ValueError → NotFoundError`，把转换崩溃、参数错误和"真的不存在"压成同一个 404。
- 文件：`services/anomaly_service.py:35-44` 取消吞异常，"不存在"由 SQL 层抛 `NotFoundError`；`api/v1/anomalies.py` 入参加约束（`status` 枚举、`handle_remark` 长度、必填）。
- 验证（live）：011 脏文本病案详情 200；011b 不存在 id → 404；011c `/anomalies/not-a-number` → 422 且 `field=path.anomaly_id`；011d `status=9` / 501 字 remark / 空 body 三者均 422。

### BERNDRG-024 【P2】record_id 悬空时详情不可读（本轮 live 复验新登记）✅
- 根因：`t_drg_anomaly.record_id` 允许指向已不存在的病案（历史同步产物），详情侧按"必有病例"组装，缺行时要么 KeyError 要么把整条异常藏起来。
- 文件：`sql/anomalies.py:291` 病例行缺失时返回空 `case_info` + `case_missing=true`。
- 验证（live）：`/anomalies/960106`（`record_id=999999`）200，`case_info.case_missing=true`，异常本体字段照常返回。

### BERNDRG-016（后端半）+ BERNDRG-031 【P2】异常列表补齐筛选谓词与科室名 ✅
- 根因：接口只认 `anomaly_type/status/drg_group`，前端两个控件（关键字、出院日期区间）的值直接被丢弃；顺带发现列表侧科室列没 JOIN 字典，同一条记录列表显示科室码、详情显示科室名（→ 新登记 031）。
- 文件：`sql/anomalies.py:69-127` 新增 `keyword`（`病案号`/`姓名` 双列 LIKE，走共享 `LIKE_ESCAPE_SQL`+`like_contains`）、`discharge_from/to`（先 `REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'` 守卫，再 `STR_TO_DATE` 比较），病例侧条件存在时 total 与列表**共享同一段 JOIN/WHERE**；`:154` 列表补 `LEFT JOIN t_drg_dept_dict`（`dept_code` 唯一键，不放大行数）、`:148` `COALESCE(dept_name, CONCAT('未知科室(',码,')'))`。`schemas/anomaly.py:15-17` 与 `api/v1/anomalies.py:26-28` 同步入参（日期 `pattern=^\d{4}-\d{2}-\d{2}$`）。
- 验证（live + 由 `t_drg_anomaly`×`t_drg_mr` 原值独立重算）：016b 关键字按病案号 7=重算；016c 按姓名 8=重算，而该片段在任何病案号里 0 命中（只搜病案号的话这里必 FAIL）；016d `%` 只命中 `QAB6%X1` 1 例（未转义会放大到 8）；016e 区间含边界 2=重算；016f 全区间 7 of 8（非法日期那例被守卫排除）；016g `2025-3-6` → 422 不静默忽略；031 列表 `QAB6_测试内科` = 详情值、裸码泄漏 0 条。

---

## 二、N2 分析与报表口径

### BERNDRG-003 / 004 / 019 【P1/P2/P2】drg-structure 三处同源 ✅
- 根因：`t_drg_group` 按 `analysis_period` 逐期存快照，但 active/inactive 两分支各自拼谓词 —— 一侧漏期间、一侧 total 不带 JOIN、items 还 INNER JOIN 目录表（`t_drg_cn_catalog` 唯一键含 `manual_version`，会做行膨胀）；`disease_type` 读的 `cc_mcc_type` 两个 SELECT 里都没有。
- 文件：`services/medical_analytics_service.py:745`（两分支共用 `analysis_period` 谓词）、`:759`（目录改 LEFT JOIN，total 与 items 同一 FROM/WHERE）、`:762`（SELECT 补 `cc_mcc_type`）。
- 验证（live + SQL 重算）：004 `?month_key=2025-03` total=3=COUNT 重算，明细 code 集合 = {AA29,AA19,AB19}；004b 同一 DRG 跨期不重复出现；004c 不传期间仍全 6 行（兼容旧行为）；004d "未开展"分支也按期间（671 vs 全期间 670，改前两者相等）；003 `page_size=1` 时 total=3/items=1 同口径；019 三项 `disease_type` 有目录真实值。

### BERNDRG-013 / 012 【P2】参数枚举与报表类型白名单 ✅
- 文件：`api/v1/drg.py:106` `status` 改 `Literal['active','inactive']`；`medical_analytics_service.py:884` 未知 `report_type` 抛校验错误（原 `return []`）。
- 验证（live）：`?status=BDhack` → 422（`field=query.status`，改前 200 并原样回显）；`?report_type=nonsense` → 422「未知报表类型: nonsense」。

### BERNDRG-005 / 029（推理侧） 【P1】推理读错目录表 + MDC 码形不对齐 ✅
- 根因：两段查询都读 `t_drg_cn_catalog`（V1 基线里的遗留表，现网 0 行且 `seed_drg_catalogs` 不灌它），而现行目录是 `t_drg_cn_drg`；`DIAGNOSIS_MDC_MAP` 的键是 `'MDCE'` 形态、查询侧比对的是单字母 `mdc_code`，恒不命中；keyword 直接拼 `LIKE '%' || $1 || '%'`，用户输入 `%` 就是全表。
- 文件：`medical_analytics_service.py:347` 起改读 `t_drg_cn_drg`（MDC 名/专科随行带出）、`:142` 与 `:949` 走共享 LIKE 转义。
- 验证（live + 全表 JS 扫描重算）：005 `diagnosis_name=肺炎` 命中 10 条、005b 带 `mdc_code=MDCE`/`specialty`、005c 按 `diagnosis_code=J18.900` 反查同样命中；029g `%` 只命中目录名真含 `%` 的 5 组（WB19/WB29/WB39/WR19/WR29），未转义会返回 674 行全表 —— 判据的分母由 Node 扫全表算出，不写死常量。

### BERNDRG-006 / 014 / 023 / 025 / 026 【P1/P2/P3/P2/P2】分母与期间口径 ✅（026 登记不修）
- 根因三件事：① `AVG(CASE WHEN … THEN col ELSE NULL END)` —— MySQL 的 AVG 跳过 NULL，分母塌成"该列恰好有值的病例数"，脏值越多均值越虚高；② 多分项相加 `SUM(_num(a)+_num(b)+_num(c))`，任一分项没录（NULL）整例被剔除；③ 环比"上期"用 `dt - timedelta(days=30)`，3 月 1 日回退 30 天落到 1 月而不是 2 月。
- 文件：`medical_analytics_service.py:511`（`_mr_num`：单列数值清洗，脏值→NULL，与 `medical_record_fact` 视图 REGEXP 同源）、`:525`（`_avg_over_cases`：分子 `COALESCE(→0)`、分母固定 `COUNT(*)` 总例数；`:299-302` 病组分项引用它）、`:542`（`_missing_count`）、`:611`+`:934`（输出 `los_missing`/`cost_missing` 如实披露脏/缺失计数）、`:620`（`_cost_indicator_value(ind, stats)` 重写，删掉 `if False else None` 死分支 → 023）、`:665`（上一自然月 = 月初回退一天 → 025）、`:670`（手术次均分母口径**注释登记**为 026，不动实现）。
- 验证（live + 逐值重算）：006 次均费用 860.05 = 重算，且与旧 AVG 口径 955.61 不相等（006b 专证"修复可观测"）；006c 次均耗材 (22+23) 补 0 后 ÷ 出院人数 = 16；006d 手术用耗材费与手术治疗费分列不混；006e 科室例均住院日 3.55（缺失 2 例照进分母）；006h 药占比 = Σ药费 ÷ Σ总费用（不是均值之比）；006i/006j 科室住院日 4.33、微创占比按 EXISTS 判定（目录一对多不膨胀）；006k–006m 病组列表/详情同 SUM÷例数（5.9 / 1500 / case_count=5）；023 次均药费 75、药占比 8.72 均与重算相等；025 上期取到 2025-02（`previous_value=500`）、环比 72.01 = 重算；014 `{los:2,cost:2}`、014d 3.73 = Σ÷13、014e 总费用 10100.5 / 手术 5 / 死亡 2、014f `?year=2024` → 0 例（过滤真实生效）；026 以 PASS 形态登记（同时打印全院次均 60 与仅手术次均 200 两个数值）。

### BERNDRG-007 / 028 【P1/P1】安全指标分子人群与计数单位 ✅
- 根因：分母是"手术患者数"，分子却在全科室病例上计数（并发症率可 >100%）；且分子写成 `COALESCE(MAX(命中条件),0)` —— MAX 是 0/1 标志，同一人群多例只算 1 例。
- 文件：`excel_reports_service.py:151`（分母为 surgeries 的指标码表）、`:224`（分子改 `SUM(命中)` 计例数）、`:315`（分子限定手术人群）。
- 验证（live + 重算）：007 全部命中 3 例、手术人群命中 2 例，接口取后者；007b 发生率 100%（分子分母同集合）；007c 全院无 >100%；007d 并发症率 1/2=50%（未限定人群会算成 2/2=100%）；028 分子 2 = 重算例数。

### BERNDRG-022 【P3】死代码与遗留目录表 ✅
- 处置：删除 `get_overview / get_dept_stats / get_guokao / get_single_diseases（重复定义那份）/ get_records / get_quality_summary / get_quality_alerts / get_quality_trends` 及挂载路由（按用户裁剪偏好：直接删、不留备份、不迁注释）。`medical_analytics_service.py` 由 2623 行降到 **1009 行**（+227 / −1841）。
- 验证（live）：`/records`、`/overview`、`/guokao`、`/single-diseases`、`/quality-summary` 五条路由全部 404（未复活）；遗留 `t_drg_cn_catalog` 仍 0 行且已无查询依赖（结构报表读 `t_drg_cn_drg`）。

---

## 三、N3 前端接线

### BERNDRG-009 【P1】录入 UI 对着不存在的 POST ✅（删除处置）
- 查证：`t_drg_qc_*`/`t_quota_qc_data` 归 quota 所有，写路径在 `services/quota/backend/src/api/v1/quality.py`（POST /data）+ `sql/consume.py` 跑批；bern-drg 的 quality 模块只读，`POST /quality/data` 从来不存在（405）。
- 文件：`frontend/src/views/QualityDashboard.vue:113` 按钮换成只读说明文案，整个 el-dialog、`showDataDialog/submitting/dataForm/dataRules/submitData` 删除；`api/quality.ts` 删 `createQualityData`（−12 行）。
- 验证：live `POST /quality/data` ∈ {404,405}（实测 405）；静态闸门（去注释后）确认 `api/quality.ts` 无该 POST、`QualityDashboard.vue` 无 `createQualityData`。

### BERNDRG-010 【P1】跳转目标路由不存在 ✅
- 文件：新建 `frontend/src/views/DrgGroupAnalysisDetail.vue`（103 行：基本信息 + 核心指标 + 历史周期趋势），`router/index.ts:76` 补 `groups/analysis/:drgCode`（`perm: 'drg:read'`、`hidden`）。`deviation_rate` 不上页——后端 `get_detail` 不返回它（只有列表构造器有），宁缺不造。
- 验证（闸门）：扫全 SPA 得到 `push({name})` 目标 {DrgCaseDetail, DrgGroupAnalysisDetail}，与 14 个路由名比对 dangling=0；010b 新页面确实调 `getGroupAnalysisDetail`、列表页确实 push 该 name。

### BERNDRG-015 / 021 / 014（前端半） 【P2】概览四卡改全院口径 ✅
- 文件：`api/medicalAnalytics.ts:80` 新增 `DrgStatistics` 类型 + `getDrgStatistics()`（返回 `{ statistics: DrgStatistics }`，消费侧读 `data.statistics`）；`views/DRGQuery.vue:33` 概览块 + `:109` `overviewStats` 四卡改由 `/drg/statistics` + 全院 `status=0` 计数驱动，卡面写"（全院）"；`:117` `missingHint` 显示 `los_missing`/`cost_missing` 并注"概览为全院累计，不随筛选变化"。
- 验证（闸门 + live）：021 `'/statistics'` 有调用方；015 概览块不再出现 `tableData`；015b 缺失数有出口；live `/statistics` 值与真表重算一致（见 014 组）。

### BERNDRG-016（前端半） 【P2】控件值进请求 ✅
- 文件：`views/DRGQuery.vue:127` `listFilters()` 统一组装 `keyword` + `discharge_from/discharge_to`（日期选择器改"出院开始/结束"、`value-format="YYYY-MM-DD"`），回车与查询按钮都走 `handleQuery()`（回到第 1 页）；`api/anomaly.ts:114-116` 参数类型同步。
- 验证：闸门 016h 断言 `getAnomalies({ …listFilters() })` 形态与三参存在；后端侧 016b–016g 证明参数真的改变结果集。

### BERNDRG-017 / 018 【P2】CSV 防护与导出格式 ✅
- 文件：`utils/export.ts:8-14` `escapeCell` 首字符 `= + - @` 前置 `'`（与 cooperation-main 的 CM-031 契约逐字一致），再做逗号/引号/换行包裹；`views/DrgStructureReport.vue:125`（:79 导入）弃 JSON blob 下载，改 `exportToCsv('DRG疾病结构_<状态>_<期间>', columns, rows)`，空结果早退。
- 验证（**行为闸门**，不是字符串匹配）：从 `export.ts` 里抽出 `escapeCell` 原函数（仅剥 TS 标注）在 Node 里执行 —— `=1+1`→`'=1+1`、`+1`/`-1`/`@cmd|x` 同样加护、`a,b`→`"a,b"`、`say "hi"`→`"say ""hi"""`、`1000.50` 原样、`=SUM(A1,A2)`→`"'=SUM(A1,A2)"`（守护字符在引号内）；抽不到函数即 FAIL。018 闸门：文件无 `application/json`、有 `exportToCsv`。

---

## 四、登记不修（本批不动，理由与出口）

| 编号 | 归属 | 为什么不修 | 出口 |
|---|---|---|---|
| BERNDRG-020 | 产品口径 | `cost_control` 占比"逐例 vs 均值比"需甲方定；代码与审计时一致 | 与 026 同族，一并等产品定 |
| BERNDRG-026 | 产品口径 | 手术次均分母（出院人数 or 手术例数）未定，单方面改会静默换数 | 代码注释 + harness 每轮打印两个候选值 |
| BERNDRG-030 | 迁移层 | 唯一单点修法是重建 `v_drg_mr_wide`（101KB 生成 DDL）；`medical_record_fact` 不暴露 `is_deleted`，下游约 24 个服务点与 quota 服务共用视图链，本批动它等于跨单元扩面 | B9 / 迁移决策；harness 每轮以 `register` 暴露差值（本轮 `case_count=13` vs 剔软删 12，差 1 恰为探针 960010） |
| BERNDRG-032 | 跨单元 | `utils/export.ts` 各 SPA 各一份（共享包无 CSV helper），本批只补 bern-drg；administration/quota/uaca-pre 三份副本仍无公式防护 | B7/B9 统一收敛（可考虑提为共享 helper） |
| 编号 027 | — | 空号：登记过程中该现象最终并入 024/028，编号不回收 | 台账留说明，防后来者找不到 |

---

## 五、闸门与回归基线

| 闸门 | 结果 |
|---|---|
| `.logs/qa/b6_verify.mjs`（live 打 :8006 + mysql2 真表独立重算 + Node 执行前端函数 + 静态接线闸门） | **87/87 PASS · 0 FAIL · 1 登记待修**（可重复执行：状态机用例自带前置） |
| `qa-tests/unit` | 93 passed |
| `qa-tests/schema_check.py` | ERROR=0 / KNOWN-VIOLATION=5 / WARN=0（exit 0；030 未新增跨库引用） |
| bern-drg `vue-tsc --noEmit` | exit=0 |
| `.logs/qa/b6_anchor_gate.mjs`（本批台账 file:line 自审闸门） | **36/36 可解析 · 0 FAIL**：抽取 `status/bern-drg.md` + 本文件里每处 `路径:行号`，对 `services/bern-drg` 全树按后缀解析（后缀命中多份即判歧义 FAIL），核实行号在文件长度内且引用处非空，并打印该行内容供人工核对 |
| 本批末尾复跑 | `b6_verify.mjs` 在**不重新灌数**的前提下再跑一次仍 **87/87**（含 031），四个 gate 全部复测通过 |
| 服务重启 | `.logs/qa/restart-backends.sh` 整树重启，六端口 /health=200；改服务后先做"能区分改前/改后"的冒烟（本轮冒烟即 `/anomalies` 的 `dept_name` 由码变名） |

## 六、踩坑记录（防止下批重犯）

1. **`/statistics` 响应嵌在 `data.statistics` 下**，按扁平对象读得到 `{}`，会把已修好的 014 判成 FAIL——先确认包壳再判缺陷。
2. **判别式必须"改前必错"**：029e 首轮把探针诊断名写成不含 `%` 的文案，"转义后 0 命中"与"未转义 0 命中"不可区分；016c 用"命中数 > 病案号命中数"在这批数据上两侧同为 7。两条都改成由数据本身导出判据（`by_no=0` vs `by_name=8`、扫全表算期望值）。
3. **状态机类用例必须自带前置**：合法链 0→1→2→3 第二轮跑到时，行已被上一轮推到终态 3，三步全 409 被误读成状态机坏；现用例先 UPDATE 回初始态（只灌初始态，断言仍走接口）。
4. **静态闸门先剥注释**（B5 Q4 纪律沿用）；017 更进一步改成行为闸门：直接执行生产源里的函数，避免"串匹配过了但行为不对"。
5. **`await all(path).body` 少一层括号**读的是 Promise 的 `.body`（undefined），断言静默拿到空对象——harness 里 `await` 与成员访问的优先级坑。
6. **台账行号会漂**：本批 `medical_analytics_service.py` 删了 1614 行死代码，所有指向它后段的引用整体位移；写第一版台账时留下 7 处错号（含把 quota 的函数名 `_mr_comp_sum` 当成 bern-drg 的、指向已删除代码的 `:2312`）。修法不是"下次注意"，而是把核对固化成 `.logs/qa/b6_anchor_gate.mjs`——大改（删块/重排）之后凡在台账里写 file:line，跑一遍闸门。
7. **环境类**：3308 验证库是手工 `mysqld --defaults-file=D:/ywjg-mysql-audit/my.ini` 起的，机器重启后不会自启（只留 MySQL3307 服务）；后端也须重新 `restart-backends.sh`。本轮开工先核对端口，别把"连不上库"误判成代码回归。
