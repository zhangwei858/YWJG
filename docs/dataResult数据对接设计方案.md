# datafront 数据对接与跑批设计方案（原 dataResult 方案，v1.2 更名）

> 版本：v1.2（2026-08-18）
> **命名演进（v1.2，用户已确认）**：贴源层库由旧名 dataresult 更名为 `datafront`；owner 服务由规划中的 data-ingest 定型为 `data-front`（配置化数据接入服务，前后端独立）。本文正文已全部更新；服务详细设计见《docs/data-front服务设计方案.md》。
> 范围：外部系统（HIS/EMR/LIS/PACS/病理/医保/DRG 绩效平台）原始数据接入 datafront 贴源层的设计，以及各微服务从 datafront 拉取 + 跑批加工的数据流设计。本文只做设计，不含实现代码。
> 依据文档：
> - 《外部对接文档/艾登协作平台接口字段说明.xlsx》（21 个 HIS/EMR 侧视图规范，下称"艾登规范"）
> - 《外部对接文档/DRG:DIP绩效对接字段.docx》（CMS_V_BRXX 病例级、CMS_V_KSZS 科室月度 2 个绩效接口，下称"绩效回传"）
> - 《外部对接文档/第三方数据对接规范.xlsx》（本项目按自身业务表结构生成的 10 个对接视图，由 docs/生成对接规范.py 产出，下称"自产规范"）
> - 《docs/数据库结构说明.md》（5 个域库、136 表 + 2 视图现状）、《docs/数据库Schema所有权与变更约定.md》（所有权与只读契约）

---

## 一、结论摘要

**总体判定：艾登规范可以直接复用为 datafront 贴源层的字段基线，"原始数据只对接一次"的架构成立。**

| 维度 | 结论 |
|------|------|
| 架构复用 | 艾登规范本身就是"医院侧建视图 → 平台定时拉取"的贴源模式，与 datafront 方案天然一致；其 UPDATE_DATE 增量水位、UNIQ_FIELD 排重、RELATION_FIELD 关联三键体系可直接沿用为全库通用机制 |
| 服务覆盖 | bern-drg（覆盖度高）、quota（覆盖度高）的原始数据需求基本全部满足；administration 部分满足（医师字典、合理用药、手术报告补全可自动，管理流程类数据本院产生）；cooperation-main、uaca-pre 不依赖临床原始数据 |
| 绩效回传 | 《DRG:DIP绩效对接字段.docx》的 2 个接口是**第二数据源**（分组结果/点值/倍率/CMI 等来自医保 DRG/DIP 平台，HIS 里没有），单独建 2 张 ods 表承接 |
| 自产规范 | 10 个视图中仅 3 个（手术扩展、医师资质、排班/会诊）具备"部分医院有现成系统"的对接价值；其余 7 个（不良事件、核心制度、MDT、培训考试、质量指标等）现实中 HIS 无现成数据，**本院平台自身就是数据生产系统**，只能作为"客户医院已有同类系统时的可选对接项" |
| 主要缺口 | ①管理动作类数据（本院录入）②人事资质完整数据（需 HR）③目录字典类（官方文件导入）④医保稽核/飞检规则（医保局）⑤院感数据 ⑥秒级实时性（消息通道）——详见第十节 |

各服务覆盖度评估：

| 服务 | 域库 | 数据需求性质 | 艾登规范覆盖度 | 说明 |
|------|--------|-------------|---------------|------|
| bern-drg | drg | 病案首页/诊断/手术/费用/分组结果 | 高 | 住院主线视图 + 绩效回传几乎全覆盖 |
| quota | quota | 质控指标分子分母、首页/文书质控 | 高 | 病案 + 医嘱 + ICU + 输血 + 检验 + 文书全覆盖；院感类指标缺源 |
| administration | admin | 医师/资质/排班等管理数据 + 用药/手术临床数据 | 中 | 临床侧可自动（字典/医嘱/手术/费用）；管理侧本院录入为主 |
| cooperation-main | public | 门户聚合、审计 | 不依赖 | 全部来自库内各域库，无需外部数据 |
| uaca-pre | public | 用户/角色/权限/字典/机构 | 不依赖 | 全部本院维护 |

---

## 二、设计目标与原则

1. **一次对接（One ODS）**：外部原始数据统一落地 datafront 贴源层，任何服务不直连 HIS/EMR 源库。
2. **贴源不动语义**：datafront 保留源系统字段原名原值（含"医院原值域"），语义清洗、代码转换、行转列全部在消费服务的跑批中完成。好处：字段规范升级（如艾登 2021 年多次"修改定义/新增字段"）只影响贴源层加列。
3. **遵守库内既有约定**：
   - 新增域库名统一小写 `datafront`（与 owner 服务 data-front 同名，与 admin/drg/quota 命名一致；v1.2 前曾称 dataresult）；
   - DDL 一律走 Migration Runner（`services/<owner>/backend/db/migration/V{n}__*.sql`），禁止手工 DDL；
   - 全程原生 SQL（aiomysql），SQL 集中在 `sql/*.py`，严禁 ORM；
   - 跨库访问只读白名单制（MySQL 无 search_path，引用必须写 `` `datafront`.`表` ``），消费方不得在 datafront 库内建视图/触发器；MySQL 无物化视图，原"物化视图"一律改为消费方自有汇总表 + 刷新过程（如 quota 的 `public.sp_refresh_mv_quality_trend_monthly`）（约定 3.2.4）。
4. **敏感数据落库即加密**：身份证号、电话等按项目现行 AES-256-GCM 方式加密存储，明文不落 datafront。
5. **T+1 为主、小时级补充**：出院病案按艾登约定凌晨批量；在院患者列表（CMS_V_BA_INDEX/CMS_V_BALB）支持小时级轮询。

