# 医院医务监管系统 — 服务架构全景图

> 更新日期：2026-08-17（本次新增：数据库迁移体系「自研 Runner」、Schema 所有权与表管理、AI 协作治理制度）

---

## 一、系统架构总览

```
┌─────────────────────────────────────────────────────────────────┐
│                     统一入口：cooperation-main                    │
│                     端口 :3001 / :8001                          │
│              门户层：驾驶舱 + 登录 SSO + 跨服务跳转                │
└────────────────────────┬──────────────┬──────────────┬──────────┘
                         │              │              │
                ┌────────▼──────┐ ┌────▼─────┐ ┌─────▼──────────┐
                │ administration │ │  quota   │ │  bern-drg      │
                │    :3004       │ │  :3003   │ │    :3006       │
                │    :8004       │ │  :8003   │ │    :8006       │
                │  医政管理服务   │ │  配额质控  │ │  DRG分组分析    │
                └────────────────┘ └──────────┘ └────────────────┘
                         │
                 ┌───────▼────────┐
                 │   uaca-pre     │
                 │    :3002       │
                 │    :8002       │
                 │  用户中心(基础) │
                 └────────────────┘
                         │
                 ┌───────▼────────┐
                 │ PostgreSQL 16  │
                 │ medical_supervision │
                 │ 共享库（79张业务表 │
                 │ + 5张迁移历史表）│
                 │ 迁移:自研Runner │
                 └────────────────┘
```

---

## 二、服务详情

### 服务一：cooperation-main（门户层）

| 项目 | 说明 |
|------|------|
| 端口 | 前端 :3001 / 后端 :8001 |
| 技术栈 | Vue 3 + FastAPI |
| 定位 | 统一登录入口 + 领导驾驶舱 + 跨服务聚合中心 |
| 核心功能 | Portal 门户首页、LeaderDashboard 驾驶舱、SSO 单点登录 |

**API 路由清单（前缀 `/api/v1/cooperation`）：**

| 路由文件 | 子路径 | 功能 |
|---------|--------|------|
| `login.py` | `/auth` | 登录认证 |
| `dashboard.py` | `/dashboard` | 驾驶舱数据聚合 |
| `auth_org.py` | `/auth` | 机构认证 |
| `system.py` | `/system` | 系统配置读取 |
| `audit_logs.py` | `/audit-logs` | 全局审计日志 |
| `institutions.py` | `/institutions` | 机构管理 |

---

### 服务二：uaca-pre（用户中心·基础设施）

| 项目 | 说明 |
|------|------|
| 端口 | 前端 :3002 / 后端 :8002 |
| 技术栈 | Vue 3 + FastAPI |
| 定位 | 统一权限与基础配置（基础设施服务，不承载业务逻辑） |
| 核心功能 | 用户管理、角色权限、数据字典、系统配置、审计日志 |

**API 路由清单（前缀 `/api/v1/uaca`）：**

| 路由文件 | 子路径 | 功能 |
|---------|--------|------|
| `login.py` | `/auth` | 登录认证 |
| `users.py` | `/users` | 用户 CRUD |
| `roles.py` | `/roles` | 角色管理 |
| `dicts.py` | `/dicts` | 数据字典 |
| `system.py` | `/system` | 系统配置 |
| `audit_logs.py` | `/audit-logs` | 审计日志 |
| `departments.py` | `/departments` | 科室树 |

---

### 服务三：administration（医政管理）

| 项目 | 说明 |
|------|------|
| 端口 | 前端 :3004 / 后端 :8004 |
| 技术栈 | Vue 3 + FastAPI |
| 定位 | 医师全生命周期管理 + 医疗核心业务（最大功能模块） |

**API 路由清单（前缀 `/api/v1/admin`）：**

