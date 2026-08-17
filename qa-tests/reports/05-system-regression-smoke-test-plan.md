# 05 · 全系统回归 + 冒烟测试计划（测试步骤文档）

> 计划日期：2026-08-17 · 执行环境：本地开发环境（macOS，PostgreSQL + Redis + 5 后端 + 5 前端）
> 定位：一次系统性体检，产出六项结论——连通性、板块功能、数据充分性、代码冗余、架构健康度、优化方向
> 前序基线：BUGS.md（9 BUG 已修复，API 25/25 · 后端 20/20 · E2E 53/53）+ FIX-SUMMARY.md NEW-6（280 端点 / 52 页面三屋试验）

---

## 一、测试目标与关注点映射

| # | 用户关注点 | 对应测试阶段 | 交付结论 |
|---|-----------|-------------|---------|
| C1 | 系统连通性 | 阶段一（T1）冒烟 | 连通性矩阵：全通 / 部分通 / 不通清单 |
| C2 | 每个服务板块是否正常 | 阶段二（T2）回归 | 5 板块 ×（API/渲染/交互）三格结论 |
| C3 | 哪个板块无数据、需补模拟数据 | 阶段三（T3）数据盘点 | 空数据端点清单 + 种子数据方案 |
| C4 | 服务代码是否存在冗余 | 阶段四（T4）冗余审查 | 冗余清单（含 04 报告复核）+ 处置建议 |
| C5 | 架构是否存在问题 | 阶段五（T5）架构评估 | 架构风险清单（按严重度分级） |
| C6 | 下一步优化方向 | 阶段六（T6）汇总 | 优化路线图（P0/P1/P2 分级） |

执行顺序：**T1 → T2 → T3 → T4 → T5 → T6**，每阶段结束输出小结，全部完成后汇总为总报告 `05-system-regression-smoke-report.md`。

---

## 二、环境基线与资产清单

### 2.1 服务端口矩阵（已核实，来自 qa-tests/api_endpoints.json 与 run_e2e.py）

| 板块 | 后端 | 前端 | 业务域 |
|------|------|------|--------|
| cooperation-main 协作门户 | 8001 | 3001 | 登录/门户/领导驾驶舱/机构/审计 |
| uaca-pre 用户中心 | 8002 | 3002 | 用户/角色/字典/系统配置/审计日志 |
| quota 质控绩效 | 8003 | 3003 | 宏观决策 analytics + 指标运维 qc |
| administration 医务管理 | 8004 | 3004 | 医务综合 medical-admin + 医疗质控 medical-quality |
| bern-drg DRG 分析 | 8006 | 3006 | DRG 查询/分组分析/异常/质量看板 |

> 8005/3005 空缺属历史遗留，T5 架构评估时确认是否回收编号。

### 2.2 固定测试凭据（红线：不得修改）

- 账号：`user_admin` / `Admin@2026！`（用户指定，任何任务不得重置）
- 数据库：PostgreSQL `medical_supervision`（多 schema：admin/quota/drg/public…）

### 2.3 既有测试资产复用表（优先复用，禁止重复造轮子）

| 资产 | 用途 | 在本计划中的位置 |
|------|------|----------------|
| `qa-tests/e2e/run_e2e.py` | 59 用例全量 E2E（登录→门户→子系统→页面） | T1-S4、T2-R3 |
| `qa-tests/e2e/deep_scan.py` | 52 页面渲染扫描（XHR 状态/数据渲染/控制台错误） | T2-R3 |
| `qa-tests/e2e/interaction_scan.py` | 页面交互扫描（点击/分页） | T2-R4 |
| `qa-tests/api/api_matrix.py` + `api_endpoints.json` | 280 端点全量矩阵 | T2-R1 |
| `qa-tests/api/test_auth_security.py` / `test_refresh_rotation.py` / `test_invalid_writes.py` | 认证安全专项 | T2-R2 |
| `qa-tests/backend/test_dimensions.py` | 后端单元/维度测试 | T2-R5 |
| `qa-tests/reports/04-redundancy-report.md` | 上一轮冗余审查结论（A~E 组） | T4 复核基线 |
| `services/.venv/bin/python` | 统一 Python 运行时 | 全部命令 |

### 2.4 启动与状态检查

```bash
# 启动（若未运行）
./start-dev.sh

# 进程/端口占用速查
lsof -iTCP -sTCP:LISTEN -P | grep -E ':(3001|3002|3003|3004|3006|8001|8002|8003|8004|8006|5432|6379)'
```

---

## 三、阶段一（T1）· 冒烟：系统连通性

> 目标：10 分钟内判定"系统是否整体活着"。任何一步失败即记录为连通性故障，不阻塞后续阶段（但要标记受影响板块）。

