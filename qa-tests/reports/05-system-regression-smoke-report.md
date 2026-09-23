# 05 系统回归与冒烟测试总报告

- 日期：2026-08-17
- 执行：Trae 工程师 Agent（按 [05-system-regression-smoke-test-plan.md](05-system-regression-smoke-test-plan.md) 执行）
- 环境：本地开发环境（macOS，Python 3.14.6，PostgreSQL medical_supervision，REDIS_ENABLED=false）
- 账号：user_admin（凭据见 qa-tests/conftest.py，全绿）

## 0. 结果总览

| 维度 | 结果 | 结论 |
|------|------|------|
| T1 连通性 | 5 后端 + 5 前端 + SSO 门户跳转全通 | 通过 |
| T2 API 回归 | 280 端点探测 0 BUG；140 GET 深测 0 个 5xx | 通过 |
| T2 认证安全 | 无 token/伪 token 100% 401；越权写 100% 4xx | 通过 |
| T2 页面回归 | 深扫 52 页 0 异常；E2E 59/59 全绿 | 通过 |
| T2 后端单测 | pytest 45/45 | 通过 |
| T3 数据盘点 | 种子注入后 36 板块全部有数据（含 2 个聚合看板） | 通过 |
| T4 冗余审查 | 新发现死代码 ~646 行/17 文件；模板冗余 3 类 | 有遗留 |
| T5 架构评估 | 10 项中 6 项达标，3 项缺口（A4/A5/A9），1 项低风险 | 有缺口 |

**总体结论：功能与连通性全绿，可支撑演示/验收；架构存在 3 项需排期的缺口（网关能力、服务划分、审计可观测性），冗余清理有明确清单。**

---

## 1. T1 冒烟：连通性矩阵

| 服务 | 端口 | /health | 前端 | SSO |
|------|------|---------|------|-----|
| cooperation-main | 8001 / 3001 | OK | OK | 门户宿主 |
| uaca-pre | 8002 / 3002 | OK | OK | postMessage 注入 OK |
| quota | 8003 / 3003 | OK | OK | OK |
| administration | 8004 / 3004 | OK | OK | OK |
| bern-drg | 8006 / 3006 | OK | OK | OK |

- Redis：REDIS_ENABLED=false 为本地预期（多实例部署必须开启，见部署清单）
- 门户 6 张服务卡 → 弹窗跳转全部命中目标路由（E2E portal-card 6/6）

## 2. T2 回归测试

### 2.1 API 矩阵（280 端点）
- 探测 280 端点：无 token/伪 token → 100% 401；合法 token + 非法 ID → 0 个 500（`api-matrix.json`）
- GET 深测 140 端点：139 OK + 1 个"200 非 JSON"（`/admin/physicians/export` 文件下载，属预期行为）；0 个 5xx（`get-endpoint-scan.json`）

### 2.2 页面与交互
- 深扫 52 页：XHR 全 200、0 console error、0 空白页（`deep-scan.json`，重跑于种子数据后）
- 交互扫描 52 页：35+ 次点击、17 次分页，0 失败（`interaction-scan.json`）
- E2E 全链路（登录→门户→子系统→卡片跳转）：**59/59**（`e2e-scan.json`，2026-08-17 重跑）

### 2.3 本轮发现并修复的 BUG（T2 期间）

| # | 端点/页面 | 根因 | 修复 |
|---|-----------|------|------|
| 1 | GET /quota/medical-analytics/disease-groups/{id} | SQL 关键字截断致 500 | medical_analytics_service.py 修正 SQL |
| 2 | POST /admin/notices/{id}/read | 无存在性校验，500 应为 404 | notice_service.py 补校验 |
| 3 | GET /admin/assessments | SQL 缺 JOIN 列，asyncpg KeyError | sql/assessments.py 补 physician_name 等 3 列 |
| 4 | GET /admin/training/results/statistics | fetchval 应为 fetchrow | training_service.py 修正 |
| 5 | GET /admin/training/courses?course_type=&keyword= | 空串过滤参数误当条件 | list_courses 空串归一为 None |

修复后复测：pytest 45/45、E2E 59/59、深扫 52/52。

