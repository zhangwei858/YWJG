# 数据库 Schema 所有权与跨服务变更约定

> 适用范围：YWJG 平台 5 个后端服务（administration / bern-drg / cooperation-main / quota / uaca-pre）共享的 PostgreSQL 16 实例。
> 本文档是数据库结构变更（migration）体系的前置约定，migration 目录拆分、脚本归属、审核规则均以本文档为准。
> 数据来源：2026-08-17 对 5 个服务源码的全量 SQL 扫描（扫描工具见第四节），非人工估计。

---

## 一、现状基线（实测数据）

数据库共 4 个 schema、79 张表：

| Schema | 表数 | 业务域 |
|--------|------|--------|
| `admin` | 42 | 医务管理（医师、资质、投诉、会诊、监管…） |
| `quota` | 15 | 质控/配额 |
| `drg` | 11 | DRG 分析 |
| `public` | 11 | 系统公共（sys_* 家族、科室、机构、审计日志分区） |

另含：1 个函数（`fn_audit_trigger`）、75 个触发器、`audit_log` 按月分区表（`audit_log_p202608` / `p202609` / `pmax`）。

各服务通过 `create_database("<search_path>")` 绑定各自的 schema 解析顺序：

| 服务 | search_path | 写域 |
|------|-------------|------|
| administration | `admin, public` | admin |
| bern-drg | `drg, quota, public` | drg |
| cooperation-main | `public, admin` | —（见第二节归属） |
| quota | `quota, drg, public` | quota |
| uaca-pre | `public` | —（见第二节归属） |

---

## 二、约定一：Schema 对象所有权（Ownership）

### 2.1 域 schema 归属（延续现状，无争议）

| Schema | Owner 服务 | 说明 |
|--------|-----------|------|
| `admin` | administration | 域内全部表/索引/触发器 |
| `drg` | bern-drg | 同上 |
| `quota` | quota | 同上 |

### 2.2 `public` schema 对象归属（本轮划清）

实测发现的写者分布与归属决定：

| 对象 | 实测写者 | 决定 Owner | 依据 |
|------|---------|-----------|------|
| `sys_user` | 仅 uaca-pre | **uaca-pre** | sys_* 家族，系统管理服务 |
| `sys_role` | 仅 uaca-pre | **uaca-pre** | 同上 |
| `sys_role_permission` | 仅 uaca-pre | **uaca-pre** | 同上 |
| `sys_permission` | 无人写（种子数据） | **uaca-pre** | 静态数据，随其 owner 服务管理 |
| `sys_config` | uaca-pre **和** cooperation-main ⚠️ | **uaca-pre** | 系统配置归系统管理服务；cooperation-main 为复制代码，属违规（见 2.4） |
| `dict_item` | 仅 uaca-pre | **uaca-pre** | 字典主数据 |
| `department` | administration **和** quota ⚠️ | **administration** | 科室是医务管理域主数据；quota 为复制代码，属违规（见 2.4） |
| `institution` | 仅 cooperation-main | **cooperation-main** | 机构主数据，唯一写者 |
| `audit_log`（主表 + 月分区） | 各服务经触发器写入 | **uaca-pre** | 平台级审计设施，结构（含分区）由系统管理服务统一维护 |
| `fn_audit_trigger` 及各表触发器 | — | **各表所属域的 owner** | 触发器跟随表走 |

### 2.3 所有权意味着什么

1. **DDL 变更权**：一个对象的 `CREATE / ALTER / DROP / CREATE INDEX / COMMENT` 只能出现在 **owner 服务** 的 migration 目录（`services/<svc>/backend/db/migration/`）中。其他服务的 migration 脚本中出现非自有对象的 DDL，视为违规，审核不通过。
2. **写权限（DML）**：只有 owner 服务可以对对象执行 `INSERT / UPDATE / DELETE / TRUNCATE`。`audit_log` 例外：仅允许通过触发器写入，任何服务不得直接对其发 DML。
3. **月分区维护**：`audit_log` 分区由 uaca-pre 的 migration 负责**提前创建**（原则：始终保持未来至少 2 个月分区已存在）。新增分区的脚本按 `V{n}__audit_partition_YYYYMM.sql` 命名，或由 runner 的固定脚本自动补建。
4. **种子数据**：`sys_permission` 等静态数据的 INSERT 变更归 owner 服务的 migration 管理。

### 2.4 现存违规与整改计划

以下违规是历史复制代码造成的，**约定生效后列入整改**，随 migration runner 落地任务一并处理：

