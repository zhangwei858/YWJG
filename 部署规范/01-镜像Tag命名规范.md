# 镜像 Tag 命名规范（V1.0）

> 适用范围：YWJG 平台全部 Docker 镜像（6 后端 + 6 前端，共 12 个）。
> 本规范是版本管理、升级迭代、CI 流水线的共同基础，配套文档：
> [02-升级迭代与迁移回滚编排流程.md](02-升级迭代与迁移回滚编排流程.md)、[03-CI镜像构建发布流水线设计.md](03-CI镜像构建发布流水线设计.md)。

---

## 一、镜像清单与命名

| 服务 | 后端镜像 | 前端镜像 | 端口（后端/前端） |
|------|---------|---------|------------------|
| cooperation-main（服务门户） | `ywjg-cooperation-main-backend` | `ywjg-cooperation-main-frontend` | 8001 / 3001 |
| uaca-pre（UACA 预评） | `ywjg-uaca-pre-backend` | `ywjg-uaca-pre-frontend` | 8002 / 3002 |
| quota（绩效监测） | `ywjg-quota-backend` | `ywjg-quota-frontend` | 8003 / 3003 |
| administration（医政管理） | `ywjg-administration-backend` | `ywjg-administration-frontend` | 8004 / 3004 |
| bern-drg（DRG 分析） | `ywjg-bern-drg-backend` | `ywjg-bern-drg-frontend` | 8006 / 3006 |
| data-front（数据集成） | `ywjg-data-front-backend` | `ywjg-data-front-frontend` | 8007 / 3007 |

**镜像全名结构**（GHCR）：

```
ghcr.io/<github-user>/<镜像名>:<tag>
例：ghcr.io/zhangwei858/ywjg-quota-backend:v2.3.0-a1f3b2c
```

> 使用 GitHub 内置 `secrets.GITHUB_TOKEN` 即可登录 GHCR 推送，无需额外 PAT。

---

## 二、Tag 结构（核心规则）

### 2.1 主格式：语义版本 + commit 短哈希

```
v<MAJOR>.<MINOR>.<PATCH>-<commit短哈希7位>
例：v2.3.0-a1f3b2c
```

- **一个 commit 构建出的所有镜像（含前后端）共享同一个哈希后缀**，保证"一个版本 = 一次提交"的原子性。
- commit 哈希取 git HEAD 的前 7 位；同 commit 重打镜像时追加 `-r<N>`（如 `v2.3.0-a1f3b2c-r2`），禁止原地覆盖。

### 2.2 语义版本递增规则

| 版本位 | 何时递增 | 示例 |
|--------|---------|------|
| MAJOR（主版本） | 含不兼容变更：破坏性 DDL（删列/改类型）、API 契约破坏、认证机制变更 | v2 → v3 |
| MINOR（次版本） | 新增功能、新增表/接口、新增迁移脚本 V{n+1} | v2.3 → v2.4 |
| PATCH（修订号） | Bug 修复、性能优化、无 schema 与 API 变更 | v2.3.0 → v2.3.1 |

- 单次发布只递增一个位；上一发布为 v2.3.0，则下一发布只能是 v2.3.1 / v2.4.0 / v3.0.0 之一。
- 6 个服务共用同一套全局版本号（整平台一起发布），不做按服务独立版本号——原因：迁移脚本与共享包（`ywjg-common`、`@ywjg/shared`）跨服务联动，独立版本会造成组合爆炸。

### 2.3 Tag 类型与用途

| Tag 类型 | 格式 | 用途 | 可变性 |
|---------|------|------|--------|
| **精确 tag**（生产唯一凭证） | `v2.3.0-a1f3b2c` | 生产 compose 的 `image:` 字段只允许写它 | 构建后不可变 |
| **里程碑 tag** | `v2.3.0` | git tag 打点，供人快速识别；与同版本最新哈希 tag 指向同一镜像 | 每版本只指一次 |
| **latest** | `latest` | 仅指"最近一个通过完整验证的稳定版"，禁止日常开发覆盖 | 谨慎更新 |
| **staging / dev** | `staging`、`dev` | 测试/预发环境浮动 tag，指向当前部署候选 | 可更新 |

### 2.4 禁止事项