---

## 三、总体架构

```
┌──────────────────────────────────────────────────────────────────────────┐
│ 外部源系统（按艾登规范在院内侧建视图 / 绩效平台推送）                        │
│  HIS ── CMS_V_BA_INDEX/BALB/BA/DIAG/OPER/FEE/FEE_YB/FY/YZ                │
│  EMR ── CMS_V_QBA（病案文书）/ BA_CHS（编目后）                            │
│  LIS ── CMS_V_JYBG        PACS/RIS ── CMS_V_JCBG        病理 ── BLJCBG   │
│  医保结算 ── 结算字段（并入 BA_INDEX/BALB/MZ）                              │
│  DRG/DIP 绩效平台 ── CMS_V_BRXX（病例级）/ CMS_V_KSZS（科室月度）            │
└──────────────────────────────┬───────────────────────────────────────────┘
                               │ 定时增量拉取（UPDATE_DATE 水位 + UNIQ 幂等）
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ datafront 库（贴源 ODS 层，owner：data-front 数据接入服务）                   │
│  23 张业务贴源表 + 11 张元数据表（连接/视图/映射/任务/水位/批次/对账/DDL/导入） │
└──────┬──────────────────┬──────────────────┬─────────────────────────────┘
       │ 只读 SELECT（白名单）│                  │
       ▼                  ▼                  ▼
┌────────────┐   ┌────────────┐   ┌────────────────────┐
│ bern-drg   │   │ quota      │   │ administration     │
│ 跑批写 drg  │   │ 跑批写 quota│   │ 跑批写 admin        │
│ t_drg_mr 等 │   │ 指标/质控表 │   │ 医师字典/用药/手术补全│
└────────────┘   └────────────┘   └────────────────────┘
       ▲ 门户聚合走库内既有白名单（cooperation-main → admin/drg/quota）▲
```

数据流职责：

| 角色 | 对 datafront 库的权限 | 对自己域库的权限 |
|------|---------------------|---------------------|
| data-front（新增第 6 个轻量服务，datafront 的 owner） | 全部 DML/DDL（唯一写者） | — |
| bern-drg | 只读 SELECT（白名单登记） | drg 全部 DML |
| quota | 只读 SELECT（白名单登记） | quota 全部 DML |
| administration | 只读 SELECT（白名单登记） | admin 全部 DML |
| cooperation-main / uaca-pre | 不访问 | public 各自对象 |

> owner 选型说明：按《数据库Schema所有权与变更约定》"每对象唯一 owner 服务"的要求，datafront 需要独立 owner。推荐新建轻量数据接入服务 data-front（连接源库、水位管理、对账、监控页面）；若暂不加服务，可先由 uaca-pre 代管（系统级基础设施属性），但需在约定文档中登记，避免第二个"sys_config 式共有写者"。

---

## 四、源系统与接入清单

| # | 源 | 接入对象 | 接入方式 | 频率 | 落地表 |
|---|-----|---------|---------|------|--------|
| 1 | HIS | CMS_V_BA_INDEX 病案索引（36 字段） | 中间库视图拉取 | 每小时 + 凌晨全量 | ods_ba_index |
| 2 | HIS/病案 | CMS_V_BA_CHS 首页基本信息（213 字段，仅编目后视图） | 视图拉取 | 每日凌晨 2 点 | ods_ba |
| 3 | 病案 | CMS_V_DIAG_CHS 诊断（16 字段，仅编目后视图） | 同上 | 每日 | ods_diag |
| 4 | 病案/手麻 | CMS_V_OPER_CHS 手术操作（33 字段，仅编目后视图） | 同上 | 每日 | ods_oper |
| 5 | 病案 | CMS_V_FEE 首页费用汇总（0001–0053） | 同上 | 每日 | ods_fee |
| 6 | 医保/病案 | CMS_V_FEE_YB 清单费用（10000–30003） | 同上 | 每日 | ods_fee_yb |
| 7 | HIS | CMS_V_BALB 在院+出院全列表（61 字段） | 视图拉取 | 每小时 + 每日 | ods_balb |
| 8 | HIS | CMS_V_FY 住院费用明细（27 字段，年千万级） | 视图分页拉取 | 每日 | ods_fee_detail（按年分区） |
| 9 | HIS/EMR | CMS_V_YZ 医嘱（38 字段） | 视图拉取 | 每日 | ods_order |
| 10 | ICU | CMS_V_ICU 重症监护（11 字段） | 视图拉取 | 每日 | ods_icu |
| 11 | 输血科 | CMS_V_BLOODTRANS 输血（5 字段） | 视图拉取 | 每日 | ods_blood_trans |
| 12 | EMR | CMS_V_QBA 病案文书全文（9 字段，大文本） | 视图拉取 | 每日 | ods_mr_doc（按年分区） |
| 13 | PACS/RIS | CMS_V_JCBG 检查报告（7 字段） | 视图拉取 | 每日 | ods_exam_report |
| 14 | LIS | CMS_V_JYBG 检验报告（34 字段） | 视图拉取 | 每日 | ods_lab_report（按年分区） |
| 15 | 病理科 | CMS_V_BLJCBG 病理报告（16 字段） | 视图拉取 | 每日 | ods_pathology_report |
| 16 | HIS | DICT_USER 医师字典（6+7 字段，V1.1 扩展资质） | 视图拉取 | 每日 | ods_dict_physician |
| 17 | HIS | DICT_DEPT 科室字典（3 字段） | 视图拉取 | 每日 | ods_dict_dept |
| 18 | DRG/DIP 平台 | CMS_V_BRXX 病例级绩效（49+5 字段，V1.1 扩展 DRG 口径） | 文件/API 接收 | 按月/按批次 | ods_dip_case |
| 19 | DRG/DIP 平台 | CMS_V_KSZS 科室月度指数（24 字段） | 文件/API 接收 | 按月 | ods_dip_dept_index |
| 20 | 院感监测 | CMS_V_YG 院感事件（12 字段，YWJG 新增视图） | 视图拉取 | 每日 | ods_infection |
| 21 | HIS 排班 | CMS_V_SCHEDULE 排班（9 字段，YWJG 新增视图） | 视图拉取 | 每日 | ods_schedule |
| 22 | 手麻系统 | CMS_V_OPER_HG 手术扩展（12 字段，YWJG 新增视图） | 视图拉取 | 每日 | ods_oper_ext |
| 23 | HIS 药典 | CMS_V_DRUG_DDD 药品字典-DDD（10 字段，YWJG 新增视图） | 视图拉取 | 每日 | ods_drug_ddd |