### S1 基础设施层

| 步骤 | 命令 | 通过标准 |
|------|------|---------|
| 1.1 PostgreSQL | `psql -h localhost -U ywjg -d medical_supervision -c "SELECT 1"` | 返回 1 |
| 1.2 关键 schema 存在 | `psql ... -c "\dn"` | 含 admin/quota/drg/public |
| 1.3 Redis | `redis-cli ping` | PONG |
| 1.4 Redis 键规模 | `redis-cli dbsize` | >0（token 白名单在用） |

### S2 后端层（5 服务）

对每个后端执行（以 cooperation-main 为例，其余替换端口）：

```bash
# 健康探针（无认证端点）
curl -s -o /dev/null -w "%{http_code}" http://localhost:8001/health     # 期望 200
# OpenAPI 可达性（证明应用层完整启动）
curl -s -o /dev/null -w "%{http_code}" http://localhost:8001/docs      # 期望 200
# API 骨架
curl -s http://localhost:8001/openapi.json | python3 -c "import sys,json;print(len(json.load(sys.stdin)['paths']))"
```

| 服务 | /health | /docs | openapi paths 数 |
|------|---------|-------|------------------|
| cooperation-main:8001 | ☐ | ☐ | ☐ |
| uaca-pre:8002 | ☐ | ☐ | ☐ |
| quota:8003 | ☐ | ☐ | ☐ |
| administration:8004 | ☐ | ☐ | ☐ |
| bern-drg:8006 | ☐ | ☐ | ☐ |

### S3 前端层（5 SPA）

```bash
for p in 3001 3002 3003 3004 3006; do
  curl -s -o /dev/null -w "port $p → %{http_code}\n" http://localhost:$p/
done
```

通过标准：全部 200 且返回 HTML（非 vite 报错页）。

### S4 SSO 通路（门户 → 子系统）

复用 E2E 首选用例（覆盖登录→postMessage 注入→子系统免登跳转）：

```bash
services/.venv/bin/python qa-tests/e2e/run_e2e.py 2>&1 | tail -30
```

通过标准：59/59（或当前基线全绿）。重点盯 `portal-cards` 用例（历史上卡片跳转 404 出过 bug）。

### S5 交叉连通（前端 → 后端代理）

任选每个前端 1 个业务 XHR（浏览器 DevTools 或 Playwright network），确认 vite/nginx 代理到正确后端，无 502/504。

**T1 输出**：连通性矩阵一张表 + 故障清单（若有）。

---

## 四、阶段二（T2）· 回归：五板块功能正常性

> 目标：逐板块给出"正常 / 异常"结论。三层验证：API 层 → 渲染层 → 交互层。

### R1 API 全量回归（280 端点）

```bash
cd qa-tests && ../services/.venv/bin/python api/test_get_endpoints.py   # GET 全量
../services/.venv/bin/python api/test_invalid_writes.py                 # 无效写入（4xx 不 5xx）
../services/.venv/bin/python -m pytest api/ -q                          # 认证/安全用例集
```

判定规则：
- 无 token / 伪造 token → 必须 401
- 合法 token + 无效 ID → 必须 404/422，**严禁 500**
- 合法请求 → 200 且 JSON 结构符合 schema

### R2 认证与安全专项（对照 API 安全清单）

| 检查项 | 方法 | 通过标准 |
|--------|------|---------|
| 认证生效 | 无 token 访问全部端点 | 全部 401，无漏网 |
| Token 生命周期 | 过期 access / refresh 轮换 | refresh 旋转 + 旧 token 失效 |
| 越权（IDOR） | user_admin 访问他人资源 ID / 其他机构数据 | 403/404，不泄露数据 |
| 注入 | 参数注入 `' OR 1=1 --`、`%` 模糊注入 | 4xx 或空集，无 SQL 报错回显 |
| 错误信息泄露 | 触发 500 看响应体 | 无堆栈/SQL 片段泄露 |
| 限流 | 登录接口连打 20 次 | 有限流或锁定机制（记录现状） |
| 敏感字段 | 列表接口返回的手机号/身份证 | 脱敏展示 |

### R3 渲染层（52 页面）

```bash
services/.venv/bin/python qa-tests/e2e/deep_scan.py
```

逐页面记录：XHR 全 2xx、页面有数据渲染（非全空表格）、控制台 0 error。**此阶段同时为 T3 采集"哪些页面空数据"证据。**

### R4 交互层

```bash
services/.venv/bin/python qa-tests/e2e/interaction_scan.py
```

覆盖：按钮点击、分页、筛选、弹窗。历史上双重解包（BUG-6）和原生 fetch 401（BUG-7）都在交互层暴露。

### R5 后端单元测试