| # | 违规 | 位置 | 整改方式 |
|---|------|------|---------|
| V-1 | quota 具备 `department` 写路径（INSERT/UPDATE/软删） | `services/quota/backend/src/sql/departments.py` + `services/department_service.py` + `api/v1/departments.py` | 下线写接口（仅保留 GET），写操作走 administration 的 API |
| V-2 | cooperation-main 具备 `sys_config` 写路径（PUT /system/configs） | `services/cooperation-main/backend/src/services/config_service.py` + `api/v1/system.py` | 下线读写接口，配置修改统一走 uaca-pre（schema_check 的 WARN 连带项一并消除） |

整改完成前，`qa-tests/schema_check.py` 会将这两项列为 **KNOWN-VIOLATION**（不阻塞 CI，整改后转为硬失败）。

---

## 三、约定二：跨 Schema 只读契约

### 3.1 允许的跨 schema 依赖清单（现状实测，全部为只读）

| 消费方 → 提供方 | 依赖表 | 用途 |
|----------------|--------|------|
| cooperation-main → admin | `t_admin_physician`, `t_admin_credential`, `t_admin_cred_type`, `t_admin_incident`, `t_admin_policy`, `t_admin_superv_plan`, `t_admin_superv_rec`（7 张） | 门户首页看板聚合 |
| quota → drg | `t_drg_mr`, `t_drg_cn_catalog`, `t_drg_dept_dict`, `t_drg_perf_ind`, `t_drg_single_disease`, `t_drg_surgery_catalog`（6 张） | 质控指标计算引用 DRG 明细 |
| bern-drg → quota | `t_quota_qc_data`, `t_quota_qc_ind`（2 张） | DRG 分析引用质控结果 |
| 各服务 → public | `sys_user`, `sys_role`, `sys_permission`, `sys_role_permission`, `department`, `institution` | 登录鉴权、科室/机构名称解析 |

### 3.2 契约条款

1. **只读**：跨 schema 访问只允许 `SELECT`。任何对他域/他 owner 对象的 `INSERT / UPDATE / DELETE / TRUNCATE / DDL` 均违规（2.4 的已知项除外，整改后清零）。
2. **新增依赖需评审**：新增跨 schema 直读时，PR 描述中必须说明"为什么不走提供方的 API"。评审原则：高频大结果集的统计查询允许直读；单条/事务性查询优先走 API。
3. **消费方适配责任**：owner 对被依赖对象做破坏性变更时，**未取得全部消费方适配确认前不得合入**。
4. **禁止传递依赖**：消费方不得基于他域表创建自己的视图/物化视图/触发器（避免变更影响链不可见）。

### 3.3 变更分级与流程（owner 义务）

| 变更类型 | 级别 | Owner 义务 |
|---------|------|-----------|
| 加可空列、加索引、加 COMMENT | 非破坏 | 无需通知，正常发版 |
| 加 NOT NULL 列（带 DEFAULT）、加唯一约束 | 半破坏 | PR 中列出受影响消费方，发版说明提一句 |
| 删表、删列、改名、改列类型、改约束导致语义变化、改触发器行为、改分区规则 | **破坏** | 两阶段（expand-contract）+ 通知 |

**两阶段（expand-contract）流程**：

```
阶段一（expand）：只加新结构，新旧并存，消费方无感知
  → owner 发版 A：V{n}__expand_xxx.sql
  → 通知全部消费方适配新结构（PR/群通知，列明旧结构废弃时间点）
  → 消费方逐个确认适配完成并各自发版
阶段二（contract）：确认所有消费方适配后，owner 发版 B 删除旧结构
  → V{m}__contract_xxx.sql（m > n）
```

任何情况下**禁止**在同一版内完成"加新 + 删旧"。

---

## 四、自动化检查

`qa-tests/schema_check.py` 是本约定的 enforcement 工具（由本次扫描脚本固化而来）：

- 扫描 5 个服务源码中的全部 SQL 引用，按 search_path 解析对象归属
- **ERROR**：非 owner 服务的跨域写操作（DML/DDL）
- **KNOWN-VIOLATION**：2.4 清单内的已知项（当前登记 2 项违规；脚本输出计数为**代码行级命中次数**，如 quota→department 在 3 个文件中命中即计 3，并非违规项数量）
- **WARN**：不在 3.1 白名单内的新增跨域读（提醒评审）

运行方式（本地 / CI 通用）：

```bash
python3 qa-tests/schema_check.py
```

整改完成后，KNOWN-VIOLATION 清单置空，任何 ERROR 直接以非零退出码阻塞 CI。

---

## 五、与 Migration Runner 的衔接

本文档是 migration 体系的归属依据：

