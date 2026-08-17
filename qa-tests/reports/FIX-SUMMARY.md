# 修复总结报告

> 修复轮次：2026-08-16（基于 BUGS.md 台账）
> 范围：9 个功能 BUG + 3 个安全合规问题 + 3 个修复中新发现问题
> 结果：全量回归 98/98 通过（API 25 · 后端 20 · E2E 53）

---

## 一、按问题 → 修复文件映射

| 问题 | 严重度 | 修改文件 | 修改内容 |
|------|--------|----------|----------|
| BUG-1 | P1 | `services/quota/backend/src/sql/departments.py` | `t_admin_physician` 全部加 `admin.` 前缀（跨 schema 显式引用） |
| BUG-2 | P1 | `services/administration/backend/src/services/credential_service.py` | 异物 `t_admin_cred_type` → `credential_type`（SQL 别名 + 响应 key） |
| BUG-3 | P0 | `services/administration/backend/src/schemas/credential.py` | `CredentialApply`/`CredentialQuery` 字段名恢复 `credential_type` |
| BUG-4 | P1 | （随 BUG-3） | 查询参数名恢复，筛选生效 |
| BUG-5 | P2 | （随 BUG-2） | 响应 key 恢复，类型列正常显示 |
| BUG-6 | P1 | `services/administration/frontend/src/views/TrainingCourses.vue`、`TrainingScores.vue`、`NoticeDetail.vue` | 双重解包 `res.data.items` → `res.items`（10 处） |
| BUG-7 | P2 | `services/administration/frontend/src/views/CommitteeList.vue`、`NewTechApply.vue`、`CommitteeMeetings.vue` | 原生 `fetch` → 认证 API 调用（4 处） |
| BUG-8 | P2 | `services/cooperation-main/backend/src/services/dashboard_service.py`、`schemas/dashboard.py` | 枚举异物恢复短名：CATEGORY_MAP / severity / SQL CASE / 权限码（17+ 处） |
| BUG-9 | P3 | `services/quota/backend/src/services/quality_service.py` | CATEGORY_MAP key 恢复短名 |
| ISS-1 | P0 | 5 个服务 `backend/src/database.py`（cooperation-main / uaca-pre / quota / administration / bern-drg）+ `credential_service.py` | `set_user_context` 自动按 user_id 补全真实 username；审计 module 名纠正 |
| ISS-2 | P1 | `docs/部署指南.md` | 真实密码 → `<YOUR_STRONG_PASSWORD>` 占位符 + 安全警告 |
| ISS-3 | P1 | （数据库操作，无代码改动） | 29 个测试用户 + 2 门测试课程软删（is_deleted=1） |
| NEW-1 | P1 | `services/administration/frontend/src/stores/auth.ts` | 删除 `result.refresh_token` 无效访问（后端无轮换，TS 构建报错） |
| NEW-2 | P1 | `services/administration/frontend/dist/`（重建产物） | `npm run build` 重建，使 F5/F6 源码修复生效 |
| NEW-3 | P2 | （无文件改动） | 服务改用 `start_new_session=True` 分离启动，避免随终端退出被杀 |
| NEW-4 | P1 | 4 个子服务前端 `src/router/guards.ts` + `src/utils/sso-init.ts`（uaca-pre / quota / bern-drg / administration）；附带修复 quota、bern-drg 的 `stores/auth.ts` TS 构建错误（与 NEW-1 同款） | 门户首次打开子服务闪现登录页：守卫在 `/auth/me` 竞态失败时直接跳 login。修复 = 多层防护：① `autoPreLogin` 加 3s 超时；② 门户来源窗口（`window.opener`）SSO 等待 2s→5s；③ 新增 `waitForSsoRefresh`：me 失败后清 token 等门户 500ms 重发 SSO_AUTH 再重试一次。验证：故障注入（首次 me 503）0 次途经 /login，自动恢复 |

## 二、共性根因分析