| 分类 | 模块 | 路由文件 | 子路径 | 页面 | 归属依据 |
|------|------|---------|--------|------|---------|
| **人员管理** | 医师档案 | `physicians.py` | `/physicians` | PhysicianList.vue, PhysicianEdit.vue | 人员基础信息 |
| | 科室管理 | `departments.py` | `/departments` | DepartmentList.vue | 组织架构 |
| | 用户管理 | `users.py` | `/users` | UserList.vue | 系统用户 |
| **资质授权** | 资质授权 | `credentials.py` | `/credentials` | CredentialList.vue, CredentialApply.vue, CredentialApproval.vue, CredentialExpiry.vue | 依法执业动态授权 |
| | 继续教育 | `education.py` | `/physicians`（嵌套） | — | 医师教育经历 |
| **核心业务** | 会诊管理 | `consultations.py` | `/consultations` | ConsultationList.vue, ConsultationApply.vue | 院内/院外/MDT会诊 |
| | 重大手术 | `surgeries.py` | `/surgery-reports` | SurgeryReportList.vue, SurgeryReportApply.vue | 手术分级报告 |
| | 排班管理 | `schedules.py` | `/schedules` | ScheduleList.vue | 医师值班排班 |
| | 住院总 | `residencies.py` | `/residency-totals` | — | 住院总医师申请 |
| | 三级查房 | `ward_rounds.py` | `/ward-rounds` | WardRounds.vue | 三级查房记录 |
| **风险管控** | 不良事件 | `incidents.py` | `/incidents` | IncidentList.vue | 医疗安全不良事件上报 |
| | 预警管理 | `qc_alerts.py` | `/qc-alerts` | QcAlerts.vue | 质控预警列表 |
| | 合理用药 | `drug_usage.py` | `/drug-usage` | DrugUsage.vue | 抗菌药物使用监管 |
| | 风险预警 | `risk_alerts.py` | `/risks` | RiskRules.vue, RiskAlerts.vue | 风险预警规则+记录 |
| **督导管理** | 督导检查 | `supervisions.py` | `/supervisions` | SupervisionList.vue | 督导计划+执行记录 |
| | 医德医风 | `virtues.py` | `/virtues` | VirtueList.vue | 锦旗/表扬/投诉登记 |
| **制度公示** | 通知公告 | `notices.py` | `/notices` | NoticeList.vue, NoticeDetail.vue | 全院/科室/角色通知 |
| | 制度文档 | `policies.py` | `/policies` | PolicyList.vue | 制度文档版本管理 |
| | 核心制度 | `core_systems.py` | `/core-systems` | CoreSystems.vue | 18项核心制度执行 |
| **新增功能** | 医疗纠纷 | `complaints.py` | `/complaints` | ComplaintList.vue, ComplaintDetail.vue | 投诉→转办→调查→归档 |
| | MDT管理 | `mdt.py` | `/mdt` | MdtList.vue, MdtApply.vue | MDT会诊全流程 |
| | 培训考试 | `training.py` | `/training` | TrainingCourses.vue, TrainingExams.vue, TrainingScores.vue | 课程/题库/考试/成绩 |
| | 医师考核 | `assessments.py` | `/assessments` | PhysicianAssessment.vue | 年度/轮转/日常考核 |
| | 新技术准入 | `new_tech.py` | `/new-tech` | NewTechList.vue, NewTechApply.vue | 立项→审批→授权→考察 |
| | 委员会 | `committees.py` | `/committees` | CommitteeList.vue, CommitteeMeetings.vue | 委员会+会议管理 |
| | 满意度调查 | `surveys.py` | `/surveys` | SatisfactionSurvey.vue | 问卷配置/答卷/统计 |
| **医政概览** | MedAdmin | `med_admin.py` | `/medical-admin` | MedAdmin.vue | 医务管理功能清单总览 |

---

### 服务四：quota（配额质控）

| 项目 | 说明 |
|------|------|
| 端口 | 前端 :3003 / 后端 :8003 |
| 技术栈 | Vue 3 + FastAPI |
| 定位 | 病历质控 + 等级评审 + 绩效考核 + 医疗数据分析 |

**API 路由清单（前缀 `/api/v1/quota`）：**

| 分类 | 模块 | 路由文件 | 子路径 | 页面 | 归属依据 |
|------|------|---------|--------|------|---------|
| **运营分析** | 监测总览 | `medical_analytics.py` | `/medical-analytics` | MedicalOverview.vue | 跨维度数据聚合 |
| | DRG病组分析 | `medical_analytics.py` | `/medical-analytics` | DiseaseGroupAnalysis.vue | DRG病组维度分析 |
| | 科室分析 | `medical_analytics.py` | `/medical-analytics` | DeptAnalysis.vue | 科室维度分析 |
| | 国考指标 | `medical_analytics.py` | `/medical-analytics` | GuokaoIndicators.vue | 三级公立医院绩效考核 |
| | 医疗质量 | `medical_analytics.py` | `/medical-analytics` | QualityMonitoring.vue | 医疗质量趋势 |
| | 单病种质量 | `medical_analytics.py` | `/medical-analytics` | SingleDisease.vue | 单病种质量管理 |
| | 病案明细 | `medical_analytics.py` | `/medical-analytics` | MedicalRecords.vue | 病案数据查询 |
| **病历质控** | 病历内涵质控 | `record_qc.py` | `/record-qc` | RecordQC.vue, Dimensions.vue | 4维度评分+雷达图 |
| | 病案首页质控 | `homepage_qc.py` | `/homepage-qc` | HomepageQC.vue, Defects.vue | 甲乙丙级+缺陷分析 |
| **等级评审** | 等级评审 | `accreditation.py` | `/accreditation` | Accreditation.vue | 100+条款评审 |
| | 评审指标 | `accreditation.py` | `/accreditation` | Indicators.vue | 条款指标明细 |
| | 绩效考核 | `assessment.py` | `/ph-assessment` | Overview.vue, Indicators.vue | 国考4大维度 |
| **指标监控** | 指标配置 | `metrics.py` | `/metrics` | MetricsConfig.vue | 16项指标定义 |
| | 指标看板 | `metrics.py` | `/metrics` | MetricsDashboard.vue | 达标判定三态 |
| | 趋势分析 | `metrics.py` | `/metrics` | MetricsTrend.vue | 趋势对比图表 |
| **基础数据** | 科室 | `departments.py` | `/departments` | — | 科室树形结构 |
| **质量安全** | 质量分析 | `quality.py` | `/quality` | — | 质量指标总览 |

