# quota 修复记录（2026-10-22 · B5 批）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ 551dec4（B2 之后）
范围：`services/quota/**`（后端 service/schema/sql/api + 前端 metrics/analytics 契约）+ quota 自身一条新尾巴迁移 `V5__metrics_direction_and_unique.sql`。**无跨服务越界**（022 的修法早已落在共享 `docs_urls`，本批只做归属服务的复验）

## 本轮切分与总体结论

- **Q1 部门域**：QUOTA-004 / 011 / 016 —— 三条同源于"科室 SQL 没有 org 归属、UPDATE 固定全列 SET、父子关系无环检测"。
- **Q2 指标域**：QUOTA-006 / 007 / 014 / 021 / 023 + 新登记 031（本轮 live 复验发现）+ 032（登记不修，延后-产品）—— 五条同源于"指标域接口契约从未被列支撑"：`direction` 在 PG 存档与 MySQL V1 里都不存在，"适中"判定是死代码；`report_dept_id` 可空使唯一键无从建立；DTO 缺列使前端弹窗恒空白。
- **Q3 医疗分析域**：QUOTA-001 / 002 / 003 / 005 + 新登记 033（登记不修，归 Q4）—— 四条同源于"`medical_analytics_service.py` 里同名函数被后定义覆盖 + 占位符编号手工累加"：生效的 `get_single_diseases` 只有一份参数化正确的实现的上半身，`args` 却 append 两次把 `LIMIT` 顶成字符串；`get_guokao` 的低风险正则与 `month_key` 抢同一个 `$1`。
- **Q4 口径 / 死数据 / P3 簇**：QUOTA-008 / 009 / 010 / 012 / 015 / 018 / 024 / 025 / 026 / 028 / 029 / 033 + live 复验新登记 034 —— 同源于"同一指标在两条代码路径上各写一份"：环比月与当期月各算、总览与方法链详情各算、单病种与国考各自解释 `keywords`、active/inactive 两分支各自拼期间谓词。修法是把来源收敛成一份片段常量 + 谓词同源，剩下三条（010 伪造趋势、024 跑批复活软删、028 恒真 HAVING）是死数据/噪音。
- 闸门：`.logs/qa/b5_verify.py`（live 打 8003 + pymysql 独立重算 + 探针回收）**42/42 PASS**、`.logs/qa/b5_q3_verify.py` **48/48 PASS**、`.logs/qa/b5_q4_verify.py` **100/100 PASS**；`qa-tests/unit` **93 passed**；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**；quota 前端 `vue-tsc --noEmit` **exit=0**。

---

## 一、Q1 部门域

### QUOTA-004 【P0】PUT /departments/{id} 部分更新必 500 ✅
- 根因：`DepartmentUpdate` 全字段 Optional，但 SQL 层是**固定全列 SET**（原 `DEPARTMENT_UPDATE`），服务把未提交的列直传 `None` → MySQL `Column 'dept_name' cannot be null`（1048）冒 500。
- 文件：`src/sql/departments.py:72-85` 新增 `build_update(dept_id, fields, org_id, operator_id)` 按请求出现的列动态拼 SET（可更新列顺序固定为 `DEPARTMENT_UPDATABLE`，同一组字段永远得到同一条 SQL）；原 `DEPARTMENT_UPDATE` 常量删除。`src/services/department_service.py:69-91` 用 `req.model_dump(exclude_unset=True)` 区分"没传"与"显式传 null"，并对 `DEPARTMENT_REQUIRED_FIELDS` 里的列显式 null → `ValidationError`（422），否则 1048 只是换个地方冒 500。
- 验证（live）：Q1-1 `PUT {"status":0}` → 200 且库内 `dept_name/category` 保持原值；Q1-2 只改 `contact_person` 其余列不动；Q1-3 空 body → 422「未提供任何要更新的字段」；Q1-4 `{"dept_name": null}` → 422「dept_name 不能为空」；Q1-13 本轮 15 次接口调用**无一次 500**。
- 附带核实（推翻台账的"联动脱敏"要求）：`services/quota/backend/src/core/exceptions.py` 是共享层 shim，脱敏条件在 `packages/shared-python/ywjg_common/exceptions.py:207 debug_effective = settings.app_debug and settings.app_env != "production"`。开发环境回显 MySQL 原文是既有设计（否则 1062/1048 无法定位），生产遮蔽由 B1b `qa-tests/unit/test_shared_exceptions.py` 覆盖 —— 故 QUOTA-004 的"泄漏 DB 错误"半不需在 quota 本地补 handler。

### QUOTA-011 【P1】父子成环无检测（A↔B 互指）✅
- 根因：原代码只挡 `parent_id == dept_id`。A↔B 互指能写进去，而 `_build_tree` 里环上节点既进不了根也挂不上父 → **整条子树从科室树里静默消失**（不是报错，是少数据）。
- 文件：`department_service.py:94-107 _assert_parent_valid`（写侧：自指 / 父不存在 / 父落在自身子树，子树用 `DEPARTMENT_SUBTREE` 递归 CTE 取，同 `($2 IS NULL OR org_id=$2 …)` 归属口径）；`:197-226 _promote_cycle_roots`（读侧保底：先从已知根 BFS 标可达，再在每个不可达分量里挑**最小 id** 断父链升为根——只断一条，避免同一节点既在根层又留在别人子树里被重复渲染，并 `logger.warning` 留痕）。
- 验证（live）：Q1-7 `PUT d1 {"parent_id": d2}`（d2 是 d1 的下级）→ 422「不能是自己的下级科室」且库内 `parent_id` 仍 NULL（未写入）；Q1-12 绕过接口用 SQL 造 A↔B 后 `GET /departments`：**树内节点数 6 = 库内有效科室数 6**（改前是 4<6）、两个环节点都在树里且其一出现在根层。