## 3. T3 数据盘点

- 盘点前：36 个数据板块中 19 个空（涉及 24 张空表）
- 方案：`qa-tests/seed_test_data.sql`——SEED_ 前缀、幂等（先删后插）、外键引用真实主键
- 注入域：委员会、医师考核、培训课程/报名/考试、风险规则/预警、投诉、新技术、MDT、额度指标（13 张表）
- 验证（2026-08-17 重跑 data_census）：
  - incidents=319、notices=18、new-tech=3、complaints=3、anomalies=80、groups/analysis=148 等全部非零
  - cooperation 门户两大看板（overview/leader）返回聚合结构非空（kpi.total_physicians=175、incident_trend 有值）
- 回滚方式：按 SEED_ 前缀 DELETE（脚本头部附语句）

> 2026-09-22 更新（MySQL 迁移）：从仓库脚本重建的新库没有历史科室/账号/医师，上述依赖真实主键的写法已改为
> 种子脚本自带基准行（科室 901-903、账号 9001、医师 88-93，见 `seed_test_data.sql` 的 0b 段）；
> 本节的 incidents/physicians 等数字是当时连着 PG 开发库跑出来的，重建库上不再成立。

## 4. T4 冗余审查

### 4.1 04 报告遗留复核

| 项 | 现状 | 结论 |
|----|------|------|
| A1/A2 缓存残留 | .pytest_cache/.vite 已清理并入 .gitignore | 已闭环 |
| C1 t_admin_* 非 SQL 残留 | 仍余 22 处（前端类型/文档引用，非运行时） | 低危，随迭代清理 |
| D1 git 工作区 | 236 处变更未提交 | 待用户决策提交节奏 |
| D3 部署指南密码 | 已按规范处理 | 已闭环 |
| B1 测试数据 | 29 个测试账号 + 2 条 AUTOTEST 课程在库 | 待决策：演示环境保留 / 生产前清除 |

### 4.2 新疑点扫描（Y1~Y6）

| 项 | 发现 | 定级 |
|----|------|------|
| Y1 共享包收敛 | ywjg_common 被 5 服务引用；本地 database.py/security.py 均为 8~24 行转发 shim | 达标（正确模式） |
| Y2 前端 utils | chart.ts(66行)/encrypt.ts(8行) 5 份字节级拷贝且 **0 引用**；export.ts 仅 quota 用（4 份死拷贝）；format.ts 3 份死拷贝 | **死代码 ~646 行/17 文件，建议删除或上收 @ywjg/shared** |
| Y3 模板冗余 | vite.config.ts / nginx.conf / Dockerfile 各 5 份，差异仅端口/服务名（约 10/40 行） | 低优先（可 ARG 参数化，暂不动） |
| Y4 requirements.txt | 5 份内容一致、无版本漂移；但注释头全部误写"uaca-pre 后端依赖" | 文档瑕疵，低优先 |
| Y5 死代码 | 见 Y2（utils 为主要来源） | 中收益、零风险清理项 |
| Y6 main.py 样板 | 74 行/服务，差异仅服务名 + quota 种子逻辑 | 可接受，不冗余 |

## 5. T5 架构评估（A1~A10）

