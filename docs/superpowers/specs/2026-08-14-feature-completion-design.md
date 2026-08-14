# 功能补全与文档输出设计

> 日期：2026-08-14
> 范围：YWJG 医院医务监管系统 — 在现有 5 服务架构上补全功能缺口 + 输出三份文档
> 参考源：hospital-quality-platform（http://localhost:5173/，代码 /Users/aden/PycharmProjects/aden-zw/hospital-quality-platform）

---

## 零、参考源使用规范

本次功能补全涉及 UI 样式和数据交互设计时，以 hospital-quality-platform 为参考：

- **前端参考**：http://localhost:5173/ 实际运行界面（Ant Design + ECharts 图表风格）
- **API 参考**：http://localhost:3001/api 接口数据结构与返回格式
- **代码路径**：`/Users/aden/PycharmProjects/aden-zw/hospital-quality-platform/`
- **注意**：YWJG 保持 Vue 3 + Element Plus + FastAPI 技术栈不变，仅参考竞品的设计风格和数据模型，不照搬代码

---

## 一、项目背景

YWJG 系统已拆分 5 个微服务（cooperation-main、uaca-pre、administration、quota、bern-drg），共享 PostgreSQL `medical_supervision` 库，已完成 25 个基础任务。本次任务基于竞品功能对比分析，补齐各服务功能缺口，并输出三份架构/数据文档。

---

## 二、架构约束

1. **共享数据库**：所有业务表均在 `medical_supervision` 库，不各服务独立建库
2. **服务边界**：各服务通过自己的后端 API 访问共享表，不直接跨服务调用数据库
3. **技术栈不变**：后端 FastAPI + 原生 SQL，前端 Vue 3 + TypeScript + Element Plus
4. **数据库约定**：新表沿用现有规范（BIGSERIAL 主键、is_deleted 软删除、审计触发器、fn_auto_updated_at）

---

## 三、功能补全范围

### 3.1 Administration 服务（P0~P3）

#### P0：医疗纠纷管理
- 投诉登记 → 上级转办 → 院内调查 → 医调委转介 → 司法诉讼 → 归档
- 赔付管理、风险人员黑名单
- 状态机：pending → transferred → investigating → resolved → archived

#### P0：核心制度执行（18项）
- 制度配置：首诊负责/三级查房/会诊/分级护理/值班交接/疑难讨论/危重抢救/术前讨论/死亡讨论/查对/手术安全核查/手术分级/新技术准入/危急值报告/病历管理/抗菌药物分级/临床用血/信息安全
- 执行记录：每份制度的检查频次、责任人、检查结果

#### P0：MDT 管理
- MDT 会诊申请 → 多级审批 → 讨论过程记录 → 诊后随访
- 参与人员管理（多学科专家）

#### P1：培训考试中心
- 课程管理（上传视频/文档、章节、课时）
- 题库管理（分类、单选/多选/判断、答案/解析）
- 在线考试（组卷、自动阅卷、成绩统计）
- 学员报名与学习进度

#### P2：医疗风险管理
- 预警规则配置（参数/权重/分值）
- 风险预警记录（患者关联、预警等级、干预闭环）

#### P2：医师考核管理
- 年度技术评价 / 新职工轮转考核 / 返聘考核 / 日常行为记分
- 综合记分规则配置

#### P2：新技术准入管理
- 立项申请 → 委员会审批 → 医师授权 → 阶段性考察 → 评定
- 全流程状态跟踪

#### P3：委员会管理
- 各类委员会信息维护
- 会议计划 / 会议记录管理

#### P3：满意度调查
- 问卷配置（门诊患者 / 住院患者 / 医务人员三类）
- 答卷收集与数据分析

### 3.2 Quota 服务（P1）

#### 指标监控中心（16项质量指标）
- 六大类：效率 / 质量 / 安全 / 药事 / 护理 / 服务
- 指标定义 + 目标值 + 达标阈值
- 趋势图 + 科室对比 + 达标判定三态（达标/预警/不达标）

### 3.3 Bern-DRG 服务（P1）

#### 入组异常分析
- 超限定药品 / 超限操作 / DICOM 入组异常检测
- 异常列表 + 详情 + 处理状态

#### 病组深度分析
- 12 病组费用 / 权重 / 标准成本对比

#### 病例明细分页查询
- 按 DRG 分组结果分页查询病例明细

---

## 四、数据库变更

### 4.1 Administration 新增表

| 表名 | 用途 |
|------|------|
| `complaint` | 医疗纠纷投诉主表 |
| `complaint_transfer` | 投诉转办/流转记录 |
| `core_system_config` | 核心制度配置（18项定义） |
| `core_system_execution` | 核心制度执行记录 |
| `mdt_consultation` | MDT会诊主表 |
| `mdt_consultation_member` | MDT参与人员 |
| `training_course` | 培训课程 |
| `training_question` | 题库 |
| `training_exam` | 考试记录 |
| `training_enrollment` | 学员报名 |
| `risk_alert_rule` | 风险预警规则 |
| `risk_alert_record` | 风险预警记录 |
| `physician_assessment` | 医师考核记录 |
| `new_technology_apply` | 新技术准入申请 |
| `committee` | 委员会信息 |
| `committee_meeting` | 委员会会议记录 |
| `satisfaction_survey` | 满意度问卷 |
| `satisfaction_response` | 满意度答卷 |

