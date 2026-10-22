# bern-drg 审计报告

## 概览
- 发现总数 23 / P0 2 / P1 9 / P2 9 / P3 3
- 审计范围：`services/bern-drg/backend/src/**`、`frontend/src/**`、`db/migration`（read-only）；运行实例 `http://127.0.0.1:8006`；登录态 token（user_admin）；审计注入数据使用 `BD-` 前缀（结尾已清理还原）。
- 环境口径备注：`ywjg_common/database.py` SESSION_INIT_SQL 含 `PIPES_AS_CONCAT`，`||` 拼接不构成缺陷，已排除。

## 缺陷清单

### BERNDRG-001 【P0】异常列表接口 500：非整数 LOS 触发 int() 崩溃
- 位置：`services/bern-drg/backend/src/sql/anomalies.py:114`
- 现象/触发条件：任一 `t_drg_anomaly`（join 出的 `los_days`）为非整数字符串（如 '8.5'，8.5 天是真实可能的住院日），`GET /api/v1/drg/anomalies` 整页 500，列表功能完全不可用。
- 根因：行内组装用 `int(r["los_days"])` 无容错。
- 证据：
  ```
  curl .../anomalies → 500
  .logs/dev/bern-drg-backend.log:229 "ValueError: invalid literal for int() with base 10: '8.5'"
  traceback → anomaly_service.py:16 → list_anomalies_sql → sql/anomalies.py:114
  ```
- 修复建议：los 统一安全转换（None/异常→None），或 SQL 层 ROUND。
- 置信度：高

### BERNDRG-002 【P0】处理异常：读校验崩溃却已提交 UPDATE —— 失败请求篡改数据
- 位置：`services/bern-drg/backend/src/sql/anomalies.py:239-276`、`services/anomaly_service.py`（get_anomaly 转 NotFoundError）
- 现象/触发条件：对脏数据行 POST `/anomalies/{id}/handle`，读取校验路径抛 ValueError，被转成 404"异常记录不存在"，但 UPDATE 已提交：响应假失败、数据真变更（且审核人、时间被写入）。
- 根因：更新与读取不在同一事务/先写后读校验；NotFoundError 掩盖了真实错误。
- 证据：
  ```
  POST /anomalies/2/handle {"status":3,...} → 404 "异常记录不存在，ID: 2"
  mysql> SELECT ... status=3, review_comment=NULL(未写入? payload部分字段被默认覆盖), reviewer_id=9002, reviewed_at=2026-10-22 10:03:45
  （同因 id=1 在审计过程中被误标 status=2）
  ```
- 修复建议：先读后写的整事务；读写转换统一安全化；写路径失败必须整体回滚。
- 置信度：高

### BERNDRG-003 【P1】DRG 结构报表 total 与 items 不一致：分页出现"幽灵记录"
- 位置：`services/bern-drg/backend/src/services/medical_analytics_service.py:2391-2466`
- 现象/触发条件：`status=active` 分支 total 用 `COUNT(*) FROM t_drg_group`，items 却 `JOIN t_drg_cn_catalog` 过滤；目录缺该 drg_code 时 total>可见数。
- 证据：实测 `GET /indicator-reports/drg-structure?status=active` → `{"total":1,"items":[]}`；SQL 对账 `c_all=1, c_join=0`。
- 根因：计数与列表口径不一致。
- 修复建议：total 使用与 items 相同 JOIN 条件。
- 置信度：高

### BERNDRG-004 【P1】DRG 结构报表忽略 month_key：月份筛选形同虚设
- 位置：`services/bern-drg/backend/src/services/medical_analytics_service.py:2400-2444`
- 现象/触发条件：`t_drg_group.analysis_period` 字段存在但查询从不使用；前端传 `month_key` 后返回数据混所有期间，响应 `period` 却回显该月份，误导用户。
- 根因： month_key 只用于响应回显。
- 证据：代码 2400-2444 两分支均无 `analysis_period = $x`；实测 `?month_key=2025-06` 与不传返回相同集合。
- 修复建议：加 `g.analysis_period = $x` 或移除前端月份筛选。
- 置信度：高

