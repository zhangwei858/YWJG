# 数据库 Schema 所有权与跨服务变更约定

> 适用范围：YWJG 平台 6 个后端服务（administration / bern-drg / cooperation-main / data-front / quota / uaca-pre）共享的 MySQL 8.0 实例。
> 本文档是数据库结构变更（migration）体系的前置约定，migration 目录拆分、脚本归属、审核规则均以本文档为准。
> 数据来源：2026-08-17 对服务源码的全量 SQL 扫描（扫描工具见第四节），2026-09-22 随 PG→MySQL 迁移复核并补齐 data-front。

---

## 一、现状基线（实测数据）

MySQL 按业务域拆成 5 个 database（MySQL 的 database 即 schema，没有 PG 的 schema 层级）：

| 库 | 表数 | 视图 | 带审计触发器的表 | 业务域 |
|----|------|------|------------------|--------|
| `public` | 17 | 0 | 7 | 系统公共（sys_* 家族、科室、机构、审计日志） |
| `admin` | 43 | 0 | 20 | 医务管理（医师、资质、投诉、会诊、监管…） |
| `quota` | 16 | 0 | 5 | 质控/配额 |
| `drg` | 26 | 2 | 8 | DRG 分析（CN-DRG 明细表由 bern-drg V3 建表，数据由 `tools/seed_drg_catalogs.py` 导入） |
| `datafront` | 34 | 0 | 0 | 数据前置（视图/抽取任务配置） |

计数取自 2026-09-22 本地 MySQL 落地后的 `information_schema` 实测（表数含运行时产物）。公共函数与存储过程集中在 `public`（9 FUNCTION + 2 PROCEDURE），其中 `fn_set_audit` / `fn_audit_trigger` 家族负责写入审计列。

各服务连接时绑定一个默认库；**MySQL 没有 search_path，跨库引用必须显式写成 `` `库`.`表` ``**，否则报"表不存在"。`create_database("<默认库>")` 只提供默认库：

| 服务 | 默认库 | 写域 |
|------|--------|------|
| administration | `admin` | admin |
| bern-drg | `drg` | drg |
| cooperation-main | `public` | —（见第二节归属） |
| data-front | `datafront` | datafront |
| quota | `quota` | quota（V-3 已整改，目录导入器迁至 tools/，见 2.4） |
| uaca-pre | `public` | —（见第二节归属） |

---

## 二、约定一：Schema 对象所有权（Ownership）

### 2.1 域库（schema）归属（延续现状，无争议）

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
| `sys_config` | 仅 uaca-pre | **uaca-pre** | 系统配置归系统管理服务（V-2 已整改，见 2.4） |
| `dict_item` | 仅 uaca-pre | **uaca-pre** | 字典主数据 |
| `department` | 仅 administration | **administration** | 科室是医务管理域主数据（V-1 已整改，见 2.4） |
| `institution` | 仅 cooperation-main | **cooperation-main** | 机构主数据，唯一写者 |
| `audit_log`（RANGE COLUMNS 月分区表） | 各服务经触发器写入 | **uaca-pre** | 平台级审计设施，结构（含分区）由系统管理服务统一维护 |
| `sp_audit_log` 及各表触发器 | — | **各表所属域的 owner**（存储过程落 public，随共享例程分发） | 触发器跟随表走；PG 的 `fn_audit_trigger` 在 MySQL 拆成通用存储过程 + 逐表触发器 |

### 2.3 所有权意味着什么

1. **DDL 变更权**：一个对象的 `CREATE / ALTER / DROP / CREATE INDEX / COMMENT` 只能出现在 **owner 服务** 的 migration 目录（`services/<svc>/backend/db/migration/`）中。其他服务的 migration 脚本中出现非自有对象的 DDL，视为违规，审核不通过。
2. **写权限（DML）**：只有 owner 服务可以对对象执行 `INSERT / UPDATE / DELETE / TRUNCATE`。`audit_log` 例外：仅允许通过触发器写入，任何服务不得直接对其发 DML（唯一备案例外见 **5.3**，仅限 uaca-pre 登录审计）。
3. **月分区维护**：`audit_log` 是 `PARTITION BY RANGE COLUMNS (created_at)` 的原生分区表，边界写在 uaca-pre 的 V1 基线里（因此是**固定日期**）。MySQL 的 RANGE 分区不会自动扩展，缺分区时新数据静默落进 `audit_log_pmax`——不报错，但分区裁剪失效。约定：
   - 安装时：`tools/mysql-migration/apply_baselines.py` 落地基线后自动补建到未来 2 个月。
   - 运行期：cron 每月执行 `python tools/mysql-migration/audit_partitions.py --apply`（缺分区时退出码 1，可挂报警）；幂等，按**逐月边界集合**判定：本月起连续 N 个月每月都必须有一个 `VALUES LESS THAN ('YYYY-MM-01')` 分区。中间缺月切"边界大于缺失月份的第一个现有分区"，只有缺未来月份时才切 `audit_log_pmax`（一次 REORGANIZE 只能切一个分区，脚本会合并同宿主分区的多个缺失边界）。
   - 分区命名约定：`audit_log_p<边界年月>`（边界 2026-11-01 → `audit_log_p202611`）；V1 基线里手写的 `p202608(→'2026-09-01')` / `p202609(→'2026-10-01')` 是旧命名，脚本对名字与边界不一致的分区只打 WARNING，不阻断补齐。
   - 该工具**只补分区，从不删分区**；历史分区归档/删除属 DBA 决策，不在本约定范围。