---

### 服务五：bern-drg（DRG分组）

| 项目 | 说明 |
|------|------|
| 端口 | 前端 :3006 / 后端 :8006 |
| 技术栈 | Vue 3 + FastAPI |
| 定位 | 专注DRG分组技术与病案数据深度分析 |

**API 路由清单（前缀 `/api/v1/drg`）：**

| 分类 | 模块 | 路由文件 | 子路径 | 页面 | 归属依据 |
|------|------|---------|--------|------|---------|
| **DRG分组** | DRG查询 | `drg.py` | `/` | DRGQuery.vue | 诊断/手术查入组 |
| | 手术级别 | `drg.py` | `/` | SurgeryLevelQuery.vue | 手术分级目录 |
| | 质量看板 | `quality.py` | `/quality` | QualityDashboard.vue | 质量分析聚合 |
| **入组分析** | 入组异常 | `anomalies.py` | `/` | DrgAnomalies.vue | 超限定/超限/DICOM异常 |
| | 病组分析 | `group_analysis.py` | `/` | DrgGroupAnalysis.vue | 费用/权重/标准成本 |
| | 病例明细 | — | — | DrgCaseDetail.vue | 病例分页查询 |
| **基础数据** | 科室 | `departments.py` | `/departments` | — | 科室树形结构 |

---

## 三、数据流向

```
第三方系统 (HIS/LIS/EMR)
    │
    ▼
[对接规范文档] → 第三方按规范开发视图 → 我方通过 API 获取
    │
    ▼
PostgreSQL medical_supervision (共享库)
    │
    ├── uaca-pre       ← owns: sys_* 家族 / dict_item / audit_log 分区（public）
    ├── cooperation-main ← owns: institution（public）；聚合查询只读 admin 域 7 张表
    ├── administration ← owns: admin 域全部（含 public.department）
    ├── quota          ← owns: quota 域；只读 drg 域 6 张表
    └── bern-drg       ← owns: drg 域
    │
    ▼
结构变更统一走【自研 Migration Runner】（见第五节），启动时自动执行
```

---

## 四、技术约束

| 约束 | 说明 |
|------|------|
| 数据库 | PostgreSQL 16，共享库 `medical_supervision` |
| 后端 | Python 3.11+ / FastAPI / asyncpg / 原生明文 SQL（禁用 ORM） |
| 前端 | Vue 3 + TypeScript + Element Plus + ECharts + Vite |
| 认证 | JWT RS256 跨服务 SSO，cooperation-main 统一登录 |
| 审计 | 全链路触发器写 `audit_log`（按月分区） |
| 敏感数据 | 身份证/手机号 AES-256-GCM 加密存储 |
| 部署 | 本地开发：uvicorn + vite dev；生产：Docker Compose |
| API 前缀 | 各服务独立：`/api/v1/admin`、`/api/v1/uaca`、`/api/v1/quota`、`/api/v1/drg`、`/api/v1/cooperation` |
| **结构迁移** | 自研 Migration Runner（`ywjg_common/migration.py`），启动时 lifespan 自动执行，详见第五节 |
| **AI 协作治理** | 改动强制登记 `CHANGELOG-AI.md`，pre-commit 钩子硬校验，详见第六节 |
| **会话管理** | Access 30 分钟 / Refresh 7 天（轮换吊销）；前端 401 三层递进处理，详见第七节 |

---

## 五、数据库结构变更管理 — 自研 Migration Runner

### 5.1 选型结论