### QUOTA-016 【P2】get/update/delete 无 org_id 过滤（IDOR）✅
- 根因：`DEPARTMENT_ALL` 带 org 过滤，但 GET/UPDATE/SOFT_DELETE/SUBTREE/HAS_CHILDREN/SUMMARY 只认 `id` —— 任持本机构 token 者可跨机构读、改、删科室。
- 文件：归属谓词**内联进每条语句**而不是在 service 拼串（防止同一条件在 get/update/delete 三处口径漂移）：`sql/departments.py` GET(:34-40)/SUBTREE(:18-32)/HAS_CHILDREN(:46-50)/SOFT_DELETE(:91-97)/SUMMARY(:107-125)/build_update 的 WHERE 一律 `($n IS NULL OR org_id = $n OR org_id IS NULL)`；`api/v1/departments.py` 把 `user.org_id` 透传下去；服务侧 `_get_scoped`(:37-43) 作为存在性+归属的唯一前置。
- 验证（live）：Q1-8 插一条 `org_id=2` 的探针科室，用 org 1 的 admin token：GET/PUT/DELETE **全 404「科室不存在」**，库内 `is_deleted=0/status=1` 未被改动，`/departments/flat` 不含该科室；Q1-9 `/departments/summary` 同口径（只命中本机构探针）。
- ⚠ 本轮踩到并当场闭口的一处：`DEPARTMENT_SOFT_DELETE` 加 `$3` 归属谓词后，占位符与实参顺序被写成 `(SET updated_by=$2 ← org_id, WHERE org_id=$3 ← operator_id)`，`conn.execute(..., dept_id, org_id, operator_id)` 全部"用得上"所以 SHR-032 的未用实参告警也不会响 —— 结果是叶子科室删除返回**假 404**、`updated_by` 落进机构号。由 Q1-11（改前 FAIL：404 且 `is_deleted=0`）抓出，已改回 `$2=org_id / $3=operator_id` 并在常量上方写死实参顺序注释。这类"参数齐但语义错位"只能靠真库断言，静态检查看不见。

---

## 二、Q2 指标域

### 结构变更 V5（QUOTA-007 的 DDL 半不再拆给迁移批，本批同趟落）
`services/quota/backend/db/migration/V5__metrics_direction_and_unique.sql`（已应用：`public.schema_migrations_quota` version=5；V1~V4 字节与校验和一字未动 —— 改已应用脚本会直接把启动挡住）：
1. `t_quota_metric` 加 `direction VARCHAR(16) NULL`（`NULL=按编码推断`，存量行为不变）；
2. `t_quota_metric_data.report_dept_id`：先 `UPDATE … = 0 WHERE IS NULL` 折算，再 `MODIFY … NOT NULL DEFAULT 0`——**顺序不能反**，带着 NULL 收紧直接失败；根因是 MySQL 唯一键不含 NULL，全院口径必须是值而不是 NULL；
3. 按 `(metric_id, report_dept_id, report_period)` 去重保留 `MAX(id)`，再建 `uk_metric_data_metric_dept_period`。
- 验证：`information_schema` 复核 `direction varchar(16) YES NULL`、`report_dept_id IS_NULLABLE=NO DEFAULT=0`、`uk_metric_data_metric_dept_period NON_UNIQUE=0`；迁移前 20 行数据迁移后仍在（除重复合并）。三段 DDL 各写成**单行字符串字面量**，不依赖 MySQL 相邻字面量拼接。
- 文档同趟刷新：`docs/数据库结构说明.md` 用 `tools/mysql-migration/gen_schema_doc.py --inplace` 重生成（+16/-14 行，含本批 direction/NOT NULL 两行，另带出两处**既有文档漂移**：`admin.t_admin_new_tech.org_id`、`quota.t_quota_qc_data.dept_id` 的哨兵定义——库里早已是 NOT NULL DEFAULT 0，文档还写可空）；`docs/服务架构全景图.md:312` 索引数 482→486 并注明口径（622 STATISTICS 行 − 136 主键）与本批新增 1 个唯一键。

### QUOTA-007 【P1】指标数据同键可重复插入 ✅
- 文件：`src/services/metrics_service.py:225-268 create_metric_data` 改 `INSERT … ON DUPLICATE KEY UPDATE actual_value/data_source/remark/updated_by/updated_at, is_deleted=0, id=LAST_INSERT_ID(id)`（`LAST_INSERT_ID(id)` 让覆盖与首插都返回同一个 data_id，否则前端拿到 0）；看板 `get_dashboard`(:396-494) 的 `ROW_NUMBER() OVER (PARTITION BY metric_id ORDER BY report_period DESC, id DESC)` 补 tie-break。
- 验证（live）：Q2-9 不传科室 → 库内 `report_dept_id=0`、`report_period='202607'`；Q2-10 同键二次录入 → **行数=1**、id 与首次相同、值被覆盖成 7.5；Q2-25 软删后重新录入 → 原行 `is_deleted=0` 复活而不是插新行；Q2-24 连续两次看板返回 JSON 逐字节相同（取值确定，无同键随机命中）。

### QUOTA-006 【P1】targets 不传 dept_id 必 500 ✅
- 文件：`metrics_service.py:322-352 create_target` 落 `req.dept_id if req.dept_id is not None else ALL_DEPT_ID`（:36 `ALL_DEPT_ID = 0`，与 `t_quota_qc_data.dept_id`/consume 的既有全院口径对齐）；出口三处（`list_targets` :310-311、`list_metric_data`、`_get_dept_name` :568-576）统一 `r["report_dept_id"] or None` + `dept_name or "全院"`。
- 验证（live）：Q2-13 不传科室 POST `/metrics/targets` → 200（改前 `1048 Column 'report_dept_id' cannot be null` 冒 500），库内 `report_dept_id=0`；Q2-14 同年重复提交走唯一键覆盖，`updated_by=9002` 落审计人；Q2-26/27 列表出口 0→`dept_id=null`/`dept_name=全院`、`?dept_id=0` 过滤条数与真表计数一致；Q2-28 数据列表同口径。

### QUOTA-014 【P2】create/update metric 丢弃 direction/description/data_source ✅
- 根因不是"忘了写列"，而是**契约从未有列**：PG 存档与 V1 都没有 `direction`，`_eval_status` 的"适中"分支是不可达死代码。
- 文件：schema `src/schemas/metrics.py:17-46`（`Direction = Literal[三值]`，`MetricCreate.direction` 必填、`MetricUpdate` 扩到 11 个可更新字段）；服务 `metrics_service.py:39-51 _METRIC_COLUMNS` 白名单 + `:127-145 build_metric_update` 动态 SET + `:101-125 create_metric` 落 definition/calculation_formula/data_source/direction；`:496-505 _direction(stored, metric_code)` 优先库存值、NULL 才回落 `:507-519 _infer_direction`（启发式函数体**逐字保留**，避免存量指标的判定漂移）；顺带删除零引用的 `src/sql/metrics.py`（239 行，`git rm`，全仓含 docs/tests 无 importer）。
- 验证（live）：Q2-1 四字段全部落库（未提交的 weight/refresh_cycle 取 DDL 默认 1.000000/monthly）；Q2-2 `direction="随便"` → 422 且 `data.errors[]` 定位到 `direction`、坏数据未落库；Q2-5 只改 direction 时 definition/name/data_source 保持；Q2-6 配置级 `target_value/warning_low/warning_high` 终于可更新（改前 `COALESCE($5-$7)` 恒传 None）；Q2-4 存量 `SEED_M01`（列值 NULL）仍走编码推断，不外野值。