1. **批量替换异物（BUG-2/3/4/5/8/9 的共同根因）**：8-15 表重命名时，全局替换 `credential_type → t_admin_cred_type` 类操作误伤了 Python 字符串字面量、dict key、枚举值 —— 表名前缀混入了业务字段名。修复原则：**只有 SQL 的表引用处才带 schema 前缀，字段/枚举/权限码一律短名**。
2. **前端契约不一致（BUG-6/7）**：request 拦截器已统一解包，个别页面二次解包；个别组件绕过统一实例用原生 fetch 丢失认证头。修复原则：所有请求走 `@/utils/request` 与认证 API 封装。
3. **审计上下文断链（ISS-1）**：`set_user_context` 调用方多数只传 user_id 不传 user_name，触发器兜底写 "system"。修复原则：database 层自动补全，调用方无需逐个改。

## 三、数据变更（不可逆操作均未执行）

- 软删测试用户/课程：`UPDATE ... SET is_deleted=1`（可恢复，未物理删除）
- 审计历史 84,195 条 `system` 记录：**未改写**（保留审计链完整性，标注历史数据不可信）

## 四、回归验证

| 套件 | 结果 |
|------|------|
| api/test_auth_security.py | 14/14 ✅ |
| api/test_get_endpoints.py + test_invalid_writes.py | 11/11 ✅ |
| backend/test_dimensions.py | 20/20 ✅ |
| e2e/run_e2e.py（5 前端 53 路由） | 53/53 ✅ |

修复前后对比：140 GET 端点 500 数 2 → 0；E2E 失败页 3 → 0；资质申请（P0）不可用 → 可用。

## 五、遗留建议（不阻塞，供后续决策）

1. `start-dev.sh` 可考虑内置 nohup/setsid 守护（当前用外部分离启动规避，未改脚本——按用户要求保留不动）
2. 历史审计数据如需彻底治理，可离线批量标注 `historical=true` 标记
3. `qa-tests/` 目录在上线前可整体归档或移除（当前保留供复测）

---

## 六、架构改造落地记录（2026-08-16，用户已批准的范围）

按用户指示：除「start-dev.sh 裸 & 启动」一项保留不动外，其余全部完成。

### T1 后端：Refresh Token 轮换 + 吊销（已完成）
- 轮换：refresh 时旧 token 立即作废并签发新 token（Redis `rt:{jti}` 白名单，值 `{uid}:{epoch}`）
- 世代吊销：改密/重置密码 bump `rt-epoch:{uid}`，该用户全部已签发 refresh token 随即失效
- Redis 未启用时降级为进程内存存储（单进程可用，多 worker 必须启用 Redis）

### T2 前端：移除硬编码自动登录（已完成）
- 5 个前端删除 `AUTO_LOGIN_USER/PASS` 凭据与 `autoPreLogin`
- 认证统一改为：门户登录 → postMessage SSO 注入；测试经 API 登录注入 localStorage

### T3 前端：npm workspaces + `@ywjg/shared` 共享包（已完成）
- 根 `package.json` workspaces：`packages/*` + `services/*/frontend`
- `packages/shared`：`request`（axios 工厂）、`auth`（pinia store 工厂，含 refresh 轮换）、`sso`（postMessage + 等待/重试）、`router`（`setupChildGuards`/`setupPortalGuards`）
- 5 个前端改为唯一包名（`@ywjg/portal|uaca-pre|quota|administration|bern-drg`）+ 依赖 `@ywjg/shared@1.0.0`
- 各服务 `request.ts`/`stores/auth.ts`/`guards.ts`/`sso-init.ts` 变为薄 shim，业务代码零改动
- 删除 5 个服务级 `package-lock.json`（standalone `npm ci` 已不可用，根 lockfile 为唯一权威）
- 前端 Dockerfile 改为根上下文 workspaces 构建；compose `context: ../..`
- 新增根 `.dockerignore`

### T4 生产统一网关（已完成）
- `deploy/nginx-gateway/`：80 端口唯一入口；`/`→门户，`/uaca/`、`/quota/`、`/admin/`、`/drg/`→子前端（前缀改写），`/api/v1/*`→各后端
- 子前端 vite 增加 `base: VITE_BASE || '/'`，router 改 `createWebHistory(import.meta.env.BASE_URL)`
- 子服务 compose 构建参数：`VITE_BASE: /admin|/uaca|/quota|/drg/`
- 门户 `.env.production`：卡片 URL 改网关相对路径；`Portal.vue` 的 `new URL(s.url, window.location.origin)` 支持相对地址
- 补 3 个前端缺失的 `vite-env.d.ts`（bern-drg/quota/uaca-pre）

