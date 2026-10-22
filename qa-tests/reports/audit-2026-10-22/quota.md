# quota 审计报告

## 概览
- 审计范围：`services/quota/backend/src/**`（9 个路由文件 + 11 个 service + 4 个 sql 模块 + schemas + consume/scheduler）、`db/migration/V1-V3`、`frontend/src/**`（20 个页面 + utils/api/router）、共享包 `packages/shared-python/ywjg_common`（database.py / sqlbind.py / auth）。
- 发现总数：**30**（P0=4，P1=8，P2=9，P3=9）。另有 1 条"非缺陷/技术债"附注。
- 验证方式：标注（live verified）的条目均以真实 API 请求复现（token 在 `/tmp/qtoken.txt`，base `http://127.0.0.1:8003/api/v1/quota/`），服务端堆栈见 `.logs/dev/quota-backend.log`；其余为静态调用链证据。
- 环境说明：drg 库全部事实表为空（v_drg_mr_wide / medical_record_fact / t_drg_main / ods_ba_index 均 0 行；t_drg_perf_ind、t_drg_single_disease、t_quota_qc_ind 为空）。涉及 medical-analytics 接口"返回空数据"属环境状态，不作缺陷；以下仅报结构性缺陷。SQL 会话中的 PIPES_AS_CONCAT（`||` 拼接）与 ONLY_FULL_GROUP_BY 关闭由共享包 SESSION_INIT_SQL 处理，不作为缺陷。
- 测试数据已清理：departments 906/907 硬删并重置 AUTO_INCREMENT=906；record_qc id=1/2 软删；QAQC-M1 指标及其 data/tgt 删除；metrics/data 20 行 SEED 保留。

---

## 缺陷清单

### QUOTA-001 【P0】单病种列表 system_name 筛选必 500（参数双 append + 占位符错位 → BindingError）
- 位置：`services/quota/backend/src/services/medical_analytics_service.py:1559-1611`（模块内第二个同名 `get_single_diseases` 定义，覆盖 975-1109 的第一定义）
- 现象/触发条件：GET `/medical-analytics/single-diseases?system_name=内科` → HTTP 500。
- 根因：`system_name` 先加入 base where（1578-1580，idx 1→2），total_sql 又使用 `${idx}`（即 `$2`）并**再次 append**（1604-1606）→ `fetchrow(total_sql, *args)` 收到 2 个实参，SQL 里只有 `$2`，`$1` 未被使用；共享包 sqlbind 对 unused-arg 抛 BindingError。
- 证据（live verified）：
  ```
  GET /api/v1/quota/medical-analytics/single-diseases?system_name=内科
  → 500
  log: BindingError: 实参未被使用: [1]（共 2 个实参）
  ```
- 修复建议：total_sql 复用 `$1`、去掉重复 append；并删除 975-1109 死代码定义（其关键词/有病例过滤反而完整，见 QUOTA-005）。
- 置信度：高

### QUOTA-002 【P0】国考接口 guokao 带 month_key 必 500（两个变量共用同一占位符 $1）
- 位置：`services/quota/backend/src/services/medical_analytics_service.py:686-755`（748-749）
- 现象/触发条件：GET `/medical-analytics/guokao?month_key=2023-01` → HTTP 500。
- 根因：SQL 中 `dx_name REGEXP $1`（低风险关键词）与 `month_key = $1` 共用 `$1`；实际绑定 `args=[LOW_RISK_KEYWORDS, month_key]`，`$2` 无引用。
- 证据（live verified）：
  ```
  GET /api/v1/quota/medical-analytics/guokao?month_key=2023-01
  → 500
  log: BindingError: 实参未被使用: [2]
  ```
- 修复建议：month_key 使用 `$2`（或占位符递增拼接）；为所有多变量 SQL 模板补一条 ping 测试防回归。
- 置信度：高

### QUOTA-003 【P0】病案明细"导出"永远失败：后端返回 `{total, items}` 包装，前端按裸数组消费且错误被静默吞掉
- 位置：
  - 后端 `services/quota/backend/src/api/v1/medical_analytics.py:226-230`（`success({"total": len(items), "items": items})`）
  - 前端 `services/quota/frontend/src/api/medicalAnalytics.ts`（`exportMedicalRecords` 期待数组）
  - 前端 `services/quota/frontend/src/views/analytics/MedicalRecords.vue:226-259`（`data.length` 判断、`exportToCsv(rows(...))`）