### 4.2 Quota 新增表

| 表名 | 用途 |
|------|------|
| `quality_metric_config` | 16项质量指标定义 |
| `quality_metric_data` | 指标实际值（按科室+周期） |
| `quality_metric_target` | 指标目标值与达标阈值 |

### 4.3 Bern-DRG 新增表

| 表名 | 用途 |
|------|------|
| `drg_anomaly_record` | DRG入组异常记录 |
| `drg_group_analysis` | 病组深度分析数据 |

### 4.4 第三方数据对接规范（交付物，非实际视图）

> **重要说明**：以下不是在我们数据库中创建的视图，而是**面向 HIS/LIS/EMR 等第三方厂商的接口规范文档**。
> 文档形式为 Excel/Word 表格，每个 sheet 对应一个数据主题，字段格式参考国家医保局对接模板。
> 第三方厂商工程师根据规范在他们侧开发对应视图/接口，我们通过 API 或数据库链接方式获取数据。

| 文档名 | 数据主题 | 对应功能模块 |
|--------|---------|------------|
| 病案首页数据对接规范 | 住院病案基本信息、诊断、手术、费用 | bern-drg / 质量指标 |
| 手术数据对接规范 | 手术操作、麻醉、术者信息 | administration / bern-drg |
| 会诊数据对接规范 | 院内/院外会诊申请与记录 | administration |
| 医师资质数据对接规范 | 医师执业信息、授权状态 | administration |
| 排班数据对接规范 | 医师值班排班信息 | administration |
| 不良事件数据对接规范 | 医疗安全不良事件上报 | administration |
| 核心制度执行数据对接规范 | 18项核心制度执行情况 | administration |
| MDT会诊数据对接规范 | 多学科会诊申请与结论 | administration |
| 培训考试数据对接规范 | 培训课程、考试、成绩 | administration |
| 满意度调查数据对接规范 | 患者/医务人员满意度答卷 | administration |
| 指标监控数据对接规范 | 16项质量指标数据来源 | quota |

---

## 五、API 路由规划

### 5.1 Administration 新增路由

```
POST   /api/v1/complaints           # 创建投诉
GET    /api/v1/complaints           # 投诉列表
GET    /api/v1/complaints/{id}      # 投诉详情
PUT    /api/v1/complaints/{id}      # 更新投诉
POST   /api/v1/complaints/{id}/transfer  # 转办
GET    /api/v1/core-systems/config  # 核心制度配置列表
PUT    /api/v1/core-systems/config  # 更新配置
GET    /api/v1/core-systems/executions  # 执行记录
GET    /api/v1/mdt                  # MDT列表
POST   /api/v1/mdt                  # 申请MDT
GET    /api/v1/mdt/{id}             # MDT详情
POST   /api/v1/mdt/{id}/approve     # 审批
POST   /api/v1/mdt/{id}/members     # 添加参与人员
GET    /api/v1/training/courses     # 课程列表
POST   /api/v1/training/courses     # 创建课程
GET    /api/v1/training/exams       # 考试列表
POST   /api/v1/training/exams       # 创建考试
GET    /api/v1/training/results     # 成绩统计
GET    /api/v1/risks/rules          # 预警规则
POST   /api/v1/risks/rules          # 创建规则
GET    /api/v1/risks/alerts         # 预警记录
GET    /api/v1/assessments          # 医师考核列表
POST   /api/v1/assessments          # 创建考核记录
GET    /api/v1/new-tech             # 新技术准入列表
POST   /api/v1/new-tech             # 提交申请
PUT    /api/v1/new-tech/{id}        # 更新/审批
GET    /api/v1/committees           # 委员会列表
POST   /api/v1/committees           # 创建委员会
GET    /api/v1/committees/{id}/meetings  # 会议记录
GET    /api/v1/surveys              # 问卷列表
POST   /api/v1/surveys              # 创建问卷
POST   /api/v1/surveys/{id}/submit  # 提交答卷
```

### 5.2 Quota 新增路由

```
GET    /api/v1/metrics/config       # 指标定义列表
PUT    /api/v1/metrics/config       # 更新指标配置
GET    /api/v1/metrics/data         # 指标实际值（按科室+周期）
POST   /api/v1/metrics/data         # 上报指标数据
GET    /api/v1/metrics/dashboard    # 聚合看板（达标判定）
```

### 5.3 Bern-DRG 新增路由

```
GET    /api/v1/anomalies            # 入组异常列表
GET    /api/v1/anomalies/{id}       # 异常详情
GET    /api/v1/groups/analysis      # 病组分析
GET    /api/v1/cases                # 病例明细（分页）
```