```bash
cd services && .venv/bin/python -m pytest ../qa-tests/backend/ -q
```

**T2 输出**：五板块三层数据表（示例）：

| 板块 | API（通过/总数） | 渲染（正常页/总数） | 交互 | 结论 |
|------|-----------------|--------------------|------|------|
| cooperation-main | / | / | ☐ | 正常/异常 |
| uaca-pre | / | / | ☐ | |
| quota | / | / | ☐ | |
| administration | / | / | ☐ | |
| bern-drg | / | / | ☐ | |

---

## 五、阶段三（T3）· 数据充分性盘点（空板块 → 模拟数据）

> 目标：回答"哪个板块现在无数据"。方法：不靠肉眼，逐核心列表端点统计 `total`。

### 3.1 盘点脚本（新增一次性脚本 `qa-tests/api/data_census.py`，测后按需保留）

对每个板块的**核心列表端点**（每板块 5~10 个，取自 api_endpoints.json）以 user_admin 登录后 GET，记录：

```json
{"service": "administration", "endpoint": "/api/v1/admin/credentials", "total": 0, "items_len": 0}
```

### 3.2 盘点范围（每板块至少覆盖其首页 Dashboard 依赖的全部端点）

| 板块 | 必查端点（首页数据依赖） |
|------|------------------------|
| cooperation-main | dashboard/overview、pending-tasks、alerts、leader |
| uaca-pre | users、roles、dicts、system-config、audit-logs |
| quota | analytics/overview、qc/metrics-dashboard、record-qc、accreditation |
| administration | med-admin 首页 4 端点、medical-quality 首页 4 端点（参照 deep_scan 页面清单） |
| bern-drg | quality-dashboard、anomalies、groups-analysis |

### 3.3 判定与模拟数据方案

- `total = 0` 且页面空 → 列入**空数据清单**
- 种子数据原则（吸取 04 报告 B1/B2 教训）：
  1. 统一前缀：`SEED_`（区别于历史 `AUTOTEST_`/`autotest_` 污染）
  2. 每板块一份 `seed_{service}.sql`/Python 脚本，幂等可重放、可整体回滚（`DELETE WHERE name LIKE 'SEED_%'`）
  3. 不触发现有触发器副作用链（或验证后接受）
  4. 补数后重跑该板块 deep_scan 页面验证渲染
- 数据库直查兜底：`SELECT relname, n_live_tup FROM pg_stat_user_tables` 快速定位 0 行表

**T3 输出**：空数据端点/表清单 + 种子数据脚本清单 + 补数后复验结果。

---

## 六、阶段四（T4）· 服务代码冗余审查

> 基线：04-redundancy-report.md（A~E 组）。本阶段做两件事：复核处置状态 + 新增结构性冗余扫描。

### 4.1 复核 04 报告遗留项

| 项 | 内容 | 复核方式 |
|----|------|---------|
| A1/A2 | `.pytest_cache/`、`.vite/` 是否已删/ignore | `ls -a` + .gitignore 检查 |
| C1 | 81 处 `t_admin_*` 异物（已修 BUG-2~9） | 重跑 04 报告第四节的 grep 命令，统计残留数 |
| D1/D2 | git 工作区 94 改动/11 未跟踪 是否已提交入库 | `git status --porcelain | wc -l` |
| D3 | docs/部署指南.md 真实密码是否脱敏 | grep 密码串 |
| B1/B2 | 29 测试账号 + AUTOTEST 课程是否仍在库 | psql count |

### 4.2 新增结构性冗余扫描（重点疑点）

| # | 疑点 | 验证方法 | 判定 |
|---|------|---------|------|
| Y1 | 各服务 backend 仍各自保留 `config.py/database.py/redis_client.py/security.py`，与 `packages/shared-python/ywjg_common` 并存——共享包是否真正被引用？ | `grep -r "ywjg_common" services/*/backend/src` + `grep -r "from .database" services/*/backend/src` | 双轨并存=冗余，列出未迁移服务清单 |
| Y2 | 前端 5 套重复 `utils/(request/chart/format/export/encrypt).ts`、`styles/design-tokens.css`、`icons/` 与 `@ywjg/shared` 并存 | `grep -r "@ywjg/shared" services/*/frontend/src` 对比各副本 diff | 重复实现清单 + 漂移检测（副本间 diff 不为空=已漂移） |
| Y3 | 前端 5 份 `vite.config.ts`/`nginx.conf`/Dockerfile 模板重复 | diff 相似度 | 可模板化程度 |
| Y4 | 5 份 requirements.txt 依赖版本漂移 | 逐行 diff | 版本不一致清单（锁定风险） |
| Y5 | 死代码：未被路由引用的 view/service/sql 常量 | `vulture` 或 grep 引用计数（04 报告 C2 方法） | 死代码清单 |
| Y6 | 后端各服务 main.py/启动样板重复度 | diff | 共享程度 |

