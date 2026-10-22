# quota 复核状态台账（2026-10-22 复核阶段）

> 复核方式：`services/quota/**` git 工作区无改动（与审计时逐行一致）；`packages/shared-python` 已修 SHR-008/032（sqlbind 未使用实参 BindingError→warning）、SHR-006（事务连接复用/池超时）、SHR-009/013 等。live 仅执行 GET/SELECT；写路径按当前代码静态判定。
> 环境事实：quota 后端 8003 运行中（已加载共享包新代码）；drg 库事实表仍为空（t_drg_perf_ind=0 行、quota.t_quota_qc_ind=0 行），`drg.t_drg_cn_catalog`/`t_drg_cn_drg` 在库中存在但迁移链无建表语句。

## B5 修复轮次（2026-10-22，Q1 部门域 + Q2 指标域）

harness `.logs/qa/b5_verify.py`（live 打 8003 + pymysql 独立重算 + 探针回收）**42/42 PASS**；单元 `qa-tests/unit` 93 passed；`qa-tests/schema_check.py` ERROR=0（V-1 quota→public.department 写路径仍为已登记历史违规）；quota 前端 `vue-tsc --noEmit` exit=0。逐条修法与实测抄录见 `fix-log/quota-fix.md`（第二轮）。结构变更走新尾巴脚本 `services/quota/backend/db/migration/V5__metrics_direction_and_unique.sql`（已应用，历史表 version=5），V1 字节与校验和未动。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | 15 | 001 002 003 005 008 009 010 012 015 018 024 025 026 028 029 |
| 已修✅(本单元 · B5 Q1/Q2) | 9 | 004 006 007 011 014 016 021 023 031（031 为本轮 live 复验新发现） |
| 已修✅(共享层 · B2 docs_urls) | 1 | 022 |
| 未确认 | 2 | 027 030 |
| 延后-产品 | 4 | 017 019 020 032（032 为本轮新登记） |
| 延后-迁移 | 1 | 013 |
| 延后-其他批 | 0 | — |

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句）|
|---|---|---|---|---|
| QUOTA-001 | P0 | 单病种 system_name 筛选必 500 | 未修 | live GET `single-diseases?system_name=内科` → 500 `(1064 ... near ''内科' OFFSET 15')`。共享层 SHR-032 降级 unused-arg 后 total_sql 侥幸通过（两实参同值），但 medical_analytics_service.py:1606 重复 append 使主查询 `LIMIT $2`（:1611）绑定到 '内科' → 由 BindingError 变 MySQL 语法错，仍必 500 |
| QUOTA-002 | P0 | guokao 带 month_key 必 500（共用 $1） | 未修 | live GET `guokao?month_key=2023-01` → 200（500 症状已由共享层 sqlbind warning 化消除）。但 medical_analytics_service.py:704 `month_key = $1` 与 :748-749 `REGEXP $1` 仍共用 $1，实参 [LOW_RISK_KEYWORDS, month_key] 中 $2 无引用 → 有数据时 PF014 低风险统计按 `month_key='<关键词正则>'` 过滤恒 0 行，缺陷实质仍成立且转为静默错值 |
| QUOTA-003 | P0 | 导出契约不匹配、失败静默 | 未修 | 后端 medical_analytics.py:226-230 仍 `success({"total","items"})` 包装；前端 medicalAnalytics.ts:390 `request.get<MedicalRecordItem[]>('/medical-analytics/records/export')` 按裸数组消费，MedicalRecords.vue:259 `data.length` + :260 `catch {}` 静默。live GET records/export → 200 `{"total":0,"items":[]}` 证实包装仍在 |
| QUOTA-004 | P0 | PUT 部门部分更新必 500 + 泄漏 DB 错误 | 已修✅(本单元) | `sql/departments.py:72-85 build_update()` 按请求出现的列动态拼 SET（固定全列 SET 已移除）；`department_service.py:69-91` 用 `exclude_unset` 区分"没传"与"显式 null"，必填列传 null → 422 而非 1048。live `b5_verify.py` Q1-1~Q1-4：`PUT {"status":0}` 200 且未提交列保持原值、空 body 422「未提供任何要更新的字段」、`{"dept_name":null}` 422。信息泄漏半：quota `core/exceptions.py` 是共享层 shim，开发环境按 `APP_DEBUG` 回显原文属既有设计，生产脱敏由 B1b `test_shared_exceptions.py` 覆盖 |
| QUOTA-005 | P1 | 单病种三筛选参数整段失效 | 未修 | 生效定义仍是 medical_analytics_service.py:1559（覆盖 975 完整版）：keyword 形参 0 处使用、`show_only_with_cases` 与前端 SingleDisease.vue:190 `only_with_cases` 名字断裂、:1638-1640 分页后 Python 过滤致 total 与页错位——与审计时逐行一致 |
| QUOTA-006 | P1 | targets 不传 dept_id 必 500 | 已修✅(本单元) | `metrics_service.py:322-352 create_target` 走全院哨兵 `req.dept_id if req.dept_id is not None else ALL_DEPT_ID`（:36 `ALL_DEPT_ID = 0`，口径同 `t_quota_qc_data.dept_id`/consume）；`update_target`(:354-378) 同口径。live Q2-13：不传科室 POST `/metrics/targets` → 200 且库内 `report_dept_id=0`（改前 1048 冒 500）；Q2-26/27 出口 0→`dept_id=null`/`dept_name=全院`，`?dept_id=0` 过滤与真表计数一致 |
| QUOTA-007 | P1 | 指标数据同键可重复插入 | 已修✅(本单元) | DDL 与 upsert 同批落地（不再拆给迁移批）：`db/migration/V5__metrics_direction_and_unique.sql` 先把 `report_dept_id` 的 NULL 折算成 0 再收紧 `NOT NULL DEFAULT 0`（顺序不能反，NULL 不参与唯一键去重），按 (metric_id, report_dept_id, report_period) 去重保留 MAX(id) 后建 `uk_metric_data_metric_dept_period`；服务侧 `create_metric_data`(:225-268) 改 `ON DUPLICATE KEY UPDATE … id=LAST_INSERT_ID(id)`。live Q2-9~Q2-11 同键二次录入行数=1 且值被覆盖、Q2-25 软删后重新录入原行复活、Q2-16/20/24 看板 `ROW_NUMBER … ORDER BY report_period DESC, id DESC` 取值确定（两次请求 JSON 逐字节相同） |
| QUOTA-008 | P1 | 费用控制环比月 dt-30 天 + prev 分支缺模板 | 未修 | medical_analytics_service.py:1991-1992 `prev_dt = dt - timedelta(days=30)` 原样保留（跨月跳位）；prev 模板子集不同步问题无代码变更。live 环境事实表为空无法数据复现，判静态成立 |
| QUOTA-009 | P1 | quality alerts 过滤在分页后 + P90 全表口径 | 未修 | medical_analytics_service.py:1440-1442 total 不含 alert_type、:1445 P90 全表计算、:1466-1482 items 分页后 Python 过滤——结构原样。live GET 返回 200 但环境空表，无法数据复现，静态成立 |
| QUOTA-010 | P1 | PH assessment 硬编码模拟历史趋势 | 未修 | assessment_service.py:109-116 `# 模拟历史趋势` 四点伪走势仍在，无任何"演示数据"标注。live GET 该接口返回 200（前端如实渲染） |
| QUOTA-011 | P1 | dept 父子成环无检测（A↔B 互指） | 已修✅(本单元) | 写侧 `department_service.py:94-107 _assert_parent_valid`：自指 / 父不存在 / 父落在自身子树（`DEPARTMENT_SUBTREE` 递归 CTE）三类各 422；读侧 `:197-226 _promote_cycle_roots` 对**存量**环保底——先 BFS 标可达，再把不可达分量里最小 id 断父链升为根并 `logger.warning`，避免整条子树从树里静默消失。live Q1-7：`PUT d1 {"parent_id": d2}`（d2 是 d1 下级）→ 422 且库内 parent_id 仍 NULL；Q1-12：绕过接口用 SQL 造 A↔B 后 `/departments` 树内节点数=库内有效数（6=6）且环节点出现在根层 |
| QUOTA-012 | P1 | record_qc 接受不存在 dept + inner-join 错位 | 未修 | create_case（record_qc_service.py:243-256）无 dept 存在性校验；list_cases 计数 :172 不 join，明细 :204 `JOIN department`（INNER）→ total>len(items) 结构仍在（静态，写路径禁做） |
| QUOTA-013 | P2 | V3 缺 t_drg_cn_catalog 建表 → fresh install 500 | 延后-迁移 | V1/V3 grep 均无 `t_drg_cn_catalog` 建表（迁移链缺口原样）；live 库中该表存在（手工建）故当前 active 分支可用。修复归属：补 V4 建表+seed，属迁移批 |
| QUOTA-014 | P2 | create/update metric 丢弃 direction/description/data_source | 已修✅(本单元) | 根因是**契约从未有列**：PG 存档与 V1 都没有 `direction`，"适中"分支永远不可达。V5 补 `t_quota_metric.direction VARCHAR(16)`；`create_metric`(:101-125) INSERT 落 direction/definition/calculation_formula/data_source，`update_metric`(:147-162) 改走 `build_metric_update`(:127-145) 动态 SET（原 `COALESCE($5-$7)` 恒传 None → target/warning 永远改不动）。schema 侧 `MetricCreate.direction` 用 `Literal[三值]` 强制契约。live Q2-1/5/6 四字段落库且部分更新不串列、Q2-2 非法导向 422 定位到 `direction`、Q2-4 存量 NULL 仍走编码推断 |
| QUOTA-015 | P2 | qc_date 任意字符串 500 + 泄漏 1292 | 未修 | api/v1/record_qc.py:31 `qc_date: str = Field(...)` 无日期 validator，record_qc_service.py:255 原样入库；DB 错误原文透出仍成立（本次复核 live 500 响应均带 mysql 原文）（静态） |
| QUOTA-016 | P2 | depts get/update/delete 无 org_id 过滤（IDOR） | 已修✅(本单元) | 归属谓词内联进每条语句而非拼串，避免三处口径漂移：`sql/departments.py` 的 GET(:34-40)/SUBTREE(:18-32)/HAS_CHILDREN(:46-50)/SOFT_DELETE(:91-97)/SUMMARY(:107-125)/build_update 的 WHERE 一律带 `($n IS NULL OR org_id = $n OR org_id IS NULL)`，`api/v1/departments.py` 把 `user.org_id` 透传到 service，服务侧 `_get_scoped`(:37-43) 统一前置存在性。live Q1-8：org_id=2 的探针科室对本机构 token 的 GET/PUT/DELETE 全 404 且库内 `is_deleted=0/status=1` 未动、扁平列表不含他机构科室；Q1-9 summary 同口径 |
| QUOTA-017 | P2 | dept_stats 与 overview 分母口径不一致 | 延后-产品 | medical_analytics_service.py:631-632 level4/minimal_rate 分母 discharges，:800-804（guokao）分母 surgeries，两处口径仍不一致。统一取哪种口径属产品口径决策，归属：产品口径 |
| QUOTA-018 | P2 | _calc_period_stats/HQMS AVG(a+b) NULL 连带剔除等口径缺陷 | 未修 | :1941-1945 材料费 `AVG(CASE..+CASE..)` 任一 NULL → 该行剔除原样；:2345-2347 HQMS `AVG(三费相加)` 原样；avg/avg 与 sum/sum 混用未声明。代码可修（COALESCE/口径注释），归属：本单元（口径终值需产品确认） |
| QUOTA-019 | P2 | quality 死模块：qc_ind 无 seed、无管理入口 | 延后-产品 | live SELECT `quota.t_quota_qc_ind` = 0 行（仍无 seed）；api/v1/quality.py 仅 GET indicators/data/trends + POST data（:54，指标缺失时业务 404 路径不变）。需产品定"管界指标 CRUD 或基线 seed"，归属：产品口径（seed 部分转迁移批） |
| QUOTA-020 | P2 | homepage_qc 死模块：无写接口/seed | 延后-产品 | api/v1/homepage_qc.py 仅 GET /stats、/cases（:16/:26），无任何注入途径，与审计一致。页面去留/数据来源属产品决策，归属：产品口径 |
| QUOTA-021 | P2 | configure list 响应缺 definition/calculation_formula/created_at | 已修✅(本单元) | 契约补齐而非前端删字段：`list_metrics`(:62-75) 改用 `_METRIC_SELECT_COLUMNS`(:54-60) + `_metric_dto`(:77-99) 返回 definition/calculation_formula/data_source/direction/created_at/updated_at（原只有 get_metric 有、列表没有，且 `get_metric` 无路由与调用方，已随 021 删除死函数）；`sql/metrics.py` 整文件零引用，`git rm` 移除 239 行。前端 `api/metrics.ts` 的 `MetricConfig` 声明 `direction`、`MetricsConfig.vue` 编辑弹窗回填 direction/definition/data_source（改前恒置空 → 弹窗看不到已配置值）。live Q2-3：列表六个字段齐且 `direction` 取库存值 |
| QUOTA-022 | P3 | /openapi.json 与 /docs 无认证 | 已修✅(共享层) | 修法在 B2：`services/quota/backend/src/main.py:79` 改为 `FastAPI(..., **docs_urls(settings.app_env))`，唯一权威 `ywjg_common/config.py` 的 `docs_urls()` 只对 `_DEV_ENVS` 放行。本轮按 B2 同法对 **quota 自身**复验：`APP_ENV=production APP_DEBUG=false` 起临时实例 :8009 → `/docs`、`/openapi.json`、`/redoc` 全 404，而 `/health` 200、`/api/v1/quota/metrics/config` 未带 token 401（只注销文档、服务与路由表完好）；开发实例 8003 三件套仍 200。分发闸门由 B1b/B2 的 `test_shared_token_policy.py` 兜住"六份 main.py 没被改回硬编码" |
| QUOTA-023 | P3 | metric data create 忽略 period_end | 已修✅(本单元) | 关单口径：**同一自然月校验 + 拒绝跨月**，不新增 period_start/end 两列（表以 `report_period VARCHAR(8)` 为自然月粒度，落两列会与唯一键口径打架）。`create_metric_data`(:225-268) 比 `req.period_end.strftime("%Y%m") != period_str` → 422「需落在同一自然月，跨月请分月录入」，schema `MetricDataCreate` 文档串同步说明。live Q2-11：`2026-07-01 ~ 2026-08-31` → 422 且行数仍=1（改前静默截断成 202607 落库）。若产品后续要"区间级"录入，属结构增强，另开迁移版本 |
| QUOTA-024 | P3 | consume upsert 重置 is_deleted=0 复活软删行 | 未修 | sql/consume.py:144、:168 两处 `ON DUPLICATE KEY UPDATE ... is_deleted=0` 原样——软删行仍会被跑批复活（静态，禁写） |
| QUOTA-025 | P3 | guokao detail 分布统计全量病例；PF010/PF014 monthly 恒 null | 未修 | medical_analytics_service.py:930-938 dept_distribution `COUNT(*) FROM medical_record_fact GROUP BY dept` 不带指标口径；:911-926 monthly 分支无 low_risk_death_rate/single_disease_rate → PF010/PF014 value 恒 None——原样（静态） |
| QUOTA-026 | P3 | quality trends p90 None → high_cost 恒 0 | 未修 | :1517-1518 p90 可为 None，:1528 `total_cost > $1` 绑定 NULL → CASE 恒不成立 → 计数 0，原样（静态；live 空表不可复现） |
| QUOTA-027 | P3 | depts create/update user_context 与审计写入不同事务 | 未确认 | 与现状不符：department_service.py:58-67/:76-84 已将 `db.set_user_context(conn,…)` 与业务写放在同一 `db.transaction()` 的同一 conn 上；共享层 database.py:327 set_user_context 就在传入 Session 执行。审计所指"不同事务"未能对应当前代码，需审计方澄清具体泄漏点后定级 |
| QUOTA-028 | P3 | HQMS HAVING COUNT(*)>0 冗余 | 未修 | medical_analytics_service.py:2355 `HAVING COUNT(*) > 0` 原样（GROUP BY 组必非空，恒真冗余） |
| QUOTA-029 | P3 | drg group 取 cc_mcc_type 但未 SELECT → disease_type 恒空 | 未修 | :2162 `r.get("cc_mcc_type")`，active 分支 SELECT(:2112-2117) 无该列（inactive 分支 :2130-2134 亦无）→ disease_type 恒 ""，原样（静态） |
| QUOTA-030 | P3 | avg_score 维度统计分母含 None 指标数 | 未确认 | 审计定位"metrics_service.py 维度统计段"：当前 metrics_service.py 无维度统计/avg_score 段；最相近为 assessment sql/assessment.py:56-71 `AVG(s.score)`（LEFT JOIN）——MySQL AVG 本身忽略 NULL，行膨胀仅在 ph_score 一对多时出现，与描述不完全吻合。需审计方给出确切行号后复核 |
| QUOTA-031 | P1 | PUT /metrics/targets/{id} 必 500（AttributeError） | 已修✅(本单元) | B5 Q2 基线复验新发现：`update_target` 读 `req.passing_threshold/req.excellent_threshold`，而 `MetricTargetUpdate` 的字段名是 `warning_low/warning_high` → 改前 live PUT 返回 500 `'MetricTargetUpdate' object has no attribute 'passing_threshold'`（列名与入参名两套口径在同一函数里错位，静态阶段被 006 的 500 遮住）。修法 `metrics_service.py:354-377`：入参名按 schema、列名按 DDL，注释点破这层映射。live Q2-15：PUT `{target_value:5.5, warning_low:7.0}` → 200，库内三列与预期逐值相等（未提交的 excellent 保持原值 2.5） |
| QUOTA-032 | P2 | 指标分类词表三处不一致（Tab 与分类筛选恒空） | 延后-产品 | B5 Q2 期间登记的新观察：种子 `quota.t_quota_metric.metric_group` 实际取值是 合理用药/学科能力/手术管理/病案质量/运行效率（SELECT GROUP BY 实测 5 类各 1 条），而后端 `metrics_service.py:21-28 CATEGORY_LABELS` 与前端 `MetricsConfig.vue` 的 `CATEGORIES` 都是 效率/质量/安全/药事/护理/服务 —— 两套词表零交集，`category_name` 走 `.get(k, k)` 兜底回显原值，Tab 计数与 `?category=` 筛选恒 0 命中。`MetricCreate.category` 仍是自由文本（未收 Literal），新建指标只会继续加大分裂。统一成哪套（或改为字典表 `dict_item`）属产品口径，归属：产品口径；本单元不改数据也不擅自换词表 |