1. **baseline 拆分**：`docs/数据库初始化脚本.sql` 按第二节的归属表拆分为各服务的 `V1__baseline.sql`（admin 域归 administration、drg 域归 bern-drg、quota 域归 quota、public 按对象归属拆给 uaca-pre / administration / cooperation-main，触发器跟随表）。
2. **历史表隔离**：每个服务一张 `schema_migrations_<service>` 历史表，版本号空间互不干扰。
3. **审核规则**：migration PR 审核时核对——脚本是否只含自有对象的变更；破坏性变更是否走了两阶段流程；是否更新了 3.1 依赖清单。
4. **新环境验证**：全新库上 5 个服务按任意顺序启动，最终结构必须与现有生产库一致（这是 migration 体系验收标准之一）。

### 5.1 落地状态（v1.2 更新，2026-08-17 实施完成 + 审核跟进修复）

| 项 | 现状 |
|------|------|
| Runner 实现 | `packages/shared-python/ywjg_common/migration.py`（advisory lock 全局串行 + SHA-256 校验和防篡改 + baseline 登记模式） |
| 各服务脚本目录 | `services/<svc>/backend/db/migration/V1__baseline.sql`（5 服务全部就位，Dockerfile 已 COPY db/） |
| 服务接入 | 5 个服务 `main.py` lifespan 启动时执行（db 连接池建立之前），失败即终止启动 |
| 已部署环境首次接入 | 环境变量 `MIGRATION_BASELINE=1`（登记 V1 不执行；5 服务各成功启动一次后删除该变量，见 `deploy/env.production.conf.example`） |
| 共享对象冗余分发 | 平台函数（fn_auto_updated_at / fn_auto_audit_log / fn_audit_trigger）、业务编号函数（fn_generate_*）、共享序列（seq_*_no）以 `CREATE OR REPLACE` / `IF NOT EXISTS` 幂等语句分发到全部 5 个 baseline——任意服务先启动时触发器依赖均成立 |
| 物化视图归属特例 | `public.mv_quality_trend_monthly` 随数据源表（quota.t_quota_qc_data）归 **quota** baseline；普通视图 `drg.medical_record_fact` 归 **bern-drg** |
| 初始化脚本同步修复 | t_drg_main 列定义缺失补全、t_drg_mr 814 列 quote_ident 引号化（HCV-Ab / 数字开头费用列等）、drg.t_drg_main_id_seq 序列补齐、8 个业务函数 + 2 视图 + 5 序列定义注入 |
| V2 修复（审核跟进） | 共享函数 `public.fn_generate_survey_code` 的序列引用由未限定的 `satisfaction_survey_id_seq` 改为 `admin.satisfaction_survey_id_seq`（5 服务同发 `V2__fn_generate_survey_code_seq_qualified.sql`）。该缺陷源自源库：序列仅存在于 admin schema，未限定引用只有在调用方 search_path 含 admin 时才能解析 |
| V1 rebaseline 备案（2026-08-17） | 空库乱序验证（5 种轮转顺序）发现 2 处跨基线 DDL 期序列依赖：administration 的 `public.department` 表 DEFAULT 需要 `department_id_seq`、cooperation-main 的 `public.institution` 表 DEFAULT 需要 `institution_id_seq`，而两序列仅在 uaca-pre 基线创建——owner 服务先于 uaca-pre 启动即失败。修复：两序列按幂等分发模式补入各自 owner 服务的 V1（`CREATE SEQUENCE IF NOT EXISTS`）。因 V1 已在本机真实库登记且生产未部署，属“首发前 rebaseline”窗口：本机 `schema_migrations_administration / schema_migrations_cooperation_main` 的 V1 校验和已受控重同步（新增语句在本机为 no-op）。**此为 V1 最后一次内容变更**；此后任何环境均已可正常走 V2+ 递进 |
| 源库既有数据笔误（保留不改） | `drg.t_drg_mr` 列 `“其他手术作麻醉医师38”` 缺“操”字（30~37、39 均为“其他手术操作麻醉医师”）。经真实库核对为**源库原始列名**，基线忠实导出；若更名反而与源库结构漂移、破坏 ETL 映射。涉及该列的映射代码须按此真实列名书写 |
| baseline 环境变量解析 | 各服务统一走 `migration.baseline_from_env()`：未设/空白 → None；非整数 → MigrationError 快速失败（可读报错替代 ValueError 堆栈） |
| 验收结果 | 空库 **5 种轮转顺序**（每服务各当一次首发）执行 V1+V2 全部成功，函数限定引用在默认 search_path 下可调用；真实库 5 服务校验和通过 + 幂等重跑 0 新应用 + 篡改检测生效；5 服务真实启动 lifespan 迁移链路正常 |

---

*文档版本：v1.2（2026-08-17），基于当日源码实测；v1.1 补充 runner 落地状态，v1.2 记录审核跟进修复（V2 序列限定、baseline_from_env、源库列名笔误保留说明）。归属表或依赖清单变更时，需同步更新本文档与 `qa-tests/schema_check.py` 内置配置。*