### QUOTA-021 【P2】配置列表 DTO 缺三字段 ✅
- 取舍：**补契约**而不是前端删字段——`definition/calculation_formula/data_source` 是已入库的业务信息，列表页编辑弹窗需要回显。
- 文件：`metrics_service.py:54-60 _METRIC_SELECT_COLUMNS` + `:77-99 _metric_dto`，`list_metrics` 与单条返回同一套 DTO；死函数 `get_metric`（无路由、无调用方）删除。前端 `frontend/src/api/metrics.ts` 的 `MetricConfig` 声明 `direction`、`MetricUpdateReq` 补 `data_source`；`frontend/src/views/MetricsConfig.vue` 导向项加 `prop="direction"` + 必填规则，`handleEdit` 从列表 DTO 回填 direction/definition/data_source（改前恒置空 → 弹窗看不到已配置的导向与说明），提交时带上 `data_source`。
- 验证：Q2-3 列表返回含 definition/calculation_formula/data_source/direction/created_at/updated_at 且 `direction` 取库存值；`vue-tsc --noEmit` exit=0。

### QUOTA-023 【P3】create 忽略 period_end ✅（以"同一自然月校验"关单）
- 口径决定：`report_period` 是自然月粒度且已进唯一键，**不新增 period_start/end 两列**（会与唯一键口径打架、且区间级录入属产品增强）。改为显式拒绝不一致的输入：`create_metric_data` 比 `req.period_end.strftime("%Y%m") != period_str` → 422「需落在同一自然月，跨月请分月录入」；`MetricDataCreate` 文档串同步改写。
- 验证（live）：Q2-11 `2026-07-01 ~ 2026-08-31` → 422 且**行数仍=1**（改前静默按 period_start 截断成 202607 落库，等于替用户编造区间）；Q2-9 正常同月录入不受影响。

### QUOTA-031 【P1】PUT /metrics/targets/{id} 必 500（本轮 live 基线新发现）✅
- 根因：`update_target` 读 `req.passing_threshold / req.excellent_threshold`（**列名**），而 `MetricTargetUpdate` 的字段是 `warning_low / warning_high`（**入参名**）→ `'MetricTargetUpdate' object has no attribute 'passing_threshold'`。基线阶段该接口 100% 500，被同批 006 的 500 掩盖，静态台账未收录。
- 文件：`metrics_service.py:354-377` 入参按 schema、列名按 DDL，注释点破这层两套口径映射。
- 验证（live）：Q2-15 `PUT {target_value:5.5, warning_low:7.0}` → 200，库内 `passing_threshold=7.0`、未提交的 `excellent_threshold` 保持 2.5、`target_value=5.5`。

### QUOTA-032 【P2】指标分类词表三处不一致（登记，延后-产品）
- 实测：`SELECT metric_group, COUNT(*) FROM quota.t_quota_metric WHERE is_deleted=0 GROUP BY 1` → 合理用药/学科能力/手术管理/病案质量/运行效率（5 类各 1 条）；而后端 `metrics_service.py:21-28 CATEGORY_LABELS` 与前端 `MetricsConfig.vue CATEGORIES` 都是 效率/质量/安全/药事/护理/服务 —— **两套词表零交集**。后果不是报错而是功能恒空：`category_name` 走 `.get(k, k)` 兜底回显原值，Tab 计数与 `?category=` 筛选恒 0 命中；`MetricCreate.category` 仍是自由文本，新建指标只会继续加大分裂。
- 未修原因：统一词表（换种子 / 换常量 / 改字典表 `dict_item`）是产品口径决策，且动种子数据属迁移批。本轮不改数据、不擅自换词表。

### QUOTA-022 【P3】/docs 与 /openapi.json 无认证 ✅（共享层承载，本批复验）
- 现状：`services/quota/backend/src/main.py:79 FastAPI(..., **docs_urls(settings.app_env))`，唯一权威 `ywjg_common/config.py docs_urls()` 只对 `_DEV_ENVS` 放行。
- 验证（live，按 B2 同法对 quota 自身）：`APP_ENV=production APP_DEBUG=false` 起临时实例 :8009 → `/docs` 404、`/openapi.json` 404、`/redoc` 404，同时 `/health` 200、`/api/v1/quota/metrics/config` 未带 token 401（只注销文档、服务与路由表完好）；开发实例 8003 三件套仍 200。临时实例验毕已终止（8009 无监听，8003 health 200）。

---

## 三、Q3 医疗分析域（单病种 / 国考 / 病案导出）

### 前置：本域缺陷必须灌数据才可见

`drg` 库事实表原本为空，QUOTA-001/002/005 的空表现象是"200 + 空集"，静态读代码只能判定、无法证明修法正确。故 Q3 先建探针库 `.logs/qa/b5_q3_lib.py`（gitignored）：`drg.t_drg_mr` 10 行（id 950001-950011、月份 2024-01/2024-02、科室 QA_B5_D1/D2、`离院方式='5'` 造 3 例死亡）、`drg.t_drg_single_disease` 5 条（SD01 keywords=`心肌梗死,STEMI` 双词、SD02 肺炎、SD03 髋关节置换=零病例、SD04 阑尾炎、SD05 白内障）、`drg.t_drg_perf_ind` 3 条国考定义（QA_B5_N004/N010/N014 ↔ PF004/PF010/PF014）。改前基线先跑一遍存 `.logs/qa/tmp/b5_q3_before.md`（四条缺陷全部复现），改后跑 `.logs/qa/b5_q3_verify.py`。两个坑记档：`drg.medical_record_fact`/`v_drg_mr_wide` 是**视图**，写它报 1288，探针必须写基表 `t_drg_mr`；应用连接带 `PIPES_AS_CONCAT`（`packages/shared-python/ywjg_common/database.py:63-64` 的 init_command），服务里 `'%' || x || '%'` 是**有效写法**不是 PG 残留，而 harness 的 pymysql 会话没有该模式，重算一律自己用 `CONCAT()`/Python `in` 拼。

### QUOTA-001 + QUOTA-005 【P0/P1】单病种列表：500 + 三个筛选参数全失效 ✅