1. **禁止"latest 漂移"**：生产 compose 的 `image:` 出现 `:latest` 视为事故隐患，评审不通过。
2. **禁止重打已发布 tag**：任何已推送到 registry 的 tag 不允许覆盖；修正问题一律发新 PATCH 版本。
3. **禁止用分支名/日期做生产 tag**（如 `main`、`20260818`）——无法反查源码。
4. **禁止 secrets 进镜像**：JWT 密钥、DB 密码、AES key 一律走 `/app/secrets/` 挂载与 env.conf 注入，Dockerfile 与镜像层内不得出现任何凭据。

---

## 三、镜像元数据（Label）规范

每次构建必须写入以下 OCI 标准 label（构建参数注入，`docker inspect` 可查）：

| Label | 内容 | 用途 |
|-------|------|------|
| `org.opencontainers.image.revision` | 完整 git commit SHA | 反查源码 |
| `org.opencontainers.image.version` | 语义版本（v2.3.0） | 版本识别 |
| `org.opencontainers.image.created` | 构建时间（ISO 8601） | 时间线追溯 |
| `org.opencontainers.image.source` | 仓库地址 | 来源确认 |
| `ywjg.service` | 服务名（如 quota-backend） | 镜像分类 |
| `ywjg.migration-max` | 镜像内 `db/migration/` 最大版本号（如 V5） | **快速判断该镜像会把 schema 推到哪一版** |

> `ywjg.migration-max` 是升级排障的关键：运维可在拉取前 `docker inspect` 确认镜像携带的迁移版本，判断升级影响面。

---

## 四、基础镜像锚定策略

| 用途 | 基础镜像 | 锚定方式 |
|------|---------|---------|
| 后端运行时 | `python:3.11-slim` | 固定 `@sha256:<digest>`，季度评审升级 |
| 前端构建 | `node:20-alpine` | 同上 |
| 前端运行时 | `nginx:1.25-alpine` | 同上 |
| 基础设施 | `postgres:16`、`redis:7` | compose 中同样建议 digest 锚定 |

- digest 锚定后升级基础镜像 = 显式改 Dockerfile 中的 digest + 走完整构建验证流程，杜绝供应链"静默漂移"。
- 升级基础镜像属 PATCH 级变更（无业务代码改动，但需全量回归）。

---

## 五、构建上下文规则（强制）

1. **所有镜像构建上下文必须是仓库根目录**（后端需 COPY `packages/shared-python`，前端 workspace 需全部服务 package.json）：
   ```
   docker build -f services/<svc>/backend/Dockerfile  -t <镜像名>:<tag> .
   docker build -f services/<svc>/frontend/Dockerfile -t <镜像名>:<tag> .
   ```
   （在仓库根目录执行；context 写 `.`，不写相对路径）
2. **分层顺序固化为**：基础镜像 → 装共享包 → 装 requirements / npm ci → COPY 源码+迁移目录。日常改动只命中最后一层，充分利用缓存。
3. **迁移目录必须随镜像分发**：后端镜像必须包含 `db/`（migration runner 启动时执行），漏打 = 升级后 schema 与代码不一致。

---

## 六、与 git 的版本联动

| 动作 | 规则 |
|------|------|
| 发布打 tag | 先打 git tag `vX.Y.Z`，再构建镜像；两者版本号必须一致 |
| 镜像哈希后缀 | 取打 tag 时的 commit，即 git tag 指向的 commit |
| 查证路径 | `docker inspect <镜像> → revision` → `git show <revision>` 可完整还原源码 |
| 登记义务 | 每次发布（含 staging）在 `CHANGELOG-AI.md` 登记版本号、变更内容、验证结果 |

---

## 七、落地检查清单

- [ ] 本次构建 tag 是否为 `vX.Y.Z-<hash>` 格式且未与既有 tag 重复
- [ ] 12 个镜像是否共享同一 commit 哈希
- [ ] `docker inspect` 六项 label 是否齐全（重点 `ywjg.migration-max`）
- [ ] 生产 compose 的 `image:` 是否使用精确 tag
- [ ] 基础镜像是否 digest 锚定
- [ ] 镜像内是否确认无任何凭据（构建日志 + `docker history` 抽查）
- [ ] CHANGELOG-AI.md 是否已登记本版本
