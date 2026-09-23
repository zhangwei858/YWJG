# data-front 数据接入服务设计方案

> 版本：v1.0（2026-08-18）
> 定位：第六个独立微服务——配置化数据集成服务（医院简化版 Fivetran），承接全部外部数据接入，功能服务从其库表拉取原始数据跑批。
> 决策依据（用户已确认）：源库类型 Oracle + SQL Server 双适配；域库统一 `datafront`（MySQL 8.0 独立 database）；接口文档 xlsx 导入器放 P1；绩效回传（CMS_V_BRXX/KSZS）文件导入由本服务统一承接。
> 硬约束：**独立新增服务，不破坏既有 5 个服务的任何代码与数据**；DDL 走 Migration Runner；严禁 ORM；敏感字段 AES-256 加密。
> 关联文档：《docs/dataResult数据对接设计方案.md》（数据层总体设计，其中 `dataresult` 库与 `data-ingest` 服务名已演进为本文的 `datafront` 与 `data-front`）。

---

## 一、目标与设计原则

**要解决的问题**：传统数据对接是"后台黑盒 py 脚本"——每个医院对接都要开发下场写代码、改配置、排查错，技术支持成本高。data-front 把对接过程变成**界面可配置**：

| 对接动作 | 传统方式 | data-front 方式 |
|---------|---------|----------------|
| 连接源库 | 改配置文件/硬编码 | 界面录入 + 测试连接按钮 |
| 视图→库表映射 | 手写建表 SQL + ETL 代码 | 界面映射 + 同名直通 + 自动生成 DDL |
| 增量策略 | 代码里写死水位逻辑 | 表单选水位字段/唯一键/关联键 |
| 定时任务 | crontab/APScheduler 硬编码 | 界面配 cron + 启停开关 |
| 出错排查 | 翻服务器日志 | 批次监控页看行数/错误/重跑 |

**设计原则**：
1. **元数据驱动**：一切皆配置（连接、映射、调度、对账规则），引擎只有一套通用代码；
2. **贴源不动语义**：ods 表保留源字段原名原值，清洗转换在消费服务跑批完成；
3. **最小惊讶**：界面默认值即可跑通（同名同序直通），高级能力（转换/加密/值域映射）按需展开；
4. **纪律兼容**：自动生成的 DDL 落成 migration 文件走既有 Migration Runner，不绕过 DB 变更纪律；
5. **失败友好**：任何批次失败不丢数据（水位只在成功后推进），可一键重跑/回补。

---

## 二、总体架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│ 外部源系统                                                                │
│  HIS 中间库(Oracle/SQL Server) ── 23 个 CMS_V_* 视图（按接口规范）         │
│  DRG/DIP 绩效平台 ── CMS_V_BRXX / CMS_V_KSZS（月度 xlsx/csv 文件）         │
└───────────────┬─────────────────────────────────────┬───────────────────┘
                │ ① JDBC 拉取（oracledb / pymssql）     │ ② 文件上传导入
                ▼                                       ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ data-front 服务（前端 3006 + 后端 8010，独立部署）                         │
│                                                                         │
│  ┌ 前端（Vue3+TS+Element Plus）────────────────────────────────┐         │
│  │ 连接管理│视图清单│映射配置│调度配置│运行监控│数据预览│文件导入 │         │
│  └──────────────────────────────────────────────────────────────┘        │
│  ┌ 后端（FastAPI + aiomysql）─────────────────────────────────┐          │
│  │ REST API ── 配置管理 / 试跑 / 批次操作                      │          │
│  │ 同步引擎 ── 连接适配层(Oracle/SQLServer方言) → 水位增量      │          │
│  │            → 分页拉取 → 批量 upsert(ON DUPLICATE KEY)      │          │
│  │ 文件导入器 ── xlsx/csv 解析 → 列映射复用 → 入 ods            │          │
│  │ 调度器 ── APScheduler + Redis 锁（多实例防重入）             │          │
│  │ 对账器 ── 行数/费用三方/必填率/孤儿行                        │          │
│  └─────────────────────────────────────────────────────────────┘        │
│                                                                         │
│  datafront 库：11 张元数据表 + 23 张 ods 贴源表（配置自动建表）            │
└──────┬──────────────────┬──────────────────┬─────────────────────────────┘
       │ 只读白名单 GRANT SELECT │              │
       ▼                  ▼                  ▼
  bern-drg(drg)      quota(quota)     administration(admin)
  各自跑批拆解到自己的服务库表（不变：消费方逻辑完全不改）