- 根因（两处叠加）：①文件里 `get_single_diseases` **定义了两遍**（:975-1109 参数化完整的旧版被 :1559 生效版覆盖，Python 后定义生效），生效版里 `args.append(system_name)` 执行了两次，导致主查询 `LIMIT $2` 绑到 `'内科'` → MySQL 1064 冒 500；②`keyword` 是零引用形参、`show_only_with_cases` 与前端 `SingleDisease.vue:190` 发的 `only_with_cases` 名字断裂、`only_with_cases` 在**分页之后**用 Python 过滤（原 :1638-1640）→ total 与页内容口径打架。
- 文件：`src/services/medical_analytics_service.py` 删除被覆盖的死实现与其孤儿段头/零引用常量 `SYSTEM_CATEGORIES`、删除零引用的 `get_records_export`（全仓 0 处 import），文件 2381 → 2148 行；生效版重写为 `:1314-1412`，**一个 args/idx 累加器同时喂 total 与分页查询**，`LIMIT ${idx} OFFSET ${idx+1}` 按最终参数长度编号，total 用 `SELECT COUNT(*) FROM ({agg_sql}) q`；keyword 按逗号拆词、每词一个占位符下推 `(sd.disease_name LIKE $n OR sd.keywords LIKE $n)`；`only_with_cases` → SQL 层 `HAVING case_count > 0`；排序走白名单常量 `SINGLE_DISEASE_SORTS`(:1306-1312，值为可直接进 ORDER BY 的表达式，`death_rate` 用 `death_count/NULLIF(case_count,0)` 原值排序，与返回的百分比单调等价）。路由侧 `api/v1/medical_analytics.py:159` 参数改名 `only_with_cases`（:164 位置传参）。
- 验证（live，`.logs/qa/b5_q3_verify.py` A1-A19）：A4 `?system_name=QA_B5_内科系统` → **200**（改前 500 且响应体回显 1064 原文）、A5 过滤后 codes=['QA_B5_SD01','QA_B5_SD02'] total=2；A6 `page=1/2&page_size=1` 两页互斥且并集=全量（p1=[SD01] p2=[SD02]）；A7 越界页 200 + 空 items + total 保持 5；A8 `keyword=肺炎` total=1（改前 keyword 无效 → 5）、A9 逗号多词 OR total=2、A10 keyword 命中目录 `keywords` 列而非仅病种名；A11 前端参数名 `only_with_cases=true` → total=4（零病例的 SD03 被排除）、A12 `only_with_cases=true&page_size=2` → total=4 而 n_items=2（**改前 total=2=页长度**，即后置过滤污染总数）、A13 false 时零病例病种仍在；A14 `sort=avg_los` 实序 [9.0, 6.3, 3.5, 1.0, None]、A15 `sort=death_rate` [50.0, 50.0, 25.0, 0.0, 0.0]（改前 ORDER BY 硬编码 case_count）；A16 非法 sort 参数不 500；A17 systems 分组计数与真表 GROUP BY 逐元组相等；A2 五字段聚合值与 pymysql 独立重算**逐条相等**（含 A3 双词 SD01 命中 4 例这条非空断言）；A18 跨端点自洽——SD01 详情月度趋势合计 4 例/1 死 = 列表 case_count/death_count；A19 不存在的病种 → 404。
- 静态闸门：D1 函数全文只定义一次（`count == 1`）、D2 死符号 `get_records_export`/`SYSTEM_CATEGORIES` 零残留、D3 无重复 append、D4/D8 前后端参数名两侧同名、D9 本轮 35 次调用**无一次 5xx**。

### QUOTA-002 【P0】国考 PF014 低风险死亡率恒 0（`month_key` 与正则共用 `$1`）✅

- 根因：`get_guokao` 的 where 子句用 `$1` 绑 `month_key`，低风险 `REGEXP $1` **又引用了同一个 `$1`**，实参 `[LOW_RISK_KEYWORDS, month_key]` 两个都被引用 → 共享层 SHR-032 的"未使用实参"闸门**不会触发**（它只对未引用编号告警），表现是 PF014 按 `month_key='<关键词正则>'` 过滤，恒 0 行。审计时记的是"必 500"，500 半已被共享层降级消掉，**剩下的静默错值更危险**（接口 200、数字看着像真值）。
- 文件：`medical_analytics_service.py:747-757`——正则自己占最后一个编号：`low_risk_args = [*args, LOW_RISK_KEYWORDS]`、`low_risk_ph = f"${len(low_risk_args)}"`，并在注释里点破"共用编号不会报错，只会静默错值"这条 SHR-032 的盲区。
- 验证（live，B1-B5）：PF014 全年 **25.0**（低风险 4 例中 1 死）、2024-01 **33.33**（3 例 1 死）、2024-02 **0.0**（1 例 0 死），三个月与 pymysql 独立重算逐值相等；**改前基线同探针为 25.0 / 0.0 / 0.0**（分月恒 0，见 `b5_q3_before.md` 第 4 节）；B2 断言分月不再恒 0 且有非零月；B5 空月份 200 且口径为 0（不是 null、不是 500）。ROUND 口径：MySQL 对 DECIMAL 是 half-up、Python `round()` 是银行家舍入（6.25 → 6.3 vs 6.2），重算必须走 `Decimal.quantize(..., ROUND_HALF_UP)`，否则会把正确实现判成 FAIL。

### QUOTA-003 【P0】病案导出契约不匹配 + 失败静默 ✅

- 根因：后端 `/records/export` 返回 `success({"total","items"})`，前端 `medicalAnalytics.ts:389` 声明并消费的是**裸数组**（直接把响应交给 exportToCsv 并读 `data.length`）→ 导出永远为空，且 `MedicalRecords.vue` 的 `catch {}` 把任何异常也吞掉，用户点了"导出"没有任何反馈。
- 文件：后端 `api/v1/medical_analytics.py:212-232` 改 `return success(items)`（裸数组契约，注释说明为何不能包装）；`/indicator-reports/export`(:302-310) **故意保持** `{total,items}`——它的前端声明的就是这个形状，统一改成裸数组反而会打坏另一个页面。前端 `views/analytics/MedicalRecords.vue:224-269` 补两条出口：`:238` 空结果 `ElMessage.warning('当前筛选条件下没有可导出的记录')`、`:265-268` 原 `catch {}` → `ElMessage.error('导出失败：…')`（拦截器只对非 2xx 提示，响应结构异常/CSV 生成本身失败必须在调用点说出口）。
- 验证（live，C1-C8）：C1 响应是 list（改前 dict）；C2 该月导出 8 行 = 真表 2024-01 的 8 行；C3 无筛选 10 行 = 全量；C4 `dept_code=QA_B5_D1` 过滤 5=5；C5 `keyword=肺炎` 命中 2=2（首版用 `QA_B5_肺炎` 两侧都 0，属空集恒真，已改成非空断言并加 C5b"零命中返回空数组而非 null"）；C6 首行字段齐备（id/patient_no/dept_name/dx_code/dx_name/los_days/total_cost/self_pay/discharge_way/discharge_date/gender/age/pay_way/admission_way/record_quality 全在）且 dx 前缀为探针；C7 同一筛选下分页 `total` == 导出 `len` == 真表数；C8 `/indicator-reports/export` 仍 `{total,items}`（未被本批打扰）。
- 诚实标注：前端 toast 只经 `vue-tsc --noEmit`（exit=0）+ 静态闸门 D6/D7（catch 里有出口、空结果有提示）验证，**没有做浏览器点击流**（与 Q2 前端字段回填同一验收口径）。

### QUOTA-033 【P2】国考 PF010 与单病种 keywords 口径分裂（登记，归 Q4）

- 现象：同一个 `t_drg_single_disease.keywords`（逗号多词）在两处解释不同——单病种列表/详情用 `JSON_TABLE(CONCAT('["', REPLACE(keywords,',','","'), '"]'))` 拆词逐词 LIKE（:1363-1369、:1432、:1460、:1483），国考 PF010 的 EXISTS 把**整串**当模式（:771-775 `f.dx_name LIKE '%' || sd.keywords || '%'`）→ 多词病种永不命中、整批不进分母。
- 实测（同一批探针）：列表口径命中 9 例（含 SD01 4 例），PF010 分母只有 5 例 → PF010 全年 = 60.0（2/5 死亡），按列表口径应 ≈66.7（3/9）。harness B3 用**现状口径**重算仍 PASS，说明这是口径选择而非实现 bug，故登记不擅改：统一到拆词（推荐，写法现成、改动局部）还是统一到整串（则须把列表侧改回）属产品口径，归 Q4 处理。
- **Q4 已按拆词口径收口**（见第四节 QUOTA-025+033），本条记的是当时的判定过程与实测差；行号以 `status/quota.md` 的终值为准。

> 行号口径：本节（Q3）的 file:line 是当时快照；Q4 在同一文件加了说明注释后，`medical_analytics_service.py` 后续行号整体 +2 左右。终值一律以 `status/quota.md` 逐条表为准，勿按本节行号跳读。

---

## 四、Q4 口径 / 死数据 / P3 簇（2026-10-23）

范围：QUOTA-008 / 009 / 010 / 012 / 015 / 018 / 024 / 025 / 026 / 028 / 029 / 033 + live 复验新登记 **034**（022 由共享层 `docs_urls` 承载，本批只做 quota 侧复验）。**无结构变更**（迁移历史仍 `public.schema_migrations_quota` version=5）。探针沿用 Q3 的 `.logs/qa/b5_q3_lib.py` 与 `QA_B5_`/`qa_b5_` 前缀，另加 Q4 段 id 950012-950020、科室 `QA_B5_Q4*`、`t_drg_cn_drg/cn_drg_weight/cn_catalog/grp/hqms` 与 `t_quota_rec_qc` 探针。harness：`.logs/qa/b5_q4_verify.py`，**100/100 PASS**（A 12 / B 8 / C 21 / D 11 / E 11 / F 16 / G 5 / H 11 / 回收 Z 4；84 次真实调用无 5xx）。

### QUOTA-008 + QUOTA-018 【P1/P2】费用控制上期映射 + 多分项费用 NULL 连带剔除 ✅

- 根因：①`prev_month` 用 `dt - timedelta(days=30)`，1 月 31 日 → 1 月 1 日，"上月"落在**同一个月**，环比恒 0；②平均材料/药品费写 `AVG(fee_22 + fee_23)`，MySQL 里 `NULL + 数` = NULL → 只录了 22 没录 23 的病例**整例被 AVG 剔除**，同时空串 `''` 不过数值 REGEXP 也变 NULL。两类都是"少算分母"的静默错数。
- 文件：`medical_analytics_service.py:1923` 改 `(cur_dt.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")`（月初回退一天必落上一自然月），current/previous 两侧七个指标统一走 `_calc_period_stats`(:1843-1847)，不再各抄一份模板；口径片段三件套 `:187 _mr_num`（单列清洗，空串/NULL/中文占位→NULL）、`:198 _mr_comp_sum`（分项 `COALESCE(...,0)` 相加，缺项按 0 计入）、`:200 _mr_avg`（"任一分项有值即计入该病例"的平均），`_MATERIAL_COLS/_DRUG_COLS`(:206-207) 为唯一分项来源。HQMS(:2258-2265) 的 avg_drug/avg_material 同法，药占比/耗材占比统一 `SUM(分项)/SUM(总费用)`，不再 avg/avg 与 sum/sum 混用。
- 验证（live，A 组 12 + B 组 8）：A1-A4 逐指标 current/previous/mom 三值 = `drg.t_drg_mr` + `t_drg_fee` 独立重算；**A3/A4 是判别性断言**——探针 950001 只有 22、950014 只有 23、950016 两项都空串，新口径平均耗材费 **5000.0**，旧 `AVG(22+23)` 得 **1000.0**，两个数不相等才能证明改动生效；A7 无数据月不报错且口径为 0；A8 不传期间走默认月；B2 HQMS 六个分项逐值=按 `t_drg_fee` 独立透视重算；B3 断言与旧 `AVG(13+14+15)` **不相等**；A8 空月与 B 组占比同为重算值。

### QUOTA-009 + QUOTA-026 【P1/P3】quality alerts 后置过滤 + P90 全表口径 + 阈值 None 静默 0 ✅

- 根因：①`alert_type` 在**分页之后**用 Python `continue` 筛，total 不含该条件 → 页内容比 total 少、翻页错乱；②P90 阈值子查询扫全表，与主查询的月份/科室范围无关，"高费用"判据随范围变化时纹丝不动；③`trends` 的高费用判据只写 `total_cost > $1`，阈值取不到（该期无数据）时绑 NULL，`NULL > NULL` 既非真也非假 → CASE 落 ELSE，**high_cost 显示 0 而不是"无阈值"**。
- 文件：`get_quality_alerts`(:1262-1378) 三段下推——`:1321` 起 alert_type 判据进 WHERE、total 与明细共用同一 `where_clauses`、`:1294` `p90_scope = "".join(f" AND {c}" for c in where_clauses[1:])` 让 P90 与主查询同范围同实参(:1300)；`:1312` `if p90_threshold is None` 显式守卫；阈值在 summary(:1252)/alerts(:1377)/trends(:1427) 三处如实回显，空集为 null。`get_quality_trends`(:1402) 改 `CASE WHEN $1 IS NOT NULL AND total_cost IS NOT NULL AND total_cost > $1`。
- 验证（live，C 组 21）：C1 三个范围（全院/月/科室）的 summary 计数与阈值逐一=重算；C4 十组 `alert_type × 月份/科室` 的 total 与 id 集合=真表重算；C5 保留 `all`=全部病例的原语义（改前注释即"始终返回全部病例"，未借修 bug 偷换口径）；C6 逐页条数相加=total；C7 每条 item 都 > 阈值且响应带阈值（**scoped P90=70000 vs 全表=45000**，两个数不同才证明范围真的下推了）；C8 趋势五条序列含 high_cost 与逐月重算相等且带阈值字段；空月 2099-01 返回 null 阈值 + 0 计数而非伪 0。闸门 H2（函数体内 `continue`=0）、H3（p90 引用 2 处共享实参）、H4（三处回显）。

### QUOTA-025 + QUOTA-033 【P3/P2】国考详情方法链分叉 + keywords 口径分裂 ✅

- 根因：①`get_guokao_detail` 的 monthly 与 dept_distribution 各自手抄一份聚合列，detail 那份缺 `low_risk_death_rate`/`single_disease_rate` 两个分支 → PF010/PF014 的 monthly **恒 null**；科室分布用整表 `COUNT(*) GROUP BY dept`，与任何指标的分母都无关；②`t_drg_single_disease.keywords` 是逗号多词，单病种列表/详情用 JSON_TABLE 拆词逐词 LIKE，而国考 PF010 的 EXISTS 把**整串**当 LIKE 模式 → `心肌梗死,STEMI` 这类目录项永远 0 命中、整批不进分母。
- 文件：`_GUOKAO_AGG_COLUMNS`(:801-816) 与 `_guokao_value`(:754) 成为总览/详情**唯一**方法链来源（monthly :1024-1037、dept_distribution :1039-1058）；新增命中判据片段 `_SD_HIT`(:153-161)，国考侧三处引用（:814/:815 的 sd_total/sd_deaths、:903 的单病种分母），整串写法全文清除（闸门 H8：`_SD_HIT` 引用 4 处）。**口径选择记入注释**(:147-152)：单病种列表/详情从目录出发 LEFT JOIN 病例，国考从病例出发算分母，方向相反所以不共用同一个 Python 常量，**共用的是同一条拆词规则（逗号分隔 + TRIM + LIKE），三处必须同步改**——这就是 QUOTA-033 的病灶。
- 验证（live，D 组 11）：D1 PF004/PF014/PF010 逐月值=独立重算且非空（PF010 2024-01=57.14 / 02=100.0 / 03=75.0）；D2 科室分布 count = 该指标自己的分母（PF004 8/7、PF014 5/2、PF010 7/6，三组互不相同，证明不再是全量 15 例）；D3 详情 monthly 与总览 `/guokao` 跨端点逐月一致；**D4 是本批判别性最强的一条**：同批探针整串口径命中 8 例 vs 拆词 13 例，接口 2024-02=100.0 与拆词重算相等；D5 `QA_B5_STEMI`（诊断名只含第二关键词）确实进了 PF010 分母。
- **诚实登记：这是一次有意的行为变更**。PF010 分母与数值随口径改变而改变（全年 8 例→9 例、60.0%→66.67%），Q3 harness 的 `sd_expected_guokao()` 已同步改为拆词口径后 Q3 **48/48** 复跑通过。选拆词的理由：既有目录数据就是逗号分隔多关键词，整串匹配让这类条目永远漏计，是错数而不是另一种合理口径。

### QUOTA-029 + QUOTA-034 【P3/P2】drg-structure 的 disease_type 恒空 + 期间不过滤 ✅

- 根因：①`disease_type` 取自 `cc_mcc_type` 却没进 SELECT，恒为 ""；而它原来 JOIN 的 `t_drg_cn_catalog` 只为拿 `mdc_name`，该表唯一键含 `manual_version` → 同一 drg_code 跨版本成倍复制行，INNER JOIN 又让目录缺失的在组 DRG **整行消失**；②（034，灌 Q4 探针时暴露）两个分支都不带 `analysis_period` 条件，`?month_key=` 只回显在 period 字段上，`t_drg_group` 逐期存快照 → 同一 DRG 返回多行。
- 文件：`get_drg_structure_report`(:1992) active 分支 `LEFT JOIN drg.t_drg_cn_drg d`(:2024) + SELECT `d.cc_mcc_type`(:2025)，inactive 同样带(:2047)，DTO :2079 `disease_type` 不再恒 ""；换表根因写进 :2014-2017；期间谓词 `period_pred`(:2008) 与 `d_period_pred`(:2042) **同源**，占位符编号按实参个数现算，`LIMIT/OFFSET` 不再是写死的 `$2/$3`。
- 验证（live，E 组 11）：E3 disease_type 与目录 `cc_mcc_type` 逐值相等（QA_B5_E1=MCC / QA_B5_E2=CC）；**E4 判别性**：`t_drg_cn_catalog` 真实 0 行时 active 仍返回 2 行（改前 INNER JOIN → 恒空）；E2 按期过滤后 total 与 codes=重算（2024-01=E1+E2 / 2024-02=E1+E3）；E5/E5b 分页 total 与页长解耦、逐页互斥且拼起来=全量；E6 inactive 随期间变化（全部=E4；2024-01=E3+E4；2024-02=E2+E4）；E1 如实记录"不传期间=返回全部期间快照"的现状语义。闸门 H6（函数体代码行内 0 处目录表引用）、H7（两分支谓词各 1 处定义）。

### QUOTA-012 + QUOTA-015 【P1/P2】record_qc 科室归属口径 + qc_date 入参校验 ✅

- 根因：①计数不 JOIN、明细 INNER JOIN `public.department` → 科室被软删（或历史悬空 ID）的记录算进 total 却永远不出现在 items，实测"共 3 条、翻完只有 1 条"；写侧对 `department_id` 无任何存在性校验，可随意写进悬空归属；②`qc_date` 是裸 str，`'2026-13-45'` 一路走到 INSERT 撞 MySQL 1292 冒 500 并把库内原文透出。
- 文件：`record_qc_service.py:190` 计数保持不 JOIN、`:225` 明细改 `LEFT JOIN \`public\`.\`department\` d … AND d.is_deleted = 0`（科室名留空但记录可见）；`:19-26` 新增 `_DEPARTMENT_EXISTS`/`_ensure_department_exists`（带 `is_deleted=0`），create :262、update :318 各前置一次；`api/v1/record_qc.py:33/:56` 两侧 `department_id` 加 `ge=1` 堵住 0/负数绕过；`:19-30 _qc_date_or_raise()` 按声明格式 `strptime` 判定，`CaseCreate`(:47)/`CaseUpdate`(:70) 各挂一个 `field_validator("qc_date")`（Update 侧 None 直通，部分更新不受影响）。
- 验证（live，F 组 16）：F1 total=3=明细（改前 3 vs 1）；F2 空科室名 2 条 + 有效科室 1 条；F5/F6 不存在(900123)与软删科室 POST 均 422「科室不存在」且库内探针行数仍=3；F7 合法科室仍 200（校验没把正常写入拦死）；F9/F10 PUT 悬空/软删 422 且同请求内的 score **未部分生效**；F11 三种非法 `qc_date`（`2026-13-45`/`abc`/`2024-02-30`，末条专挑"格式对但日历不存在"）→ 422 + `errors[].field="qc_date"` + 响应体不含 `1292/incorrect datetime/truncated/pymysql/INSERT INTO` 任一关键词 + 库内探针行 0；F12 PUT 非法值 422 且库内保持 `2024-01-15`；F14 删除写入门探针后回到 3 条基线。闸门 H11（校验定义 1 + create/update 各调用 1 次）。
- 关于"泄漏 DB 错误"半：核实为**不需要改**——`core/exceptions.py` 是共享层 shim，脱敏在 `ywjg_common/exceptions.py` 按 `app_debug and app_env != "production"` 生效，开发环境回显原文是既有设计（否则无法定位 1062/1048），生产行为由 B1b 的 `test_shared_exceptions.py` 覆盖。

### QUOTA-010 【P1】删除硬编码模拟历史趋势 ✅

- 判断：不是"加演示标注"，而是**删除**。三级公立医院绩效考核数据对外报送，按 `base_score` 递减编造的 4 期走势（score-5/-3/-1、rank+200/+120/+50）是错数，标"演示"仍然出现在同一个响应字段里，下游无从分辨。
- 文件：`assessment_service.py:90-116 get_indicator` 删除伪造数组，只回显 `t_quota_ph_score` 当期实分，:110-115 留注释说明真实历史只能来自逐期落库；前端 `api/assessment.ts` 的 `history` 字段声明同步删除（无消费方，不留死字段）。
- 验证（live，G 组 5）：G1 六指标详情可取；G2 六个响应 0 处 `history`；G3 逐值=库（73.8/83.1/1802），如实回显而不是补 0；G4 静态断言伪造数组与"模拟历史趋势"注释各 0 处残留；G5 前端契约同步。

### QUOTA-024 【P3】跑批 upsert 复活软删行 ✅（**静态闭口，如实登记**）

- 文件：`sql/consume.py:143`（`upsert_monthly_metrics`）与 :169（`upsert_doc_counts`）两条 `ON DUPLICATE KEY UPDATE` 去掉 `is_deleted=0`，只更新数值列；:145-146/:171 注释写明"软删是人为决定，跑批只更新数值、不改删除位"；:107 是水位表 `t_quota_consume_state` 的 upsert，本就无删除位。闸门 H9 断言"SQL upsert 子句 3 处（散文提及 1 处）、重置删除位 0 处"。
- **无 live 复验**：跑批链路需要 `datafront.ods_ba_index/ods_mr_doc` 有数并触发 `quota_qc_batch`，属 B7/B8 的 ETL 面。台账与 ARGUS 均按"静态闭口"标注，真库断言（软删行跑批后仍 `is_deleted=1`）挂 B7/B8 补。

### QUOTA-028 【P3】删除 HQMS 恒真 HAVING ✅

- 文件：`get_hqms_single_disease_report`(:2177) 尾部 `HAVING COUNT(*) > 0` 删除——GROUP BY 出来的组必非空，恒真条件只让读者误以为它在筛什么。全文复扫 HAVING 仅剩两处**有语义**的：:1484 单病种 `HAVING case_count > 0`（`only_with_cases` 的真实实现）与 :1456 的说明文字。
- 验证：live B5 断言 HQMS 结果集与去掉 HAVING 的重算行数一致（探针里刻意含"规则命中但病例数为 0"的目录项，改前改后都不该被它影响——用这条证明删的是噪音不是口径）。

### QUOTA-022 【P3】quota 侧 docs 复验 ✅（修法在共享层 B2）

- `services/quota/backend/src/main.py:79` 用 `**docs_urls(settings.app_env)`；本批按 B2 同法对 **quota 自身**复验：`APP_ENV=production APP_DEBUG=false` 起临时实例 :8009 → `/docs`、`/openapi.json`、`/redoc` 全 404，而 `/health` 200、`/api/v1/quota/metrics/config` 未带 token 仍 401（只注销文档，服务与路由表完好）；开发实例 8003 三件套仍 200。

### 本批踩到的两类"假信号"（闸门自引入，全部是断言侧返工，不是代码问题）

1. **静态字符串闸门必须去注释后再匹配**。修 bug 时习惯在源码注释里原样引用改前写法（"改前用 `dt - timedelta(days=30)`"），于是整文件 `in` 匹配把"注释提到旧写法"判成"旧写法还在"——本批 H1/H6/H9 三条首版全因此假 FAIL。返工方式：harness 加 `code_only()` 剔除 `#`/`--` 开头行；H9 还要按"赋值/子句形态"过滤，因为 `sql/consume.py:121` 的 docstring 里那句"幂等：…ON DUPLICATE KEY UPDATE 覆盖"是散文不是 SQL。
2. **`schema_check.py` 不剥注释**，所以代码注释里写裸表名会被判成跨库违规 ERROR。本批 `record_qc_service.py:17/:186` 的 QUOTA-012 说明注释写了 `JOIN department` → ERROR=2（自引入假阳性）。决策是**不放宽闸门**，把注释里的表名限定全（`` `public`.`department` ``），复跑得 ERROR=0 / KNOWN-VIOLATION=5 / WARN=0。
3. 顺带一次台账失真：`_SD_HIT` 的头注释原写"单病种列表/详情/国考 PF010 共用本片段"，实际列表/详情是**方向相反的内联写法**，不共用同一常量。注释重写后同文件后续行号整体 +2，本批所有 file:line 引用重新 grep 过一遍。教训：**台账里的行号必须在最后一批代码改动之后再核对**，否则证据指向的不是被验的代码。
4. E5 首版用"不传期间的 active 全量"验分页互斥，而跨期快照合法地会让同一 `drg_code` 出现两次 → 假 FAIL。互斥性只在**同一期间内**成立，改为 `month_key=2024-01` 分页并另加 E5b 记录不传期间的现状 total。

## 五、总验证账

| 项 | 结果 |
|---|---|
| `.logs/qa/b5_verify.py`（live 8003 + 真表独立重算 + 探针回收） | **42/42 PASS**（Q1 13 项 + Q2 28 项 + 回收 1 项；Q3 改完后回归重跑仍 42/42） |
| `.logs/qa/b5_q3_verify.py`（Q3：单病种/国考/导出） | **48/48 PASS**（A 组 19 + B 组 8 + C 组 9 + D 组 10，D9/D10 为全局闸门）；**Q4 改完后复跑仍 48/48**，唯一改动是 `sd_expected_guokao()` 的口径随 033 换成拆词（PF010 全年 8 例→9 例、60.0%→66.67%） |
| **`.logs/qa/b5_q4_verify.py`（Q4：口径/死数据/P3 簇）** | **100/100 PASS**（A 12 + B 8 + C 21 + D 11 + E 11 + F 16 + G 5 + H 11 + 回收 Z 4；84 次真实调用零 5xx；改完两处注释后复跑仍 100/100） |
| 判定重算 | `expect_status()` 在 harness 内**独立实现**（不与被测代码共享），Q2-19/22 逐条对照、Q2-23 计数自洽（`compliant/warning/noncompliant` 与逐项判定一致）、Q2-16/20/21 与 pymysql 直查逐值相等；Q3 的 `sd_rows()`/`sd_expected_guokao()` 同样独立实现（拆词口径给 A2、整串口径给 B3），A18 用"详情月度合计=列表 case_count"做跨端点自洽；Q4 每个断言都带一份独立重算副本：费用控制按 `t_drg_mr`+`t_drg_fee` 逐分项透视、HQMS 六分项同法、alerts 在 Python 里按同范围自己算 P90 与 id 集合、guokao detail 的 monthly/dept_distribution 各自按指标分母重算、drg-structure 按 `t_drg_group`+`t_drg_cn_drg` 重算 `disease_type`、rec_qc 按真表 `COUNT(*)` 与 LEFT JOIN 明细条数对照 |
| 反向验证 | Q2-4/26 等断言"至少一条非空/条数=2"，排除空集恒真；Q3 的 A3/A8/A9/A11/A12/B2/C5 都要求非零命中或改前改后值差（如 PF014 分月 0.0 → 33.33），C5 首版空集恒真已返工；**Q4 的"改后必须与改前不同"是刻意设计**：A3/A4 平均耗材费 5000.0 ≠ 旧 `AVG(22+23)` 的 1000.0、C7 scoped P90 70000 ≠ 全表 45000、D4 拆词命中 13 例 ≠ 整串 8 例、E4 目录表 0 行时 active 仍返回 2 行、B3 断言与 `AVG(13+14+15)` **不相等**、F1 total 3=明细 3（改前 3 vs 1）；回收闸门要求删除计数非零，排除"探针没建起来所以残留=0" |
| `qa-tests/unit` | **93 passed**（Q4 无新增单元，异常契约与 docs 分发闸门由 B1b/B2 的 `test_shared_exceptions.py`/`test_shared_token_policy.py` 常驻） |
| `qa-tests/schema_check.py` | **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**，KNOWN 仍是 `quota→public.department` 写路径的 V-1 历史违规（行号随本批重排为 :57/:79/:92）。Q4 一度因注释里裸写 `JOIN department` 冒出 2 条 ERROR，属闸门不剥注释的自引入假阳性，见上一节第 2 条 |
| quota 前端 `vue-tsc --noEmit` | exit=0（Q3 改 `MedicalRecords.vue`、Q4 删 `api/assessment.ts` 的 `history` 与补 `medicalAnalytics.ts` 的 `high_cost_threshold`/`dept_distribution` 声明后各重跑一次） |
| 六后端 | `.logs/qa/restart-backends.sh` 整树重启后 `/health` 全 200；迁移历史 V1~V5 连续（**Q3/Q4 均无结构变更，version 仍 5**） |
| 探针回收 | Q1/Q2：`qa_b5_`/`QA_B5_` 前缀 metric/data/tgt/dept 残留 **0/0/0/0**（本次删除 data=2 tgt=2 metric=1）；基线阶段被改动的 `SEED_M01` 指标名已按 `qa-tests/seed_test_data.sql:124` 复原为 `SEED_病案首页主要诊断编码正确率` 并回读确认。Q3：drg 探针 `删除={'mr_base':10,'sd':5,'ind':3}` → `残留={'mr_base':0,'view_fact':0,'sd':0,'ind':0}`。Q4：`删除={'rec_qc':4,'dept':2,'mr_q4':5,'fee':20,'cn_drg':4,'cn_weight':4,'grp':4,'hqms':1,'mr_base':10,'sd':5,'ind':3}` → 业务表残留全 0（hqms 回到 **10 行真实 seed**，非探针）、费用子表随 `t_drg_fee` 外键级联清空（950001~950099 段 0 行）、`audit_log` 796→825 只做增量核对（触发器 append-only，**不删审计行**） |

## 六、未动与遗留

- **B5 全批未动**：`homepage_qc`（020）、`quality`（019）两个死模块仍原样（缺 seed/写接口，产品口径）；`api/v1/departments.py` 只加 org 透传不改路由；五个兄弟服务与 `packages/**` 零改动（022 复用 B2 已落地的共享 `docs_urls`）；`env.conf` 的 `APP_ENV/APP_DEBUG` 归 B8；`quota.t_quota_ph_ind` 的 `is_national` 与 Q2 里 `MetricTargetCreate` 移除的同名字段无关（前者是国考标记，有列）。
- **V-1 仍在**：quota 写 `public.department`（owner=administration）是约定文档 2.4 的已登记历史违规，本批只补归属过滤、**没有**把写路径迁到 administration API —— 属业务整改，不在本批范围。
- **遗留（后续批）**：027/030 待审计方澄清定位；013 归迁移批；017/019/020/032 归产品口径；**QUOTA-024 的 live 批次断言挂 B7/B8**（本批静态闭口，跑批链路需要 datafront ODS 有数 + 触发 `quota_qc_batch`）。
- **工具切换（B6 起生效）**：新 harness 一律用 **Node** 写，真表重算所需的 MySQL 访问靠 `mysql2`（devDependencies，用户已授权安装）；`.logs/qa/b5_*.py` 保留复用、不主动移植。
- **harness 未入库**：`.logs/` 被 gitignore 排除，断言与实测值已抄录进本文件；下次回归需按本文重写或从备份分支取回。Q3 的灌数据脚手架（`b5_q3_lib.py`）与视图/`PIPES_AS_CONCAT`/ROUND 三个坑已在"前置"小节写清，Q4 直接复用；Q4 额外确立的两条闸门纪律（去注释再匹配、`schema_check.py` 不剥注释）见第四节末。
