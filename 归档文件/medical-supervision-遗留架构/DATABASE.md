# 医院医务监管系统数据库文档

> 数据库：`medical_supervision`（PostgreSQL 16，localhost:5432）
> 用户：`med_admin`　|　建表脚本：`medical-supervision/sql/init/*.sql`（01-11）
> 迁移脚本：`medical-supervision/sql/migrations/*.sql`（001-006，可重复执行）
> 数据导入脚本：`medical-supervision/scripts/*.py`
> 最后更新：2026-08-10

---

## 一、全局约定（所有表通用）

| 约定 | 说明 |
|---|---|
| **主键** | 统一 `id BIGSERIAL PRIMARY KEY`（分区表 `audit_log` 除外） |
| **软删除** | 除 `audit_log` 外均有 `is_deleted SMALLINT DEFAULT 0`（0=有效 1=已删），查询需加 `is_deleted=0` |
| **时间字段** | `created_at` / `updated_at`（`TIMESTAMPTZ`，默认 `NOW()`）；`updated_at` 由触发器 `fn_auto_updated_at` 自动维护 |
| **全链路审计** | 所有表挂 `AFTER INSERT/UPDATE/DELETE` 触发器，写 `audit_log`；操作人由会话变量 `app.user_id`/`app.user_name`/`app.module` 注入 |
| **敏感数据加密** | `sys_user`、`physician` 的身份证号/手机号以 AES-256-GCM 加密存于 `*_encrypted` 列 |
| **权限模型** | 角色-权限 RBAC：`sys_user → sys_role → sys_role_permission → sys_permission` |

---

## 二、表清单（按业务域分组）

### 1. 系统基础（RBAC / 配置 / 字典 / 审计）

| 表名 | 作用 | 关键字段 / 关联 |
|---|---|---|
| `sys_role` | 系统角色（如 admin），`is_system` 标识内置角色 | `role_code`、`level` |
| `sys_permission` | 权限点定义（如 `system:config:read`），`module` 分组 | `perm_code`(唯一)、`parent_id` 层级 |
| `sys_role_permission` | 角色-权限关联（多对多） | 联合唯一 `(role_id, perm_id)` |
| `sys_user` | 系统登录用户（员工账号），关联医师档案 | `role_id`→sys_role、`physician_id`→physician、`dept_id`→department；登录安全字段：`login_fail_count`、`locked_until` |
| `sys_config` | 系统级配置键值对（系统名称/版本、通知默认有效期、I级事件自动通知、离职自动撤销资质等），有种子数据 | `config_key`(唯一)、`category` |
| `dict_item` | 通用数据字典（如职称 title=051住院医师…），有种子数据 | 联合唯一 `(dict_code, dict_value)` |
| `audit_log` | **审计日志（按月分区）**，全库写操作自动落库，当前数据量最大 | 分区表：`audit_log_p202608`…`audit_log_pmax`；`after_data`/`before_data` 为 JSONB |

### 2. 组织与人员

| 表名 | 作用 | 关键字段 / 关联 |
|---|---|---|
| `department` | 科室（树形，`parent_id` 自关联），`category` 区分临床/医技/行政 | `dept_code`(唯一)、`dept_name`、`status` |
| `physician` | **医师档案**（执业信息），身份证/手机号加密存储 | `physician_code`、`practitioner_no`(执业证号唯一)、`title_code/name` 职称、`dept_id`→department、`status`(在岗/离职) |
| `physician_education` | 医师教育经历（学历/学校/毕业时间） | `physician_id`→physician |
| `physician_title_log` | 医师职称变更记录（历史追溯） | `physician_id`→physician、`new_title_code`、`approved_by` |
| `v_physician_profile` | 视图：医师综合信息（档案+科室+当年职称变动次数） | 供医师列表/详情页查询 |
| `v_dept_physician_summary` | 视图：科室医师统计（主任/主治/住院医师人数） | 供科室人力看板查询 |

### 3. 资质与执业管理