- 现象/触发条件：MedicalRecords 页面点击"导出"→ 前端对 `data.items` 与数组 API（length/map）不匹配抛 TypeError，被 catch 静默吞掉，无任何文件产出、无用户可见报错。
- 根因：路由把全量导出当列表接口包了 wrapper；前端导出链路契约未对齐。
- 证据（live verified）：
  ```
  GET /api/v1/quota/medical-analytics/medical-records/export
  → {"code":200,"data":{"total":0,"items":[]}}
  ```
- 修复建议：导出端点返回裸数组或直接 CSV 流；导出失败必须向前端 toast，不可静默。
- 置信度：高

### QUOTA-004 【P0】科室"部分更新"必 500 且泄漏 MySQL 内部错误：schema 全字段 optional，SQL 却强制全 SET
- 位置：`services/quota/backend/src/sql/departments.py:55-60` + `services/quota/backend/src/services/department_service.py:70-87` + `schemas` 中 `DepartmentUpdate` 全字段 Optional
- 现象/触发条件：`PUT /departments/906 {"status":"disabled"}`（只传一个字段）→ 500，响应含数据库原文。
- 根因：`DEPARTMENT_UPDATE` 固定 `SET dept_name=$2, parent_id=$3, category=$4, ...` 全列，未按请求字段构建动态 SET，optional 字段传 None → `Column 'dept_name' cannot be null`；全局异常处理器把 DB 错误原样透出（信息泄漏）。
- 证据（live verified）：
  ```
  PUT /api/v1/quota/departments/906 {"status":"disabled"}
  → 500, msg: (mysql 1048) Column 'dept_name' cannot be null
  ```
- 修复建议：动态 SET 或读旧值回填补齐全字段；全局 handler 对 DB 错误统一脱敏。
- 置信度：高

### QUOTA-005 【P1】单病种三个筛选参数整段失效：keyword 被服务层丢弃 + `only_with_cases`/`show_only_with_cases` 参数名断裂 + 过滤发生在分页之后
- 位置：`medical_analytics_service.py:1559-1611`（签名 `keyword:1561`、`show_only_with_cases:1566`，函数体 0 处使用）+ `medical_analytics_service.py:975-1109`（死掉的完整实现）+ `frontend/src/views/analytics/SingleDisease.vue:190`（发 `only_with_cases`）
- 现象/触发条件：①前端"仅看有病例"过滤静默无效（参数名不匹配）；②keyword 前端发送但结果不变；③若按 975 版本补过滤，则 Python 侧分页后过滤导致 total 与 items 错位。
- 根因：Python 后定义覆盖（后者生效），前端契约 review 失守；Python 侧后置过滤模式与 QUOTA-009 同根因。
- 证据：静态（签名对比 + vue 源码行）。
- 修复建议：删除死代码定义、三个参数接入 SQL where、参数名前后端统一，并以 OpenAPI/codegen 防再发。
- 置信度：高

### QUOTA-006 【P1】`POST /metrics/targets` 不传 dept_id 必 500（"null=全院"语义在实现端失效）
- 位置：`services/quota/backend/src/services/metrics_service.py:296-319`
- 现象/触发条件：接口文档/前端约定"不传 dept_id=全院"→ 实际 NOT NULL insert 失败。
- 根因：`report_dept_id` 列 NOT NULL，service 未对 None 做"全院"专门分支/哨兵值。
- 证据（live verified）：
  ```
  POST /metrics/targets {"metric_code":"M001","month_key":"2023-01","target_value":95}
  → 500 Column 'report_dept_id' cannot be null
  ```
- 修复建议：引入固定哨兵 dept（如 0=全院）或可选全院表 split，在 create_target 显式分支。
- 置信度：高

### QUOTA-007 【P1】指标数据同键 (metric_code, dept_id, month_key) 可重复插入 → dashboard 取值不确定
- 位置：`services/quota/backend/src/services/metrics_service.py:215-（create_metric_data）` + 迁移建表（对应唯一约束缺失）
- 现象/触发条件：同键两连 POST → data_id 32/33 共生两条（live verified）；dashboard `_rn()=ROW_NUMBER()` 取一行且无 ORDER BY → 取值随机。
- 根因：插表无 UNIQUE 约束也未用 upsert。
- 修复建议：唯一键约束 + `ON DUPLICATE KEY UPDATE value`；历史重复数据清洗脚本。
- 置信度：高