### T5 数据库备份（已完成）
- `deploy/backup/backup.sh`：pg_dump -Fc + 14 天保留（cron 调度）
- `deploy/backup/restore.sh`：pg_restore --clean 覆盖式恢复（二次确认）
- `deploy/backup/README.md`：备份/恢复/PITR 操作文档
- `docker-compose.infra.yml`：`archive_mode=on` + `wal_archive` 卷（WAL 归档）

### T6 CI（已完成）
- `.github/workflows/ci.yml`：
  - `frontend-build`：npm ci + 5 workspace 全量构建（vue-tsc + vite）
  - `backend-smoke`：矩阵 5 服务，pip install + compileall + 无 DB 应用导入冒烟（本地实测 24/32/62/158/24 路由导入成功）
  - `qa-tests`：手动触发（self-hosted runner `ywjg-dev`），跑 API 认证/轮换/GET 三套

### T7 慢 SQL 监控 + Redis 生产确认（已完成）
- `docker-compose.infra.yml`：`shared_preload_libraries=pg_stat_statements`
- `deploy/monitoring/slow_sql.sh`：TOP 慢 SQL（平均/总耗时、命中率），首次自动建扩展
- `env.conf.example`：新增 `REDIS_ENABLED=true` 及生产说明（refresh 轮换依赖，多 worker 必须 true）

### 回归验证（本次改造后）
- `pytest qa-tests/api qa-tests/backend`：**45/45 通过**
- E2E（新 dist + 共享包实现）：**53/53 页通过**，0 console 错误、0 5xx、0 白屏
- 前端构建：5 workspace 全部成功（含 vue-tsc 类型检查）

### 已知事项
- `docker-compose.infra.yml` 的 init SQL 挂载路径 `./归档文件/medical-supervision-遗留架构/...` 实际不存在（历史遗留，未改动；Docker 部署时需另行初始化库结构）
- 生产网关首次部署顺序：`docker network create platform-net` → infra → 各服务 → `deploy/nginx-gateway`

---

## 七、系统性体检（2026-08-16 第二轮：改造后全面复查）

### 体检范围与结论

| 检查项 | 结论 |
|--------|------|
| 网关配置一致性 | ✓ 通过（三层静态验证；Docker 未运行无法动态起网关） |
| 后端模块冗余 | ⚠ 存在 2 类冗余（不阻塞，见建议） |
| 前端内存泄漏 | ✗ 发现 7 处 → **已全部修复** |
| 前端冗余设计 | ⚠ ChartCard 组件两份已分叉（见建议） |
| pytest 回归 | ✓ 45/45 通过 |
| E2E 回归（新 dist） | ✓ 53/53 页通过，0 console 错误 / 0 5xx / 0 白屏 |

### 网关验证（三层静态一致性）

1. **容器名层**：网关 10 个 upstream 引用的容器名与各 compose `container_name` 完全一致
2. **API 前缀层**：网关 5 条 `/api/v1/*` location 与 5 个后端 `APIRouter(prefix=...)` 完全一致；`proxy_pass` 无 URI → 完整路径透传，正确
3. **前端路径层**：`VITE_BASE`（compose 构建参数）↔ 网关 location 前缀 ↔ 门户 `.env.production` 卡片 URL 三方一致
- 限制：本机 Docker daemon 未运行，无法 `nginx -t`/动态起容器。**建议首次部署时执行 `docker compose -f deploy/nginx-gateway/docker-compose.yml up -d` 后用 `docker exec ywjg-gateway nginx -t` 复验**

### 前端内存泄漏（7 处，已修复）

共性根因：SPA 页面切换时 `window` resize 监听器未移除 + ECharts 实例未 dispose，闭包互相引用导致无法 GC，随页面往返累积。

