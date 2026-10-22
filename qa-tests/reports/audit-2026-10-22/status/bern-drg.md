# bern-drg 复核状态台账（2026-10-22 复核阶段）

> 复核方式：只读。git 工作区 `services/bern-drg` 无任何改动（git status 确认，仅 `packages/shared-python` 9 个文件为共享批修改）。
> live 环境：http://127.0.0.1:8006，token 取自 :8001 cooperation/auth/login（user_admin）。
> **关键环境事实**：drg 库当前 `t_drg_mr / v_drg_mr_wide / medical_record_fact / t_drg_anomaly / t_drg_cn_catalog / t_drg_group` 全部 0 行（SELECT COUNT 实测）。审计注入数据已清理且无存量业务数据，故数据驱动型缺陷无法 live 复现，一律按当前代码静态判定；缺陷触发代码全部未变。
> 共享层复核：fix-log/shared-packages-fix.md 修复项（sqlbind、连接池/事务、JWT claims、Redis 降级等）均不落在本 23 条根因路径上；`t_drg_mr.实际住院（天）` 仍为 TEXT（V1__mysql_baseline.sql:185），行内 int()/float() 转换在服务层，无共享层兜底。无一条可判"已修✅(共享层)"。

## 汇总
| 状态 | 计数 |
|---|---|
| 未修 | 22 |
| 已修✅(共享层) | 0 |
| 未确认 | 0 |
| 延后-产品 | 1（BERNDRG-020） |
| 延后-迁移 | 0（014 修口含迁移层视图，计入未修并标注归属） |
| 延后-其他批 | 0 |
| 合计 | 23 |