### QUOTA-008 【P1】费用控制报表：环比月取 `dt - 30 天` 跨月跳位 + 大多数指标 prev_value 恒 None → 环比列整体不可用
- 位置：`services/quota/backend/src/services/medical_analytics_service.py:1981-1999`（`prev_dt = dt - timedelta(days=30)`）
- 现象/触发条件：
  1. 月度基准 2023-03 的环比月算成 2023-01（30 天 < 月长）→ prev 月账期错位（live verified）；
  2. 多数指标 prev_value 侧分支缺模板，模板 `p_prev` 某些字段恒 None → 环比变化率未计算。
- 根因：用天数近似月差；模板计算的 metric 子集与环比子集不同步。
- 修复建议：用 `relativedelta(months=1)` 或 `DATE_FORMAT + %Y-%m` 字符串递减；环比子集对齐全 metric 集。
- 置信度：高

### QUOTA-009 【P1】质量预警 alert_type 过滤位于 SQL 分页之后 + P90 全表口径 → total 与 items 错位
- 位置：`services/quota/backend/src/services/medical_analytics_service.py:1407-1502`（filter 分支 1466-1482）
- 现象/触发条件：`GET /medical-analytics/quality/alerts?alert_type=high_cost` → total = 全部病例数（非同类型数），分页 items 错位；`_p90_sql()` 不带 filter 全表算 P90 → high_cost 判定口径与当前过滤口径不一致。
- 根因：分页后 Python 侧过滤（与 QUOTA-005 同模式）。
- 修复建议：SQL 层 filter + WHERE 前置 filter 的 P90 子查询；total 与总 P90 同源。
- 置信度：高

### QUOTA-010 【P1】PH assessment 历史 hardcoded "模拟历史趋势" → 前端展示虚构数据（伪数据冒充真实）
- 位置：`services/quota/backend/src/services/assessment_service.py:109-116`
- 现象/触发条件：任何指标 GET history → 返回 6 点 -1..1 伪随机"模拟历史趋势"走势，前端如实渲染为真实数据。
- 根因：实现占位未删；前端无"演示数据" banner。
- 修复建议：接 `month_key` 链路或明确标注"演示数据"，切不可默认渲染。
- 置信度：高

### QUOTA-011 【P1】内科树 dept 父子成环：parent==自身被阻断，但 A↔B 互指父节点 → 树构建丢节点/双根
- 位置：`services/quota/backend/src/services/department_service.py`（update 仅 73-74 阻断 parent==self，无环路检测）
- 现象/触发条件：PUT 906 parent=907、907 parent=906 可先后成功（live verified）→ 树视图"根查找"后两者全部消失。
- 根因：无祖先链路检测；更新只阻断 parent==self，未限制设为自己的后代。
- 修复建议：update 前沿 parent 链向上扫描，命中自身即拒绝；保证新 parent 不是本节点的后代。
- 置信度：高

### QUOTA-012 【P1】record_qc create 接受不存在的 department_id + 列表 inner-join → total vs len(items) 错位
- 位置：`services/quota/backend/src/services/record_qc_service.py`（create 无 dept 校验；list 用 inner join departments）
- 现象/触发条件：POST 创建 dept_id=999999 成功（live verified）；随后列表 total=2 而 items=1（join 丢行），分页计数与页内不符。
- 根因：外键数据完整性校验缺失 + 列表 join 模式。
- 修复建议：创建前校验 dept 存在性；列表计数与明细使用一致的 LEFT JOIN 口径。
- 置信度：高

---

### QUOTA-013 【P2】V3 迁移缺失 `t_drg_cn_catalog` 表 → fresh install 后 drg-structure 相关接口必 500
- 位置：`services/quota/backend/db/migration/V3__mysql_cn_drg_catalog_tables.sql`（未建）vs `medical_analytics_service.py` drg-structure active 分支 JOIN 该表
- 现象/触发条件：空库 fresh install → 代码期望 `drg.t_drg_cn_catalog` 不可解析。
- 根因：表为手工/外部方式建立，未入迁移链。
- 修复建议：补充 V4 建表与 seed；迁移链一致性 CI 校验（fresh install + smoke）。
- 置信度：高