| 文件 | 问题 | 修复 |
|------|------|------|
| administration `DrugUsage.vue` | 匿名 resize 监听器 + 2 chart 无 dispose | 具名 handler + onUnmounted 移除/dispose |
| administration `CoreSystems.vue` | 同上（1 chart） | 同上 |
| administration `WardRounds.vue` | 同上（1 chart） | 同上 |
| administration `SatisfactionSurvey.vue` | 统计弹窗每次打开新建饼图实例不释放 | 实例入数组，弹窗关闭/组件卸载统一 dispose |
| quota `Accreditation.vue` | 匿名监听器 + 3 chart 无 dispose | 同 DrugUsage 模式 |
| quota `HomepageQC.vue` | 监听器无移除 + 3 chart 无 dispose | 补 onUnmounted |
| quota `RecordQC.vue` | 同上 | 同上 |

修复模式与既有规范页（bern-drg `SurgeryLevelQuery` 等）对齐。修复后 administration/quota 重新构建通过（vue-tsc + vite），相关页面 E2E 全绿。

**审查确认无泄漏项**：bern-drg 全部图表页 ✓；quota analytics 系列全部有 onUnmounted ✓；Portal/LeaderDashboard 定时器有清理 ✓；ChartCard 组件自带 dispose ✓。

**特性澄清（非缺陷）**：门户 Portal.vue 每 500ms 向子窗口重发 SSO token 直至窗口关闭——这是支撑「子应用刷新页面自动重注入 token」的有意设计，保留。

### 后端冗余（建议项，未改动）

| 项 | 现状 | 建议 |
|----|------|------|
| `redis_client.py` | 5 服务 md5 完全相同 | 可提取 Python 共享包（类似前端 @ywjg/shared） |
| `core/security.py` | 2 个功能等价版本（3+2 分叉，docstring/签名风格差异） | 统一为单版本，避免后续维护分叉 |
| `config.py`/`database.py` | 核心逻辑相同，仅连接参数不同 | 同上（收益中等，独立部署下可接受） |

未发现死代码、未使用导出、测试残留。

### 设计观察（P3，记录备查）

1. 网关 `location ~ ^/(docs|openapi.json)` 正则会劫持门户潜在的同名路由（门户当前无 /docs 路由，暂无影响）
2. infra compose init SQL 挂载路径不存在（上轮已记录，沿用）

### 回归证据（第二轮）

- `pytest qa-tests/api qa-tests/backend` → **45 passed**
- E2E（修复后 dist）→ **53/53 页通过**，0 console 错误、0 5xx、0 白屏
- 前端构建：administration ✓ / quota ✓（其余 3 个未改动）

---

## 后端共享包改造（ywjg-common v0.1.0，2026-08-16）

对应上表「后端冗余」建议项的落地：提取 5 服务重复的 config/database/security/redis_client 为 monorepo 本地共享包，服务保持独立部署（不新增服务/容器），业务代码 import 路径零改动。

### 变更清单

| 类别 | 文件 | 说明 |
|------|------|------|
| 新增 | `packages/shared-python/ywjg_common/{__init__,config,database,security,redis_client}.py` | 共享实现；`config` 增加 `init_settings(app_name)` 工厂、`database` 增加 `create_database(search_path)` 工厂 |
| 新增 | `packages/shared-python/pyproject.toml` | 包名 `ywjg-common` v0.1.0，依赖与各服务 requirements 一致 |
| 新增 | `packages/shared-python/tests/` | 24 个单测（配置工厂/AES/bcrypt/JWT/Redis 内存降级） |
| 替换 | 5 服务 `src/{config,database,redis_client}.py` + `src/core/security.py` | 改为 shim（12~25 行）：转发共享包并注入服务差异（app_name / search_path），业务代码相对导入不变 |
| 修改 | 5 服务 `requirements.txt` | 追加 `ywjg-common==0.1.0` 版本锁定（本地包，勿从 PyPI 拉取） |
| 修改 | 5 服务 `Dockerfile` | 构建上下文改为仓库根：`docker build -f services/X/backend/Dockerfile -t ywjg-X .`，先装共享包再装 requirements |
| 修改 | `.github/workflows/ci.yml` | backend-smoke 增加「安装后端共享包」步骤（pip install requirements 之前） |
| 修改 | `.gitignore` | env.conf 改为提交（项目公共环境变量，Docker 引用）；secrets/ 与 *.pem 保持忽略 |