## 逐条状态表
| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句）|
|---|---|---|---|---|
| BERNDRG-001 | P0 | 异常列表 int() 500 | 未修 | `sql/anomalies.py:114` 仍 `int(r["los_days"])` 无容错；`get_anomaly` 同型风险 :228-229；源列 TEXT（V1:185）。live GET /anomalies 200（表 0 行无法触发，静态属实）。 |
| BERNDRG-002 | P0 | handle 假 404 真写库 | 未修 | `sql/anomalies.py:250-261` UPDATE 自动提交后 :276 才调 get_anomaly 读校验；读崩溃 ValueError 经 `services/anomaly_service.py:37-38` 转 404；无事务包裹（服务未用事务上下文，共享层 SHR-006 不改变此路径）。 |
| BERNDRG-003 | P1 | drg-structure total/items 不一致 | 未修 | `medical_analytics_service.py:2415` total 仍 `COUNT(*) FROM t_drg_group` 无 JOIN，items :2408-2409 带 catalog JOIN。现两表 0 行（live total=0），幽灵记录代码未变。 |
| BERNDRG-004 | P1 | drg-structure 忽略 month_key | 未修 | :2400-2444 两分支均无 `analysis_period` 过滤，month_key 仅 :2462 回显；live `?month_key=2025-06` 返回 `period:"2025-06"` 证实回显误导仍在。 |
| BERNDRG-005 | P1 | 推理语义映射 MDCE vs 'E' 永不命中 | 未修 | :450-461 `DIAGNOSIS_MDC_MAP` 仍 'MDCB/MDCF/MDCE…'，查询 :927 `mdc_code = $1`；live `GET /inference?diagnosis_name=肺炎` 返回 matched:[]（现目录 0 行，但映射不匹配根因代码未变）。 |
| BERNDRG-006 | P1 | AVG 对 NULL 弃行、均值偏高 | 未修 | `_calc_period_stats` :2231-2236 非数字→NULL 后 `AVG()` 跳行、分母不用总行数；excel 各报表同模式（如 :264 avg_los）。代码未变。 |
| BERNDRG-007 | P1 | 医疗质量比率 >100% | 未修 | `excel_reports_service.py:286-294,303` 并发症分子按全科室病例计数、分母 surgeries，未限定手术人群；安全指标 S01 段 :201-227 同模式。代码未变。 |
| BERNDRG-008 | P1 | handle 无状态机/幂等 | 未修 | `sql/anomalies.py:250-256` `UPDATE … WHERE id=$4` 无前置状态约束、无转移表；重复处理覆盖 reviewer/reviewed_at。代码未变（静态，写路径禁 live）。 |
| BERNDRG-009 | P1 | POST /quality/data 不存在（405） | 未修 | `api/v1/quality.py` 仅 4 个 GET 路由，无 POST /data；前端 `api/quality.ts:319` 仍 `request.post('/quality/data')`、`QualityDashboard.vue:394` 仍调用。静态（live 写路径受限，审计 405 证据仍有效）。 |
| BERNDRG-010 | P1 | DrgGroupAnalysisDetail 路由不存在 | 未修 | `frontend/src/views/DrgGroupAnalysis.vue:327` 仍 push 该 name；`router/index.ts` 全部路由名 grep 无此名称（含 NotFound 兜底 :88）。 |
| BERNDRG-011 | P1 | 脏数据错误伪装 404 | 未修 | `services/anomaly_service.py:29-30,37-38` 仍无条件 `except ValueError → NotFoundError`；转换崩溃与"记录不存在"未分类。 |
| BERNDRG-012 | P2 | export report_type 无白名单 | 未修 | `medical_analytics_service.py:2512` 结尾仍 `return []`；live `GET /indicator-reports/export?report_type=BD%20nonsense` → 200 `{"total":0,"items":[]}` 复现。 |
| BERNDRG-013 | P2 | drg-structure status 无枚举校验 | 未修 | `api/v1/drg.py:103` 仍裸 `str`；live `?status=BDhack` → 200 且原样回显 `"status":"BDhack"`，走 else"未开展"分支。 |
| BERNDRG-014 | P2 | 脏字符串费用静默置 NULL 计入病例数 | 未修 | `medical_record_fact` 视图 REGEXP 不符→NULL（V1__mysql_baseline.sql:1993-2001），`get_drg_statistics` :2532-2539 `COUNT(*)` 照计、AVG 弃行，无入库校验/脏数据标记。根因跨迁移视图+服务层。 |
| BERNDRG-015 | P2 | DRGQuery 统计卡当前页口径当全局 | 未修 | `DRGQuery.vue:102-112` 四卡均由本页 tableData 汇总；仅首卡文案"本页病案数"，其余"总费用/平均住院日/待处理异常"仍全局口径文案；请求 :124 仅传 page/page_size。 |
| BERNDRG-016 | P2 | searchQuery/dateRange 参数无效 | 未修 | `DRGQuery.vue:9,18,91-92` 绑定 UI，但 `loadData` :124 `getAnomalies({page,page_size})` 未携带两变量，关键字/日期被丢弃。 |
| BERNDRG-017 | P2 | CSV 导出未防公式注入 | 未修 | `frontend/src/utils/export.ts:7-13` escapeCell 仍只做引号/逗号转义，无 `=+-@` 前缀防护。 |
| BERNDRG-018 | P2 | DRG 结构导出为 JSON 文件 | 未修 | `DrgStructureReport.vue:115-127` 仍 `JSON.stringify(res.items)` 下载 .json blob。 |
| BERNDRG-019 | P2 | disease_type 恒空 | 未修 | items 组装读 `r.get("cc_mcc_type")`（:2453），两分支 SELECT（:2402-2413, :2419-2433）均无该列，永远空串。 |
| BERNDRG-020 | P2 | cost_control 占比口径均值/均值 | 延后-产品 | `medical_analytics_service.py:2312,2315` 仍以 avg_drug/avg_cost 算占比，与逐例口径不等；代码与审计时一致。属口径选择（审计自评置信中、"可辩护但未注解"），需产品先定口径再改/加注。 |
| BERNDRG-021 | P2 | 后端 /statistics 前端无调用 | 未修 | 后端 `api/v1/drg.py:81-88` /statistics 存在；前端 grep 仅 quality.ts 的 supervision/incident statistics，DRGQuery 未接 /drg/statistics。与 015 同因，未修。 |
| BERNDRG-022 | P3 | medical_analytics_service 死代码 | 未修 | get_overview:193 / get_dept_stats:686 / get_guokao:975 / get_single_diseases:1264 与 1850（重复定义，后者遮蔽前者）/ get_records:1418 / get_quality_summary:1641 / get_quality_alerts:1698 / get_quality_trends:1802；全后端 grep 除本文件外零引用。 |
| BERNDRG-023 | P3 | `if False else None` 残留 | 未修 | `medical_analytics_service.py:2292` 该行原样存在，值恒 None，靠 :2294-2303 手动映射兜底。 |