### QUOTA-014 【P2】create_metric/update_metric 丢弃 direction/description/data_source；update 无法更新 target_value/warning_low/warning_high
- 位置：`services/quota/backend/src/services/metrics_service.py:100-211` + `sql/metrics.py:56-59`（`data_source` 列已在 METRIC_INSERT 但 service 未使用）
- 现象/触发条件：任意 POST/PUT 带 direction/description/data_source → 库中对应列恒 None；PUT 更新这些字段层失败也静默成功。
- 根因：inline SQL 硬编码 None；update SQL 字段 whitelist 缺失。
- 修复建议：inline SQL 补齐字段；update SQL 扩 permit 子集；与 `frontend MetricsConfig.vue` 契约对齐。
- 置信度：高

### QUOTA-015 【P2】record_qc `qc_date` 任意字符串 → 500 且泄漏 DB 1292 错误
- 位置：`record_qc_service.py`（create 未做日期解析）+ schemas 无 validator
- 现象/触发条件：POST 带 `qc_date:"not-a-date"` → 500，过载响应含 mysql 1292 错误原文（live verified）。
- 根因：字段缺 datetime validator；错误信息未脱敏。
- 修复建议：Pydantic `date`/`datetime` 类型转换（或 validator）+ handler 脱敏。
- 置信度：高

### QUOTA-016 【P2】depts get/update/delete 无 org_id 过滤 → 跨机构 IDOR（仅 list 有 org filter）
- 位置：`sql/departments.py`（DEPARTMENT_GET/UPDATE/DELETE 三条 WHERE 仅 id+is_deleted）+ 三个 service 调用点
- 现象/触发条件：非本机构用户如果拿到 id（例如 id 顺序扫描）就能读取/改/删跨机构科室-detail data。
- 根因：仅 list API 过滤 org_id 写入；详细接口未带 hierarchy 上下文。
- 修复建议：detail 路径统一 enforce org_id/context filter；对 id-type 操作做权限+归属 校验。
- 置信度：高

### QUOTA-017 【P2】`get_dept_stats` level4_rate/minimal_rate 分母与 overview 统计口径不一致（discharges vs surgeries）
- 位置：`medical_analytics_service.py` dept_stats 段 vs overview 段
- 现象：同一"微创手术/四级手术占比"在 overview 用 surgeries 数做分母、dept_stats 用 discharges → 数字不可对账。
- 根因：分母口径历史错乱。
- 修复建议：统一为一种口径并在类目定义中固定注释。
- 置信度：高

### QUOTA-018 【P2】`_calc_period_stats` 汇总口径缺陷：材料费 `AVG(a+b)` 遇 NULL 全条剔除；premium 药占比 avg/avg 偏差；HQMS avg_drug 用 SUM(三费相加) NULL 连带
- 位置：`medical_analytics_service.py` period stats 段 + HQMS 段
- 现象：任一费用 NULL → 该病例全部三费被 AVG 剔除，均值被人为偏差；规范基金占比 avg(avg) 与 sum/sum 有差。
- 根因：AVG 复合表达式语义未用 COALESCE/IFNULL 声明；两种 avg 语义混用。
- 修复建议：表达式内 NULL → 0 并结合 `count(where)` 定义收费率；按业务结论选择 sum/sum 或 avg/avg，并说明口径。
- 置信度：高

### QUOTA-019 【P2】quality 模块为死模块：t_quota_qc_ind 无 seed、无创建 API → `/quality/*` 全空 + `POST /quality/data` 恒 404
- 位置：`quality_service.py` + V1-V3 未 seed `t_quota_qc_ind`
- 现象/触发条件：quality 指标 list 恒 []；任何 `/quality/.../data` 提交 404（discover 指标前置失败）。
- 根因：无 data path 操作入口；也缺 seed。
- 修复建议：增管界指标 CRUD 或 seed 至少一套基线指标；404→有业务错提示。
- 置信度：高