### 顺带修复的原有缺陷

1. cooperation-main `config.py` 缺 `import logging`（aes_key_bytes 触发 NameError）→ 共享版已修复
2. `app_env/app_debug/app_name` 字段无 alias 且 `case_sensitive=True`，env.conf 的 `APP_ENV=production` 读不到，生产环境 ENCRYPTION_KEY 强制校验失效 → 共享版补 alias（APP_ENV/APP_DEBUG/APP_NAME）
3. JWT 密钥路径原依赖 `__file__` 相对定位（共享包化后失效）→ 改为环境变量优先 + `cwd/secrets/` 兜底（服务 cwd=backend/，与原 src/../secrets 等价）

### 安装与升级约定

- 本地开发：`services/.venv/bin/python -m pip install -e packages/shared-python`（已完成，editable 模式）
- CI：backend-smoke 先 `pip install packages/shared-python` 再装 requirements（已适配）
- Docker：仓库根为 context 构建（Dockerfile 已适配）
- 升级共享包：改代码 → 升 `pyproject.toml` 版本 → 同步 5 个 requirements.txt 锁定版本；单独升级某服务镜像时共享包随该服务镜像内嵌，互不影响

### 回归证据（第三轮，共享包化后）

- 共享包单测：**24/24 passed**
- 5 后端编译 + 应用导入冒烟：**5/5 PASS**（app_name/search_path 注入正确）
- `pytest qa-tests/api qa-tests/backend` → **45 passed**
- E2E → **53/53 页通过**（含登录链路，验证共享 security.py JWT 签发/校验正常）
- 健康检查 5/5（/health 返回各服务正确 app_name）

### 遗留说明

- `services/.venv` 的 pip 脚本 shebang 指向历史路径（项目迁移前），直接 `pip` 报 bad interpreter；请用 `services/.venv/bin/python -m pip`（本次安装即此方式，未重建 venv 以保留现有依赖）
- 共享 venv 为支撑 E2E 增装 `playwright` 包（测试依赖，浏览器缓存复用现有 chromium）
- uvicorn `reload=True` 仅监控服务目录，修改 `packages/shared-python` 代码后需手动重启对应服务生效

---

## 生产部署准备（2026-08-17）

目标：远程服务器 Docker 部署，全新空库（init SQL 初始化）。本机无 Docker，镜像构建与部署在服务器执行。

### 部署前修复的阻塞项

| 项 | 问题 | 修复 |
|----|------|------|
| infra init SQL 挂载 | 指向不存在的 `./归档文件/...` | 改挂 `./docs/数据库初始化脚本.sql`（4882 行全量脚本，仅空卷执行） |
| 5 服务 compose backend context | 共享包改造后 Dockerfile 需仓库根 context，compose 仍是 `./backend` | 统一改为 `context: ../..` + `dockerfile: services/X/backend/Dockerfile` |
| 跨文件 depends_on | `depends_on: postgresql/redis` 引用 infra compose 的服务，compose 解析直接报错 | 移除，改为启动顺序约定 + `restart: unless-stopped` 自动重试 |
| compose 变量插值 | `${DB_PASSWORD}` 插值不读 `env_file`（仅容器注入），直接 up 会得到空密码 | start-prod.sh 统一 `docker compose --env-file env.conf` 调用 |

### 新增部署资产

- `deploy/env.production.conf.example`：生产环境变量模板（APP_ENV=production、容器网络寻址 DB_HOST=postgresql/REDIS_HOST=redis、REDIS_ENABLED=true、占位符校验）
- `start-prod.sh` 重写为唯一生产入口（up/down/build/logs/restart/status）：compose V2 优先回退 V1；全部 compose 调用带 `--env-file env.conf`；APP_ENV=production 时硬校验占位符与 ENCRYPTION_KEY≥32；生成 5 服务共享 JWT 密钥对（deploy/secrets/ → 分发 services/X/secrets/，支撑跨服务 SSO）；infra 健康等待替代裸 sleep；网关改用 deploy/nginx-gateway/docker-compose.yml；新增 status 子命令与启动冒烟
- `.gitignore` 增加 `env.conf.bak.*`（服务器端备份不入库）
- 临时创建过 `deploy/deploy.sh` 后按单入口原则删除（能力已并入 start-prod.sh，避免双入口漂移）