---

## 六、前端页面规划

### 6.1 Administration 新增页面

| 页面 | 路由 | 说明 |
|------|------|------|
| ComplaintList.vue | `/complaints` | 医疗纠纷列表 |
| ComplaintDetail.vue | `/complaints/{id}` | 投诉详情+转办 |
| CoreSystems.vue | `/core-systems` | 18项制度配置+执行 |
| MdtApply.vue | `/mdt/apply` | MDT申请 |
| MdtList.vue | `/mdt` | MDT列表 |
| TrainingCourses.vue | `/training/courses` | 课程管理 |
| TrainingExams.vue | `/training/exams` | 考试管理 |
| TrainingScores.vue | `/training/scores` | 成绩统计 |
| RiskAlerts.vue | `/risks/alerts` | 预警记录 |
| RiskRules.vue | `/risks/rules` | 预警规则配置 |
| PhysicianAssessment.vue | `/assessments` | 医师考核 |
| NewTechApply.vue | `/new-tech/apply` | 新技术申请 |
| NewTechList.vue | `/new-tech` | 新技术列表 |
| CommitteeList.vue | `/committees` | 委员会列表 |
| CommitteeMeetings.vue | `/committees/{id}/meetings` | 会议记录 |
| SatisfactionSurvey.vue | `/surveys` | 满意度调查 |

### 6.2 Quota 新增页面

| 页面 | 路由 | 说明 |
|------|------|------|
| MetricsConfig.vue | `/metrics/config` | 指标配置 |
| MetricsDashboard.vue | `/metrics/dashboard` | 指标看板 |
| MetricsTrend.vue | `/metrics/trend` | 趋势分析 |

### 6.3 Bern-DRG 新增页面

| 页面 | 路由 | 说明 |
|------|------|------|
| DrgAnomalies.vue | `/anomalies` | 入组异常 |
| DrgGroupAnalysis.vue | `/groups/analysis` | 病组分析 |
| DrgCaseDetail.vue | `/cases` | 病例明细 |

---

## 七、三份输出文档

### 7.1 服务架构图（docs/服务架构全景图.md）
- 5 服务关系图（Mermaid 或 ASCII）
- 每个功能归属标注
- 模块分类依据说明

### 7.2 数据库表说明文档（docs/数据库表说明.md）
- 所有表完整结构（字段名/类型/说明/关联）
- 各表与服务的关联关系
- 视图说明

### 7.3 对外对接规范（docs/第三方数据对接规范/ 目录，Excel 多 Sheet）
- 面向 HIS/LIS/EMR 等第三方厂商
- 跨数据库兼容（不绑定 PostgreSQL 语法，字段类型使用通用描述）
- 每个数据主题一个 Sheet，格式参考国家医保局对接模板：
  - 字段名 / 类型 / 是否必填 / 字段含义说明 / 备注（数据来源建议）
- 交付形式：Excel 文件，每个 Sheet 对应一个数据主题
- 访问方式说明：第三方按规范开发视图后，我方通过数据库链接或 API 调用获取

---

## 八、参考项目对标说明

### 8.1 前端样式参考
- 竞品使用 Ant Design + ECharts，YWJG 使用 Element Plus + ECharts
- 数据表格、统计卡片、趋势图表的布局与交互方式可参考竞品
- 颜色主题保持 YWJG 现有 Design System（#5b6ef5 主色）

### 8.2 数据模型参考
- 竞品的 `indicators` 表设计可作为 quota 指标监控中心的参考
- 竞品的 `core_systems` + `core_system_executions` 设计可作为 administration 核心制度执行的参考
- 竞品的 `alerts` 表设计可作为 risk_alert_record 的参考

### 8.3 API 返回格式参考
- 列表接口：`{ data: [...], total: N, page: 1, page_size: 20 }`
- 详情接口：单对象或嵌套结构
- 统计接口：直接返回聚合数据对象

---

## 九、任务拆分建议

按以下顺序拆分为子任务（每个任务独立可交付）：

1. **task-021**：数据库建表脚本（administration P0：complaint/core_system/mdt）
2. **task-022**：administration 医疗纠纷管理后端 API
3. **task-023**：administration 医疗纠纷管理前端页面
4. **task-024**：administration 核心制度执行后端 API
5. **task-025**：administration 核心制度执行前端页面
6. **task-026**：administration MDT管理后端 API
7. **task-027**：administration MDT管理前端页面
8. **task-028**：administration 培训考试中心（后端+前端）
9. **task-029**：administration 风险预警 + 医师考核（后端+前端）
10. **task-030**：administration 新技术准入 + 委员会（后端+前端）
11. **task-031**：administration 满意度调查（后端+前端）
12. **task-032**：quota 指标监控中心（后端+前端）
13. **task-033**：bern-drg 入组异常 + 病组分析（后端+前端）
14. **task-034**：服务架构图文档
15. **task-035**：数据库表说明文档
16. **task-036**：第三方对接规范文档