> 裁剪决策（2026-08-18 评审确认）：①门诊 4 视图（CMS_V_MZ / MZ_DIAG / MZ_OPER / MZ_FY）**不接入**；②病案基本/诊断/手术三视图**仅需编目后（_CHS）一套**，编目前视图不接；③V1.1 扩展：DICT_USER 增 7 个资质字段、CMS_V_BRXX 增 5 个 DRG 口径字段、新增院感/排班/手术扩展/药品字典 4 视图（用户确认 HIS 均可提供）。已同步至对外规范《外部对接文档/YWJG数据对接接口规范.xlsx》。

对源侧的技术要求（写进与 HIS 厂商的对接附件，艾登规范已自带，直接引用）：
- 每视图对 `UPDATE_DATE` 建倒序索引，对 `UNIQ_FIELD`、`RELATION_FIELD` 建索引；
- 视图须能区分"前一天出院"与"前一天修改的历史病案"两类增量（规范原文约定）；
- 病案基本/诊断/手术三视图仅提供编目后（_CHS）一套，字段与艾登规范完全一致。

---

## 五、datafront 贴源层表设计

### 5.1 通用技术列（每张 ods 表统一附加）

| 列 | 类型 | 说明 |
|----|------|------|
| `_id` | BIGINT AUTO_INCREMENT | 技术主键 |
| `org_id` | bigint | 机构 ID（多院区） |
| `source_system` | varchar(64) | 来源标识（HIS/EMR/LIS/PACS/PATH/DIP） |
| `sync_batch_id` | bigint | 同步批次号（关联 df_batch） |
| `synced_at` | datetime(3) | 入库时间（DEFAULT CURRENT_TIMESTAMP(3)） |
| `raw_json` | json | 原始行留档（设计项，当前基线未建此列） |
| `is_revoked` | smallint | 源侧撤销标记（退结算 JSZT、退费 TFXH 等），0 正常 |

业务列保持源字段原名（如 `RELATION_FIELD`、`ZFY`、`DIAG_CODE`），类型宽松（varchar/decimal/datetime(3)/text），强类型转换在消费侧完成。身份证/电话类字段只落密文列（`SFZH_ENC`），不落明文。

### 5.2 表清单与源视图映射（23 张业务表）

| 贴源表 | 源视图/接口 | 唯一约束（幂等键） | 关联键 |
|--------|------------|-------------------|--------|
| ods_ba_index | CMS_V_BA_INDEX | (org_id, UNIQ_FIELD) | RELATION_FIELD |
| ods_ba | CMS_V_BA_CHS（仅编目后） | (org_id, UNIQ_FIELD) | RELATION_FIELD, PATIENT_ID+VISIT_ID |
| ods_diag | CMS_V_DIAG_CHS（仅编目后） | (org_id, RELATION_FIELD, DIAG_TYPE, DIAG_SEQ) | RELATION_FIELD |
| ods_oper | CMS_V_OPER_CHS（仅编目后） | (org_id, RELATION_FIELD, OPER_SEQ) | RELATION_FIELD |
| ods_fee | CMS_V_FEE | (org_id, RELATION_FIELD, FEE_CODE) | RELATION_FIELD |
| ods_fee_yb | CMS_V_FEE_YB | (org_id, RELATION_FIELD, FEE_CODE) | RELATION_FIELD |
| ods_balb | CMS_V_BALB | (org_id, UNIQ_FIELD) | RELATION_FIELD |
| ods_fee_detail | CMS_V_FY | (org_id, UNIQ_FIELD) | RELATION_FIELD, YZXH |
| ods_order | CMS_V_YZ | (org_id, Y_ID, RELATION_FIELD) | RELATION_FIELD |
| ods_icu | CMS_V_ICU | (org_id, RELATION_FIELD, inICUCount) | RELATION_FIELD |
| ods_blood_trans | CMS_V_BLOODTRANS | (org_id, RELATION_FIELD, BLOOD_TYPE) | RELATION_FIELD |
| ods_mr_doc | CMS_V_QBA | (org_id, UNIQ_FIELD) | RELATION_FIELD, BAMC+WBMC |
| ods_exam_report | CMS_V_JCBG | (org_id, UNIQ_FIELD) | RELATION_FIELD |
| ods_lab_report | CMS_V_JYBG | (org_id, UNIQ_FIELD) | RELATION_FIELD, LAB_TEST_ID |
| ods_pathology_report | CMS_V_BLJCBG | (org_id, UNIQ_FIELD) | RELATION_FIELD, PATHOLOGICAL_NUMBER |
| ods_dict_physician | DICT_USER（含 V1.1 扩展 7 字段） | (org_id, YSDM) | YSCODE 贯标码 |
| ods_dict_dept | DICT_DEPT | (org_id, KSDM) | KSCODE_V / KSCODE_B |
| ods_infection | CMS_V_YG | (org_id, YGBH) | RELATION_FIELD |
| ods_schedule | CMS_V_SCHEDULE | (org_id, UNIQ_FIELD) | KSDM+YSDM+BCRQ+BCDM |
| ods_oper_ext | CMS_V_OPER_HG | (org_id, RELATION_FIELD, OPER_SEQ) | RELATION_FIELD+OPER_SEQ |
| ods_drug_ddd | CMS_V_DRUG_DDD | (org_id, YPBM) | YPBM ↔ ods_order 药品编码 |
| ods_dip_case | CMS_V_BRXX | (org_id, bah, jzh, stat 批次) | bah+jzh ↔ BAH+ZYH/RELATION_FIELD |
| ods_dip_dept_index | CMS_V_KSZS | (org_id, stat_time, ksbm) | ksbm ↔ 科室码 |