| 表名 | 作用 | 关键字段 / 关联 |
|---|---|---|
| `credential` | **资质授权记录**：处方权/手术权/技术准入的申请→审批→生效→到期全生命周期 | `apply_no`(唯一，序列 `seq_credential_no`)、`physician_id`→physician、`credential_type`、`status`(0待审批 1有效 2已过期 3已撤销 4已拒绝)、`expiry_date` |
| `credential_type` | 资质类型配置（如抗菌药物/麻精药品/手术分级），含最低职称要求、有效期 | `type_code`(唯一)、`required_title`、`validity_years` |
| `rule_definition` | 规则引擎定义（JSON 配置化，按 rule_group 分组，可设优先级/有效期） | `rule_id`(唯一)、`rule_config` JSONB、`status` |
| `v_credential_expiry_alert` | 视图：资质到期预警（90天内，分紧急/警告/提醒/已过期四级） | 供资质预警看板查询 |

### 4. 医务核心业务（会诊 / 手术 / 排班 / 通知 / 制度）

| 表名 | 作用 | 关键字段 / 关联 |
|---|---|---|
| `consultation` | 会诊管理（院内/院外/多学科），申请→审批→完成 | `consult_no`(唯一，序列 `seq_consultation_no`)、`apply_dept_id`→department、`applicant_id`→sys_user、`status` |
| `surgery_report` | 重大手术报告（申请审批，手术分级1-4） | `report_no`(唯一，序列 `seq_surgery_report_no`)、`physician_id`→physician、`surgery_level`、`status` |
| `schedule` | 医师排班（早/午/夜/值班，可替班请假） | 唯一 `(physician_id, schedule_date, shift_type)`、`substitute_id` 替班 |
| `residency_total` | 住院总医师申请（轮转起止时间审批） | `physician_id`→physician、`start_date/end_date`、`status` |
| `notice` | 通知公告（类型：普通/紧急/政策/红头；范围：全院/科室/角色） | `title`、`target_dept_ids` JSONB、`target_role_codes` JSONB、`status`(1草稿 2已发布 3已撤回)、`read_count` |
| `notice_read` | 通知已阅记录（回执） | 联合唯一 `(notice_id, user_id)` |
| `policy_doc` | 制度文档管理（版本化，含文件附件） | `doc_code`(唯一)、`category`、`version`、`is_active` |

### 5. 督导与不良事件

| 表名 | 作用 | 关键字段 / 关联 |
|---|---|---|
| `supervision_plan` | 督导计划（交班/三级查房/疑难病例/术前讨论/死亡讨论等类型，可设频次与目标科室） | `check_type`、`frequency`、`target_dept_ids` JSONB、`status` |
| `supervision_record` | 督导检查记录（执行→整改→归档全流程） | `plan_id`→supervision_plan、`physician_id`/`dept_id`、`status`(0待执行…4已归档)、`result` |
| `incident_report` | **不良事件上报**（医疗/手术/输血/跌倒/感染/安全…，Ⅰ-Ⅳ级，支持匿名） | `report_no`(唯一，序列 `seq_incident_no`)、`reporter_id`(匿名=-1)、`incident_type`、`incident_level`、`status` |
| `incident_investigation` | 不良事件调查（原因分析、整改计划与期限） | `report_id`→incident_report、`investigator_id`、`status` |
| `virtue_log` | 医德医风登记（锦旗/表扬信/拒收红包/投诉） | `physician_id`→physician、`event_type`、`event_date` |

### 6. 绩效与目录数据（外部数据源，ETL 导入，只读）

| 表名 | 作用 | 数据来源 / 导入脚本 | 数据量 |
|---|---|---|---|
| `performance_indicator` | **国考绩效监测指标定义表（2025版手册，55+1 个，26 个国家级）**，含公式/口径/导向/数据来源 | `sql/migrations/003` | 56 |
| `performance_indicator_ext` | 指标延伸/子项公式（如指标10的特定病种/肿瘤质控子模块） | `sql/migrations/003` | 27 |
| `surgery_level_catalog` | 公立医院绩效考核手术级别目录（四级/三级/微创，支撑指标4/5/6计算） | `资料库/…手术级别目录.xlsx` → `scripts/import_surgery_catalog.py` | 6511 |
| `cn_drg_catalog` | 国考 CN-DRG 分组目录（26 MDC / 416 ADRG / 806 DRG），支撑入组推理查询 | `资料库/CN-DRG.xlsx` → `scripts/import_cn_drg.py` | 806 |
| `medical_record` | **病案首页原始数据宽表**：真实脱敏样例，809 列中文名、全 TEXT 保真，支撑指标演示/分析 | `资料库/hqmsts_2023M1-6…csv` → `scripts/import_hqms_data.py` | 18395 |
| `hqms_field_mapping` | 病案首页字段三层映射：中文名=HQMS码=西医卫通码=中医卫通码（对接第三方用） | `资料库/表头对照表.xlsx` → `scripts/import_hqms_mapping.py` | 811 |