| 方案 | 结论 | 理由 |
|------|------|------|
| Flyway 独立容器 | **否决** | 需新增常驻容器与 Java 依赖；5 服务共享库但 schema 独立，Flyway 单历史表无法表达"谁改了哪个 schema"的归属 |
| 各服务框架自带迁移（Alembic 等） | **否决** | 与"禁 ORM、原生明文 SQL 集中在 sql/*.py"的技术栈冲突 |
| **自研 Runner（Python 内置）** | **采用** | 零新增依赖（asyncpg 已有）；每服务独立迁移目录 + 独立历史表，天然对齐 schema 所有权；约 200 行代码，审计点集中 |

### 5.2 核心机制

实现位于 `packages/shared-python/ywjg_common/migration.py`，5 个服务后端启动时在 lifespan 中自动调用 `migration.run("<service>", "<migration_dir>")`。

| 机制 | 说明 |
|------|------|
| **脚本发现** | 每服务 `services/<svc>/backend/db/migration/` 目录，命名 `V{n}__描述.sql`，n 为不重复正整数，按序执行 |
| **历史表隔离** | 每服务一张历史表 `public.schema_migrations_<service>`，记录版本号、描述、sha256、执行时间与耗时 —— 谁改的、什么时候改的、改的内容指纹，一目了然 |
| **校验和锁定** | 已应用版本的 sha256 被记录；脚本内容事后被篡改 → 启动即报错拒绝执行（防止"悄悄改历史"） |
| **全局串行** | `pg_advisory_lock` 跨服务互斥：多服务同时启动时排队执行，避免并发 DDL 冲突 |
| **幂等** | 启动只应用历史表未登记的版本；已应用的跳过，重复重启无副作用 |
| **Baseline 接入** | 存量环境首次接入时设 `MIGRATION_BASELINE=1`：V1 只登记不执行（表已存在），V2 起正常应用；空环境（新库/CI）不设，从零全量执行 |

### 5.3 目录结构与版本现状

```
services/<svc>/backend/db/migration/
├── V1__baseline.sql        # 基线：该服务 owned 对象的完整 DDL（空库可建全）
└── V{n}__描述.sql          # 后续增量变更，只增不改
```

| 服务 | V1 基线内容 | V2 |
|------|------------|-----|
| uaca-pre | public.sys_* / dict_item / department / institution / audit_log 分区 | 同左模式 |
| administration | admin 域 42 张表 + 触发器/函数/视图 | 补 DDL 期序列依赖 |
| quota | quota 域 15 张表 | 补 DDL 期序列依赖 |
| bern-drg | drg 域 11 张表 | 同上 |
| cooperation-main | institution 等 owned 对象 | 补 DDL 期序列依赖 |
| 全部 | — | `fn_generate_survey_code` 序列限定修复（5 服务冗余分发） |

**版本纪律**：V1 一经登记即锁定（校验和监控），任何修复走 V2+ 新版本；例外（DDL 期序列依赖修复、首发前 rebaseline）已在《数据库Schema所有权与变更约定.md》5.1 节备案。

### 5.4 Schema 所有权与跨 Schema 只读契约（摘要）

数据库表管理的两条根本约定，全文见 [数据库Schema所有权与变更约定.md](数据库Schema所有权与变更约定.md)：

1. **所有权（Ownership）**：每张表/函数/触发器有且只有一个 owner 服务。**DDL 只能出现在 owner 的 migration 目录**，DML 只有 owner 可写。public 的 11 张表已划清：sys_* 家族与 audit_log 分区归 uaca-pre，department 归 administration，institution 归 cooperation-main
2. **跨 schema 只读契约**：消费方服务对非自有表的访问仅限 `SELECT`（如 quota 只读 drg 6 张表、cooperation-main 只读 admin 7 张表）。新增跨 schema 依赖必须先在约定文档 3.1 白名单登记评审

配套自动化检查：`qa-tests/schema_check.py` 扫描 5 个服务源码的全部 SQL，跨 schema 写操作直接 ERROR，新增未登记的跨 schema 读 WARN 提示评审（CI 可跑）。

### 5.5 典型操作

```bash
# 新增一个结构变更（示例：administration 加列）
# 1. 在 owner 服务目录新增脚本（版本号 = 当前最大 + 1）
vim services/administration/backend/db/migration/V3__add_xxx_column.sql
# 2. 重启服务即自动应用；或本地手动验证：
docker compose exec postgres psql -U med_admin -d medical_supervision \
  -c "SELECT * FROM schema_migrations_administration ORDER BY version"

# 存量环境首次接入 runner（表已存在的环境）
MIGRATION_BASELINE=1 ./start-dev.sh start   # V1 只登记不执行
```