### 5.3 元数据表（4 张）

| 表 | 用途 |
|----|------|
| df_watermark | 每源表的高水位（last UPDATE_DATE）、上次同步时间、状态 |
| df_batch | 批次日志：起止时间、行数、状态（批次级审计，代替逐行审计触发器——见 5.5） |
| df_check_result | 对账结果：行数对账、金额三方对账、孤儿行、唯一键冲突 |
| df_value_map | 医院原值域 → 国标码映射（性别、离院方式、切口等级等，艾登规范大量字段"建议填写医院原值域"，映射一次、全库复用） |

### 5.4 分区与索引

- 按年 RANGE 分区：ods_fee_detail、ods_lab_report、ods_mr_doc（三甲医院年出院 5–8 万例，费用明细年约 1,000–3,000 万行，文书为大文本）。
- 其余表常规堆表 + 唯一约束（见 5.2）+ RELATION_FIELD 索引 + 同步月索引。
- 分区预建原则沿用 audit_log 约定：始终保持未来 ≥2 年分区存在，由 data-front 的 migration 负责。

### 5.5 与审计约定的关系

datafront 为批量写入场景，**不挂**逐行审计触发器（会放大写放大），改以 df_batch 批次级审计（谁、何时、从哪个源、拉了多少行、对账结论）。此例外已写入《数据库Schema所有权与变更约定》并同步 schema_check.py 规则。

---

## 六、主数据与三键体系

### 6.1 三键体系（全库统一，沿用艾登规范定义）

| 键 | 含义 | 用途 |
|----|------|------|
| UNIQ_FIELD | 源系统排重唯一键（自增 ID 或联合键拼接） | 幂等 upsert |
| RELATION_FIELD | 单次住院唯一标识（住院流水号/就诊流水号/病案号+住院次数） | 病案主线关联 |
| PATIENT_ID + VISIT_ID | 双主键厂商（中联、天健等）的患者 ID + 就诊次数 | RELATION_FIELD 无法统一时的兜底关联 |

关联优先级：RELATION_FIELD → PATIENT_ID+VISIT_ID → BAH+ZYCS。三键同时落所有明细表，跑批时按优先级解析为内部 `visit_uid`。

### 6.2 四类主数据映射

| 主数据 | 源 | 目标 | 说明 |
|--------|-----|------|------|
| 患者主索引 | ods_ba/ods_balb（HZDM、SFZH_ENC、BAH） | datafront 内归一为 patient_uid | 以 SFZH 密文优先、病案号兜底 |
| 科室 | ods_dict_dept：KSDM（院内）↔ KSCODE_V（卫健委 03.01）↔ KSCODE_B（医保 A03.01） | public.department / drg.t_drg_dept_dict | 三码对照表，所有统计口径以 KSCODE_B 为准，院内码用于回写 |
| 医师 | ods_dict_physician：YSDM（工号）↔ YSCODE（贯标码）↔ *_ZSBM（执业证号） | admin.t_admin_physician | 贯标码用于医保清单，执业证号用于资质核验，工号用于院内关联 |
| 诊断/手术编码 | DIAG_CODE（要求医保 2.0 版）+ 临床版 ICD | 值域映射表 | 双版本并存时以映射表转换，版本号随批次记录 |

---

## 七、增量同步与跑批机制

### 7.1 同步算法（每源表统一）

1. 读 df_watermark 取上次高水位 `W`；
2. `SELECT ... WHERE UPDATE_DATE > W ORDER BY UPDATE_DATE LIMIT n`（分页，n≈5000）；
3. 逐页 upsert：`INSERT ... ON DUPLICATE KEY UPDATE`（幂等键即 ods 表的 `UNIQUE (org_id, 幂等列)`），写 sync_batch_id/synced_at；
4. 页内记录最大 UPDATE_DATE 为新水位，批次结束写 df_batch；
5. 源侧撤销（退结算/退费）不物理删，置 is_revoked=1，消费侧按撤销处理；
6. 明细视图（DIAG/OPER/FEE/ICU/BLOODTRANS）在艾登原规范中**没有 UNIQ_FIELD/UPDATE_DATE 字段**（仅 RELATION_FIELD）：若厂商按对外规范封面要求补齐这两个字段，则走统一水位增量；否则降级为**主表驱动整组刷新**——以 ods_ba_index/ods_ba 的水位圈定增量病案的 RELATION_FIELD 清单，按清单重拉全部明细并整组替换（按 RELATION_FIELD delete+insert）。

### 7.2 跑批时刻表（凌晨窗口错峰）