## 待修清单（P0→P3，修复归属）

**P0（本单元，quota）**
1. QUOTA-001 单病种 system_name 500：删 :1606 重复 append、total_sql 复用 `$1`、rows 查询占位符按最终 args 长度重排（现 `LIMIT $2` 绑到字符串）；删除 975-1109 死代码并让位完整实现（联动 QUOTA-005）。
2. QUOTA-002 guokao 占位符共用：:704 where 占位符改 `$2`（或 idx 递增拼接）——500 虽被共享层掩盖，现为静默错值，更危险。
3. QUOTA-003 导出契约：后端返回裸数组（或 CSV 流）+ 前端导出失败必须 toast（MedicalRecords.vue:260 空 catch）。
4. ~~QUOTA-004 部门 PUT~~ **已修（B5 Q1）**；"联动：quota 全局异常处理器对 DB 错误脱敏"核实为**不需要**——`core/exceptions.py` 是共享层 shim，脱敏在 `ywjg_common/exceptions.py` 按 `app_debug and app_env != "production"` 生效，开发环境回显原文是既有设计（否则无法定位 1062/1048），生产行为由 `test_shared_exceptions.py` 覆盖。

**P1（本单元，quota）**
- QUOTA-005 参数名/keyword/后置过滤三处对齐（与 001 一并重构）。
- ~~QUOTA-006 全院哨兵~~ / ~~QUOTA-007 唯一键+upsert~~ / ~~QUOTA-011 环路检测~~ / ~~QUOTA-031 targets PUT 入参名~~ **已修（B5 Q1/Q2）**。
- QUOTA-008 prev 月改 %Y-%m 字符串递减 + 环比子集对齐全 metric 集。
- QUOTA-009 alert_type 过滤与 P90 子查询下推 SQL 层。
- QUOTA-010 删除模拟趋势或显式"演示数据"标注。
- QUOTA-012 create 前 dept 存在性校验 + list 计数与明细同 JOIN 口径。