### 验证

- 前端生产构建：根目录 `npm run build` → 5/5 dist 产出（quota 60 / administration 100 / bern-drg 23 / uaca-pre 19 / cooperation-main 11 assets）
- compose YAML 语法与结构断言：5 服务 backend context/dockerfile 正确、无 depends_on 残留、infra 挂载路径正确
- `bash -n deploy/deploy.sh` 语法通过

### 部署顺序（服务器执行）

```
1. git clone/pull → 仓库根
2. cp deploy/env.production.conf.example env.conf → 替换全部 <CHANGE_ME>
3. ./deploy/deploy.sh
4. crontab 挂 deploy/backup/backup.sh；CREATE EXTENSION pg_stat_statements
```

### 密钥策略（全新空库）

- 生产 ENCRYPTION_KEY：openssl rand -base64 32 生成，deploy.sh 校验 ≥32
- 生产 JWT：deploy.sh 自动生成 2048 RSA 密钥对（deploy/secrets/，不入库），分发给 5 服务（跨服务 SSO 需同一密钥对）
- 开发环境密钥与生产完全隔离；开发库数据不迁移

---

## NEW-8：SSO 架构升级——门户唯一登录页（方案 B，2026-08-17）

### 背景

用户提出：子服务必须有 /login 吗？有没有更好的微服务单点登录方案。评估后实施「门户唯一登录 + 生产同源 token 共享」：生产网关下门户与子服务同源（同 localStorage），门户登录后子服务直接可读；开发环境保留 postMessage 注入。

### 变更清单

| 类别 | 文件 | 说明 |
|------|------|------|
| 共享包 | `packages/shared/src/sso/index.ts` | 新增 `markChildApp()`/`isChildApp()`/`redirectToPortalLogin()`（BASE_URL 判断网关/开发，开发走 VITE_PORTAL_URL 默认 3001）；删除「/login 收到 token 自动 replace」分支 |
| 共享包 | `packages/shared/src/router/index.ts` | 子服务守卫失败（SSO 超时/用户信息加载失败）→ 跳门户 `/login?redirect=完整URL`；redirect 带 BASE_URL 子路径 |
| 共享包 | `packages/shared/src/request/index.ts` | 401 三分支：opener 等注入 / 子服务跳门户 / 门户跳自身登录 |
| 门户 | `views/Login.vue` | 登录成功 redirect 解析：门户路由 SPA 跳转 / 子服务地址整页跳 / 外域拒绝（防钓鱼），`router.resolve` 区分门户路由与网关子路径 |
| 4 子服务 | `router/index.ts` | 删除 /login 路由 |
| 4 子服务 | `views/Login.vue` | **删除文件**（-4） |
| 4 子服务 | `components/Layout/AppHeader.vue` | 退出登录 → `redirectToPortalLogin()`（原 `router.push('/login')`） |
| bern-drg | `utils/sso-init.ts` | 旧版独立实现（**缺 NEW-7 拒绝名单**）→ 改为共享 shim，顺带补齐修复 |

### 行为矩阵

| 场景 | 行为 |
|------|------|
| 生产：门户登录 → 打开子服务 | 同源 localStorage 直读，直接进入（postMessage 不再必要） |
| 生产：子服务 token 失效 | 跳门户登录 → 登录后自动跳回原子服务页面 |
| 开发：门户卡片打开子服务 | postMessage 注入（不变） |
| 开发：子服务过期跳门户登录后 | 跳回子服务（跨源无 token）→ 守卫超时回门户 → 已登录落门户首页，一次往返稳定（需再点卡片；生产无此绕路） |
| 任何环境：无效 token 循环注入 | NEW-7 拒绝名单 + 跳门户收敛，无闪动 |

### 验证（新增 `verify_portal_only_login.py` 5/5 + `verify_login_roundtrip.py` + 更新 `verify_sso_fix.py` 3/3）