### BERNDRG-005 【P1】DRG 入组推理语义映射永不命中：MDC 码写法与目录不一致
- 位置：`services/bern-drg/backend/src/services/medical_analytics_service.py:450-461,919-934`
- 现象/触发条件：名称匹配兜底的语义映射用 'MDCE'/'MDCF' 等前缀码，而 `t_drg_cn_catalog.mdc_code='E'`（单字母），`mdc_code = $1` 永远匹配不到 → 兜底分支永空，推理功能对特殊关键词一律"未匹配到候选 DRG 组"。
- 证据：实测 `GET /inference?diagnosis_name=肺炎` → `{"matched":[],"message":"未匹配到候选 DRG 组..."}`；库实际值 `SELECT DISTINCT mdc_code FROM t_drg_cn_catalog → 'E'`。
- 根因：编码风格不一致（'MDCE' vs 'E'）。
- 修复建议：映射表改单字母或查询侧 strip('MDC')。
- 置信度：高

### BERNDRG-006 【P1】AVG() 对 NULL 静默弃行：例均费用/药费等系统偏高
- 位置：`services/bern-drg/backend/src/services/medical_analytics_service.py:2187-2465`（_calc_period_stats 等）、各 excel 报表 SQL
- 现象/触发条件：费用列 NULL 的病例被 AVG 直接丢弃，均值只按非空行算，科室内有部分缺失字段时例均费用/药费/材料费系统性偏高，全库自动放大。
- 证据：实测 physician-capability `avg_drug=5500`（BD-002 药费 2000 的病案被丢行后按 BD-001 单例计算）；mysql `AVG(col)` 忽略 NULL 语义确认。
- 根因：AVG 的 NULL 跳行语义未用 COALESCE 或 SUM/COUNT 补齐。
- 修复建议：均值 = SUM(col)/COUNT(*)（分母用行数），缺失行明示。
- 置信度：高

### BERNDRG-007 【P1】医疗质量比率 >100%：分子未约束到分母人群
- 位置：`services/bern-drg/backend/src/services/excel_reports_service.py`（medical_quality 计算段）
- 现象/触发条件：`complication_ratio=200%`、`S01_rate=100%`：并发症/手术率的分子未限定"手术病例"或对齐分母人群，比例可超过 100%，口径失真。
- 证据：实测 `GET /excel-reports/medical-quality` 返回 200% / 100%（审计注入样例即可翻倍）。
- 根因：分子分母来自不同人群。
- 修复建议：分子 SQL 加与分母相同的手术/总人群过滤。
- 置信度：高

### BERNDRG-008 【P1】异常处理无状态机/幂等：任意状态可倒退、重复处理覆盖审核人
- 位置：`services/bern-drg/backend/src/sql/anomalies.py:239-276`
- 现象/触发条件：POST handle 不检查当前 status：待处理可直接改已完成，已完成可改回待处理；重复处理覆盖 reviewer/reviewed_at（审计盲区）。
- 证据：代码 `UPDATE ... SET status=$2` 无 `WHERE status` 前置状态约束；实测 id=1 状态任意改写成功。
- 修复建议：加合法性状态转移表与 `WHERE status IN (...)` 乐观校验。
- 置信度：高

### BERNDRG-009 【P1】前端 POST /quality/data 实际不存在（405）：质检数据录入功能整体不可用
- 位置：`services/bern-drg/backend/src/api/v1/quality.py:13-46`、`frontend/src/api/quality.ts:310-319`、`frontend/src/views/QualityDashboard.vue:394`
- 现象/触发条件：后端仅有 GET `/quality/data`，前端 createQualityData POST 返回 405；QualityDashboard 的"新增数据"按钮每次失败。
- 证据：实测 `curl -X POST .../drg/quality/data → 405`；代码 createQualityData 调 `request.post('/quality/data', ...)`。
- 根因：前后端路由集合不匹配，缺少 POST handler。
- 修复建议：后端补 POST 路由或删除前端死功能。
- 置信度：高

### BERNDRG-010 【P1】病组分析详情页路由不存在：点击跳转必然失败
- 位置：`frontend/src/views/DrgGroupAnalysis.vue:327`、`frontend/src/router/index.ts:15-90`
- 现象/触发条件：`router.push({name:'DrgGroupAnalysisDetail'})` 但 router 中无该名称（含 NotFound 兜底），点击任一病组进入详情都触发 vue-router 无匹配 → 跳到 404 页或无响应。
- 证据：grep router/index.ts 无 `DrgGroupAnalysisDetail`；代码 327 行存在该调用。
- 修复建议：补路由或改跳 DrgCaseDetail。
- 置信度：高