| 时刻 | 执行者 | 任务 |
|------|--------|------|
| 每小时 | data-front | ods_ba_index / ods_balb 在院患者增量（可配置关闭） |
| 02:00 | data-front | 全量贴源拉取（前日出院 + 历史修改）+ 绩效回传入库（如到批） |
| 02:40 | data-front | 对账（见 7.3），异常写 sync_check_result 并告警 |
| 03:00 | bern-drg | ods → drg.t_drg_mr 宽表（诊断/手术行转列）、medical_record_fact、分组分析、绩效指标、异常病例 |
| 04:00 | quota | 国考/质控指标计算（t_quota_metric_data）、首页质控（t_quota_home_qc）、记录质控（t_quota_rec_qc） |
| 05:00 | administration | 医师字典同步（t_admin_physician 增量）、合理用药统计（t_admin_drug_usage）、手术报告自动补全（t_admin_surg_rep 基础字段） |

调度实现选型：data-front 服务内 APScheduler + 库级 advisory lock 防多实例重入（多实例部署时依赖 Redis 锁，与项目 REDIS_ENABLED 约定一致）。不引入 Airflow 等重型组件。

### 7.3 对账规则（每批次强制）

| 对账项 | 规则 | 容差 |
|--------|------|------|
| 行数 | 批次拉取行数 = 水位窗口内源侧 COUNT | =0 |
| 总费用三方 | ods_ba.ZFY ≈ ods_fee(0001) ≈ SUM(ods_fee_detail.JE 未退费) | 差额记录并告警（退费时点差为正常） |
| 幂等键 | UNIQ_FIELD 无重复入库 | =0 |
| 孤儿行 | ods_diag/ods_oper/ods_fee_detail 的 RELATION_FIELD 必须能关联到 ods_ba | 记录清单 |
| 必填率 | 艾登规范标 Y 的字段按月统计空值率 | 纳入数据质量看板 |

---

## 八、各服务消费映射矩阵（核心）

### 8.1 bern-drg（写 drg 库）

| 目标表 | 来源 ods 表 | 加工逻辑要点 |
|--------|------------|--------------|
| t_drg_mr（病案首页主表，规范化） | ods_ba + ods_dip_case | 只保留患者/住院/结算等"一行一病例"字段；DIP 分组结果（dipdm/jy/zfje/fybl）并入行 |
| t_drg_diag / t_drg_oper / t_drg_fee / t_drg_fee_yb（子表，新增） | ods_diag / ods_oper / ods_fee / ods_fee_yb 平移直灌 | 一行一条诊断/一台手术/一项费用，保留 DIAG_SEQ / OPER_SEQ / FEE_CODE 原生顺位，不再透视 |
| v_drg_mr_wide（兼容视图，替代原宽表 t_drg_mr） | 主表 + 子表实时透视 | 按现有 API/前端所需的中文列形态（其他诊断 1..N、费用 0001–0053 转置）生成，现有代码零改动 |
| medical_record_fact（科室月度事实） | 同上聚合 | dept_code 以 KSCODE_B 对照；month_key=出院月 |
| t_drg_group（分组分析） | ods_dip_case 聚合 / 本地分组 | 病组例数、次均费用、平均住院日；权重用 blds_fz |
| t_drg_perf_ind(_ext)（绩效指标） | ods_dip_dept_index | CMI、时间/费用消耗指数、结余、个人负担比、自费率直灌 |
| t_drg_anomaly（异常病例） | ods_ba/ods_fee_detail/ods_order/ods_dip_case | 高低倍率（gdblbs）、费用-医嘱一致性、主诊编码疑点规则 |
| t_drg_dept_dict | ods_dict_dept | KSDM+KSCODE_B 双码 |

关键点（2026-08-18 评审确认的拆表决策）：**原 t_drg_mr 中文列宽表拆分为规范化"主表 + 子表"**——诊断/手术/费用不再透视成固定列数的宽列，而是子表平移直灌。收益：①诊断条数、费用分类数量无上限，不会静默丢失；②源系统字段增减只影响 ods 层加列，drg 层各实体独立演进；③跑批从"行转列透视"简化为平移，与艾登视图结构一一对应；④原宽表形态降级为兼容视图 v_drg_mr_wide，现有 API/前端零改动。实施时按 Migration 新建子表与视图，原 t_drg_mr 表在视图验证通过后于下一版本退役。

> **实施状态（2026-08-19，V4__mr_split.sql 已落地）**：t_drg_mr 保留为主表（134 列患者/住院/结算字段，不退役），
> 新增 t_drg_diag（735,800 行）/ t_drg_oper（754,195 行）/ t_drg_fee（515,060 行）三张子表
> 并从存量宽列回填完毕，v_drg_mr_wide 兼容视图（814 列）还原原宽表全形，
> medical_record_fact 亦重建为读本视图。bern-drg / quota 两服务读路径已全部切换至
> v_drg_mr_wide（仅读主表字段的 group_analysis 与 consume 写入路径保留 t_drg_mr，前者更快、后者本就只写主表列）。
> 后续 ods_diag/ods_oper/ods_fee 接入后按本节"平移直灌"映射灌子表。

### 8.2 quota（写 quota 库）

| 目标表 | 来源 | 典型指标示例（字段级） |
|--------|------|----------------------|
| t_quota_metric_data | ods_ba/diag/oper/fee/icu/blood + ods_infection | 31 天再住院计划 SFZZYJH、非计划再手术 SFYFJHECSS、死亡率 HZZT=3/SW、剖宫产（OPER 筛查）、输血 BLOODTRANS、ICU 转归 ZZJHCSZJ、日间手术 SFRJSS/BAZFLX=5、单病种 BAZFLX=4、院感发生率/病原学送检率（ods_infection）（门诊类指标因门诊视图不接入而移除） |
| t_quota_home_qc（首页质控） | ods_ba | 艾登规范 Y 级必填字段完整性、逻辑校验（出入院时间、新生儿体重、编码版本）自动打分，defects 存具体缺陷 |
| t_quota_rec_qc（记录质控） | ods_mr_doc | 按 BAMC（入院记录/首次病程/手术记录/出院记录等）存在性 + 时限性（CREATE_DATE vs RYSJ/CYSJ）自动核查，人工复核留 checker |
| t_quota_acc_*（等级评审） | 上述结果 | 复用指标，不新增源 |