### 4.3 冗余分级

- **R-冗余（应消除）**：同一逻辑双轨、死代码、缓存残留
- **S-合理（保留）**：微服务各自 requirements（04 报告 E1 结论）、各自 Dockerfile
- **D-待决策**：业务资料目录、qa-tests 去留（04 报告 A3/D2 遗留）

**T4 输出**：冗余清单（分 R/S/D 三级 + 处置建议 + 预估影响面）。

---

## 七、阶段五（T5）· 架构健康度评估

> 目标：回答"架构是不是有问题"。逐项检查、按严重度分级（A 阻塞上线 / B 应优化 / C 可接受）。

| # | 检查项 | 方法 | 风险参照 |
|---|--------|------|---------|
| A1 | 跨 schema 引用治理 | 扫描 `sql/*.py` 中跨 schema 表引用（如 quota→admin.t_admin_physician），核对 search_path 配置 | BUG-1 直接根因 |
| A2 | 共享包治理 | ywjg_common 是否语义化版本 + requirements 锁版本；@ywjg/shared 是否被 5 前端统一消费 | 项目约定 |
| A3 | 认证一致性 | 5 服务 JWT 密钥/算法/过期策略是否同源同配置；Redis 会话白名单是否全服务启用 | REDIS_ENABLED 约定 |
| A4 | 统一入口 | nginx 网关配置（gzip/静态缓存/健康检查/限流）是否齐备并作为唯一入口 | 生产入口约定 |
| A5 | 服务划分合理性 | administration 承载 26 个 API 模块（最重），是否应再拆（如 quality 独立） | 目录计数对比 |
| A6 | 端口规划 | 8005/3005 空缺、后端 8006 与前端 3006 跳号 | 编号回收或说明 |
| A7 | 依赖健康 | Python 3.14（前沿版）兼容性、依赖锁定、CI 矩阵覆盖 | 04 报告 E2 |
| A8 | 数据库架构 | 25 表/8 视图/3 函数/8 触发器与文档一致性；物化视图刷新机制 | schema_check.py |
| A9 | 可观测性 | pg_stat_statements 慢 SQL、服务日志规范、审计日志 user_name='system' 占 91.4%（ISS-1）是否修复 | 04 报告 B3 |
| A10 | 前端构建 | 5 前端 dist 构建是否全绿、`.env.production.local` 约定落地情况 | 记忆约定 |

**T5 输出**：架构风险清单（A/B/C 分级，每项附证据与整改建议）。

---

## 八、阶段六（T6）· 优化方向汇总

将 T1~T5 全部发现按以下模板汇总为路线图（不在本计划展开，测试完成后输出）：

| 优先级 | 定义 | 典型来源 |
|--------|------|---------|
| P0 | 阻碍上线/合规硬伤/安全隐患 | T2 安全项、T5-A 级 |
| P1 | 功能完整性/数据完整性 | T2 异常项、T3 空数据补种 |
| P2 | 可维护性/性能/工程效率 | T4 冗余消除、T5-B 级 |

总报告文件：`qa-tests/reports/05-system-regression-smoke-report.md`，含六项结论逐条对应第一章的 C1~C6。

---

## 九、通过标准（Gate）

| 阶段 | Gate |
|------|------|
| T1 | 基础设施 3/3 通、后端 5/5 健康、前端 5/5 可达、SSO E2E 全绿 |
| T2 | API 无 500（无效输入下）、渲染层 52 页 0 控制台错误、交互无 401/双重解包回归 |
| T3 | 空数据清单闭环：每个空板块要么补种后复验通过，要么明确标记"设计如此/暂无业务" |
| T4 | 每项冗余有 R/S/D 定级与处置建议（本轮只记录，删除动作另行确认） |
| T5 | 每项架构检查有 A/B/C 定级与证据 |
| T6 | 路线图可执行（每项有验收标准） |

## 十、执行约定

1. **本轮是"体检+补数+记录"，不是"大扫除"**：T4/T5 发现的问题只登记不定删，删除/重构经用户确认后另开任务（最小改动原则）。
2. 测试脚本统一放 `qa-tests/`，用完按用户以往要求清理临时脚本（保留可复用资产）。
3. 任何文件改动（含新增种子数据脚本）登记 CHANGELOG-AI.md；不触碰保护清单（packages/shared*、deploy/、.claude/ 等除非明确授权）。
4. 数据库写操作仅限 SEED_ 前缀数据，不动 user_admin 及真实业务数据。
5. 每阶段完成即出小结（对话内），全部完成出总报告，等用户确认后关闭。