> 本组为**外部数据目录/样例数据**，由 ETL 脚本一次性导入（脚本均幂等可重跑），产品侧只读引用。

### 7. 质量指标（上报 + 聚合）

| 表名 | 作用 | 关键字段 / 关联 |
|---|---|---|
| `quality_indicator` | 质量指标定义（督导/不良事件/资质/手术/会诊等类目，含公式、目标值、预警阈值） | `indicator_code`(唯一)、`category`、`formula`、`target_value`、`threshold_low/high`、`refresh_cycle` |
| `quality_data` | 质量指标数据（按科室+周期上报的实际值） | `indicator_code`→quality_indicator、`dept_id`→department、`period_start/end`、`value`；联合唯一 `(indicator_code, dept_id, period_start)` |
| `mv_quality_trend_monthly` | **物化视图**：质量指标月度趋势（按指标+科室按月聚合 avg/max/min） | 基于 `quality_data`，需手动 `REFRESH MATERIALIZED VIEW mv_quality_trend_monthly` |

---

## 三、序列（业务单号）

| 序列 | 用途 | 表字段 |
|---|---|---|
| `seq_consultation_no` | 会诊单号 | `consultation.consult_no` |
| `seq_credential_no` | 资质申请单号 | `credential.apply_no` |
| `seq_incident_no` | 不良事件编号 | `incident_report.report_no` |
| `seq_surgery_report_no` | 重大手术报告单号 | `surgery_report.report_no` |

其余 `*_id_seq` 为各表 `BIGSERIAL` 主键自动序列，无需关注。

---

## 四、核心数据流与关联

```
【权限体系】sys_user → sys_role → sys_role_permission → sys_permission
【组织】     department(树) ← physician / sys_user
【人员】     physician ← physician_education / physician_title_log / credential
【医务】     department/physician/sys_user → consultation / surgery_report / schedule / residency_total
【督导风控】 supervision_plan → supervision_record；incident_report → incident_investigation
【公示】     notice → notice_read；policy_doc
【绩效支撑】 performance_indicator(_ext) 指标定义
            surgery_level_catalog     手术级别/微创判定（指标4/5/6）
            cn_drg_catalog            DRG 入组推理（指标14 低风险组死亡等）
            medical_record            病案首页真实样例（指标计算/演示的数据底座）
            hqms_field_mapping        病案字段 ↔ 第三方编码映射
【质量】     quality_indicator → quality_data → mv_quality_trend_monthly
【审计】     所有业务表写操作 → audit_log（按月分区）
```

---

## 五、使用注意事项

1. **中文列名必须加双引号**：`SELECT "姓名","出院主要诊断名称" FROM medical_record LIMIT 5;`
2. **病案数据是脱敏样例**：仅 13 个不同病案号（18383 行共用占位病案号 `2.02321E+13`），做患者级统计会失真；日期为 `2023/1/18` 文本格式，需 `to_date()` 转换。
3. **病案号/证件号是长数字字符串，绝不转数值**（个别值还是 Excel 科学计数法文本）。
4. **物化视图需手动刷新**：`REFRESH MATERIALIZED VIEW mv_quality_trend_monthly;`
5. **审计日志按分区存储**：旧分区可归档/清理，当前分区名按年月增长（`audit_log_pYYYYMM` + `audit_log_pmax` 兜底）。
6. **新增业务表**：建表请放 `sql/migrations/`，并挂 `fn_auto_updated_at` 与 `fn_audit_trigger` 触发器（见 005/006 范例）。
7. **目录数据更新**：重跑对应 `scripts/import_*.py` 即可（DELETE+INSERT 幂等），`medical_record` 导入需无超时连接（业务连接池 30s 会超时）。