---

## 六、AI 协作治理 — 强制登记制度

多 Agent（Trae / Claude Code / 其他模型）协同开发的行为边界，规范全文见 `.trae/rules/project_rules.md`：

| 层 | 机制 | 说明 |
|----|------|------|
| 规则声明 | `project_rules.md`（alwaysApply） | 最小改动原则：只修与当前缺陷直接相关的代码；保护清单（shared 包、env、部署配置、V1 基线等）触碰前必须征得用户同意 |
| 强制日志 | `CHANGELOG-AI.md` | 每次改动登记：原因 / 改动文件 / 验证证据 / **未动声明**（明确写出没碰什么，倒逼收尾自查越界） |
| 硬门槛 | git pre-commit 钩子 | 改动未登记 = **拒绝提交**；已登记但未新增条目（空白符蒙混）同样拒绝 |

配套门槛：凡改动前端构建 / 配置 / 认证 / shared 包，收尾必须跑 `services/.venv/bin/python qa-tests/e2e/run_e2e.py`（5 前端 × 主路由 + SSO 链路）并记录结果。

---

## 七、认证与会话管理 — 401 三层递进处理

### 7.1 令牌时效与产生背景

| 令牌 | 有效期 | 说明 |
|------|--------|------|
| Access Token | 30 分钟（`JWT_ACCESS_EXPIRE_MINUTES`，默认值，各服务 .env 可覆盖） | 短命，减少被盗用窗口 |
| Refresh Token | 7 天（`JWT_REFRESH_EXPIRE_DAYS`） | 每次**刷新即轮换**：后端发新 RT，旧 RT 立即作废（Redis 白名单 + 世代机制） |

产生背景：access token 过期后，旧逻辑对页面数据请求的 401 只做"静默清 token"，既不刷新也不跳转——用户停在空白页，必须手动关闭重开页面才能恢复（重开时路由守卫才走 refresh 通道）。修复原则：**30 分钟过期应无感续期；7 天真到期才要求重新登录**。

### 7.2 三层递进机制（实现在 `packages/shared/src/request/index.ts`）

```
业务接口返回 401
    │
    ├─ 第一层：静默刷新（无感续期，覆盖 99% 日常场景）
    │    用 refresh_token 调 /auth/refresh（裸 axios 直调，防递归）
    │    单飞锁：并发 401 共享同一次刷新；他请求已刷新则直接重放
    │    成功 → 保存新 token（RT 轮换）→ 自动重放原请求 → 数据直接上屏
    │
    ├─ 第二层：刷新失败（RT 7 天到期 / 被轮换吊销）→ 会话真死
    │    markTokenRejected(死token)   ← 阻断门户 500ms 重发同值死 token（防闪屏循环）
    │    清空本地令牌 → 跳门户登录页 3001/login?redirect=原页面（登录后自动跳回）
    │    （生产网关部署自动切同源根路径，不硬编码 3001）
    │
    └─ 第三层：门户子窗口救援（仅 window.opener 存在时）
         门户可能已自行轮换出新 token 并持续重发 → 短暂等待新值到达
         （SSO 监听器忽略已否决旧值，只接受新值）
         等到 → 用新 token 重放；等不到 → 跳门户登录页
```

配套改动（`Portal.vue`）：门户对已打开子窗口的 SSO_AUTH 心跳重发（500ms）改为**每次重读 localStorage 最新值**——门户自身静默刷新（轮换）后，子窗口才能收到新 token，避免"门户活着、子窗口会话被吊销"的轮换分歧。

### 7.3 特殊路径

| 场景 | 行为 |
|------|------|
| `/auth/login`、`/auth/refresh` 自身 401 | 不参与刷新重放（防递归）；透出后端 message（如"用户名或密码错误"），登录页依赖此提示 |
| 门户自身（3001）会话死 | 跳本应用 `/login`，弹"登录已过期"（2 秒节流，防并发轰炸） |
| 已重放仍 401 | 不再二次刷新（`_retried` 标记），走清理+跳转，杜绝循环 |

### 7.4 验证结论（2026-08-17）

| 场景 | 结果 |
|------|------|
| 坏 access + 有效 refresh 直开子服务页 | 表格 15 行上屏、token 已轮换、URL 不跳转（无感自愈） |
| 双令牌均死直开子服务页 | 首跳即 `3001/login?redirect=http://…3003/qc/homepage-qc`（登录后跳回原页面） |
| 门户自身双令牌死 | 跳 `3001/login` |
| 错误密码登录 | 显示"用户名或密码错误"，停留登录页（顺带修复了原版无提示缺陷） |