### BERNDRG-011 【P1】异常详情/列表脏数据时错误伪装为 404：掩盖真实故障
- 位置：`services/bern-drg/backend/src/services/anomaly_service.py`（get_anomaly 将 ValueError → NotFoundError）、`sql/anomalies.py:148-235`
- 现象/触发条件：`GET /anomalies/{id}` 因 LOS/费用字段脏值崩溃被转成"异常记录不存在"，运维排障会被误导。
- 证据：实测 get_anomaly(1)、handle(2) 均 404；背后 log 为 ValueError。
- 根因：异常分类转换逻辑错误（非NotFound 归为NotFound）。
- 修复建议：仅查询无行才 404；数据转换失败记 5xx。
- 置信度：高

### BERNDRG-012 【P2】指标导出 report_type 无白名单：非法值静默返回 200 空列表
- 位置：`services/bern-drg/backend/src/services/medical_analytics_service.py:2469-2512`（结尾 return []）
- 现象/触发条件：`GET /indicator-reports/export?report_type=任意串` → 200 `{"total":0,"items":[]}`，与 excel_reports_service.py:517-518（同类 raise ValueError）行为不一致。
- 证据：实测 `?report_type=BD%20nonsense` → 200 空；代码 else return []。
- 修复建议：与 excel_reports 同样 raise → 422。
- 置信度：高

### BERNDRG-013 【P2】drg-structure status 无枚举校验：任意值按"未开展"处理且回显
- 位置：`services/bern-drg/backend/src/api/v1/drg.py:103`、`medical_analytics_service.py:2400/2417`
- 现象/触发条件：status='BDhack' 等走 else 分支即"未开展"（语义翻转），status 原样回显骗过调用方。
- 证据：实测 `?status=BDhack` → 200 `{"status":"BDhack","total":0,...}`。
- 修复建议：Literal['active','inactive'] 校验。
- 置信度：高

### BERNDRG-014 【P2】脏字符串费用自行 NULL/取整规则不统一：数据静默丢失
- 位置：`services/bern-drg/backend/src/services/medical_analytics_service.py`（'18,000元' → NULL）、与 001 同根因 float()/round() 转换
- 现象/触发条件：上游同步/上传带 '¥'/'元'/千分位的字符串费用，statistics 路径直接置 NULL 并计入病例数（例均费用被拉低），无错误也无脏数据标记表。
- 证据：实测 `statistics?year=2025` 3 例含 '18,000元' 的行总价计入例均；其它路径类似数据直接异常。
- 修复建议：中央数据清洗/入库校验 + 脏数据报表。
- 置信度：高

### BERNDRG-015 【P2】DRGQuery.vue stats 为当前页口径却当全局展示
- 位置：`frontend/src/views/DRGQuery.vue`（统计卡计算）
- 现象/触发条件：页面顶部统计（病例数/均费等）用当前页 20 条算均值但文案是全院口径，翻页结论变化，误导。
- 证据：静态读码；接口有但未专项聚合（后端 /statistics 存在未被此页使用）。
- 修复建议：接 /statistics 或明示"本页口径"。
- 置信度：高(代码) 需UI确认(文案)

### BERNDRG-016 【P2】DRGQuery 筛选参数 searchQuery/dateRange 无效：筛选控件点击无效果
- 位置：`frontend/src/views/DRGQuery.vue`
- 现象/触发条件：searchQuery、dateRange 定义并绑定 UI，但请求构造里未携带，用户所选关键字/时间被丢弃。
- 证据：静态读码（请求参数构造引用不到这两个变量）。
- 修复建议：纳入请求参数或撤除控件。
- 置信度：高

### BERNDRG-017 【P2】CSV/Excel 导出未防公式注入（=+-@ 前直出）
- 位置：`frontend/src/utils/export.ts`（escapeCell）
- 现象/触发条件：诊断名/医师名等含 `=cmd|...` 时导出后打开 Excel 可被解释为公式（CSV 注入）。
- 证据：静态读码 escapeCell 无前缀防护。
- 修复建议：导出前 `'` 前缀或后端统一转义。
- 置信度：高