4. **种子数据**：`sys_permission` 等静态数据的 INSERT 变更归 owner 服务的 migration 管理。

### 2.4 现存违规与整改计划

2026-10-24 起 V-1/V-2 已整改完毕，现存违规清单为空。`qa-tests/schema_check.py` 的
`KNOWN_VIOLATIONS` 只允许登记**带整改期限**的临时例外；超过期限未整改的条目直接判 ERROR，
CI 变红（不再有"永久 KNOWN"）。

| # | 违规 | 位置 | 整改方式 |
|---|------|------|---------|
| U-1（例外，不整改） | uaca-pre `auth_service._audit_login` 对 `public.audit_log` 直接 INSERT（2026-10-22 审计修复 UACA-020） | `services/uaca-pre/backend/src/services/auth_service.py` | 仅触发器写入规则的登记例外（备案细则见 **5.3**）：失败登录（账号不存在）无 sys_user 行变更，触发器覆盖不到；由 owner 服务补写精简审计行（不含 before/after 全列 JSON、无敏感列，查询侧脱敏）。已在 `schema_check.py` 的 `TRIGGER_ONLY_KNOWN` 通道登记 |
**已整改**：

| # | 违规 | 整改记录 |
|---|------|---------|
| V-1 | quota 具备 `department` 写路径（INSERT/UPDATE/软删） | 2026-10-24：下线 `POST/PUT/DELETE /api/v1/quota/departments*` 与对应 service/SQL/schema/前端 API 封装，仅保留 GET；写操作统一走 administration 的 `/api/v1/admin/departments`。`schema_check` KNOWN 条目已删除 |
| V-2 | cooperation-main 具备 `sys_config` 写路径（PUT /system/configs） | 2026-10-24：下线 `PUT /api/v1/cooperation/system/configs/{key}` 与 `config_service.update_config`，仅保留 GET；配置修改统一走 uaca-pre 的 `PUT /api/v1/uaca/system/configs/{key}`。`schema_check` KNOWN 条目与 3.1 白名单备注一并消除 |
| V-3 | quota 的目录导入器直写 drg 域表 `t_drg_surgery_catalog`、`t_drg_cn_*` 明细表 | 2026-09-23：`seed_catalogs.py` 迁出为独立运维脚本 `tools/seed_drg_catalogs.py`（手动执行，镜像本就不含 资料库/，容器内启动种子一直是空跑）；9 张 `drg.t_drg_cn_*` 建表 DDL 归属回归 owner（新增 bern-drg `V3__mysql_cn_drg_catalog_tables.sql`，quota 的 V3 因已应用、校验和不可变而原样保留，两份逐字相同、幂等） |
| V-4 | administration / bern-drg / cooperation-main / quota 的 `auth_service.py` 复制代码直写 `public.sys_user` 登录态（`login_fail_count`/`locked_until`/`last_login_at`，2026-09-23 凌晨 QA 防爆破改造引入） | 2026-09-23：登录/刷新/登出/当前用户与 user_service、schemas、audit 簇统一收敛至 `packages/shared-python/ywjg_common/auth/`（configure 注入各服务 db/redis/异常类，SQL 统一 `public`.` 限定），各服务原路径仅留薄 shim（同 database.py 模式）；登录态写实现全仓唯一，uaca-pre 为 schema owner 且经同一实现发起登录，视为约定 2.2 平台公共登录流 |

`schema_check.py` 对未登记的写路径直接判 ERROR；登记为 KNOWN 的临时例外必须带整改期限，
到期即转为 ERROR（CI 变红）。

---

## 三、约定二：跨 Schema 只读契约

### 3.1 允许的跨库依赖清单（现状实测，全部为只读）

跨库引用必须写成 `` `库`.`表` ``（MySQL 无 search_path）。下表 2026-09-22 随迁移复核补齐 data-front 与 quota 的分析页读依赖。

| 消费方 → 提供方 | 依赖表 | 用途 |
|----------------|--------|------|
| cooperation-main → admin | `t_admin_physician`, `t_admin_credential`, `t_admin_cred_type`, `t_admin_incident`, `t_admin_policy`, `t_admin_superv_plan`, `t_admin_superv_rec`, `t_admin_drug_usage`（8 张） | 门户首页看板聚合（含不合理用药率） |
| cooperation-main → public | `audit_log`, `sys_config` | 审计日志查询页；sys_config 随 V-2 下线 |
| cooperation-main → quota | `t_quota_home_qc`, `t_quota_qc_data`, `t_quota_metric`, `t_quota_metric_data`, `t_quota_metric_tgt`（5 张） | 院领导驾驶舱 4 指标：病历甲级率/手术安全核查率/指标达标率 |
| quota → drg | `t_drg_mr`, `t_drg_cn_catalog`, `t_drg_dept_dict`, `t_drg_perf_ind`, `t_drg_single_disease`, `t_drg_surgery_catalog`（6 张） | 质控指标计算引用 DRG 明细 |
| quota → drg | `medical_record_fact`, `t_drg_cn_drg`, `t_drg_cn_drg_weight`, `t_drg_cn_mdc`, `t_drg_group`, `t_drg_hqms_single_disease`, `v_drg_mr_wide`, `t_drg_main`（8 张） | 医疗数据分析页（`medical_analytics_service`）；`t_drg_main` 用于低风险组口径统一（病例→病组 risk_level，与 bern-drg 报表一致） |
| quota → drg | `mv_medical_record_fact`（1 张） | 病案读路径物化（V13，替代 10-31 合并退役的 `t_drg_mr_flat` 方案）：病案明细/导出改读 bern-drg 物化表（**物化读模型，随 drg_case_batch 跑批末尾 `sp_refresh_mv_medical_record_fact` 全量刷新**）；实时口径保留于 `medical_record_fact_src`，对外视图 `medical_record_fact` 改读物化表 |
| quota → admin | `t_admin_physician` | 科室删除前校验、医师计数列 |
| uaca-pre → admin | `t_admin_physician` | 科室删除前医师计数 |
| bern-drg → quota | `t_quota_qc_data`, `t_quota_qc_ind`（2 张） | DRG 分析引用质控结果 |
| bern-drg → admin | `t_admin_superv_rec`, `t_admin_incident`, `t_admin_credential`, `t_admin_physician`, `t_admin_consult`（5 张） | 质量看板 7 项医政过程指标自动取数（数据源归位 administration） |
| 各服务 → public | `sys_user`, `sys_role`, `sys_permission`, `sys_role_permission`, `department`, `institution` | 登录鉴权、科室/机构名称解析 |

### 3.2 契约条款

1. **只读**：跨 schema 访问只允许 `SELECT`。任何对他域/他 owner 对象的 `INSERT / UPDATE / DELETE / TRUNCATE / DDL` 均违规（2.4 的已知项除外，整改后清零；**3.2a 已登记的跨域写契约除外**）。
2. **新增依赖需评审**：新增跨 schema 直读时，PR 描述中必须说明"为什么不走提供方的 API"。评审原则：高频大结果集的统计查询允许直读；单条/事务性查询优先走 API。
3. **消费方适配责任**：owner 对被依赖对象做破坏性变更时，**未取得全部消费方适配确认前不得合入**。
4. **禁止传递依赖**：消费方不得基于他域表创建自己的视图/物化视图/触发器（避免变更影响链不可见）。

### 3.2a 跨域写契约白名单（2026-10-28 登记）

与 2.4"历史违规待整改"性质不同：以下为已评审登记的**常驻跨域写契约**，`qa-tests/schema_check.py` 的 `CONTRACT_WRITES` 清单同步维护，登记必须写明数据流向与原因。

| 消费方 → 对象 | 契约说明 |
|--------------|---------|
| bern-drg → `quota.t_quota_qc_data` | 质量看板录入契约：质量看板页（QualityDashboard.vue）归属 bern-drg（见《服务架构全景图》），页面录入直接写入 quota 域质量数据表（bern-drg 对同表本就有跨库只读依赖）；前端只与本服务后端通信，不引入跨服务 HTTP。owner=quota 保留完整读写权，结构变更按 3.3 履行通知义务 |


> **2026-10-30 整合注**：合并核实 bern-drg 后端写点仍在（`services/bern-drg/backend/src/sql/quality.py` 的 `INSERT INTO quota.t_quota_qc_data`），契约成立；但 theirs 侧 BERNDRG-009 已将前端录入入口只读化（QualityDashboard.vue 移除录入按钮）。若 services 冲突裁决后 bern 录入端点下线，本契约与 `schema_check.py` 的 `CONTRACT_WRITES` 条目须同步废止。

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

- 静态扫描 6 个服务源码中的全部 SQL 引用；裸表名按**该文件连接的默认库**解析（文件里若写了 `connect_kwargs("drg")`/`create_database("drg")` 就以它为准，否则取服务默认库，见第一节），不连数据库
- **ERROR**：非 owner 服务的跨域写操作（DML/DDL）；以及**未加库名限定的跨库引用**——这类写法在 PG 时代靠 search_path 兜底能跑，MySQL 上必报"表不存在"
- **KNOWN-VIOLATION**：2.4 清单内的已知项（当前登记 V-1 / V-2 两项待整改 + U-1 audit_log 精简审计例外；V-3 / V-4 已整改；脚本输出计数为**代码行级命中次数**，如 quota→department 在 3 个文件中命中即计 3，并非违规项数量）
- **WARN**：不在 3.1 白名单内的新增跨库读（提醒评审）

运行方式（本地 / CI 通用，无需数据库）：

```bash
python3 qa-tests/schema_check.py
```

已接入 `.github/workflows/ci.yml` 的 `mysql-selfcheck` job（在落地基线之前先跑，纯静态、秒级失败）。
整改完成后，KNOWN-VIOLATION 清单置空，任何 ERROR 直接以非零退出码阻塞 CI。

---

## 五、与 Migration Runner 的衔接

本文档是 migration 体系的归属依据：

1. **baseline 拆分**：PG 时代的 `docs/数据库初始化脚本.sql` 先按第二节的归属表拆成各服务 `V1__baseline.sql`（admin 域归 administration、drg 域归 bern-drg、quota 域归 quota、public 按对象归属拆给 uaca-pre / administration / cooperation-main，触发器跟随表）；这批 PG 脚本现归档在 `tools/mysql-migration/archive/migration_pg/<svc>/`（2026-09-23 从各服务 `backend/db/` 迁出，初始化脚本原件同入 `archive/`），MySQL 侧的 `V1__mysql_baseline.sql` + `V2__mysql_routines.sql` 由 `tools/mysql-migration/`（ddl_convert / view_convert / gen_triggers / regen）从归档脚本折算得到。
2. **历史表隔离**：每个服务一张 `public.schema_migrations_<service>` 历史表，版本号空间互不干扰。
3. **审核规则**：migration PR 审核时核对——脚本是否只含自有对象的变更；破坏性变更是否走了两阶段流程；是否更新了 3.1 依赖清单。
4. **新环境验证**：全新 5 个域库上 6 个服务按任意顺序启动，最终结构必须与现有生产库一致（本地/CI 用 `tools/mysql-migration/apply_baselines.py` + `verify_baselines.py` 直接核对，这是 migration 体系验收标准之一）。

### 5.1 落地状态（MySQL 重建，2026-09-22）

| 项 | 现状 |
|------|------|
| Runner 实现 | `packages/shared-python/ywjg_common/migration.py`：`GET_LOCK('ywjg_migration', 60)` 全局串行（会话级锁，断连自动释放）+ SHA-256 校验和防篡改 + baseline 登记模式 |
| 脚本目录 | 每服务 `db/migration/V1__mysql_baseline.sql`（建表/索引/视图，按 `USE <域库>;` 分段）+ `V2__mysql_routines.sql`（审计触发器 + 例程）；6 服务全部就位；9 张 `drg.t_drg_cn_*` 明细表 DDL 现由 owner bern-drg 的 `V3__mysql_cn_drg_catalog_tables.sql` 承载（quota 的同名 V3 因已应用而原样保留，两份逐字相同、幂等）；PG 原脚本移入 `tools/mysql-migration/archive/migration_pg/` 归档（2026-09-23），不再被 Runner 执行 |
| 服务接入 | 6 个服务 `main.py` lifespan 启动时执行（建池之前），失败即终止启动 |
| 已部署环境首次接入 | 环境变量 `MIGRATION_BASELINE=1`（V1 只登记不执行；6 服务各成功启动一次后删除该变量）。登记前 runner 逐句解析该脚本的 `USE`/`CREATE TABLE|VIEW`，对 information_schema 做**对象存在性自检**，缺任一即 `MigrationError` 拒绝启动——防止对着空库误设 baseline 留下"已登记却没建表"的静默漂移（后续版本因 `version in applied_map` 永久跳过） |
| 自检豁免 | `MIGRATION_BASELINE_FORCE=1`（或 `migration.run(..., force=True)`）：仅当结构确实由外部工具（DTS/手工 DDL）维护、自检口径覆盖不到时使用，把失败降级为 WARNING 后照常登记；由 `migration.baseline_force_from_env()` 统一解析，6 服务 main.py 已传入 |
| 共享例程分发 | 9 FUNCTION + 2 PROCEDURE 统一建在 `public`（`fn_set_audit`/`fn_audit_trigger`/`fn_nextval`/`fn_generate_*`/`sp_audit_log`），随各服务 V2 幂等冗余分发——任一服务先启动时触发器依赖均成立；`sp_refresh_mv_quality_trend_monthly` 随 quota V1 落地 |
| 序列的 MySQL 等价物 | 列默认值类序列并入 `AUTO_INCREMENT`；被函数/DML 显式取值的 5 个落成 `public.ywjg_sequence` 计数表 + `fn_nextval()` |
| 视图与"物化视图" | 普通视图（`drg.v_drg_mr_wide` 等 2 个）随各自 owner 基线落地；MySQL 无物化视图，`public.mv_quality_trend_monthly` 落成普通表，由 quota 的刷新过程重建，归属仍记 **quota** |
| 审计分区 | `public.audit_log` 为 `RANGE COLUMNS(created_at)` 月分区 + `audit_log_pmax` 兜底；`apply_baselines.py` 落地后自动补齐未来 2 个月，运维侧每月跑 `tools/mysql-migration/audit_partitions.py --apply`（只补不删） |
| 验收结果 | `verify_baselines.py` 35 项通过 / 0 失败；`schema_check.py` ERROR=0 KNOWN-VIOLATION=4 WARN=0（V-3/V-4 已整改清零，余 V-1 三处 + V-2 一处行级命中）；`check_service_sql.py` 532 条静态语句 0 失败；`sweep_read_paths.py` 运行时扫掠 SQL 失败 0 |

### 5.3 备案条款：`audit_log` 直写白名单（UACA-020 登录审计降噪，2026-10-28 架构裁决备案）

约定 2.3 第 2 条"`audit_log` 仅触发器可写"的唯一登记例外，白名单式备案如下：

| 项 | 内容 |
|------|------|
| 备案对象 | `services/uaca-pre/backend/src/services/auth_service.py` 的 `_audit_login()`（对 `public.audit_log` 直接 INSERT） |
| 业务场景 | 登录成功（`LOGIN`）/ 登录失败（`LOGIN_FAIL`）精简审计行。失败登录（账号不存在等）不产生任何 `sys_user` 行变更，触发器覆盖不到，必须由应用侧直写补记（2.4 表 U-1 条目） |
| 设计依据 | UACA-020 登录审计降噪：登录心跳/失败计数走触发器会产生全行审计噪音，登录审计改为应用直写精简行（不含 before/after 全列 JSON、无敏感列），并带 `request_ip` / `user_agent` / `user_role` 上下文 |
| 白名单范围 | **路径唯一**：全仓仅此一处直写（`schema_check.py` 的 `TRIGGER_ONLY_KNOWN` 通道同步登记）；**主体唯一**：仅 uaca-pre（`audit_log` owner 服务）可用，其余 5 个服务仍一律禁止直写，审计需求一律走各表触发器 |
| 失败语义 | 直写失败仅 `logger.warning`（含堆栈）不影响登录主流程，审计缺失由告警日志兜底可追溯 |
| 变更约束 | 该例外仅限登录/登出审计场景；uaca-pre 若需扩展直写范围（新 module/action），须先修订本备案并同步 `schema_check.py`，否则按违规处理 |

| 2026-10-30 整合注 | ① theirs 侧 unify_audit_context（V4~V6）仅补共享审计上下文取值（request_url/method/ip/ua），**未移除该直写点**，本备案继续有效；② ours S7 SQL 收敛后语句落位 `services/uaca-pre/backend/src/sql/auth.py`（`AUDIT_LOGIN_INSERT`），调用点仍在 `auth_service._audit_login`，`schema_check.py` 的 `TRIGGER_ONLY_KNOWN` 已按新路径登记 |

以下 5.2 为 PG 时代的落地记录，保留仅供追溯（其中的 search_path / advisory lock / 序列限定名等表述已被上表取代）。

### 5.2 PG 时代落地记录（存档，2026-08-17 实施完成 + 审核跟进修复）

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
