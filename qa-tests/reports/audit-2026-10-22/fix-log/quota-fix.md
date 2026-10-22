# quota 修复记录（2026-10-22 · B5 批）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ 551dec4（B2 之后）
范围：`services/quota/**`（后端 service/schema/sql/api + 前端 metrics/analytics 契约）+ quota 自身一条新尾巴迁移 `V5__metrics_direction_and_unique.sql`。**无跨服务越界**（022 的修法早已落在共享 `docs_urls`，本批只做归属服务的复验）

## 本轮切分与总体结论

- **Q1 部门域**：QUOTA-004 / 011 / 016 —— 三条同源于"科室 SQL 没有 org 归属、UPDATE 固定全列 SET、父子关系无环检测"。
- **Q2 指标域**：QUOTA-006 / 007 / 014 / 021 / 023 + 新登记 031（本轮 live 复验发现）+ 032（登记不修，延后-产品）—— 五条同源于"指标域接口契约从未被列支撑"：`direction` 在 PG 存档与 MySQL V1 里都不存在，"适中"判定是死代码；`report_dept_id` 可空使唯一键无从建立；DTO 缺列使前端弹窗恒空白。
- **Q3 医疗分析域**：QUOTA-001 / 002 / 003 / 005 + 新登记 033（登记不修，归 Q4）—— 四条同源于"`medical_analytics_service.py` 里同名函数被后定义覆盖 + 占位符编号手工累加"：生效的 `get_single_diseases` 只有一份参数化正确的实现的上半身，`args` 却 append 两次把 `LIMIT` 顶成字符串；`get_guokao` 的低风险正则与 `month_key` 抢同一个 `$1`。
- 闸门：`.logs/qa/b5_verify.py`（live 打 8003 + pymysql 独立重算 + 探针回收）**42/42 PASS**、`.logs/qa/b5_q3_verify.py` **48/48 PASS**；`qa-tests/unit` **93 passed**；`qa-tests/schema_check.py` **ERROR=0**；quota 前端 `vue-tsc --noEmit` **exit=0**。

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

---

## 四、总验证账

| 项 | 结果 |
|---|---|
| `.logs/qa/b5_verify.py`（live 8003 + 真表独立重算 + 探针回收） | **42/42 PASS**（Q1 13 项 + Q2 28 项 + 回收 1 项；Q3 改完后回归重跑仍 42/42） |
| `.logs/qa/b5_q3_verify.py`（Q3：单病种/国考/导出） | **48/48 PASS**（A 组 19 + B 组 8 + C 组 9 + D 组 10，D9/D10 为全局闸门） |
| 判定重算 | `expect_status()` 在 harness 内**独立实现**（不与被测代码共享），Q2-19/22 逐条对照、Q2-23 计数自洽（`compliant/warning/noncompliant` 与逐项判定一致）、Q2-16/20/21 与 pymysql 直查逐值相等；Q3 的 `sd_rows()`/`sd_expected_guokao()` 同样独立实现（拆词口径给 A2、整串口径给 B3），A18 用"详情月度合计=列表 case_count"做跨端点自洽 |
| 反向验证 | Q2-4/26 等断言"至少一条非空/条数=2"，排除空集恒真；Q3 的 A3/A8/A9/A11/A12/B2/C5 都要求非零命中或改前改后值差（如 PF014 分月 0.0 → 33.33），C5 首版空集恒真已返工；回收闸门要求删除计数非零，排除"探针没建起来所以残留=0" |
| `qa-tests/unit` | **93 passed**（本批无新增单元，异常契约与 docs 分发闸门由 B1b/B2 的 `test_shared_exceptions.py`/`test_shared_token_policy.py` 常驻） |
| `qa-tests/schema_check.py` | **ERROR=0**，KNOWN-VIOLATION=5（`quota→public.department` 写路径仍是已登记的 V-1 历史违规，行号随本批重排为 :57/:79/:92） |
| quota 前端 `vue-tsc --noEmit` | exit=0（Q3 改 `MedicalRecords.vue` 后重跑） |
| 六后端 | `.logs/qa/restart-backends.sh` 整树重启后 `/health` 全 200；迁移历史 V1~V5 连续（Q3 无结构变更，version 仍 5） |
| 探针回收 | Q1/Q2：`qa_b5_`/`QA_B5_` 前缀 metric/data/tgt/dept 残留 **0/0/0/0**（本次删除 data=2 tgt=2 metric=1）；基线阶段被改动的 `SEED_M01` 指标名已按 `qa-tests/seed_test_data.sql:124` 复原为 `SEED_病案首页主要诊断编码正确率` 并回读确认。Q3：drg 探针 `删除={'mr_base':10,'sd':5,'ind':3}` → `残留={'mr_base':0,'view_fact':0,'sd':0,'ind':0}` |

## 五、未动与遗留

- **未动**：`record_qc*`（012/015）、`assessment*`（010）、`consume.py`（024）、`homepage_qc`（020）、`quality`（019）；`medical_analytics_service.py` 本批只重写单病种/国考/导出三段，同文件内的 008(:1761)/009(:1185-1227)/025(:920-948)/026(:1262-1272)/028(:2125)/029(:1932)/033(:771-775)/018(:1712-1713, :2115-2116) 原样留给 Q4；`api/v1/departments.py` 只加 org 透传不改路由；五个兄弟服务与 `packages/**` 零改动（022 复用 B2 已落地的共享 `docs_urls`）；`env.conf` 的 `APP_ENV/APP_DEBUG` 归 B8；`quota.t_quota_ph_ind` 的 `is_national` 与本批 `MetricTargetCreate` 移除的同名字段无关（前者是国考标记，有列）。
- **V-1 仍在**：quota 写 `public.department`（owner=administration）是约定文档 2.4 的已登记历史违规，本批只补归属过滤、**没有**把写路径迁到 administration API —— 属业务整改，不在本批范围。
- **遗留（后续批）**：Q4 = 008/009/010/012/015/018/024/025/026/028/029 + 新登记 033；027/030 待审计方澄清定位；013 归迁移批；017/019/020/032 归产品口径。
- **harness 未入库**：`.logs/` 被 gitignore 排除，断言与实测值已抄录进本文件；下次回归需按本文重写或从备份分支取回。Q3 的灌数据脚手架（`b5_q3_lib.py`）与视图/PIPES_AS_CONCAT/ROUND 三个坑已在"前置"小节写清，Q4 直接复用。