### 8.3 administration（写 admin 库）

| 目标表 | 来源 | 说明 |
|--------|------|------|
| t_admin_physician（初始化+增量） | ods_dict_physician | 新医师自动建档（YSDM/YSCODE/科室/角色 YSROLE：临床医生、编码员、主任医师）；在职状态、职称、执业证需 HR/人工补充 |
| t_admin_drug_usage（合理用药） | ods_order + ods_fee_detail | SFKSS 抗生素、SFFZYY 辅助用药、SFDSY 大输液三类标志直接可用于使用率统计；DDD 强度需 DDD 字典（缺口 C-3） |
| t_admin_surg_rep（手术报告） | ods_oper | 手术名称/编码/级别/术者/麻醉/时间自动带出，医生仅补手术经过与注意事项；如对接 OPER_HG 扩展视图可再带 ASA、出血/输血量 |
| t_admin_qc_alert / risk_alert | 上述跑批副产物 | 阈值告警 |
| t_admin_incident/consult/mdt/train_*/core_exec/schedule/superv_*/complaint/survey 等 | **无外部源** | 本院工作流产生（见第十节 A 类），系统自身即生产系统 |

### 8.4 cooperation-main / uaca-pre

不消费 datafront。门户聚合继续走既有白名单（cooperation-main → admin/drg/quota 各表），审计走 public.audit_log 触发器。

### 8.5 跨库白名单登记（新增至《数据库Schema所有权与变更约定》3.1）

| 消费方 → 提供方 | 依赖表 | 用途 |
|----------------|--------|------|
| bern-drg → datafront | ods_ba_index/ods_ba/ods_diag/ods_oper/ods_fee/ods_fee_yb/ods_fee_detail/ods_order/ods_dict_dept/ods_dip_case/ods_dip_dept_index（11 张） | 病案/DRG/DIP 跑批（高频大结果集统计，符合"直读优先"评审原则） |
| quota → datafront | ods_ba/ods_diag/ods_oper/ods_fee/ods_icu/ods_blood_trans/ods_mr_doc/ods_infection（8 张） | 质控指标与病案质控计算（含院感类指标） |
| administration → datafront | ods_dict_physician/ods_dict_dept/ods_order/ods_fee_detail/ods_oper/ods_schedule/ods_oper_ext/ods_drug_ddd（8 张） | 医师字典（含资质）、合理用药（含 DDD 强度）、手术报告补全（含 ASA/出血输血量）、排班 |

---

## 九、外部规范复用性评估

### 9.1 艾登规范 21 视图逐项判定

| 视图 | 判定 | 消费方 | 备注 |
|------|------|--------|------|
| CMS_V_BA_INDEX | 直接复用 | drg/quota/admin | 在院+出院状态、首页状态（MR_STATUS 0–4）、结算摘要，做跑批入口索引 |
| CMS_V_BA_CHS（213 字段，仅编目后） | 直接复用 | drg/quota | 首页+清单双业务字段（业务类型备注列已区分"首页/清单"），医师组 8 类人员三码齐全 |
| CMS_V_DIAG_CHS | 直接复用 | drg/quota | DIAG_TYPE 1–10 覆盖主诊/其他/门诊/病理/损伤中毒/中医主病主症；医保 2.0 编码要求满足分组需要 |
| CMS_V_OPER_CHS | 直接复用 | drg/quota/admin | 33 字段含术者/麻醉贯标码、开始结束时间（成本核算口径） |
| CMS_V_FEE | 直接复用 | drg/quota | 0001–0053 标准费用分类，直接对齐 t_drg_mr 费用列 |
| CMS_V_FEE_YB | 直接复用 | drg | 10000–30003 甲乙丙分项 + 统筹/个人支付，DRG 结余分析必需 |
| CMS_V_BALB | 直接复用 | drg/quota | 床位/当前科室/在院医生，支持在院视图 |
| CMS_V_FY | 直接复用 | drg/admin | 明细级费用 + BZJS 甲乙丙标志 + 开单/执行科室 + 退费 |
| CMS_V_YZ | 直接复用 | admin/drg | 用药监测核心（剂量/频次/途径 + 三类用药标志） |
| CMS_V_ICU | 直接复用 | quota/drg | ICU 时长、呼吸机时间、APACHEI |
| CMS_V_BLOODTRANS | 直接复用 | quota | 输血品种用 CV04.50.021 标准码 |
| CMS_V_QBA | 直接复用 | quota | 文书存在性/时限性质控的唯一可行源 |
| CMS_V_MZ / MZ_DIAG / MZ_OPER / MZ_FY | **不接入（已裁剪）** | — | 2026-08-18 评审决定门诊视图不接入，共 125 字段裁剪；未来如需门诊指标再按艾登原规范增补 |
| CMS_V_JCBG | 复用+注意 | quota | 仅 7 字段（日期/部位/项目），无报告结论文本，如需结论要扩展 |
| CMS_V_JYBG | 直接复用 | quota/admin | 34 字段含定量值/参考区间/结果代码，异常值规则可用 |
| CMS_V_BLJCBG | 直接复用 | quota | 病理诊断文本可用于编码质控校对 |
| DICT_USER（V1.1 扩展后 13 字段） | 直接复用+扩展 | admin | 原有 6 字段含角色与贯标码；V1.1 扩展职称/执业证/执业范围/在职状态 7 字段，资质管理数据源补齐 |
| DICT_DEPT | 直接复用 | 全部 | 三码对照是全库科室口径的基石 |
| CMS_V_YG（院感，YWJG 新增） | 自定义新增 | quota | 院感事件 12 字段（感染部位/日期/病原学送检/病原体），院感类指标数据源补齐 |
| CMS_V_SCHEDULE（排班，YWJG 新增） | 自定义新增 | admin | 排班 9 字段，医政排班模块数据源补齐 |
| CMS_V_OPER_HG（手术扩展，YWJG 新增） | 自定义新增 | admin/quota | ASA/出血输血量/术前术后诊断/预防用药 12 字段，与 OPER_CHS 按 RELATION_FIELD+OPER_SEQ 关联 |
| CMS_V_DRUG_DDD（药品字典，YWJG 新增） | 自定义新增 | admin | DDD 值/单位/ATC/抗菌药标志 10 字段，抗菌药物使用强度（DDD）计算补齐 |