**P2**
- ~~QUOTA-014 / 016 / 021~~ **已修（B5 Q1/Q2）**。
- QUOTA-015 qc_date Pydantic date 类型（本单元；脱敏半已并入 004 的核实结论）。
- QUOTA-018 NULL 处理与口径声明（本单元，口径终值待产品确认）。
- QUOTA-013 【延后-迁移】V4 建表 t_drg_cn_catalog/t_drg_cn_drg(+weight) 入迁移链 + fresh-install smoke。
- QUOTA-017/019/020/032 【延后-产品】分母口径统一、quality/homepage_qc 数据入口去留（019 seed 部分转迁移批）、指标分类词表统一（032 新增）。

**P3**
- ~~QUOTA-022 / 023~~ **已修（022 由共享层 `docs_urls` 承载并本轮对 8003 复验；023 以"同一自然月校验+拒绝跨月"关单）**。
- QUOTA-024 upsert 不再重置 is_deleted；QUOTA-025 分布按指标口径+补 PF010/PF014 模板；QUOTA-026 p90 None 显式语义；QUOTA-028 删冗余 HAVING；QUOTA-029 SELECT 补 cc_mcc_type。（均本单元）
- QUOTA-027/030 【未确认】待审计方澄清定位后复判。

> 附注：共享层修复（SHR-006/032/009 等）消除了"unused-arg 直接 500"和"事务内二次取池连接自锁"两类放大症状，quota 无任何一条完全由共享层根治；反而 QUOTA-001/002 的错误由显式 500 转为语法错/静默错值，须在 B5 本单元修复，防止带病进入后续批次。
>
> 结构变更纪律：本批 DDL 走新增尾巴脚本 `V5__metrics_direction_and_unique.sql`（已应用，`public.schema_migrations_quota` version=5），V1~V4 字节与校验和一字未动；`report_dept_id` 先 UPDATE 折算 NULL→0 再 MODIFY NOT NULL，顺序颠倒会让 MODIFY 直接失败。