```

**与既有系统的接触面（不破坏原则的落地）**：

| 接触点 | 改动 | 性质 |
|--------|------|------|
| services/data-front/（新目录） | 新增 | 零侵入 |
| @ywjg/shared 共享包 | 仅 import 引用，不修改 | 零侵入 |
| datafront 库 + migration 目录 | 新增（data-front 自己的 migration） | 零侵入 |
| uaca-pre 认证 | 仅新增 `data_admin` 角色数据（DB 种子数据） | 增量 |
| 门户卡片 | P1 再做，且只加卡片不改逻辑（独立变更单） | 隔离 |
| 三个消费服务 | 只授权 GRANT SELECT + 白名单登记，代码不动 | 零侵入 |

---

## 三、后端设计

### 3.1 模块划分

```
services/data-front/backend/
├── src/
│   ├── main.py                 # FastAPI 入口
│   ├── api/                    # REST 路由
│   │   ├── connections.py      # 连接 CRUD + 测试连接
│   │   ├── views.py            # 视图定义 CRUD + 源元数据发现 + 状态机
│   │   ├── mappings.py         # 字段映射 CRUD + DDL 生成 + 试跑
│   │   ├── schedules.py        # 调度 CRUD + 手动触发/停用
│   │   ├── batches.py          # 批次查询/重跑/取消/回补
│   │   ├── preview.py          # ods 数据预览（脱敏）
│   │   └── imports.py          # 绩效文件上传导入
│   ├── engine/                 # 同步引擎（无状态，纯函数式）
│   │   ├── source_adapter.py   # 源库方言适配（Oracle/SQLServer）
│   │   ├── metadata_reader.py  # 读源视图字段清单（元数据发现）
│   │   ├── sync_runner.py      # 增量/全量/整组刷新 执行器
│   │   ├── file_importer.py    # xlsx/csv → ods（绩效回传）
│   │   └── watermark.py        # 水位管理（成功才推进）
│   ├── scheduler/              # APScheduler 封装 + Redis 锁
│   ├── checker/                # 对账器（行数/费用三方/必填率/孤儿）
│   └── common/                 # 认证依赖、加密、响应模型
├── db/migration/               # V{n}__*.sql（元数据表 + 首批 ods 表）
└── sql/                        # 原生 SQL 集中定义（项目纪律：SQL 不进业务代码）
```

### 3.2 连接适配层（Oracle + SQL Server）

| 能力 | Oracle | SQL Server |
|------|--------|-----------|
| 驱动 | oracledb（thin 模式，免 Oracle Client 安装） | pymssql（免 FreeTDS 配置） |
| 元数据发现 | `ALL_TAB_COLUMNS` + `ALL_VIEWS` | `INFORMATION_SCHEMA.COLUMNS/VIEWS`（或 sys.*） |
| 分页 | `OFFSET :skip ROWS FETCH NEXT :take ROWS ONLY`（12c+） | `OFFSET :skip ROWS FETCH NEXT :take ROWS ONLY`（2012+） |
| 增量谓词 | `WHERE {watermark} > :w`（绑定变量防注入） | 同左（参数化查询） |
| 字段类型归一 | VARCHAR2/NVARCHAR2/NUMBER/DATE/CLOB → varchar/decimal/datetime(3)/text | nvarchar/varchar/datetime/datetime2/decimal → 同左 |

适配层对上暴露统一接口：`discover(view_name) -> FieldMeta[]`、`fetch_page(view, watermark, skip, take) -> rows`。新增数据库类型（MySQL/PG）只需加一个 adapter 实现。

### 3.3 同步引擎（三种模式 + 文件导入）

| 模式 | 适用 | 算法 |
|------|------|------|
| incremental 增量 | 有水位字段的视图（BA_INDEX/BA/FY/YZ/BRXX 等） | 读 df_watermark → 分页拉取 `UPDATE_DATE > W` → `INSERT ... ON DUPLICATE KEY UPDATE`（幂等键即 ods 表的 `UNIQUE (org_id, 幂等列)`）→ 批次成功后推进水位 |
| full 全量 | 字典类小表（DICT_USER/DICT_DEPT/DRUG_DDD） | 每次全拉，按幂等键 upsert；可选"临时表交换"模式防中途失败污染 |
| group_refresh 整组刷新 | 无水位字段的明细视图（DIAG/OPER/FEE/ICU/BLOODTRANS） | 主表水位圈出增量 RELATION_FIELD 清单 → 按清单重拉该病案全部明细 → 事务内 delete+insert 整组替换 |
| file_import 文件导入 | 绩效回传 CMS_V_BRXX/KSZS（月度） | 上传 xlsx/csv → 列头按 df_field_map 映射校验 → 逐行校验入库 → 出错行下载回执 |

关键保障：
- **水位只在批次成功后推进**，失败可重跑，不丢不重；
- **每页一个事务**，页级失败记入批次 partial 状态；
- **长批次可取消**（记录目标库 `CONNECTION_ID()` 与源库会话标识，必要时 `KILL`；设计项，当前未实现）；
- **backfill 回补**：指定起止水位重跑历史窗口（幂等保证安全）。

### 3.4 DDL 生成与 Migration 纪律

> ⚠️ **【TEMP-临时方案声明（用户指示 2026-08-18 记录）】**
> 当前 v1.0 的"同名直通 + 自动生成 DDL"逻辑为**临时实现，后续必须重构**，原因：字段名/类型直接从源库元数据映射生成 DDL，存在注入面（恶意/异常标识符）、类型误判、越权建表等安全隐患。当前过渡期缓解措施：目标表名/列名走 `^[a-z_][a-z0-9_]{0,62}$` 白名单正则 + 长度上限 + 保留字黑名单；DDL 落 migration 文件而非直接执行（人工过目）。
> **重构方向（V2）**：①字段映射只允许从《对外接口规范》登记的标准字段目录中选择，不支持任意源字段直通；②DDL 模板化（每个 ods 表类型固定模板，界面只填变量不生成自由 DDL）；③生成 DDL 必须经审核流（data_admin 之外的角色复核）才可落 migration。重构时本节整体替换。

映射配置保存后，"生成建表 DDL"动作产出两份：
1. 预览 DDL（界面展示，`_id/org_id/source_system/sync_batch_id/synced_at/is_revoked + 业务列`）；
2. migration 文件：写入 `services/data-front/backend/db/migration/V{n}__ods_{view}.sql`，由既有 Migration Runner 执行。

> 试跑阶段用 `df_preview_{view}` 临时表（会话级，自动清理），不触碰正式表——既满足"先试后建"，又不绕过 DDL 纪律。

### 3.5 跑批调度中心（双任务模型）

**核心概念**：全平台的数据加工分两类任务，统一在 data-front 配置与监控、状态落 datafront 库**两张 task 表**：

```
┌─ 第一类：同步任务（拉取） ─────────────────────────────────────┐
│  HIS/第三方 → datafront.ods_*                                  │
│  执行者：data-front 自己的调度器                                │
│  状态表：df_sync_task（每视图一条任务：cron/水位/批次历史）      │
└────────────────────────────────────────────────────────────────┘
┌─ 第二类：消费任务（计算） ─────────────────────────────────────┐
│  datafront.ods_* → 各功能服务自己的库表（drg/quota/admin）      │
│  执行者：各功能服务内置消费调度器（各自跑批进程）                │
│  状态表：df_consume_task（每服务每任务一条：cron/进度/结果）     │
│  data-front 只做：配置管理界面 + 状态汇总监控（不代执行）        │
└────────────────────────────────────────────────────────────────┘
```

**为什么消费任务由各服务自执行、data-front 不代跑**：
1. 消费逻辑是各服务业务代码（跑批 SQL 写自己域库），data-front 不可能持有其他服务的业务 SQL——职责不越界；
2. 各服务保持自治（可独立发版、独立扩容），只共享"任务配置 + 状态回写"两张契约表；
3. data-front 作为元数据中枢：所有任务一处配置、一处监控，但执行权留在 owner 服务（符合《数据库 Schema 所有权与变更约定》的精神）。

**同步任务调度器**（data-front 内，APScheduler CronTrigger + Redis 分布式锁，`REDIS_ENABLED=true` 是部署前提）：
- 每个 df_sync_task 一条 job，到点抢锁执行；
- overlap_policy：`skip`（上批未完跳过本批）/ `queue`（排队串行）；
- 全局并发上限（默认 3 个批次同时跑，防源库压力过大）；
- 凌晨窗口错峰（默认对齐 02:00–05:00，界面可改）。

**消费任务契约**（各功能服务实现）：
- 各服务启动时读 `df_consume_task WHERE consumer_service = 本服务 AND enabled = 1`，注册自己的 APScheduler job；
- 执行前后回写 df_consume_task：`last_run_at / next_run_at / last_status / last_message / rows_processed / duration_ms`（乐观锁 version 字段防并发写冲突）；
- 界面"手动触发"→ data-front 写 `trigger_requested = 1`，各服务调度器每 30s 轮询该标志并立即执行（跨服务触发不直接调用对方 API，避免服务间耦合）；
- 任务依赖约定（配置化）：consume 任务可声明 `depends_on_task`（如 drg 病案跑批依赖 CMS_V_BA_CHS 同步任务完成），调度器检查依赖任务当日是否成功，未成功则推迟重试。

**两张 task 表与 df_batch 的关系**：df_sync_task/df_consume_task 是"任务登记 + 最新状态"；df_batch 是"批次历史明细"（两类任务共用一张批次表，`task_type` 区分 sync/consume），监控页时间线从 df_batch 取数。

### 3.6 对账器

| 检查类型 | 规则 | 触发 |
|---------|------|------|
| row_count | 批次拉取行数 = 源侧水位窗口 COUNT | 每批次 |
| uniq_dup | 幂等键无重复 | 每批次 |
| required_rate | df_field_map 中 required=Y 字段空值率 | 每批次（结果按月聚合） |
| fee_three_way | ods_ba.ZFY ≈ ods_fee(0001) ≈ SUM(ods_fee_detail) | 每日 |
| orphan | 明细表 RELATION_FIELD 能关联到主表 | 每批次（group_refresh 型） |

结果写 df_check_result，监控页看板化；连续 2 批失败或对账超阈值 → 通知（复用项目通知渠道）。

---

## 四、datafront 库设计（11 张元数据表 + 23 张 ods 表）

### 4.1 元数据表（migration 首版创建）

| 表 | 关键列 | 说明 |
|----|--------|------|
| df_connection | id, conn_name, db_type(oracle/mssql), host, port, service_name, username, **password_enc**(AES-256-GCM), status, last_test_at, last_test_ok | 源库连接；凭据加密存储，界面永不明文回显 |
| df_view_def | id, view_code(如 CMS_V_BA_CHS), view_name, source_conn_id, source_object, category, sync_mode(4 种), uniq_field, relation_field, watermark_field, target_table(ods_ba), status(draft→mapping→tested→live→paused/error), doc_ref | 视图对接主档；状态机驱动界面 |
| df_field_map | id, view_def_id, seq, source_field, source_type_raw, target_column, target_type, transform_type(direct/value_map/encrypt/date_parse/const), value_map_id, required_yn, pk_yn, remark | 字段映射；默认同名直通（TEMP，见 3.4 声明） |
| df_value_map | id, map_code(性别/离院方式/切口等级), source_value, std_code, std_name | 医院原值域→国标码 |
| **df_sync_task** | id, task_code(uniq), view_def_id, cron_expr, enabled, batch_size, max_rows_per_run, overlap_policy, priority, next_run_at, last_run_at, last_status, last_message | **同步任务表（两张 task 表之一）**：HIS→datafront 拉取任务，data-front 调度器执行 |
| **df_consume_task** | id, task_code(uniq), consumer_service(drg/quota/administration), task_name, cron_expr, enabled, depends_on_task_code, trigger_requested, next_run_at, last_run_at, last_status, last_message, rows_processed, duration_ms, **version**(乐观锁) | **消费任务表（两张 task 表之二）**：各功能服务从 datafront 读数据计算的跑批任务；执行者=各服务内置调度器，data-front 只管配置与监控；trigger_requested 支持界面手动触发（各服务 30s 轮询） |
| df_watermark | view_def_id(PK), watermark_value(text 通用), watermark_at, last_batch_id | 水位（成功才推进） |
| df_batch | id, task_type(sync/consume), view_def_id, task_id, trigger_type(cron/manual/backfill), started_at, finished_at, status(running/success/failed/partial), rows_scanned, rows_upserted, rows_revoked, duration_ms, error_summary | 批次日志（两类任务共用，对账/审计主体） |
| df_check_result | id, batch_id, check_type, passed, expect_value, actual_value, diff_detail_json | 对账结果 |
| df_ddl_history | id, view_def_id, target_table, ddl_content, status(generated/applied), migration_file, applied_at | DDL 生成审计 |
| df_import_file | id, view_def_id, file_name, file_hash, uploader_id, batch_id, status(parsing/imported/rejected), error_msg | 绩效文件导入记录（防重复上传：file_hash 幂等） |

### 4.2 ods 贴源表（23 张，按映射生成 DDL）

沿用《dataResult数据对接设计方案》5.2 节清单（ods_ba_index/ods_ba/ods_diag/ods_oper/ods_fee/ods_fee_yb/ods_balb/ods_fee_detail/ods_order/ods_icu/ods_blood_trans/ods_mr_doc/ods_exam_report/ods_lab_report/ods_pathology_report/ods_dict_physician/ods_dict_dept/ods_infection/ods_schedule/ods_oper_ext/ods_drug_ddd/ods_dip_case/ods_dip_dept_index），统一附加技术列：

```sql
_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
org_id BIGINT NOT NULL DEFAULT 1,
source_system VARCHAR(64),
sync_batch_id BIGINT,
synced_at DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
is_revoked SMALLINT NOT NULL DEFAULT 0,
-- 以下为映射生成的业务列（源字段原名，类型宽松：varchar/decimal/datetime(3)/text）
UNIQUE KEY (org_id, <pk_yn=Y 的字段>)   -- 幂等键，upsert 依赖它；TEXT 列须取前缀长度
```

分区策略：ods_fee_detail/ods_lab_report/ods_mr_doc 设计上按年 RANGE 分区（预建未来 ≥2 年，migration 负责），**当前 PG 与 MySQL 两侧基线均未实施**，属待办；MySQL 落地时注意 `RANGE COLUMNS` 边界写死不自动扩展，需按《MySQL-SQL方言转换规则.md》坑 9 用 `tools/mysql-migration/audit_partitions.py` 的思路预建并滚动补分区。

### 4.3 权限模型

| 账号 | datafront 权限 |
|------|---------------|
| data-front 服务账号 | 元数据表全 DML + ods 表全 DML（唯一写者） |
| bern-drg / quota / administration 只读账号 | 仅 `GRANT SELECT ON datafront.*`（白名单登记进《数据库Schema所有权与变更约定》3.1） |
| 其他服务 | 无任何权限 |

> 现状说明：当前部署 6 个服务共用一个账号 `med_admin`（对 5 个域库全权），上表的按服务拆分只读账号尚未落地；跨库读约束目前由 `qa-tests/schema_check.py` 静态扫描 + CI 强制，而不是数据库权限强制。

审计：datafront 为批量写入场景，不挂逐行 audit 触发器，以 df_batch 批次级审计代替（沿用总体设计 5.5 的例外约定）。

---

## 五、前端设计（6+1 页面）

```
services/data-front/frontend/   # Vue 3 + TS + Element Plus + @ywjg/shared（只引用不修改）
路由前缀 /data-front/，端口 3006（沿用 30XX 序列首个空闲，以网关注册为准）
```

| 页面 | 核心交互 | 亮点 |
|------|---------|------|
| ① 连接管理 | 新建连接（db_type 下拉→动态表单）→ 测试连接（实时反馈版本/延迟） | 密码写后即密，回显仅尾 4 位 |
| ② 视图清单 | 23 视图卡片/表格：状态机色块（草稿/配置中/试跑/上线/异常）→ 点入配置 | 全局进度条"已上线 x/23" |
| ③ 映射配置 | 三栏：源字段（自动发现）↔ 目标列（默认同名）↔ 转换规则；「与接口文档比对」diff 高亮 | 缺字段/类型不符红标；一键全选直通（TEMP，见 3.4） |
| ④ 跑批调度中心 | **双 Tab：「同步任务（HIS→datafront）」/「消费任务（datafront→各服务计算）」**。同步任务=每视图 cron/启停/立即执行；消费任务=按服务分组列表（cron/启停/依赖任务/手动触发按钮 trigger_requested）。两张 task 表分列展示，显示下次运行/上次状态/耗时 | 全平台数据流水线一处看：拉取与计算的时间线依赖一目了然；手动触发走轮询标志不需服务间调用 |
| ⑤ 运行监控 | 批次时间线（今日/近 7 天，sync/consume 双色区分）：行数趋势图、耗时、对账通过率；失败批次一键重跑/回补 | 连续失败置顶 + 告警状态 |
| ⑥ 数据预览 | 选 ods 表 → 分页抽样；SFZH/电话自动脱敏 | 上线后快速自检 |
| ⑦ 文件导入 | 绩效月度文件上传 → 列头校验 → 预览 10 行 → 确认导入；错误行下载回执 | file_hash 防重复导入 |

**对接一个新视图的完整操作路径（信息科视角，全程无代码）**：
新建连接 → 添加视图（选源对象→自动发现字段）→ 确认映射（默认直通，标密文字段）→ 试跑（预览+空值率）→ 生成 DDL（走 migration）→ 配调度 → 上线监控。预计 15 分钟/视图。

---

## 六、与既有认证/部署体系的集成

| 项 | 方案 |
|----|------|
| 认证 | 复用 uaca-pre 的 JWT + SSO postMessage（shared 包只读引用）；新增角色 `data_admin`（数据管理员）：配置类操作仅此角色；`viewer` 可看监控/预览 |
| 网关 | nginx 增 `location /data-front/` 与 `/df-api/`（gzip/静态缓存/限流模板复用现有配置段），deploy/nginx 变更走独立审批 |
| 部署 | Docker 镜像 `data-front:<semver>-<commit>`（符合项目镜像规范）；构建上下文=仓库根（COPY shared 包） |
| CI | 加入 5→6 服务矩阵冒烟；qa-tests 扩 1 条 data-front 健康检查 |
| 配置 | 环境变量：DF_PORT、DATABASE_URL、REDIS_URL、AES_KEY（凭据加密密钥，绝不入库） |

---

## 七、实施路线

| 阶段 | 内容 | 交付物 |
|------|------|--------|
| **P0 骨架与主线** | 服务脚手架（前后端）；10 张元数据表 migration；①-⑥ 页面；Oracle/SQLServer 适配层；增量/全量/整组刷新引擎；调度器+水位；试跑预览；首批住院主线 8 视图（BA_INDEX/BA_CHS/DIAG_CHS/OPER_CHS/FEE/FEE_YB/BALB/FY）配置上线 | 可用产品：界面完成首批对接 |
| **P1 导入器与补全** | 接口文档 xlsx 一键导入初始化 23 视图配置；⑦文件导入页（绩效 BRXX/KSZS）；剩余 15 视图上线；对账全量启用；门户卡片（独立变更单）；数据质量月报 | 全量 23 视图自动化 + 绩效月度导入 |
| **P2 增强** | backfill 回补工具界面化；值域映射管理增强；MySQL/PG 适配器（如有新医院需要）；冷分区归档策略 | 运营期增强 |

**验收门槛**（每阶段）：migration 全量可重放；E2E 含 data-front 健康检查 + 登录→视图清单路径；试跑→上线全流程界面走通（无 SQL 手工介入）；CHANGELOG-AI.md 登记。

---

## 八、风险与对策

| 风险 | 对策 |
|------|------|
| Oracle thin 驱动对老版本 Oracle（11g）兼容性 | P0 压测医院实际版本；不兼容则降级 oracledb thick/SQL Server 优先 |
| 源视图无 UPDATE_DATE 索引 → 拉取拖垮 HIS | 适配层只做只读 SELECT；界面显著提示"源侧索引要求"；batch_size 可调；夜间窗口 |
| 配置错误导致脏数据入 ods | 试跑强制（tested 状态才可上线）；批次级对账；幂等 upsert 可整组重刷修正 |
| 凭据泄露 | AES-256-GCM 加密 + 密钥环境变量 + 界面永不回显明文 + 审计谁在何时改了连接 |
| 大表首次全量初始化耗时长 | 首拉支持断点续传（页级水位）+ backfill 窗口化 |
| 破坏既有服务 | 接触面清单（第二节表格）作为变更边界；共享包只 import；消费服务零改动；门户卡片独立变更单 |

---

## 九、开放项（实施前需确认）

1. 医院侧中间库的实际版本（Oracle 11g/12c+/19c，SQL Server 2012+）——影响分页语法与驱动模式；
2. data-front 前后端端口最终值（建议 3006/8010，以 deploy/nginx 现状核准）；
3. P1 门户卡片的入口层级（放"系统管理"组还是顶级）；
4. 绩效回传文件的获取方式（人工上传 vs 平台 API 拉取——影响 df_import_file 是否要加 API 通道）。