| 场景 | 结果 |
|------|------|
| A 无 token 直达 3003 | 稳定跳 `3001/login?redirect=...`，无循环 |
| B 预置有效 token 直达 | 直接进入目标页 |
| C 等待窗口内 SSO 注入 | 守卫恢复进入目标页 |
| D 门户已登录访问 /login?redirect=子服务 | 落门户首页（防跨源死循环关键断链） |
| E 子服务 /login 路由 | 已移除，无旧登录页残留 |
| 真实表单登录闭环 | 登录 → 跳子服务 → 稳定，0 console 错误 |

全量回归：pytest 45/45 ✅ · E2E 59/59 ✅ · `build:local` 5 前端 ✅

---

## NEW-7：子服务登录页闪动死循环（3003/login 反复跳转，2026-08-17）

### 现象

从门户打开子服务（如 3003）后停在 /login 反复闪动跳不进去，只能手动点登录。

### 根因（三方共振）

| 参与方 | 行为 | 问题 |
|--------|------|------|
| 门户 `Portal.vue` | 每 500ms 向子窗口重发 token 直到窗口关闭 | 不校验自己 token 是否已失效，失效后持续注入无效值 |
| 子窗口 `sso/index.ts` | /login 收到 SSO_AUTH 即写 token 并 `replace` 回目标页 | 不验证 token 有效性 → 无效值也跳 |
| 子窗口 `request/index.ts` | 401 时清 token 并 `window.location.href='/login'` 整页跳 | 与守卫的 SSO 等待逻辑竞争，整页跳转打断恢复流程 |

循环链：注入无效 token → replace 到目标页 → `/auth/me` 401 → 整页跳 /login → 500ms 后又注入 → 又 replace……无限闪动。

### 修复（全在共享包，3 处最小改动）

| 文件 | 改动 |
|------|------|
| `packages/shared/src/sso/index.ts` | 新增 `markTokenRejected()` + 拒绝名单；message 处理器忽略已否决的同值 token（门户刷新出新值自动恢复接收） |
| `packages/shared/src/router/index.ts` | 守卫记录尝试的 token，`/auth/me` + refresh 均失败时标记否决 → 门户重发同值被忽略 → 5s 等待超时后 SPA 跳 /login 稳定停住 |
| `packages/shared/src/request/index.ts` | 401 时若有 `window.opener`（门户子窗口）只清 token 不再整页跳转（交由守卫恢复或跳登录）；401 提示 2s 节流防并发轰炸 |

### 修复后行为

- 门户 token 有效：子窗口自动进入目标页（不变）
- 门户 token 失效但 refresh_token 有效：子窗口 `tryRefresh` 轮换取新 token 自动恢复（不变）
- 两者都失效：子窗口一轮尝试后**稳定停在 /login**（无闪动），手动登录即用；门户刷新出新 token 后自动恢复接收

### 验证（`qa-tests/e2e/verify_sso_fix.py`，3/3 通过）

| 场景 | 结果 |
|------|------|
| A 无效 token 每 500ms 循环注入 16s（复现用户报告） | 仅 2 个 URL 跳变后收敛，最后 6s 稳定停在 /login |
| B 有效 token SSO 注入 | 自动进入 /analytics/overview，无回归 |
| C 直接访问 + 残留无效 token（无 opener） | 一次性跳 /login 后稳定，无循环 |

全量回归：E2E 59/59 ✅；dist 已 `build:local` 重建（5 前端）。

---

## NEW-6：全量逐条体检（API 逐条 ×3 态 + 前端逐页双层，2026-08-17）

> 范围：5 后端 280 端点逐条认证矩阵/正常流/异常流 + 5 前端 52 页渲染层与交互层分离扫描

### 测试方法（新增 3 个 qa-tests 脚本）