### QUOTA-020 【P2】homepage_qc 同为死模块：无任何写接口/seed → 页面永久空
- 位置：`homepage_qc_service.py` + api 路由仅 GET
- 现象：首页质控页面从上线起即可用性 0（无 data 注入途径）。
- 修复建议：加数据写入（或复用 record_qc pipeline），或页面改为有意义占位。
- 置信度：高

### QUOTA-021 【P2】metrics configure list 响应缺 definition/calculation_formula/created_at（前端 interface 期待）
- 位置：`metrics_service.py` list/configure 段 + `frontend/src/api/metrics.ts` interface
- 现象：前端 TS interface 声明了这些字段，后端省略 → UI 字段渲染空白。
- 根因：out DTO 未对齐。
- 修复建议：SELECT 补齐字段或前端 interface 去除ột字段并灰度说明。
- 置信度：高

---

### QUOTA-022 【P3】`/openapi.json` 与 `/docs` 无认证（FastAPI 默认栈）
- 位置：FastAPI 应用构建处（默认 routes/docs 未禁用）
- 现象：未携带 token 可 GET `/api/v1/quota/openapi.json`（live verified）。
- 修复建议：生产 env disable docs；或 Docs url 加 auth 中间件。
- 置信度：高

### QUOTA-023 【P3】metrics data create 忽略 period_end（仅 period_start 生效）
- 位置：`metrics_service.py:215+`
- 现象：period_end 传入后被丢 → 周期区间业务字段失真。
- 修复建议：字段落库或从 schema 明确去除。
- 置信度：高

### QUOTA-024 【P3】consume upsert `ON DUPLICATE KEY UPDATE` 重置 `is_deleted=0` → 软删行被静默复活
- 位置：`consume` upsert SQL（is_deleted=0 弱删状态会被覆盖）
- 现象：先前被人工软删记录被下一次 consume 任务"复活"。
- 修复建议：upsert 中保留原 is_deleted；复活应显式业务动作。
- 置信度：高

### QUOTA-025 【P3】guokao detail 的 dept_distribution 统计全量病例（不按所选指标口径），monthly 对 PF010/PF014 无 value 计算恒 null
- 位置：`medical_analytics_service.py` guokao detail 段
- 现象：分布图与 detail 选择指标不对齐；PF010/PF014 月度图 undefined。
- 修复建议：distribution 参数化 to 指标; 增加这两个指标的模板 value 计算。
- 置信度：中（静态证据）

### QUOTA-026 【P3】quality trends：p90 可能为 None → high_cost 计数恒 0
- 位置：`medical_analytics_service.py` quality trends 段
- 修复建议：空 p90 chart规约按 null 显式，而非 0。
- 置信度：中

### QUOTA-027 【P3】depts create/update 里 user_context 初始化与审计写入未在同一事务中包裹（一致性隐患）
- 位置：`department_service.py` create/update 入口
- 修复建议：set_user_context + 审计语句包入同一 tx。
- 置信度：中

### QUOTA-028 【P3】HQMS 汇总 SQL `HAVING COUNT(*)>0` 无意义（聚合组本身非空才有行）
- 位置：`medical_analytics_service.py` HQMS 段
- 修复建议：删除冗余条件或在 filter 中改为目标过滤。
- 置信度：高

### QUOTA-029 【P3】t_drg_group `.get("cc_mcc_type")` 但未 SELECT 该列 → `disease_type` 恒 None
- 位置：`medical_analytics_service.py` DRG group detail 段
- 修复建议：SELECT 补 cc_mcc_type 字段。
- 置信度：高

### QUOTA-030 【P3】`avg_score` 维度统计分母含 None 指标数 → 数学意义偏小
- 位置：`metrics_service.py` 维度统计段
- 修复建议：count() 应仅计入非 None 分子指标（`COUNT(col)`）或 COALESCE 前置。
- 置信度：高

---

## 技术债/非缺陷附注
- `medical_analytics_service.py:975-1109` 同名死代码为可撞库/可维护性风险（归并 QUOTA-005 一并处理）。
- QA 基线 pytest 1 fail（`test_dimensions` 用 root 密码连库的测试自身 bug，非 quota 缺陷）。
- `.logs/dev/quota-backend.log` 中 BindingError 建议在 sqlbind 层提供 "unused-arg=warn" 模式，便于开发态排查与 QA 回归。