## 待修清单（P0→P3，含归属）
| 优先级 | 编号 | 归属 | 修复要点 |
|---|---|---|---|
| P0 | BERNDRG-001 | 本单元（后端） | anomalies.py:114/228-229 安全转换（try/None 或 SQL ROUND），列表与详情统一 |
| P0 | BERNDRG-002 | 本单元（后端） | handle 路径整体事务（先读校验后写，失败回滚）；转换错误不得转 404 |
| P1 | BERNDRG-011 | 本单元（后端） | anomaly_service 仅无行→404，ValueError→5xx 并记日志 |
| P1 | BERNDRG-008 | 本单元（后端） | 状态转移表 + `WHERE status IN (...)` 乐观校验，幂等留痕 |
| P1 | BERNDRG-003 | 本单元（后端） | total 与 items 同 JOIN 口径 |
| P1 | BERNDRG-004 | 本单元（后端） | 加 `g.analysis_period=$x` 过滤，或撤前端月份筛选 |
| P1 | BERNDRG-005 | 本单元（后端） | DIAGNOSIS_MDC_MAP 改单字母码或查询侧 `CONCAT('MDC',mdc_code)` 对齐 |
| P1 | BERNDRG-006 | 本单元（后端） | 均值改 SUM/COUNT(*)，NULL 行显式披露缺失数 |
| P1 | BERNDRG-007 | 本单元（后端） | 并发症/安全指标分子加手术人群过滤，比率封顶校验 |
| P1 | BERNDRG-009 | 本单元（前+后端） | 后端补 POST /quality/data 或删前端死功能（QualityDashboard 录入） |
| P1 | BERNDRG-010 | 本单元（前端） | 补 DrgGroupAnalysisDetail 路由或改跳 DrgCaseDetail |
| P2 | BERNDRG-012 | 本单元（后端） | 非法 report_type raise→422，与 excel_reports 对齐 |
| P2 | BERNDRG-013 | 本单元（后端） | status 用 Literal['active','inactive'] 校验 |
| P2 | BERNDRG-014 | 迁移（视图）+ 本单元（入库校验） | 视图 CAST 口径统一；入库清洗+脏数据标记，勿静默 NULL 计入分母 |
| P2 | BERNDRG-015 | 本单元（前端） | 统计卡接 /statistics 全院口径或全部明示"本页" |
| P2 | BERNDRG-016 | 本单元（前端） | searchQuery/dateRange 纳入请求参数或撤控件 |
| P2 | BERNDRG-017 | 本单元（前端） | escapeCell 对 `=+-@` 前缀加 `'` 防公式注入 |
| P2 | BERNDRG-018 | 本单元（前端） | 导出走 excel/csv（复用 exportToCsv），禁 JSON blob |
| P2 | BERNDRG-019 | 本单元（后端） | SELECT 补 cc_mcc_type 或删契约字段 |
| P2 | BERNDRG-021 | 本单元（前端） | DRGQuery 接入 GET /drg/statistics（与 015 合并修） |
| P3 | BERNDRG-022 | 本单元（后端） | 删除死函数（含 1264/1850 重复定义的 get_single_diseases） |
| P3 | BERNDRG-023 | 本单元（后端） | 清理 :2292 `if False` 表达式 |
| 延后 | BERNDRG-020 | 产品口径 | 先定占比口径（逐例 vs 均值比），再改实现并注释；当前不排修复 |

### 复核备注
- 数据面为空（0 行）系环境无业务/同步数据所致；一旦 consume 同步灌入真实病案，001/002/006/014 类文本字段缺陷即会实际爆发，P0 两条应最先修。
- 本批 live 证据：anomalies 200/total=0、drg-structure 回显 period 与 status=BDhack 200、export 非法类型 200 空、inference 肺炎 matched:[]；mysql SELECT 确认六表 0 行、列 TEXT 类型。
- 23 条无一由共享层修复覆盖：`packages/shared-python` 改动（sqlbind/database/auth/redis/migration）不在上述任一缺陷根因链上；002 的事务性失败在服务层（未用事务上下文），SHR-006 不提供保护。