| 脚本 | 层级 | 覆盖 |
|------|------|------|
| `qa-tests/api/api_matrix.py` | API 层 | 280 端点 × 3 态（无 token 须 401、伪造 token 须 401、有效 token 不得 5xx）+ 异常流（非法 id → 4xx 非 500） |
| `qa-tests/e2e/deep_scan.py` | 渲染层 | 52 页：XHR/fetch 请求状态 + 表格/图表/空态渲染 + console 错误 |
| `qa-tests/e2e/interaction_scan.py` | 交互层 | 52 页：真实点击「查询/重置/刷新」按钮与分页器下一页，捕获交互触发的 API 错误 |

### 修复的 bug（2 个）

| ID | 严重度 | 端点/页面 | 根因 | 修复 |
|----|--------|-----------|------|------|
| NEW-6a | P1 | `GET /api/v1/quota/medical-analytics/disease-groups/{dx_code}` 500 | `medical_analytics_service.py` SQL 子查询关键字截断（`LECT`，应为 `SELECT`） | 恢复为 `SELECT`（[medical_analytics_service.py](file:///Users/aden/PycharmProjects/aden-zw/Claudezw/YWJG/services/quota/backend/src/services/medical_analytics_service.py)） |
| NEW-6b | P1 | `POST /api/v1/admin/notices/{id}/read`（不存在 id）500 | `mark_read` 未校验通知存在性，直接插入触发外键违反裸 500 | 先查 `t_admin_notice`，不存在抛 `NotFoundError` → 404（[notice_service.py](file:///Users/aden/PycharmProjects/aden-zw/Claudezw/YWJG/services/administration/backend/src/services/notice_service.py)） |

### 测试脚本自 bug（2 个，已修，勿重复踩）

1. HTTP 方法必须大写：h11 对小写 `get` 返回 400 `Invalid HTTP request`，曾误报大量端点异常 → `method.upper()`
2. 认证豁免白名单需含 `/auth/logout`：它用 body 中 refresh_token 吊销，无 Bearer 依赖，无 token 422 属正常

### 结果

- API 矩阵：280 端点 0 异常（修复后复扫全绿）→ `reports/api-matrix.json`
- 渲染层：52 页 0 API 错误 / 0 console 错误 → `reports/deep-scan.json`
- 交互层：52 页 0 异常（35+ 次按钮点击、17 次翻页均无错误）→ `reports/interaction-scan.json`
- 回归：pytest 45/45 ✅ · E2E 59/59（53 直达 + 6 卡片）✅

---

## NEW-5：门户卡片 404（本地 dist 被生产构建污染，2026-08-17）

### 现象

门户（localhost:3001）点击子服务卡片 404，如 /admin/medical-admin；全部 6 张卡片同样中招。

### 根因（双重失误）

1. **构建污染**：为生产准备执行根目录 `npm run build`（vite 默认 production 模式）→ `.env.production` 的网关相对路径（/admin/medical-admin 等）被打进 dist，覆盖了本地版；而 start-dev.sh 服务的正是 dist → window.open 相对 3001 解析 → 门户无此路由 → 404
2. **测试盲区**：E2E 仅做"直达路由"遍历（直接访问各子服务端口下的真实路由），从不点击门户卡片走 window.open 跨服务链路，故未发现

### 修复

| 项 | 内容 |
|----|------|
| 本地 dist 重建 | 新增 `npm run build:local`（根 + 5 前端，`vite build --mode development`）→ dist 恢复 localhost:300X 默认地址，网关相对路径清零 |
| 生产链路不变 | 前端 Dockerfile 仍用 `npm run build`（production 模式 + .env.production 相对路径，网关同源子路径正确） |
| E2E 盲区补齐 | run_e2e.py 新增 test_portal_cards：真实点击 6 张卡片，断言弹窗 URL 前缀（必须是 3002/3003/3004/3006 而非 3001）+ 页面可达非空；此类污染今后会被立即捕获 |

### 验证

- dist 内容核验：Portal 打包产物含 localhost:3002/3003/3004/3006，无 /admin/ 等相对路径
- E2E 59/59（53 直达路由 + 6 卡片跳转）全通过，卡片落点如 医务综合→3004/medical-admin/physicians

### 使用约定（重要）

- **本地开发/演示（start-dev.sh）**：前端改动后用 `npm run build:local` 重建，勿用 `npm run build`
- **生产镜像**：Docker 内自动 production 构建，无需干预