### 9.2 绩效回传 2 接口判定

| 接口 | 判定 | 说明 |
|------|------|------|
| CMS_V_BRXX（49+5 字段） | 直接复用+扩展 | 病例级 DIP 分组、点数/点值/倍率、结余、药占比/耗占比、CCI——全部是 HIS 没有的医保侧计算结果；字段 bah/jzh 可与 BAH/RELATION_FIELD 关联；V1.1 扩展 drgdm/drgmc/drgqz/drgfl/drgzfje 5 个 DRG 口径字段，DRG 付费地区同步可算 |
| CMS_V_KSZS（24 字段） | 直接复用 | 科室月度 CMI、时间/费用消耗指数等直灌 t_drg_perf_ind |

勘误提示：CMS_V_BRXX 中"重度 zd"与"中度 zd"列名重复（T1R047/T1R048），接入前需对方确认物理列名（建议重度=zd_cd / 中度=zd_zd），落表时以对方确认件为准。

### 9.3 自产规范 10 视图现实可得性分级

| 视图 | 可得性 | 处置 |
|------|--------|------|
| CMS_V_OPER_HG（手术扩展：ASA/出血量/输血量/预防用药） | 已升级为对外规范正式视图（V1.1） | 用户确认手麻系统可提供；无手麻系统的医院降级为医生在手术报告页补录 |
| CMS_V_PHYSICIAN（职称/执业证/执业范围） | 已被 DICT_USER V1.1 扩展字段替代 | 职称/执业证/执业范围/有效期并入 DICT_USER（ZC/ZCFL/ZYZS/ZYLB/ZYFW/ZYZSYXQ），不再单独立视图 |
| CMS_V_SCHEDULE（排班） | 已升级为对外规范正式视图（V1.1） | 用户确认 HIS 排班模块可提供 |
| CMS_V_CONSULT（会诊） | B | 会诊模块在 EMR/HIS 中常有，但字段完整度低 |
| CMS_V_INCIDENT（不良事件） | C | 多数医院无系统化上报源，本院录入为主（本院表 t_admin_incident 字段即按此视图设计，双通道：录入 or 对接） |
| CMS_V_CORESYS（核心制度执行） | C | 无现成源；由 quota 从 ods_mr_doc 推算时限类指标，其余本院记录 |
| CMS_V_MDT | C | 本院流程产生 |
| CMS_V_TRAINING | C | 本院培训模块产生（或对接继续教育平台，列为远期） |
| CMS_V_METRIC（质量指标值） | C | 指标值是计算产物，应从 quota 跑批产出而非对接 |

> 结论：自产规范不作为 datafront 的必选基线，降级为"按院可选对接包"；其对账意义在于——它证明了我方业务表模型与外部可提供数据的边界。

---

## 十、缺口清单与处置

| # | 缺口 | 影响范围 | 处置方案 |
|---|------|---------|---------|
| A | 管理动作类：不良事件、核心制度执行、MDT、培训考试、投诉、满意度、督导、查房、义诊、委员会、新技术申报、规培、医德医风 | admin 42 表中的约 25 张 | **本院录入**（administration 服务即生产系统），不视为对接缺口；自产规范保留为"已有同类系统医院"的可选通道 |
| B | 人事资质完整数据：职称序列、执业证书类型/有效期、授权记录 | t_admin_physician 全量字段、t_admin_credential | **已基本解决（V1.1）**：DICT_USER 扩展 ZC/ZCFL/ZYZS/ZYLB/ZYFW/ZYZSYXQ/ZZZT 7 字段，职称/执业证/执业范围/有效期从 HIS 医师档案自动同步；手术/抗菌药物等**授权记录**仍本院维护 |
| C | 目录字典类（非 HIS 数据，官方文件导入）：CHS-DRG 目录（t_drg_cn_catalog）、手术目录（t_drg_surgery_catalog）、单病种（t_drg_single_disease）、HQMS 映射（t_drg_hqms_map）、ICD 医保 2.0↔临床版对照 | drg/admin | 建官方目录导入通道（文件导入 + 版本管理），列为 data-front 的第二类任务。**DDD 药典已解决（V1.1）**：CMS_V_DRUG_DDD 视图提供 DDD 值/单位/ATC/抗菌药标志 |
| D | 医保稽核/飞检规则库、结算清单上报回执 | supervision/risk 规则 | 医保局接口或规则包采购，人工维护入 t_admin_risk_rule |
| E | 院感数据（院内感染病例） | quota 院感类指标 | **已解决（V1.1）**：CMS_V_YG 院感事件视图（12 字段）纳入对接，院感发生率/送检率类指标可算 |
| F | 秒级实时性（在院患者实时看板、危急值实时提醒） | 全部 | 现规范最快小时级；实时需求走独立消息通道（HL7/WebSocket），不压到批处理链路，列为远期 |
| G | FHIR 标准输出（fhir-gateway 场景） | 远期 | 从 ods 层转换 Patient/Encounter/Condition/Procedure/Observation 资源，贴源层无需改造 |
| H | 检查报告结论文本（JCBG 仅 7 字段） | quota 影像类质控 | 与 PACS 厂商协商视图加列，或放弃该类质控 |