| # | 检查项 | 证据 | 定级 |
|---|--------|------|------|
| A1 | 跨 schema 引用 | quota→admin.t_admin_physician 5 处，全部显式 schema 前缀 | 达标（建议文档声明依赖方向） |
| A2 | 共享包治理 | ywjg-common==0.1.0 锁版本；@ywjg/shared 5 前端统一消费 | 达标 |
| A3 | 认证一致性 | JWT 配置同源 ywjg_common（RS256/30min/7d），5 服务 shim 转发 | 达标 |
| A4 | 统一入口能力 | deploy/nginx-gateway/nginx.conf 仅有路由+超时+body size；**缺 gzip、静态缓存、健康检查、limit_req** | **缺口（违反生产入口约定，最高优先）** |
| A5 | 服务划分 | 端点分布 administration 153 / quota 57 / uaca-pre 27 / cooperation 19 / bern-drg 19（administration 占 56%） | **偏科（建议二阶段拆 quality 域）** |
| A6 | 端口规划 | 8005/3005 空缺，bern-drg 用 8006/3006 跳号 | 低（文档说明即可） |
| A7 | 依赖健康 | 本地 Python 3.14 vs CI 3.11；requirements 用 `>=` 无上界 | 中风险（建议 CI 加 3.14 矩阵 + 锁上界） |
| A8 | 数据库架构 | mv_quality_trend_monthly 录入即 CONCURRENTLY 刷新，失败不阻断主流程 | 达标（可选：加定时兜底刷新） |
| A9 | 可观测性 | audit_log 94,418 行：user_name='system' 86,459（91.6%）、空 7,957（8.4%）、'admin' 2 | **缺口（ISS-1 未修复，服务间调用未透传真实用户）** |
| A10 | 前端构建 | 5 个 dist 全部存在且 index.html OK；.env.production.local 约定已落地 | 达标 |

## 6. 缺陷与风险清单

| 级别 | 项 | 影响 | 建议 |
|------|----|------|------|
| P0 | A4 网关缺 gzip/静态缓存/健康检查/限流 | 生产性能与安全基线不满足 | ~~上线前补齐 4 项配置~~ **已修复（08-17 20:50）**：gzip+静态 30d 缓存+/healthz+双档限流 |
| P0 | A9 审计 user_name 91.6% 为 'system' | 审计追溯失效（合规风险） | **增量已修复（08-17 20:50）**：登录路径透传真实用户实测生效；存量 92% 为历史批量导入（语义正确），交互写路径建议随迭代补 set_user_context |
| P1 | A7 Python 3.14(本地) vs 3.11(CI) 漂移 | 本地过、CI 挂或反之 | CI 矩阵加 3.14；requirements 锁上界 |
| P1 | Y2 前端死代码 ~646 行 | 维护噪声 | 删除 0 引用文件；export/format 上收 shared |
| P2 | A5 administration 端点过重 | 迭代/发布粒度粗 | 二阶段评估拆 quality 子域 |
| P2 | B1 测试账号 29 个 + AUTOTEST 课程 | 生产残留风险 | 上线清单加"数据清洗"步骤 |
| P2 | A6 端口跳号 / Y4 注释头错位 | 文档一致性 | 随下次文档更新顺带处理 |

## 7. 优化路线图

**第一阶段（上线阻断项，建议本迭代完成）**
1. 网关补 gzip + 静态资源 expires + /health 探活 + login 接口 limit_req（A4）
2. 审计日志真实用户透传（A9）：入口服务签发→下游服务从请求头/X-User 上下文取值
3. CI 增加Python 3.14 冒烟矩阵（A7）

**第二阶段（体验与可维护性）**
4. 清理前端死代码 17 文件；export/format/chart 上收 @ywjg/shared（Y2/Y5）
5. 物化视图加每日定时兜底刷新（A8 可选项）
6. 数据清洗脚本：SEED_/测试账号/AUTOTEST 一键清除（B1），入部署前检查清单

**第三阶段（架构演进，按需排期）**
7. administration 拆分评估：quality 域（ward-rounds/drug-usage/mdt/incidents 等）独立成服务（A5）
8. 模板参数化：vite.config/nginx.conf/Dockerfile 用 ARG/生成脚本去重（Y3）
9. 慢 SQL 基线：pg_stat_statements + slow_sql.sh 接入周报（A9 延伸）

## 8. 测试资产索引

| 资产 | 用途 |
|------|------|
| qa-tests/reports/*.json | 7 份机器可读扫描结果（api-matrix/deep-scan/e2e-scan/interaction-scan/data-census/get-endpoint-scan/unauth-scan） |
| qa-tests/seed_test_data.sql | 幂等种子数据（SEED_ 前缀可回滚） |
| qa-tests/e2e/run_e2e.py | 59 项全链路回归（改前端构建/配置/认证后必跑） |
| qa-tests/reports/screenshots/ | 52 页截图存档 |

---

*本报告由自动化扫描 + 人工复核生成；所有数字可在对应 JSON/脚本中复现。*