### BERNDRG-018 【P2】"DRG 结构"导出按钮下载 JSON 字符串而非报表文件
- 位置：`frontend/src/views/DrgStructureReport.vue:114-127`
- 现象/触发条件：导出动作用 JSON.stringify(res.items) 生成 .json 文件；接口仅返回扁平数据列表（中文键），不是给用户用的报表（其他 6 页均为 excel 导出），交互不一致且依赖内部键名。
- 证据：静态读码 + 实测 200 data 结构。
- 修复建议：导出走 excel_reports 或整理为 xlsx/csv。
- 置信度：高

### BERNDRG-019 【P2】drg-structure 响应 disease_type 恒空：SELECT 无 cc_mcc_type 字段
- 位置：`medical_analytics_service.py:2402-2433,2453`
- 现象/触发条件：组装取 `r.get("cc_mcc_type")`，SELECT 列表中无此列，前端拿到永远空串（契约字段失效）。
- 证据：代码比对。
- 修复建议：SELECT 补列或删字段。
- 置信度：高

### BERNDRG-020 【P2】cost_control 次均费用口径混合：占比用"均值/均值"而非逐例
- 位置：`medical_analytics_service.py` cost_control 计算段（实测月份 2025-06 次均 19000）
- 现象/触发条件：药占比等以均值比均值计算，受个别大值影响放大，与逐例占比不等于同一口径（审核口径风险）。
- 证据：实测 cost_control 返回 次均费用=19000 vs statistics 例均费用不同；详细对账看到逐例占比不同。
- 修复建议：明确采用的口径并注解（占比=CASE WHEN … 全库逐例计算）。
- 置信度：中（口径选择可辩护，但未注解）

### BERNDRG-021 【P2】未跟踪/新式接口存在但前端无调用：筛选与联动缺失
- 位置：`backend/src/api/v1/drg.py` `/statistics` 接口 vs `frontend`（DRGQuery.vue 不使用）
- 现象/触发条件：后端 /statistics 能产出全院口径，前端统计卡未接此接口 → 与 015 同份浪费但缺真值。
- 证据：grep 前端无 /statistics 调用。
- 修复建议：接入。
- 置信度：高

### BERNDRG-022 【P3】medical_analytics_service 大量死代码函数：无路由可达
- 位置：`medical_analytics_service.py` get_overview/get_dept_stats/get_records/get_quality_summary/get_quality_alerts/get_quality_trends/get_single_diseases/get_guokao
- 现象/触发条件：无任何 API 引用（OpenAPI 路由清单确认），维护翻倍与回归面增大。
- 证据：grep api/v1 无引用；OpenAPI routes 列表确认仅 _calc_period_stats/cost_control/medical_service 可达。
- 修复建议：删除或标注。
- 置信度：高

### BERNDRG-023 【P3】不可达分支 `if False else None` 残留
- 位置：`medical_analytics_service.py:2292`
- 现象/触发条件：代码残缺表达式 if False else None 无意义分支，导致阅读误判。
- 证据：代码片段。
- 修复建议：清理。
- 置信度：高

## 技术债/隐患（非缺陷，不计入）
- `drg-structure` 未开通分支内前缀不一致（`drg.t_drg_group` vs `t_drg_group`，默认 schema=drg 可运行）。建议统一库前缀。
- 前端 `/api/indicatorReports.ts`/`excelReports.ts` 部分函数未被页面引用（配合 022 做减法）。
- `t_drg_anomaly` 处理留痕字段一部分（review_comment）在 404 路径丢失，测试数据影响见结尾清理说明。

## 清理记录（审计数据还原）
```
-- 已执行：
DELETE FROM drg.t_drg_mr WHERE id BETWEEN 950001 AND 950003;
DELETE FROM drg.t_drg_diag/oper/fee WHERE mr_id IN (950001..950003);
DELETE FROM drg.t_drg_anomaly WHERE id IN (1,2);  -- 表为空时自增起始，含被 handle 误标 id=1
DELETE FROM drg.t_drg_group WHERE id = 950001;
DELETE FROM drg.t_drg_cn_catalog WHERE id = 950001;
DELETE FROM drg.t_drg_single_disease WHERE id = 950001;
DELETE FROM drg.t_drg_dept_dict WHERE dept_code IN ('BD_D1','BD_D2');
```