---

## 十一、非功能设计

**容量**（三甲规模年增量，供分区与保留策略参考）：ods_fee_detail 1,000–3,000 万行/年；ods_lab_report 300–800 万行/年；ods_mr_doc 文本约 20–50GB/年；其余合计 <500 万行/年。贴源层永久保留（即数据档案），靠分区控制活跃索引大小。

**性能**：拉取分页 5,000 行/页；HIS 侧索引为硬性前提；跑批窗口（02:00–06:00）与服务高峰错开；汇总结果表只落在消费方自己域库（MySQL 无物化视图，以表 + 刷新过程代替，约定 3.2.4）。

**安全**：SFZH/DH/电话 AES-256-GCM 加密落库，密钥走环境变量；对外展示走脱敏视图（datafront 不建消费方视图，脱敏在服务侧 SQL 层做，与现行列表脱敏约定一致）；datafront 数据库账号按服务拆分（data-front 读写、三消费账号只读白名单表）。

**监控**：df_batch/df_check_result 驱动数据质量看板（准时性、行数、对账差额、必填率），连续 2 批失败触发通知（复用项目通知渠道）。

---

## 十二、实施路线

| 阶段 | 内容 | 交付物 |
|------|------|--------|
| P0 | datafront 库建立（11 元数据表 + 23 ods 表）、data-front 骨架、三键与水位机制、HIS 住院主线 8 视图接入（BA_INDEX/BA_CHS/DIAG_CHS/OPER_CHS/FEE/FEE_YB/BALB/FY） | ods 层可用，bern-drg 跑批切换到 ods 源 |
| P1 | 绩效回传 2 接口接入 + drg 全量跑批（t_drg_mr/medical_record_fact/group/perf/anomaly） | DRG/DIP 看板数据自动化 |
| P2 | quota 跑批（指标/首页质控/文书质控，接入 QBA/ICU/BLOOD/JYBG/BLJCBG） | 质控模块数据自动化 |
| P3 | administration 跑批（医师字典含资质/合理用药含 DDD 强度/手术报告补全含 ASA 与出血输血量）+ 新增 4 视图接入（院感/排班/手术扩展/药品DDD） | 医政模块与院感指标数据自动化 |
| P4 | 官方目录导入通道（DRG 目录/手术目录/单病种/ICD 对照）+ 可选对接包（会诊/继续教育平台） | 目录与扩展数据 |

每阶段收尾按项目惯例：migration 登记版本、CHANGELOG-AI.md 登记、跑批结果对账报告归档。

---

## 十三、风险与对策

| 风险 | 对策 |
|------|------|
| HIS 厂商建视图配合度低 / UPDATE_DATE 无索引 | 将索引与增量语义写入对接合同附件（艾登规范原文已含索引要求，直接引用）；无 UPDATE_DATE 时降级为全量比对（UNIQ_FIELD+哈希） |
| 编目前/编目后双视图并存导致重复 | 已消除：仅接 _CHS 编目后一套（对外规范已约定，无需提供编目前视图） |
| 医院原值域不统一（切口等级、离院方式等） | value_map 映射表 + 上线期一次性值域普查，映射缺失进对账告警 |
| ICD 编码版本混用（临床版 vs 医保 2.0） | 批次携带编码版本，drg 分组前统一转医保 2.0；转换失败进异常表 |
| 费用明细与首页总额对不上 | 三方对账（7.3）固化差额清单，允许"在院未结算"时点差，出院后回补 |
| CMS_V_BRXX 重复列名（zd） | 接入前书面确认物理列名（9.2 勘误） |
| 大文本/明细表膨胀 | 年分区 + raw_json 按表开关 + 冷分区可选转储备份（沿用 14 天备份之外的归档策略需另行立项） |
| 多实例重复跑批 | advisory lock / Redis 锁（REDIS_ENABLED=true 已是部署前提） |

---

## 附录 A：字段数量对照

| 文档 | 视图/接口数 | 字段总数（约） | 落 ods 表数 |
|------|------------|---------------|-------------|
| 艾登规范（裁剪后采用） | 17（=21−门诊 4） | ≈515（=640−125） | 17 |
| 绩效回传（含 V1.1 扩展 5 字段） | 2 | 78（=73+5） | 2 |
| YWJG 新增视图（V1.1） | 4（院感/排班/手术扩展/药品DDD） | 43（12+9+12+10） | 4 |
| DICT_USER 扩展字段（V1.1） | —（并入 DICT_USER） | 7 | —（并入 ods_dict_physician） |
| 自产规范 | 10 | ≈290 | 0（可选对接包，启用时再加表） |
| 元数据 | — | — | 4 |
| **合计（对外规范 V1.1）** | **23 视图/接口** | **≈643** | **23** |

> 对外发布文档：《外部对接文档/YWJG数据对接接口规范.xlsx》V1.1（24 个 sheet = 封面对接说明 + 17 艾登裁剪视图 + 4 新增视图 + 2 绩效回传），由 `docs/生成对外接口规范.py` 从艾登源文件自动裁剪生成，源规范更新后可重跑再生成。
