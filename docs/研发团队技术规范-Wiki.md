# 研发团队技术规范 Wiki（YWJG）

> 本规范适用于项目全生命周期，统一约束技术栈、代码书写、数据库设计、容器交付、测试质量、日志、版本管理与变更记录、知识库沉淀。
>
> ⚠️ 本文档已按**公司工程规范**统一口径，替代此前"PostgreSQL 与 MySQL 共存"的过渡写法。**默认数据库为 MySQL 8.0**，涉及 PostgreSQL 的内容一律不再作为现行标准。
> 各章节为唯一权威：与历史文档/代码冲突时，以本文档为准（存量不符合处须按约定逐步迁移对齐）。

## 章节速览

0. [纵览规范](#0-纵览规范)
1. [前端规范](#1-前端规范)
2. [后端规范](#2-后端规范)
3. [数据库规范](#3-数据库规范)
4. [容器规范](#4-容器规范)
5. [QA（测试与质量门禁）](#5-qa测试与质量门禁)
6. [日志规范](#6-日志规范)
7. [代码版本管理](#7-代码版本管理)
8. [Agent 书写变更管理](#8-agent-书写变更管理)
9. [知识库管理](#9-知识库管理)

---

## 0. 纵览规范

### 0.1 沟通与协作要求

- **语言**：全程中文沟通，专业、简洁、不冗余废话。
- **思路先行**：先给出整体实现思路，再提供完整可直接运行的代码。
- **固定流程**：编写代码 → 自我检查 → 更新设计文档（改动同时沉淀到 `docs/` 与 `CHANGELOG-AI.md`）。
- **先冒烟后回归**：新功能/改动先跑冒烟，再做全量回归（见 [§5](#5-qa测试与质量门禁)）。

### 0.2 技术栈总览

| 层 | 技术 | 版本 | 约束/说明 |
|----|------|------|----------|
| 后端语言 | Python | **3.11+** | 所有服务统一，PEP 8 |
| Web 框架 | FastAPI | >=0.115 | 前后端分离，API 驱动 |
| ASGI 服务器 | uvicorn[standard] | >=0.34 | |
| 数据库 | **MySQL** | **8.0+** | 唯一现行数据库引擎，见 [§3](#3-数据库规范) |
| DB 驱动 | aiomysql / asyncmy | 锁版本 | **严禁使用 ORM** |
| 认证 | PyJWT | 2.10 | RS256 非对称签名 |
| 加密 | cryptography / bcrypt | 44.0 / 4.2 | AES-256 敏感数据 |
| 数据校验 | pydantic / pydantic-settings | 2.11+ | |
| 缓存 | Redis | 5.2（可选） | `REDIS_ENABLED=false` 时走内存降级，**仅限本地单机开发/测试**，见 §0.2 下方注 |
| 调度 | APScheduler | >=3.10,<4 | 跑批/消费任务 |
| 办公文档 | openpyxl | >=3.1 | Excel 导入导出 |
| 前端语言 | TypeScript | **5.x** | |
| 前端框架 | Vue | **3.x** | |
| UI 库 | Element Plus | ^2.5 | 全局注册图标 |
| 路由/状态 | vue-router / pinia | ^4 / ^2 | |
| 图表 | ECharts | ^6 | |
| 前端构建 | Vite + vue-tsc | ^5 | `build = vue-tsc --noEmit && vite build` |
| 容器化 | Docker / docker compose | >=24 / ^2 | 见 [§4](#4-容器规范) |
| 结构迁移 | **Flyway / Liquibase** | 公司标准 | 见 §3.6，替代自研 Runner |

### 0.3 版本强制约束

**后端**（`requirements.txt`）：
- 框架/工具链用 `>=`，保持向前兼容；
- **强绑定核心库**用 `==` 锁死（`aiomysql==X.Y`、`bcrypt==4.2.1`、`PyJWT==2.10.1`、`cryptography==44.0.0`）；
- 共享本地包 `ywjg-common==0.1.0`（monorepo，先 `pip install packages/shared-python`）。

**前端**（`package.json`）：
- 大版本用 `^`；`package.json` 变更必须 review，禁止随意升级破坏 UI/类型。

**共享包**：跨服务逻辑（审计上下文、加解密、通用异常）放 `packages/shared-python/ywjg_common/` 与 `packages/shared/`，**禁止在服务里复制粘贴实现**。

**Redis 内存降级约束**：

- 内存降级（`REDIS_ENABLED=false`）**仅限本地单机开发与测试环境**。
- **生产/预发等多实例环境必须强制连接 Redis**，禁止启用内存降级——否则多个实例各自持有不一致的缓存状态（如权限/会话哈希），轮询请求时用户权限会"跳跃"。
- 多实例部署时，随会话/缓存数据一律走 Redis 等共享存储，不落进程内内存。

### 0.4 工程结构与微服务边界

```
services/<svc>/backend/
  ├── requirements.txt
  ├── Dockerfile
  ├── db/migration/          # 该服务拥有的数据库迁移脚本（V{n}__描述.sql，Flyway/Liquibase）
  └── src/
      ├── main.py            # 入口（lifespan 启动迁移 + 连接池）
      ├── config.py          # pydantic-settings（统一来自环境变量）
      ├── database.py        # 连接池封装
      ├── redis_client.py
      ├── api/v1/            # 路由层（瘦）
      ├── services/          # 业务层（厚），命名 <domain>_service.py
      ├── schemas/           # pydantic 请求/响应
      ├── core/              # 异常、安全、依赖注入
      ├── consume/           # 定时/后台任务
      └── sql/               # ★ 原生 SQL 集中目录（严禁散落在 service 里）
```

- **API 根**：默认 `/api/v1/<domain>`；健康检查 `/health`、文档 `/openapi`、`/docs`。
- **微服务边界**：administration / bern-drg / cooperation-main / quota / uaca-pre（5 个后端服务），后续新增服务沿用同样式。
- 服务职责单一、数据归属明确（见 §3.2），禁止跨服务无序写库。

---

## 1. 前端规范

### 1.1 视觉与交互设计（医疗质量管理平台）

> 定位：一个**严肃、高效、值得信赖**的医疗质量管理平台。视觉以**清爽蓝紫调**为主，配合**语义化警示色（红/橙/绿）**，营造专业可信感。整体克制而不失层次，**数字信息优先**，避免装饰性元素干扰数据阅读。

**核心特征：**

- 数据为中心：驾驶舱式信息密度，KPI 高可读性优先。
- KPI 单元格：独立浅色语义背景（红橙绿按指标健康度着色）。
- 卡片：轻阴影 + 圆角；`hover` 轻微上浮增强交互感。
- 布局：左侧深色渐变侧边栏（子系统集成层）vs 顶部白色顶栏（门户层）。

**质量铁律：**

- 页面必须**响应式**，适配不同屏幕，无布局错乱。
- 浏览器控制台**无任何报错、无冗余警告**。

> 细化视图规范（色板/字体/组件）见 `DESIGN.md`。

### 1.2 工程结构

```
src/
  ├── views/            # 页面组件（single-file），单词驼峰 e.g. PhysicianList.vue
  ├── components/       # 复用组件；Layout/ 布局（AppLayout/AppSidebar/AppHeader/域 Layout）
  ├── router/           # index.ts 路由表 + guards.ts 守卫
  ├── stores/           # pinia（auth/user/institution）
  ├── api/              # 接口封装
  ├── utils/            # request.ts（axios）、格式化、加密、sso-init.ts
  ├── styles/           # 全局样式
  ├── types/
  └── main.ts           # 注册 ElementPlus 图标 + SSO 初始化 + Router/Pinia
```

### 1.3 编码约束

- **路由表与菜单 index 必须一致**：`router.push(index)` 的 `index` 必须等于路由 `path`，否则 404（教训：历史菜单少 `/medical-admin` 前缀导致 404）。
- **SSO**：登录态统一存 `localStorage(access_token/refresh_token)`，跨窗口靠 `postMessage`，**禁止把 token 拼进 URL**。
- **Token 存储安全（防 XSS 窃取）**：高敏感的 `refresh_token` **禁止落入 `localStorage`**（XSS 可直接盗取并持久劫持会话），应存 **HttpOnly + Secure + SameSite** Cookie（JS 不可读）。`access_token` 短效（如 30min）可放内存/`localStorage`，配合 refresh 轮换。选用何种策略与 SSO 跨窗口 `postMessage` 方式的取 token 途径一致，避免二者冲突。
- **请求封装**：所有请求走 `utils/request.ts`（统一加 token、统一解包、统一错误处理，401 → 跳登录）。
- **类型**：TS 严格；`vue-tsc --noEmit` 无错误是构建前必须。
- **环境变量**：服务地址一律 `import.meta.env.VITE_*` 兜底（不写死）。
- **ECharts**：类型用 `as const` 收敛（`type:'category' as const`）。

**HTML / CSS / JS 书写约定：**

- 模板缩进 2 空格；HTML5 语义化标签；**结构/样式/行为分离**（`<style scoped>`）。
- CSS 类名 **kebab-case**；BEM 语义倾向。
- JS/TS：**ES6+**；变量/函数**小驼峰**；组件名**单词驼峰**。
- 异步统一 `async/await`，避免深层 `then` 回调。
- 响应式 + 控制台零报错零冗余警告。

---

## 2. 后端规范

### 2.1 数据访问铁律

1. **严禁 ORM**（SQLAlchemy / Tortoise 一律禁止），只允许原生明文 SQL。
2. **SQL 集中到 `sql/*.py`**，大写常量命名。
3. **强制参数化**：动态条件用自增占位符（MySQL 用 `%s`），分页 `LIMIT %s,%s`。**禁止字符串拼接变量**（防注入）。
4. **深分页治理**：大表（日志/记录/流水，百万级）**禁止大偏移量分页**（`LIMIT 1000000,20` 会全表扫描回表慢查询）。改用**游标/Keyset 分页**：`WHERE id > %s ORDER BY id LIMIT %s`（用索引避免深偏移）；列表接口优先支持 `cursor` 参数而非仅 `page` 大偏移。
5. **软删除**：一律 `is_deleted = 0`，查询默认 `WHERE is_deleted = 0`。
6. **审计字段**：`created_at / updated_at / created_by / updated_by`，见 §3.4。

### 2.2 分层职责

- **api/v1 路由 = 薄壳**：只做参数绑定 + 调 service + 异常映射，禁止塞业务逻辑。
- **services = 业务核心**：单方法 `async def xxx(...)`，返回 dict。
- **schemas**：pydantic 出参入参，杜绝裸 `dict()`。
- **错误处理**：统一 `core/exceptions.py`（`NotFoundError` 等），禁止手抛裸 HTTPException。
- **日志**：见 [§6](#6-日志规范)。

### 2.3 安全基线

- **认证**：JWT（RS256），access + refresh 双令牌。
- **敏感数据**：身份证号、手机号 **AES-256 加密落库**，列表**脱敏展示**。
- **密钥治理**：凭证/密码**严禁写死进源码**，一律走环境变量；生产缺密钥快速失败。
- **CORS**：白名单限定，生产收紧。
- **审计**：敏感操作经 DB 触发器 + 用户上下文写入 `audit_log`。
- **越权防护（BOLA/IDOR）**：医疗数据（患者/病历/处方等）**严禁依赖前端隐藏或"不暴露"来防越权**。凡按 ID 拉取资源（`GET /xxx/{id}`），服务层必须校验该资源**归属当前用户/组织**（`WHERE id=? AND org_id=?` 等），杜绝通过自增 ID 枚举遍历他人数据。对外暴露的业务主键，在可复用/可枚举场景优先考虑 **Snowflake / UUID / NanoID**；若沿用自增 ID，则必须叠加上述数据级鉴权。

### 2.4 Python 编码约定

- **版本**：Python 3.11+；遵循 **PEP 8**；缩进 4 空格；命名 snake_case。
- **类型与注释**：所有函数加类型注解 + 标准 docstring（参数/返回/异常说明）。
- **异常处理**：完善捕获；接口入参出参定义清晰（走 schemas）。
- **数据库**：只用原生明文 SQL，**禁止 ORM**。
- **入参校验**：pydantic 强校验，拒绝非预期字段。

---

## 3. 数据库规范（MySQL）

> 公司标准为**唯一现行来源**，替代此前 PostgreSQL 约定。存量 PostgreSQL 相关实现须逐步迁移对齐。

### 3.1 基础配置

- 引擎：**MySQL 8.0+**；存储引擎 **InnoDB**。
- 字符集：`utf8mb4`，排序规则 `utf8mb4_general_ci`。
- 时区：统一 **`Asia/Shanghai`**。
- 驱动（Python）：aiomysql / asyncmy（锁版本）；**禁 ORM**。连接池参数随实例数与规格合理分配。
- 禁止使用 MySQL 保留字作表名/字段名（如 `order`、`group`、`select`）。

### 3.2 表命名规范

- 业务表统一 **`y_` 前缀**，小写 snake_case，语义明确，**禁止复数**。
- 关联表用双方表名拼接：`y_user_role`。
- 前缀体现服务域与公共域：业务域 `y_<域>_<实体>`；公共词条 `y_sys_*`（用户/科室/机构）、`y_dict_*`（字典）。

| 正确 | 错误 |
|---|---|
| `y_admin_schedule` | `t_admin_schedule`（旧前缀） |
| `y_user_info` | `UserInfo` / `user_roles` |
| `y_physician_credential` | `t_physician_credential`（旧前缀） |

### 3.3 字段命名规范

- 统一小写 snake_case；禁止保留字。
- 布尔字段以 `is_` 开头：`is_deleted`、`is_enabled`。
- 时间字段以 `_at`/`_time` 结尾：`created_at`、`login_time`。
- 金额字段用 **`DECIMAL(18,2)`**，禁止 `FLOAT`/`DOUBLE`。

### 3.4 公共字段

每张业务表必须包含：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | BIGINT AUTO_INCREMENT | 主键 |
| `created_at` | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| `updated_at` | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | 更新时间 |
| `created_by` | BIGINT | 创建人 ID |
| `updated_by` | BIGINT | 更新人 ID |
| `is_deleted` | **TINYINT(1)** NOT NULL DEFAULT 0 | 逻辑删除（0=未删，1=删） |
| `version` | INT NOT NULL DEFAULT 1 | **乐观锁版本号**（更新须 `WHERE version=?` 并 +1） |

> 变更提醒：存量 `is_deleted` 若为 SMALLINT/BOOL，迁移统一为 `TINYINT(1)`；缺 `version` 的表补齐乐观锁字段。

**软删除 × 唯一索引冲突（经典 MySQL 坑）**：

- 软删除 + 唯一约束会冲突：对需**可复用业务键**（邮箱/手机号/工号等）建唯一索引时，若只建在键上，软删除后无法再次使用；若建 `(key, is_deleted)`，第二次删除会出现两条 `is_deleted=1` 的记录而报唯一冲突。
- 解决方案：需可复用键的表，**增加 `deleted_at` 字段**（BIGINT 时间戳，未删为 `0/NULL`，删除写时间戳），唯一索引建为 **`uk_*_key_deleted_at (key, deleted_at)`**，靠时间戳唯一性彻底解决冲突。对**永不复用**的键（如日志流水号）无需此字段，用普通唯一索引即可。
- 说明：`deleted_at` 与 `is_deleted` 可**并存**（`is_deleted` 用于快速过滤 + `deleted_at` 用于唯一约束），非二选一。

### 3.5 索引规范

- 普通索引：`idx_<表名去前缀>_<字段>`，如 `idx_user_info_phone`。
- 唯一索引：`uk_<表名去前缀>_<字段>`，如 `uk_user_info_email`。
- 联合索引遵循**最左前缀**，区分度高字段在前。
- 单表索引 ≤5 个，避免过度索引。
- **禁止在低区分度字段（`is_deleted` 等）上单独建索引**。
- 外键字段、高频筛选字段（dept_code/status）领索引；`sort_order` 排序优先被索引。

### 3.6 结构迁移（DDL 变更管理）

- 所有 DDL 走 **Flyway / Liquibase** 管理（公司标准，替代自研 Runner）。
- 脚本命名：`V<版本号>__<描述>.sql`，如 `V1.2.0__add_y_payment_record.sql`。
- **禁止手动在生产执行 DDL**；变更须审批后由发布流程/CI 自动执行。
- 大表变更评估锁表风险，必要时用 `pt-online-schema-change` / `gh-ost`。
- **禁止生产执行 `DROP TABLE` / `TRUNCATE TABLE`**；数据清理走逻辑删除 + 定时任务。

### 3.7 数据归属与跨服务契约

- 各域表归**对应 owner 服务**；DDL 只出现在 owner 服务的 `db/migration/`。
- **写权限**：仅 owner 可 `INSERT/UPDATE/DELETE`；`audit_log` 只允许触发器写入。
- **跨服务只读**：跨域访问仅查询；新增跨域依赖须评审。owner 破坏性变更前须取得消费方确认；**禁止传递依赖**（不得基于他域表建视图/物化视图/触发器）。

---

## 4. 容器规范

### 4.1 镜像仓库

- 镜像统一推送**阿里云容器镜像服务（ACR）**，地址格式：`registry.cn-<地域>.aliyuncs.com/<命名空间>/<镜像名>:<tag>`。
- 示例：`registry.cn-hangzhou.aliyuncs.com/medical-valley/ywjg-quota-backend:v1.0.0`。

### 4.2 Tag 命名规则

| 环境 | Tag 格式 | 示例 |
|---|---|---|
| 开发 | `dev-<commit-sha-short>` | `dev-a1b2c3d` |
| 测试 | `test-<版本号>-<构建号>` | `test-1.2.0-45` |
| 预发布 | `rc-<版本号>` | `rc-1.2.0` |
| 生产 | `v<语义化版本>` | `v1.2.0` |
| 最新稳定 | `latest`（仅生产） | `latest` |

> 变更提醒：可替代此前"master 递增 minor / version-* 递增 patch"的 GHCR 规则。

### 4.3 Dockerfile 规范

- **多阶段构建**：分离构建/运行环境，精简体积，禁止包含编译工具链。
- 基础镜像**必须指定版本**，禁止 `latest`。
- **禁止 root 运行**：创建非 root 用户并 `USER`。
- **必须设置时区** `Asia/Shanghai`。
- **必须健康检查** `HEALTHCHECK`。
- **必须 LABEL 元数据**：`maintainer`/`version`/`description`。
- 构建产物最小化：只复制运行必需文件。
- **CMD 必须 exec 格式**：`CMD ["command", "arg1"]`。

```dockerfile
# 阶段一：构建
FROM node:18-alpine AS builder
WORKDIR /app
COPY . .
RUN npm ci && npm run build

# 阶段二：运行
FROM node:18-alpine
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
 && addgroup -S appuser && adduser -S -G appuser appuser
WORKDIR /app
COPY --from=builder /app/dist ./
USER appuser
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:3000/health || exit 1
LABEL maintainer="team@medical-valley.com"
LABEL version="1.0.0"
LABEL description="某子服务"
CMD ["node", "server.js"]
```

**compose 资源限制示意**（每个服务必须声明 `deploy.resources.limits`）：

```yaml
services:
  backend:
    build:
      context: services/quota/backend
      args:
        SERVICE_NAME: quota-backend
        VERSION: rc-1.2.0
    image: registry.cn-hangzhou.aliyuncs.com/medical-valley/ywjg-quota-backend:rc-1.2.0
    environment:
      - DB_HOST=${DB_HOST}
      - REDIS_ENABLED=${REDIS_ENABLED}
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 1G
        reservations:
          cpus: '0.5'
          memory: 512M
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 3s
      retries: 3
```

### 4.4 安全与配置

- 镜像通过安全扫描（如 Trivy）方可推送，高危漏洞修复后才上线。
- 镜像内**禁止硬编码配置**，环境配置经环境变量/配置中心注入。
- 所有 compose 构建带构建参数（`SERVICE_NAME`/`VERSION`/`VITE_BASE`/`APP_VERSION`），使镜像可追溯版本。
- **资源限制（必填）**：容器必须显式声明 `deploy.resources.limits`（如 `cpus: '1'`、`memory: 1G`），防 Python/Uvicorn 进程内存泄漏 OOM 拖垮同机其他服务；预留 `reservations` 按服务规格设定。

---

## 5. QA（测试与质量门禁）

### 5.1 测试分层（`qa-tests/`）

| 层 | 位置 | 内容 |
|---|---|---|
| API 集成 | `qa-tests/api/` | auth 安全、GET 端点、非法写拦截、refresh 轮换 |
| 后端维度 | `qa-tests/backend/` | 数据字段/维度抽查 |
| e2e / smoke | `qa-tests/e2e/`、`qa-tests/smoke/` | 主链路、健康 |
| schema 契约 | 归属扫描 | 跨服务 SQL 归属扫描，ERROR 阻塞 |

### 5.2 质量要求

- **单元测试覆盖率 ≥ 70%**，**核心业务逻辑 ≥ 85%**。
- 提交前通过本地静态检查（ESLint / ruff / mypy 等，按技术栈）。
- 地址用显式 IPv4 `127.0.0.1`（避免 IPv6 解析）。
- 测试数据统一 `qa-tests/seed_test_data.sql`；跑测前保证服务已启动且 DB 有数据。

### 5.3 质量门禁（提 MR 前置）

- `pytest` 全绿
- **500 清零**
- 前端 `vue-tsc --noEmit` & `vite build` 全绿
- schema 归属扫描 ERROR=0
- **SQL 静态检查**：禁 ORM + 原生 SQL 失去类型提示，须在 CI 引入 SQL lint（如 **sqlfluff**，或 IDE 绑定 DB schema）做表名/字段名拼写与语法校验，避免表结构重构后上线才暴雷。

---

## 6. 日志规范

### 6.1 后端日志

- 每服务独立 **logger**：`logger = logging.getLogger(__name__)`。
- 关键业务节点必须输出日志：操作人、操作对象、结果，便于追溯与排障。
- **级别约定**：`INFO` 业务主流程；`WARNING` 可恢复异常；`ERROR` 需人工介入；`DEBUG` 仅开发/排障。
- **禁止**打印敏感明文（密码、身份证、手机号、Token），日志须脱敏。

### 6.2 链路追踪（微服务串联）

- 后端为微服务架构（一请求跨多服务），必须支持**跨服务串联排障**：每次请求生成唯一 **`X-Request-ID` / `Trace-ID`**，并在下游调用时透传该请求头。
- Python `logger` 用 `contextvars` 将 Trace-ID 注入**每一行日志上下文**（业务服务本地 `Python` 库自动带，便于按 ID 聚合多服务日志）。
- 前端请求封装统一生成/透传 `X-Request-ID`（可在 `request.ts` 注入），网关/服务入口若无则生成。

### 6.3 审计日志

- 敏感操作（增删改关键业务数据、登录等）写入 `audit_log`，由 **触发器 + 用户上下文**维护，任何服务不得直接 DML。
- 用户上下文来自请求头，service 层读 `current_user`。

### 6.4 前端日志

- 浏览器控制台零报错、零冗余警告（纳入 QA 门禁）。
- 禁止 `console.log` 残留于生产构建。

---

## 7. 代码版本管理

### 7.1 仓库与分支模型

- 代码托管 **Gitee 企业仓库**。分支采用**双分支模型**：

| 分支 | 用途 | 保护规则 |
|---|---|---|
| `main` | 生产环境代码，随时可部署 | 禁止直接 push；合并须 Code Review + CI 通过 |
| `develop` | 开发集成分支 | 禁止直接 push；合并须 Code Review |

- 开发流程：从 `develop` 拉 `feature/<功能简述>` → 开发提交 → MR 合并回 `develop` → 发布时 `develop` 并入 `main` 并打 Tag。
- 受保护分支禁止 Force Push；MR 须指定 ≥1 Reviewer。

### 7.2 提交信息（Conventional Commits）

```
<type>(<scope>): <subject>
[body]
[footer]
```

**type**：`feat` / `fix` / `docs` / `style` / `refactor` / `perf` / `test` / `chore` / `ci`。

示例：

```
feat(auth): 新增用户登录接口

- 新增 /api/v1/auth/login
- 支持手机号+验证码登录
- 返回 JWT Token

Closes #128
```

> 该 type 枚举与 [§8](#8-agent-书写变更管理) 的 CHANGELOG-AI 条目类型一致，保持全局统一。

### 7.3 配套约束

- 单次提交保持**原子性**，一个 MR 只做一件事。
- 禁止提交敏感信息，通过 `.gitignore` + pre-commit 拦截。
- 涉及库表变更的提交，附 migration 脚本编号。

---

## 8. Agent 书写变更管理

> 本章约束所有 AI Agent（Trae、Claude Code、其他模型）与研发成员的**变更登记**，与 git 提交（§7）互补：提交用 Conventional Commits，变更说明记入 `CHANGELOG-AI.md`。

### 8.1 强制登记制度

- 仓库根目录 [`CHANGELOG-AI.md`](../CHANGELOG-AI.md) 为**多 Agent 共享的强制登记文件**。
- 任何 Agent/成员产生**每次文件改动**，一律先登记到此文件后才能提交。
- `git pre-commit` 钩子强制校验：**改动未登记 = 拒绝提交**。
- 所有 Agent 共用同一文件，禁止另起日志。

### 8.2 登记细则

- **条目类型**：与 Conventional Commits 对齐——`feat/fix/docs/style/refactor/perf/test/chore/ci`（本仓库另含 `整改/清理/设计`）。
- **时间倒序**：最新条目在最上（`##` 二级标题）。
- **一个任务/一次修复一条**；跨服务同因改动合并为一条。
- **未动声明必填**：明确写出本次**没有**触碰的模块/文件/配置。
- **验证证据必须真实**：命令 + 实际输出结论，禁止"应该没问题"式表述。

**模板：**

```markdown
## YYYY-MM-DD HH:mm | 类型 | 一句话主题
- 原因：（bug 根因或需求来源）
- 改动：（文件路径 + 每处一句话摘要）
- 验证：（命令 + 结果，如 pytest 25/25、浏览器实测截图）
- 未动：（未触碰的模块/文件/配置）
```

### 8.3 落地校验

- 提交前跑到 [§5.3](#53-质量门禁提-mr-前置) 全部门禁（pytest 全绿 + 500 清零 + 前端 build 全绿 + schema 扫描），且由 Claude Code 复审通过才算完成。
- 复审驳回（`rework_needed`）时，按 issues 修复后**重新登记/更新条目并重新走门禁**，禁止"未动声明"掩盖越界。

---

## 9. 知识库管理

### 9.1 文档资产

| 文档 | 内容 |
|---|---|
| `README.md` | 架构总览、快速开始、文档索引 |
| `DESIGN.md` | 设计稿：色板、字体、组件规范 |
| `CHANGELOG-AI.md` | 多 Agent 强制登记文件（见 §8） |
| `docs/服务架构全景图.md` | 服务拓扑与依赖 |
| `docs/数据库结构说明.md` | 库表字段字典 |
| `部署规范/` | 镜像 Tag、升级/回滚、CI/部署指南 |
| `资料库/` | 业务指标/MDC 目录/绩效公式等原始资料 |

### 9.2 沉淀规则

1. **规范类** → 本文档（Wiki 主文档）；**设计** → `DESIGN.md`；**Beishu/DB 细则** → `docs/数据库结构说明.md`。
2. **业务指标/分组方案/单病种/指标公式** → `资料库/`。
3. **踩坑教训**：SQL 类型坑、路由/菜单不一致、审计上下文丢失、驱动兼容坑等，记入知识库，供后续规避（本项目内存规范亦同步）。
4. **新增知识**必须带来源/命令验证，禁止"应该没问题"式表述（与 §8 一致）。

---

*本文档基于 2026-09-06 统一口径沉淀。现行标准：MySQL 8.0 + Gitee/develop + ACR + Flyway/Liquibase + y_ 前缀 + Conventional Commits。技术栈、DB、版本与公司规范如有更新，须同步本 Wiki，保持与实际一致。*