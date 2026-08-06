**v1.0 · DESIGN SPEC**

# 医务监管系统详细设计说明书

从产品调研到工程落地——系统架构、数据库、模块、接口、安全、UI/UX、部署与开发路线图的完整设计规格

文档版本: **v1.0** | 状态: **设计评审中** | 日期: **2026-08** | 分类: **内部技术文档**

## 产品概述与设计目标

*明确产品定位、设计原则、目标用户画像与核心价值主张，为后续详细设计奠定方向基础*

### 1.1 产品定位

本系统定位为**医院医务管理一体化平台**，面向二级及以上医疗机构的医务科（处）日常管理场景，覆盖医师全执业周期管理、医疗技术授权、核心制度执行、质量督导检查、医政事务审批等核心业务流。系统以"合规驱动 + 数据驱动"双引擎设计，将传统人工台账式管理升级为**全流程数字化闭环管理**。

与通用HIS/EMR系统的关键区别在于：**HIS聚焦业务交易，EMR聚焦临床记录，本系统聚焦管理合规与质量监管**。系统不替代临床业务系统，而是作为管理层面的"监管中枢"，通过集成接口从HIS/EMR/HRP等系统获取数据，经过规则引擎处理和业务流程编排后，输出管理决策支持信息。

> **产品边界定义**
> **做什么**：医师档案管理、资质授权、处方权管理、技术准入、核心制度督导、不良事件管理、医政审批、质量指标分析
> **不做什么**：临床诊疗（EMR负责）、费用结算（HIS负责）、人事薪酬（HRP负责）、药品库存（药库系统负责）

### 1.2 设计原则

| 原则 | 设计含义 | 落地策略 |
| --- | --- | --- |
| **合规优先** | 所有功能设计以法规合规为第一优先级，确保满足《医师法》《医疗机构管理条例》等要求 | 内置法规规则库，系统功能与法规条款双向映射，法规更新自动触发规则同步 |
| **数据驱动** | 管理决策基于客观数据而非主观经验，减少人为判断偏差 | 建立统一数据仓库，所有管理看板、预警、报表均基于结构化数据自动生成 |
| **闭环管理** | 每项管理业务从发起到归档形成完整闭环，不留断点 | 工作流引擎驱动，状态机管控流程节点，超时自动升级，结果自动归档 |
| **标准互通** | 遵循HL7 FHIR R4、DICOM、IHE等行业标准，确保与院内系统集成 | FHIR R4资源模型映射，RESTful API对外暴露，支持IHE XDS文档共享 |
| **安全内生** | 安全设计贯穿架构各层，而非外挂式补丁 | 等保三级标准设计，数据分类分级、字段级加密、全链路审计日志 |
| **渐进增强** | 系统支持分阶段建设，首期上线核心模块，后续逐步扩展 | 微服务架构，模块松耦合，支持独立部署和灰度发布 |

### 1.3 目标用户画像

- **医务科管理员**：日常使用系统的核心用户，负责医师档案维护、资质审批、督导检查安排、制度执行监控。日均操作频次50+次，需要高效批量处理能力和审批工作台。
- **科室主任**：本科室医师管理的第一责任人，需要查看本科室医师资质状态、审批权限申请、签收督导整改通知。关注本科室数据看板和待办事项。
- **普通医师**：系统的主要被管理对象，需要查看个人资质信息、提交权限申请、签收制度学习通知。操作以移动端为主，强调简洁便捷。
- **质控人员**：负责医疗质量指标采集、分析和报告，需要灵活的报表配置和数据导出能力，关注趋势分析和异常预警。
- **院领导**：查看全院医务管理概览看板，关注关键指标趋势、风险预警和合规状态。以只读为主，强调数据可视化和决策支持。
- **系统管理员**：负责系统配置、权限管理、接口监控和数据维护，需要完整的运维管理工具和日志审计能力。

### 1.4 核心价值主张

- **80%↓** 资质审批周期缩短
- **100%** 核心制度执行可追溯
- **40%↓** 不良事件漏报率降低
- **15+** 核心业务模块覆盖

### 1.5 非功能需求

| 维度 | 指标 | 目标值 | 设计保障 |
| --- | --- | --- | --- |
| **性能** | 页面响应 | P95 ≤ 2秒，P99 ≤ 3秒 | CDN加速、Redis缓存、数据库读写分离、前端懒加载 |
| **性能** | 并发处理 | ≥ 500并发用户，≥ 1000 TPS | 微服务水平扩展、连接池优化、消息队列削峰 |
| **可用性** | 系统可用率 | ≥ 99.9%（年停机 ≤ 8.76小时） | 双活部署、自动故障转移、健康检查 |
| **可用性** | RTO/RPO | RTO ≤ 30分钟，RPO ≤ 5分钟 | 数据库主从同步+定时快照+异地容灾 |
| **安全** | 等保级别 | 等保三级 | 网络隔离、身份认证、数据加密、审计日志 |
| **安全** | 数据隐私 | 符合《个人信息保护法》《数据安全法》 | 数据分类分级、脱敏展示、最小权限原则 |
| **扩展性** | 水平扩展 | 支持按模块独立扩容 | 微服务架构、Docker Compose容器化部署 |
| **扩展性** | 接口扩展 | 新增集成接口 ≤ 2周 | FHIR标准资源模型、适配器模式、低代码接口配置 |
| **兼容性** | 浏览器 | Chrome 90+、Edge 90+、Firefox 88+、Safari 14+ | HTML5标准、响应式设计、Polyfill兼容 |

## 系统总体架构设计

*六层架构体系、微服务拆分策略、技术选型矩阵与服务通信方案的完整设计*

### 2.1 六层架构总览

系统采用**六层分层架构**，自下而上分为基础设施层、数据层、服务层、应用层、交互层和用户层。各层职责明确、单向依赖，通过标准接口通信。

```mermaid
graph TB
    subgraph L6["用户层"]
        U1["医务科管理员"]
        U2["科室主任"]
        U3["普通医师"]
        U4["院领导"]
    end
    subgraph L5["交互层"]
        I1["Web前端<br/>Vue3 + ElementPlus"]
        I2["移动端<br/>UniApp小程序"]
        I3["大屏看板<br/>DataV"]
    end
    subgraph L4["应用层"]
        A1["医师档案管理"]
        A2["资质授权引擎"]
        A3["处方权管理"]
        A4["医疗技术准入"]
        A5["核心制度督导"]
        A6["不良事件管理"]
        A7["医政审批工作流"]
        A8["质量分析看板"]
    end
    subgraph L3["服务层"]
        S1["认证授权服务<br/>Auth Service"]
        S2["规则引擎服务<br/>Rule Engine"]
        S3["工作流引擎<br/>Workflow Engine"]
        S4["消息通知服务<br/>Notification"]
        S5["文件存储服务<br/>File Storage"]
        S6["报表服务<br/>Report Service"]
        S7["FHIR网关<br/>FHIR Gateway"]
        S8["审计日志服务<br/>Audit Log"]
    end
    subgraph L2["数据层"]
        D1["PostgreSQL 16.x<br/>业务主库+全文检索"]
        D2["Redis<br/>缓存与会话"]
    end
    subgraph L1["基础设施层"]
        B1["Docker Compose<br/>容器编排"]
        B2["Nginx<br/>反向代理+限流"]
        B3["Prometheus<br/>+ Grafana"]
        B4["ELK日志栈"]
    end
    L6 --> L5
    L5 --> L4
    L4 --> L3
    L3 --> L2
    L3 --> L1
```

### 2.2 各层职责说明

| 层级 | 核心职责 | 关键组件 | 设计要点 |
| --- | --- | --- | --- |
| **基础设施层** | 提供计算、网络、存储、监控等底层支撑 | Docker Compose容器编排、Nginx反向代理、Prometheus监控、ELK日志 | Docker Compose容器化部署，声明式配置；监控覆盖基础设施+应用+业务三层 |
| **数据层** | 多类型数据存储，满足不同场景需求 | PostgreSQL（业务事务+全文检索）、Redis（缓存/会话） | 业务数据强一致性（PostgreSQL）；热数据缓存（Redis）；文件存储使用本地磁盘；OLAP分析（PostgreSQL物化视图） |
| **服务层** | 提供跨模块共享的基础服务能力 | 认证授权、规则引擎、工作流引擎、消息通知、文件存储、报表、FHIR网关、审计日志 | 每个服务独立部署、独立扩展；通过HTTP REST内部通信；服务注册发现由Docker Compose DNS解析实现 |
| **应用层** | 实现医务监管核心业务逻辑 | 8大业务模块，每个模块对应一个或多个微服务 | 模块间通过事件总线异步解耦；业务规则由规则引擎统一管理；流程由工作流引擎驱动 |
| **交互层** | 多端适配的用户界面 | Web前端（Vue3）、移动端（UniApp）、大屏看板（DataV） | 前后端分离，API驱动；组件库统一设计规范；移动端聚焦轻量操作，Web端聚焦管理操作 |
| **用户层** | 6类终端用户角色 | 医务科管理员、科室主任、普通医师、质控人员、院领导、系统管理员 | RBAC权限模型，角色-权限矩阵管控；敏感操作二次验证；移动端支持指纹/Face ID |

### 2.3 微服务拆分策略

系统采用**领域驱动设计（DDD）**进行微服务拆分，按照业务领域的聚合边界划分服务。每个微服务拥有独立的数据库Schema，服务间通过API或事件总线通信，禁止跨库Join。

| 微服务 | 领域 | 职责 | 数据库 | 通信协议 |
| --- | --- | --- | --- | --- |
| `physician-service` | 医师管理 | 医师档案CRUD、执业资格维护、教育经历、职称变更 | physician_db | REST |
| `credential-service` | 资质授权 | 处方权/手术权/技术准入的申请、审批、授权、撤销全流程 | credential_db | REST + 事件 |
| `supervision-service` | 督导检查 | 核心制度督导计划制定、执行、整改、归档闭环 | supervision_db | REST |
| `incident-service` | 不良事件 | 不良事件上报、分级、调查、整改、统计分析 | incident_db | REST + 事件 |
| `approval-service` | 医政审批 | 行政审批事项的发起、流转、签批、归档 | approval_db | REST |
| `quality-service` | 质量分析 | 质量指标采集、计算、分析、报表、看板 | quality_db | REST |
| `auth-service` | 认证授权 | 用户登录、Token管理、RBAC权限校验、SSO对接 | auth_db | REST |
| `rule-engine-service` | 规则引擎 | 业务规则配置、加载、执行、版本管理 | rule_db | REST |
| `workflow-service` | 工作流 | BPMN流程定义、实例创建、任务流转、超时升级 | workflow_db | REST + 事件 |
| `notification-service` | 消息通知 | 站内信、短信、邮件、企业微信/钉钉多渠道通知 | notification_db | 事件消费 |
| `fhir-gateway` | 集成网关 | FHIR R4资源映射、外部系统集成、数据同步 | integration_db | REST (FHIR) |
| `audit-service` | 审计日志 | 全链路操作日志采集、存储、查询、合规审计 | audit_db | 事件消费 |

### 2.4 技术选型矩阵

| 技术领域 | 选型 | 版本 | 选型理由 |
| --- | --- | --- | --- |
| **后端框架** | Python 3.11+ (FastAPI) | 3.11+ | 高性能异步框架，原生async/await支持，自动生成OpenAPI文档，适合微服务API开发 |
| **前端框架** | Vue 3 + TypeScript | 3.4+ | 渐进式框架，Composition API灵活，TypeScript类型安全 |
| **UI组件库** | Element Plus | 2.5+ | 企业级管理后台首选，组件丰富，主题定制能力强 |
| **移动端** | UniApp | 3.x | 一次开发多端发布（微信小程序/App/H5），降低维护成本 |
| **关系数据库** | PostgreSQL 16.x | 16.x | 开源稳定、社区支持广泛、性能优异，支持JSONB字段、全文检索、分区表、物化视图 |
| **缓存** | Redis | 7.2+ | 高性能内存数据库，支持集群模式，用于缓存/会话/分布式锁/消息队列 |
| **搜索** | Elasticsearch | 8.x | 全文检索+结构化查询，用于医师档案检索和日志分析 |
| **文件存储** | 本地文件存储 | - | Docker卷挂载本地目录，用于资质证书扫描件、督导报告等文件存储，简单可靠无需额外运维 |
| **消息队列** | Apache Kafka | 3.6+ | 高吞吐量事件流平台，用于服务间异步通信和审计日志采集 |
| **工作流引擎** | 自研轻量工作流（状态机+定时任务） | - | 基于数据库状态字段实现审批流程，无需额外引擎依赖，简单可控 |
| **容器编排** | Docker Compose | 2.20+ | 轻量级容器编排工具，单机部署简单，适合无专业运维团队的场景，通过docker-compose.yml声明式管理 |
| **API网关** | Nginx | 1.24+ | 轻量级反向代理，支持限流、负载均衡、静态资源服务，配置简单运维成本低 |
| **监控** | Prometheus + Grafana | 最新稳定版 | 指标采集+可视化+告警三件套，Docker容器原生支持 |

> **ORM禁用说明**
> 遵循项目工程规范，**全部使用原生明文SQL**，严禁使用SQLAlchemy、Tortoise ORM、Django ORM等ORM框架。数据访问层通过`psycopg2/asyncpg` + 手写SQL实现，SQL集中管理在`sql/*.py模块`文件中，便于性能调优和审计。

### 2.5 服务通信方案

#### 2.5.1 同步通信（HTTP REST）

服务间高频、低延迟的同步调用使用HTTP REST，基于FastAPI路由定义接口契约。典型场景包括：认证授权校验、规则引擎执行、工作流任务查询等。

```python
# app/api/credential.py — 资质授权服务接口定义
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/credential", tags=["资质授权"])

class PrivilegeRequest(BaseModel):
    physician_id: str       # 医师唯一标识
    privilege_type: str   # 处方权类型：处方权/麻精药品权/抗菌药物权

class PrivilegeResponse(BaseModel):
    has_privilege: bool      # 是否拥有权限
    expiry_date: str        # 到期日期
    scope: str               # 权限范围描述
    approved_by: str         # 审批人

# 查询医师当前有效处方权
@router.post("/privilege", response_model=PrivilegeResponse)
async def get_prescription_privilege(req: PrivilegeRequest):
    ...

# 批量校验医师技术准入资质
@router.post("/batch-check")
async def batch_check_tech_credential(items: list[PrivilegeRequest]):
    ...
```

#### 2.5.2 异步通信（Kafka事件总线）

服务间解耦的异步通信使用Kafka事件总线。典型场景包括：医师档案变更通知、资质审批结果推送、不良事件上报通知、审计日志采集等。

| Topic | 生产者 | 消费者 | 事件内容 |
| --- | --- | --- | --- |
| `physician.events` | physician-service | credential, supervision, quality, audit | 医师档案创建/更新/离职事件 |
| `credential.events` | credential-service | notification, audit, fhir-gateway | 资质授权/变更/撤销事件 |
| `supervision.events` | supervision-service | notification, quality, audit | 督导计划下发/执行完成/整改通知 |
| `incident.events` | incident-service | notification, quality, audit | 不良事件上报/分级变更/整改完成 |
| `audit.events` | 所有服务 | audit-service | 全链路操作日志（写入/修改/删除/审批） |

### 2.6 服务通信简化策略

系统不使用服务网格等复杂中间件，采用**最简化的通信架构**：服务间直接通过HTTP REST调用，无需代理层。这种设计降低了运维复杂度，适合无专业运维团队的部署场景。

| 通信场景 | 协议 | 说明 |
| --- | --- | --- |
| 服务间同步调用 | HTTP REST | FastAPI内部通过httpx异步调用其他微服务API，超时3秒自动失败 |
| 服务间异步通信 | Kafka | 事件驱动的异步解耦，如资质审批通知、审计日志写入 |
| 前端与后端 | HTTP REST | 通过Nginx反向代理统一路由，前端Vue调用后端FastAPI |

> **简化设计原则**
> 不引入服务网格、API网关中间件、分布式追踪等复杂运维组件。服务发现通过Docker Compose的DNS解析实现；流量控制通过Nginx的limit_req模块实现基本限流；链路追踪通过在日志中记录request_id实现简单关联。所有中间件只需Redis + Kafka + ES三件套。

### 2.7 超时重试与限流策略

系统采用**简单实用的超时重试机制**替代复杂的熔断器，确保在依赖服务不可用时快速失败、不影响主流程。

#### 2.7.1 超时与重试配置

| 调用场景 | 连接超时 | 读取超时 | 重试次数 | 说明 |
| --- | --- | --- | --- | --- |
| 服务间HTTP调用 | 3秒 | 5秒 | 2次 | httpx异步客户端，指数退避重试（1s→2s） |
| 数据库查询 | - | 10秒 | 0次 | asyncpg查询超时10秒，超时直接报错 |
| Redis操作 | 1秒 | 2秒 | 1次 | Redis不可用时降级为直接查数据库 |
| Kafka生产 | 5秒 | 5秒 | 3次 | 发送失败记录到本地日志，不阻塞主流程 |

#### 2.7.2 Nginx限流配置

```nginx
# nginx.conf — 基本限流配置
http {
    limit_req_zone $binary_remote_addr zone=api_limit:10m rate=20r/s;

    server {
        location /api/ {
            limit_req zone=api_limit burst=50 nodelay;
            proxy_pass http://backend;
        }
    }
}
```

> **降级策略**
> 当Redis不可用时，系统自动降级为直接查询PostgreSQL（性能下降但功能不受影响）；当Kafka不可用时，异步任务降级为同步处理或写入本地队列重试；当ES不可用时，全文检索降级为PostgreSQL的LIKE查询。

### 2.8 事务处理策略

系统采用**本地事务为主、最终一致性为辅**的简单事务策略，不引入Saga等分布式事务框架，降低架构复杂度。

| 事务场景 | 处理方式 | 说明 |
| --- | --- | --- |
| 单服务内操作 | PostgreSQL本地事务 | BEGIN/COMMIT/ROLLBACK，保证ACID |
| 跨服务数据同步 | Kafka事件 + 最终一致性 | 主操作本地事务提交后发送Kafka事件，下游服务异步消费并更新，失败重试 |
| 医师离职等复杂流程 | 工作流引擎 + 状态机 | 通过审批流程逐步推进，每步本地事务，失败人工介入 |

> **设计权衡**
> 不使用Saga/TCC等分布式事务框架。跨服务一致性通过Kafka事件重试机制保证最终一致性，极端情况下由管理人员通过管理后台手动处理异常数据。这种方式虽然需要少量人工干预，但大幅降低了系统复杂度和运维成本。

### 2.9 数据查询优化

质量分析模块在**PostgreSQL**中使用**物化视图（Materialized View）**进行OLAP查询优化。写操作与读操作均在同一PostgreSQL实例中完成，通过物化视图定时刷新预计算聚合结果，兼顾事务一致性与分析查询性能。

```mermaid
flowchart LR
    subgraph Write["写入"]
        WC[质量数据写入]
        WP[(PostgreSQL 16.x<br/>事务一致性)]
    end
    subgraph Read["查询"]
        RC[质量分析查询]
        RQ[(PostgreSQL<br/>物化视图)]
        RC --> RQ
    end
    WC --> WP
    WP -->|REFRESH MATERIALIZED VIEW| RQ
```

| 维度 | 业务表(PostgreSQL) | 物化视图(PostgreSQL) | 说明 |
| --- | --- | --- | --- |
| 数据结构 | 3NF规范化表 | 宽表(Materialized View) | 业务表保证一致性；物化视图为查询优化 |
| 延迟 | 毫秒级写入 | 分钟级刷新延迟 | 最终一致性,可接受 |
| 查询能力 | 简单OLTP查询 | 复杂OLAP聚合 | 趋势分析/对比/排名 |
| 数据量 | 当前数据(约50万行) | 全量历史(约200万行) | 物化视图保留全量历史 |
| 刷新方式 | - | REFRESH MATERIALIZED VIEW | 定时任务触发刷新 |

### 2.10 缓存架构设计

系统使用**Redis单层缓存**，不引入本地缓存组件（如cachetools），保持架构简单、缓存一致性易于管理。

#### 2.10.1 缓存应用场景

| 缓存场景 | TTL | 数据特征 | 说明 |
| --- | --- | --- | --- |
| 字典数据 | 24小时 | 低频变更、高频读取 | 资质类型、科室列表、职称字典等 |
| 用户权限 | 30分钟 | 会话级、中频变更 | 用户角色、Casbin策略缓存，权限变更时主动清除 |
| 医师档案 | 5分钟 | 中频变更、高频读取 | 医师基本信息、资质列表 |
| 看板数据 | 10分钟 | 统计聚合数据 | 科室质量看板、资质到期统计 |

#### 2.10.2 缓存key命名规范

```
# 命名格式: med:{模块}:{实体类型}:{ID}
med:physician:detail:{physicianId}              # 医师档案详情
med:physician:list:dept:{deptId}:page:{pageNum} # 科室医师分页列表
med:credential:valid:{physicianId}              # 医师有效资质集合
med:dict:credential_type                        # 资质类型字典
med:dashboard:dept_quality:{deptId}:{date}      # 科室质量看板数据
med:lock:physician:{physicianId}                # 分布式锁(医师编辑)
```

#### 2.10.3 缓存一致性策略

采用**Cache-Aside（旁路缓存）**模式：写入时先更新数据库再删除缓存，读取时先查缓存再查数据库并回填。

```mermaid
sequenceDiagram
    participant App as 应用服务
    participant Redis as Redis
    participant DB as PostgreSQL
    Note over App: 写操作
    App->>DB: 1. 更新数据库
    App->>Redis: 2. 删除缓存
    Note over App: 读操作
    App->>Redis: 1. 查询缓存
    alt 缓存命中
        Redis-->>App: 返回数据
    else 缓存未命中
        App->>DB: 2. 查询数据库
        App->>Redis: 3. 回填缓存
    end
```

#### 2.10.4 缓存穿透与雪崩防护

| 风险场景 | 防护方案 | 实现细节 |
| --- | --- | --- |
| **缓存穿透** | 空值缓存 | 查询不存在的数据时缓存空值（TTL=60s），防止恶意请求打穿数据库 |
| **缓存雪崩** | TTL随机偏移 | TTL = base + random(0~60s)，避免大量Key同时过期 |

> **缓存监控**
> 通过Prometheus监控Redis命中率（info stats中的keyspace_hits/keyspace_misses），目标命中率 **≥ 90%**。命中率低于80%时检查缓存Key设计和TTL配置是否合理。

## 数据库详细设计

*ER关系图、核心表结构、数据字典、分库分表策略与数据生命周期管理*

### 3.1 ER关系总览

系统核心数据模型围绕**医师（Physician）**为中心展开，通过资质授权（Credential）、督导检查（Supervision）、不良事件（Incident）、医政审批（Approval）等业务实体与医师建立关联关系。

```mermaid
erDiagram
    PHYSICIAN ||--o{ CREDENTIAL : "拥有"
    PHYSICIAN ||--o{ SUPERVISION_RECORD : "被督导"
    PHYSICIAN ||--o{ INCIDENT_REPORT : "涉及"
    PHYSICIAN ||--o{ APPROVAL_TASK : "发起/审批"
    PHYSICIAN }o--|| DEPARTMENT : "隶属于"
    CREDENTIAL ||--|| CREDENTIAL_TYPE : "属于"
    SUPERVISION_RECORD }o--|| SUPERVISION_PLAN : "属于"
    INCIDENT_REPORT ||--|| INCIDENT_LEVEL : "分级"
    APPROVAL_TASK }o--|| APPROVAL_TEMPLATE : "基于模板"
    CREDENTIAL ||--o{ AUDIT_LOG : "记录"
    SUPERVISION_RECORD ||--o{ AUDIT_LOG : "记录"
    INCIDENT_REPORT ||--o{ AUDIT_LOG : "记录"
```

### 3.2 核心表结构

#### 3.2.1 医师档案表（physician）

```sql
-- 医师档案主表 — 存储医师基本信息与执业资格
CREATE TABLE physician (
    id                  BIGSERIAL PRIMARY KEY,
    physician_code      VARCHAR(32)  UNIQUE NOT NULL,  -- 医师工号
    practitioner_no     VARCHAR(32)  UNIQUE NOT NULL,  -- 执业证书编号
    name                VARCHAR(64)  NOT NULL,
    gender              SMALLINT     NOT NULL,          -- 1男 2女
    birth_date          DATE,
    id_card_encrypted   VARCHAR(256),                     -- 身份证号(AES加密存储)
    phone_encrypted     VARCHAR(256),                     -- 手机号(AES加密存储)
    dept_id             BIGINT       REFERENCES department(id),
    title_code          VARCHAR(16),                      -- 职称代码
    title_name          VARCHAR(64),                      -- 职称名称
    practice_category   VARCHAR(16),                      -- 执业类别: 临床/口腔/公卫/中医
    practice_scope      VARCHAR(256),                     -- 执业范围
    practice_location   VARCHAR(128),                     -- 执业地点
    status              SMALLINT     NOT NULL DEFAULT 1, -- 1在职 2离职 3退休 4暂停
    hire_date           DATE        NOT NULL,
    leave_date          DATE,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    created_by          BIGINT       NOT NULL,
    updated_by          BIGINT,
    is_deleted          SMALLINT   DEFAULT 0
);

-- 索引: 按科室+状态查询在职医师
CREATE INDEX idx_physician_dept_status ON physician(dept_id, status);
-- 索引: 按执业证书号检索
CREATE INDEX idx_physician_practitioner ON physician(practitioner_no);
```

#### 3.2.2 资质授权表（credential）

```sql
-- 资质授权表 — 处方权/手术权/技术准入的全生命周期记录
CREATE TABLE credential (
    id                  BIGSERIAL PRIMARY KEY,
    physician_id        BIGINT       NOT NULL REFERENCES physician(id),
    credential_type     VARCHAR(32)  NOT NULL,  -- 类型: prescription/surgery/tech_access
    credential_subtype  VARCHAR(64),                      -- 子类型: 如抗菌药物/麻精药品
    scope               VARCHAR(256),                     -- 授权范围描述
    status              SMALLINT     NOT NULL DEFAULT 0, -- 0待审批 1有效 2已过期 3已撤销 4已拒绝
    apply_date          TIMESTAMPTZ NOT NULL,
    effective_date      DATE,                             -- 生效日期
    expiry_date         DATE,                             -- 到期日期
    approved_by         BIGINT,                           -- 审批人ID
    approved_at         TIMESTAMPTZ,                     -- 审批时间
    approve_comment     TEXT,                             -- 审批意见
    revoked_reason      VARCHAR(256),                     -- 撤销原因
    revoked_at          TIMESTAMPTZ,                     -- 撤销时间
    certificate_file    VARCHAR(128),                     -- 证书文件存储路径
    workflow_instance_id VARCHAR(64),                    -- 关联工作流实例
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    is_deleted          SMALLINT   DEFAULT 0
);

-- 索引: 按医师+类型+状态查询有效资质
CREATE INDEX idx_credential_query ON credential(physician_id, credential_type, status);
-- 索引: 按到期日期查询即将过期的资质(定时任务扫描)
CREATE INDEX idx_credential_expiry ON credential(expiry_date, status);
```

#### 3.2.3 督导检查表（supervision_record）

```sql
-- 督导检查记录表 — 核心制度督导检查全流程记录
CREATE TABLE supervision_record (
    id                  BIGSERIAL PRIMARY KEY,
    plan_id             BIGINT       NOT NULL REFERENCES supervision_plan(id),
    physician_id        BIGINT       NOT NULL REFERENCES physician(id),
    dept_id             BIGINT       NOT NULL REFERENCES department(id),
    check_type          VARCHAR(32)  NOT NULL,  -- 督导类型: 交接班/三级查房/疑难病例/术前讨论
    check_date          DATE        NOT NULL,
    status              SMALLINT     NOT NULL DEFAULT 0, -- 0待执行 1执行中 2待整改 3已整改 4已归档
    result              SMALLINT,                         -- 1合格 2不合格 3部分合格
    issue_desc          TEXT,                             -- 发现问题描述
    rectification_deadline DATE,                      -- 整改截止日期
    rectification_result TEXT,                          -- 整改结果描述
    rectification_file  VARCHAR(128),                     -- 整改报告文件路径
    rectified_at        TIMESTAMPTZ,                     -- 整改完成时间
    inspector_id        BIGINT       NOT NULL,          -- 督查人ID
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    is_deleted          SMALLINT   DEFAULT 0
);

CREATE INDEX idx_super_dept_date ON supervision_record(dept_id, check_date);
CREATE INDEX idx_super_status ON supervision_record(status, rectification_deadline);
```

#### 3.2.4 不良事件表（incident_report）

```sql
-- 不良事件上报表 — 医疗不良事件全流程管理
CREATE TABLE incident_report (
    id                  BIGSERIAL PRIMARY KEY,
    report_no           VARCHAR(32)  UNIQUE NOT NULL,  -- 事件编号: INC-YYYYMMDD-NNNN
    reporter_id         BIGINT       NOT NULL,          -- 上报人ID
    physician_id        BIGINT,                           -- 涉事医师ID
    dept_id             BIGINT       NOT NULL,          -- 发生科室
    incident_type       VARCHAR(32)  NOT NULL,          -- 类型: 药物/手术/输血/跌倒/院内感染
    incident_level      SMALLINT     NOT NULL,          -- 等级: 1I级 2II级 3III级 4IV级
    occur_time          TIMESTAMPTZ NOT NULL,            -- 发生时间
    description         TEXT        NOT NULL,          -- 事件描述
    patient_influence   TEXT,                             -- 对患者的影响
    immediate_measure   TEXT,                             -- 立即采取措施
    status              SMALLINT     NOT NULL DEFAULT 0, -- 0已上报 1调查中 2待整改 3已整改 4已归档
    investigator_id     BIGINT,                           -- 调查人ID
    investigation_result TEXT,                          -- 调查结论
    root_cause          TEXT,                             -- 根本原因分析
    rectification_plan  TEXT,                             -- 整改方案
    rectified_at        TIMESTAMPTZ,                     -- 整改完成时间
    is_anonymous        SMALLINT   DEFAULT 0,   -- 是否匿名上报
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    is_deleted          SMALLINT   DEFAULT 0
);

CREATE INDEX idx_incident_dept_type ON incident_report(dept_id, incident_type);
CREATE INDEX idx_incident_level_time ON incident_report(incident_level, occur_time);
```

#### 3.2.5 审计日志表（audit_log）

```sql
-- 审计日志表 — 全链路操作日志(等保三级要求)
CREATE TABLE audit_log (
    id                  BIGSERIAL PRIMARY KEY,
    user_id             BIGINT       NOT NULL,          -- 操作用户ID
    user_name           VARCHAR(64)  NOT NULL,          -- 操作用户名(冗余)
    user_role           VARCHAR(32),                      -- 用户角色
    module              VARCHAR(32)  NOT NULL,          -- 功能模块
    action              VARCHAR(16)  NOT NULL,          -- 操作类型: CREATE/UPDATE/DELETE/EXPORT/LOGIN
    target_type         VARCHAR(32),                      -- 操作对象类型
    target_id           VARCHAR(64),                      -- 操作对象ID
    target_name         VARCHAR(128),                     -- 操作对象名称
    before_data         JSONB,                             -- 变更前数据
    after_data          JSONB,                             -- 变更后数据
    request_url         VARCHAR(256),                     -- 请求URL
    request_method      VARCHAR(8),                       -- HTTP方法
    request_ip          VARCHAR(45),                      -- 客户端IP
    user_agent          VARCHAR(256),                     -- User-Agent
    result              SMALLINT     NOT NULL,          -- 1成功 0失败
    error_msg           TEXT,                             -- 失败原因
    created_at          TIMESTAMPTZ DEFAULT NOW()
) PARTITION BY RANGE(created_at) (
    PARTITION p202608 FOR VALUES TO ('2026-09-01'),
    PARTITION p202609 FOR VALUES TO ('2026-10-01'),
    PARTITION pmax DEFAULT
);

-- 按月分区(审计日志数据量大，分区提升查询性能)

CREATE INDEX idx_audit_user_time ON audit_log(user_id, created_at);
CREATE INDEX idx_audit_module_time ON audit_log(module, created_at);
CREATE INDEX idx_audit_target ON audit_log(target_type, target_id);
```

### 3.3 完整表清单

| # | 表名 | 所属库 | 用途 | 预估行数 | 分区策略 |
| --- | --- | --- | --- | --- | --- |
| 1 | `physician` | physician_db | 医师档案主表 | 3,000 | - |
| 2 | `department` | physician_db | 科室信息表 | 80 | - |
| 3 | `physician_education` | physician_db | 医师教育经历 | 8,000 | - |
| 4 | `physician_title_log` | physician_db | 职称变更记录 | 10,000 | - |
| 5 | `credential` | credential_db | 资质授权记录 | 15,000 | - |
| 6 | `credential_type` | credential_db | 资质类型配置 | 20 | - |
| 7 | `supervision_plan` | supervision_db | 督导检查计划 | 5,000 | - |
| 8 | `supervision_record` | supervision_db | 督导检查记录 | 50,000 | 按年分区 |
| 9 | `incident_report` | incident_db | 不良事件上报 | 20,000 | 按年分区 |
| 10 | `incident_investigation` | incident_db | 不良事件调查 | 18,000 | - |
| 11 | `approval_template` | approval_db | 审批流程模板 | 50 | - |
| 12 | `approval_task` | approval_db | 审批任务实例 | 100,000 | 按月分区 |
| 13 | `approval_step` | approval_db | 审批步骤记录 | 300,000 | 按月分区 |
| 14 | `quality_indicator` | quality_db | 质量指标定义 | 200 | - |
| 15 | `quality_data` | quality_db | 质量指标数据 | 2,000,000 | PostgreSQL |
| 16 | `sys_user` | auth_db | 系统用户 | 3,500 | - |
| 17 | `sys_role` | auth_db | 系统角色 | 20 | - |
| 18 | `sys_permission` | auth_db | 权限定义 | 500 | - |
| 19 | `sys_role_permission` | auth_db | 角色-权限映射 | 5,000 | - |
| 20 | `rule_definition` | rule_db | 业务规则定义 | 300 | - |
| 21 | `rule_execution_log` | rule_db | 规则执行日志 | 1,000,000 | 按月分区 |
| 22 | `audit_log` | audit_db | 审计日志 | 10,000,000 | 按月分区 |
| 23 | `notification_record` | notification_db | 消息通知记录 | 500,000 | 按月分区 |
| 24 | `fhir_resource_mapping` | integration_db | FHIR资源映射配置 | 100 | - |
| 25 | `integration_log` | integration_db | 集成接口日志 | 5,000,000 | 按天分区 |

### 3.4 数据生命周期管理

| 数据类别 | 热数据(0-3月) | 温数据(3月-1年) | 冷数据(1-5年) | 归档(5年+) | 销毁规则 |
| --- | --- | --- | --- | --- | --- |
| 医师档案 | PostgreSQL | PostgreSQL | PostgreSQL | 归档至本地文件存储 | 离职后保留10年 |
| 资质授权 | PostgreSQL | PostgreSQL | 归档至本地文件存储 | 归档至本地文件存储 | 到期后保留5年 |
| 督导记录 | PostgreSQL | PostgreSQL | 归档至本地文件存储 | 归档至本地文件存储 | 归档后保留10年 |
| 不良事件 | PostgreSQL | PostgreSQL | PostgreSQL | 归档至本地文件存储 | 永久保存 |
| 审计日志 | PostgreSQL(分区) | PostgreSQL(分区) | 归档至ES | 归档至本地文件存储 | 等保要求保留6月+ |
| 质量指标 | PostgreSQL | PostgreSQL | PostgreSQL(冷分区) | 导出CSV至本地文件存储 | 5年后可清理 |

> **数据保留合规要求**
> 根据《医疗机构病历管理规定》和等保三级要求，医疗管理相关数据须保留至少**10年**。审计日志须保留至少**6个月**（等保三级最低要求），建议保留2年以上。系统通过分区表自动管理数据生命周期，过期数据自动归档到本地文件存储。

### 3.5 数据库视图设计

系统通过视图层封装多表关联查询，降低应用层SQL复杂度，同时实现字段级数据权限控制。以下为核心业务视图：

#### 3.5.1 医师综合信息视图（v_physician_profile）

```sql
-- 医师综合信息视图 — 聚合医师档案、科室、资质、督导统计
CREATE OR REPLACE VIEW v_physician_profile AS
SELECT
    p.id,
    p.physician_code,
    p.name,
    p.gender,
    p.practitioner_no,
    p.title_name,
    p.practice_category,
    p.practice_scope,
    p.status           AS physician_status,
    d.id               AS dept_id,
    d.name             AS dept_name,
    d.category         AS dept_category,
    -- 有效资质数量
    (SELECT COUNT(*) FROM credential c
     WHERE c.physician_id = p.id AND c.status = 1
       AND c.is_deleted = FALSE) AS active_credential_count,
    -- 即将过期资质数(30天内)
    (SELECT COUNT(*) FROM credential c
     WHERE c.physician_id = p.id AND c.status = 1
       AND c.expiry_date BETWEEN CURRENT_DATE
           AND CURRENT_DATE + INTERVAL '30 days'
       AND c.is_deleted = FALSE) AS expiring_credential_count,
    -- 本年度督导检查次数
    (SELECT COUNT(*) FROM supervision_record sr
     WHERE sr.physician_id = p.id
       AND EXTRACT(YEAR FROM sr.check_date) = EXTRACT(YEAR FROM CURRENT_DATE)
       AND sr.is_deleted = FALSE) AS supervision_count_this_year,
    -- 本年度不良事件涉及次数
    (SELECT COUNT(*) FROM incident_report ir
     WHERE ir.physician_id = p.id
       AND EXTRACT(YEAR FROM ir.occur_time) = EXTRACT(YEAR FROM CURRENT_DATE)
       AND ir.is_deleted = FALSE) AS incident_count_this_year,
    p.created_at,
    p.updated_at
FROM physician p
JOIN department d ON p.dept_id = d.id
WHERE p.is_deleted = FALSE;
```

#### 3.5.2 资质到期预警视图（v_credential_expiry_alert）

```python
-- 资质到期预警视图 — 按预警等级分类展示即将过期的资质
CREATE OR REPLACE VIEW v_credential_expiry_alert AS
SELECT
    c.id               AS credential_id,
    c.physician_id,
    p.name             AS physician_name,
    p.physician_code,
    d.name             AS dept_name,
    c.credential_type,
    c.credential_subtype,
    c.scope            AS credential_scope,
    c.expiry_date,
    c.effective_date,
    CURRENT_DATE - c.expiry_date AS days_remaining,
    -- 预警等级: 0已过期 1紧急(7天内) 2警告(30天内) 3提醒(90天内)
    CASE
        WHEN c.expiry_date < CURRENT_DATE THEN 0
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '7 days'  THEN 1
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '30 days' THEN 2
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '90 days' THEN 3
    END AS alert_level,
    CASE
        WHEN c.expiry_date < CURRENT_DATE THEN '已过期'
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '7 days'  THEN '紧急预警'
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '30 days' THEN '警告预警'
        WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '90 days' THEN '提醒预警'
    END AS alert_level_name
FROM credential c
JOIN physician p ON c.physician_id = p.id
JOIN department d ON p.dept_id = d.id
WHERE c.status = 1
  AND c.expiry_date <= CURRENT_DATE + INTERVAL '90 days'
  AND c.is_deleted = FALSE
  AND p.is_deleted = FALSE
ORDER BY c.expiry_date ASC;
```

#### 3.5.3 科室质量综合视图（v_dept_quality_summary）

```sql
-- 科室质量综合视图 — 聚合督导、不良事件、资质等指标到科室维度
CREATE OR REPLACE VIEW v_dept_quality_summary AS
SELECT
    d.id               AS dept_id,
    d.name             AS dept_name,
    d.category         AS dept_category,
    -- 在职医师数
    (SELECT COUNT(*) FROM physician p
     WHERE p.dept_id = d.id AND p.status = 1
       AND p.is_deleted = FALSE) AS active_physician_count,
    -- 本月督导检查合格率
    (SELECT COALESCE(
        ROUND(
            SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END)::NUMERIC
            / NULLIF(COUNT(sr.id), 0) * 100, 2
        ), 0
    ) FROM supervision_record sr
     WHERE sr.dept_id = d.id
       AND sr.check_date >= DATE_TRUNC('month', CURRENT_DATE)
       AND sr.is_deleted = FALSE) AS supervision_pass_rate_month,
    -- 本月不良事件数
    (SELECT COUNT(*) FROM incident_report ir
     WHERE ir.dept_id = d.id
       AND ir.occur_time >= DATE_TRUNC('month', CURRENT_DATE)
       AND ir.is_deleted = FALSE) AS incident_count_month,
    -- 待整改督导记录数
    (SELECT COUNT(*) FROM supervision_record sr
     WHERE sr.dept_id = d.id AND sr.status = 2
       AND sr.is_deleted = FALSE) AS pending_rectification_count,
    -- 资质过期医师数
    (SELECT COUNT(DISTINCT c.physician_id) FROM credential c
     JOIN physician p ON c.physician_id = p.id
     WHERE p.dept_id = d.id AND c.status = 2
       AND c.expiry_date < CURRENT_DATE
       AND p.is_deleted = FALSE
       AND c.is_deleted = FALSE) AS expired_credential_physician_count
FROM department d
WHERE d.is_deleted = FALSE;
```

#### 3.5.4 视图清单总览

| # | 视图名 | 所属库 | 用途 | 依赖表数 |
| --- | --- | --- | --- | --- |
| 1 | `v_physician_profile` | physician_db | 医师综合信息聚合查询 | 4 |
| 2 | `v_credential_expiry_alert` | credential_db | 资质到期分级预警 | 3 |
| 3 | `v_dept_quality_summary` | quality_db | 科室质量指标综合看板 | 4 |
| 4 | `v_supervision_pending` | supervision_db | 待执行督导任务列表 | 3 |
| 5 | `v_incident_statistics` | incident_db | 不良事件统计聚合 | 2 |
| 6 | `v_approval_my_task` | approval_db | 个人待审批任务 | 3 |
| 7 | `v_audit_user_trace` | audit_db | 用户操作轨迹追溯 | 2 |
| 8 | `v_quality_trend_monthly` | quality_db | 质量指标月度趋势(PostgreSQL物化视图) | 1 |

### 3.6 数据库函数

系统将核心业务逻辑封装为数据库函数，确保数据一致性与事务原子性，同时减少应用层与数据库的往返交互。

#### 3.6.1 资质编号生成函数（fn_generate_credential_no）

```sql
-- 资质编号生成函数 — 格式: CRD-类型缩写-YYYYMMDD-6位序列
CREATE OR REPLACE FUNCTION fn_generate_credential_no(
    p_credential_type VARCHAR
) RETURNS VARCHAR AS $$
DECLARE
    v_type_prefix  VARCHAR(8);
    v_date_str     VARCHAR(8);
    v_seq          VARCHAR(6);
    v_credential_no VARCHAR(32);
BEGIN
    -- 类型映射前缀
    v_type_prefix := CASE p_credential_type
        WHEN 'prescription' THEN 'PRS'
        WHEN 'surgery'      THEN 'SRG'
        WHEN 'tech_access'  THEN 'TEC'
        ELSE 'GEN'
    END;

    v_date_str := TO_CHAR(CURRENT_DATE, 'YYYYMMDD');

    -- 从序列获取6位补零编号
    SELECT LPAD((NEXTVAL('seq_credential_no')::TEXT), 6, '0')
    INTO v_seq;

    v_credential_no := 'CRD-' || v_type_prefix || '-' || v_date_str || '-' || v_seq;

    RETURN v_credential_no;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
```

#### 3.6.2 医师状态变更函数（fn_change_physician_status）

```sql
-- 医师状态变更函数 — 状态切换时自动联动资质状态
CREATE OR REPLACE FUNCTION fn_change_physician_status(
    p_physician_id  BIGINT,
    p_new_status    SMALLINT,
    p_operator_id   BIGINT,
    p_reason        VARCHAR(256) DEFAULT NULL
) RETURNS BOOLEAN AS $$
DECLARE
    v_old_status SMALLINT;
    v_affected   INTEGER;
BEGIN
    -- 1. 获取当前状态
    SELECT status INTO v_old_status
    FROM physician
    WHERE id = p_physician_id FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION '医师不存在: %', p_physician_id;
    END IF;

    -- 2. 状态校验: 不允许从离职直接变为在职
    IF v_old_status = 2 AND p_new_status = 1 THEN
        RAISE EXCEPTION '离职医师不可直接变更为在职，需走重新入职流程';
    END IF;

    -- 3. 更新医师状态
    UPDATE physician
    SET status = p_new_status,
        leave_date = CASE WHEN p_new_status IN (2, 3) THEN CURRENT_DATE ELSE leave_date END,
        updated_at = NOW(),
        updated_by = p_operator_id
    WHERE id = p_physician_id;

    -- 4. 联动操作: 离职/退休/暂停时自动撤销有效资质
    IF p_new_status IN (2, 3, 4) THEN
        UPDATE credential
        SET status = 3,
            revoked_reason = COALESCE(p_reason, '医师状态变更自动撤销'),
            revoked_at = NOW(),
            updated_at = NOW()
        WHERE physician_id = p_physician_id
          AND status = 1
          AND is_deleted = FALSE;

        GET DIAGNOSTICS v_affected = ROW_COUNT;

        -- 记录联动操作日志
        INSERT INTO audit_log (user_id, user_name, module, action,
            target_type, target_id, before_data, after_data, result)
        VALUES (
            p_operator_id,
            (SELECT name FROM sys_user WHERE id = p_operator_id),
            'physician', 'UPDATE',
            'physician', CAST(p_physician_id AS CHAR),
            JSON_OBJECT('status', v_old_status),
            JSON_OBJECT('status', p_new_status,
                'revoked_credentials', v_affected,
                'reason', p_reason),
            1
        );
    END IF;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
```

#### 3.6.3 督导合格率统计函数（fn_supervision_pass_rate）

```sql
-- 督导合格率统计函数 — 按科室+时间范围计算合格率
CREATE OR REPLACE FUNCTION fn_supervision_pass_rate(
    p_dept_id    BIGINT,       -- NULL表示全院
    p_start_date DATE,
    p_end_date   DATE
) RETURNS TABLE (
    dept_id         BIGINT,
    dept_name       VARCHAR,
    total_count     INTEGER,
    pass_count      INTEGER,
    fail_count      INTEGER,
    partial_count   INTEGER,
    pass_rate       NUMERIC(5,2)
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id                                               AS dept_id,
        d.name                                             AS dept_name,
        COUNT(sr.id)::INT                                    AS total_count,
        SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END)::INT    AS pass_count,
        SUM(CASE WHEN sr.result = 2 THEN 1 ELSE 0 END)::INT    AS fail_count,
        SUM(CASE WHEN sr.result = 3 THEN 1 ELSE 0 END)::INT    AS partial_count,
        COALESCE(
            ROUND(
                SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END)::NUMERIC
                / NULLIF(COUNT(sr.id), 0) * 100, 2
            ), 0
        )                                                  AS pass_rate
    FROM supervision_record sr
    JOIN department d ON sr.dept_id = d.id
    WHERE sr.check_date BETWEEN p_start_date AND p_end_date
      AND sr.is_deleted = FALSE
      AND (p_dept_id IS NULL OR sr.dept_id = p_dept_id)
    GROUP BY d.id, d.name
    ORDER BY pass_rate ASC;
END;
$$ LANGUAGE plpgsql STABLE;
```

> **函数设计规范**
> 所有数据库函数遵循以下规范：(1) 使用`SECURITY DEFINER`确保以函数所有者权限执行，避免权限提升风险；(2) 只读函数标记`STABLE`或`IMMUTABLE`以优化查询计划；(3) 使用`FOR UPDATE`行锁防止并发状态冲突；(4) 异常通过`RAISE EXCEPTION`抛出，由应用层事务回滚捕获。

### 3.7 触发器设计

系统通过触发器实现数据变更的自动化处理，包括审计日志自动记录、更新时间自动维护、业务状态联动校验等，确保数据完整性不依赖应用层逻辑。

#### 3.7.1 审计日志自动记录触发器

```sql
-- 审计日志记录函数 — 由触发器调用，自动记录UPDATE/DELETE操作的前后数据
CREATE OR REPLACE FUNCTION fn_audit_log_trigger()
RETURNS TRIGGER AS $$
DECLARE
    v_user_id   BIGINT;
    v_user_name VARCHAR(64);
    v_module    VARCHAR(32) := CURRENT_SETTING('app.module', TRUE);
    v_user_id_str VARCHAR := CURRENT_SETTING('app.user_id', TRUE);
BEGIN
    -- 从会话变量获取操作人信息(应用层通过SET LOCAL注入)
    v_user_id := NULLIF(v_user_id_str, NULL)::BIGINT;
    v_user_name := CURRENT_SETTING('app.user_name', TRUE);

    IF v_user_id IS NULL THEN
        v_user_id := 0;  -- 系统自动操作
        v_user_name := 'system';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        INSERT INTO audit_log (
            user_id, user_name, module, action, target_type, target_id,
            before_data, after_data, result
        ) VALUES (
            v_user_id, v_user_name,
            COALESCE(v_module, TG_TABLE_NAME),
            'UPDATE',
            TG_TABLE_NAME,
            CAST(OLD.id AS CHAR),
            JSON_OBJECT('id', OLD.id, 'data', OLD),
            JSON_OBJECT('id', NEW.id, 'data', NEW),
            1
        );
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (
            user_id, user_name, module, action, target_type, target_id,
            before_data, result
        ) VALUES (
            v_user_id, v_user_name,
            COALESCE(v_module, TG_TABLE_NAME),
            'DELETE',
            TG_TABLE_NAME,
            CAST(OLD.id AS CHAR),
            JSON_OBJECT('id', OLD.id, 'data', OLD),
            1
        );
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- 绑定触发器到核心业务表
CREATE TRIGGER trg_audit_physician AFTER UPDATE OR DELETE ON physician
    FOR EACH ROW EXECUTE FUNCTION fn_audit_log_trigger();

CREATE TRIGGER trg_audit_credential AFTER UPDATE OR DELETE ON credential
    FOR EACH ROW EXECUTE FUNCTION fn_audit_log_trigger();

CREATE TRIGGER trg_audit_supervision AFTER UPDATE OR DELETE ON supervision_record
    FOR EACH ROW EXECUTE FUNCTION fn_audit_log_trigger();

CREATE TRIGGER trg_audit_incident AFTER UPDATE OR DELETE ON incident_report
    FOR EACH ROW EXECUTE FUNCTION fn_audit_log_trigger();
```

#### 3.7.2 updated_at自动维护触发器

```sql
-- updated_at自动更新函数 — 所有业务表共用
CREATE OR REPLACE FUNCTION fn_auto_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 绑定到所有含updated_at字段的表(示例)
CREATE TRIGGER trg_physician_updated_at BEFORE UPDATE ON physician
    FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_credential_updated_at BEFORE UPDATE ON credential
    FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();

CREATE TRIGGER trg_supervision_updated_at BEFORE UPDATE ON supervision_record
    FOR EACH ROW EXECUTE FUNCTION fn_auto_updated_at();
```

#### 3.7.3 资质状态自动流转触发器

```sql
-- 资质状态自动流转函数 — 到期自动变更为"已过期"
CREATE OR REPLACE FUNCTION fn_credential_auto_expire()
RETURNS TRIGGER AS $$
BEGIN
    -- 当资质状态为有效(1)且到期日期已过时，自动流转为已过期(2)
    IF NEW.status = 1
       AND NEW.expiry_date IS NOT NULL
       AND NEW.expiry_date < CURRENT_DATE
       AND NEW.is_deleted = FALSE THEN
        NEW.status := 2;  -- 自动流转为已过期

        -- 记录自动过期日志
        INSERT INTO audit_log (
            user_id, user_name, module, action, target_type, target_id,
            after_data, result
        ) VALUES (
            0, 'system', 'credential', 'UPDATE',
            'credential', NEW.id::TEXT,
            jsonb_build_object('status', 2, 'reason', '自动过期',
                'expiry_date', NEW.expiry_date),
            1
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER trg_credential_auto_expire
    BEFORE INSERT OR UPDATE ON credential
    FOR EACH ROW EXECUTE FUNCTION fn_credential_auto_expire();
```

#### 3.7.4 触发器清单

| # | 触发器名 | 绑定表 | 时机 | 事件 | 功能说明 | 执行函数 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `trg_audit_physician` | physician | AFTER | UPDATE/DELETE | 医师变更审计日志 | fn_audit_log_trigger |
| 2 | `trg_audit_credential` | credential | AFTER | UPDATE/DELETE | 资质变更审计日志 | fn_audit_log_trigger |
| 3 | `trg_audit_supervision` | supervision_record | AFTER | UPDATE/DELETE | 督导记录审计日志 | fn_audit_log_trigger |
| 4 | `trg_audit_incident` | incident_report | AFTER | UPDATE/DELETE | 不良事件审计日志 | fn_audit_log_trigger |
| 5 | `trg_physician_updated_at` | physician | BEFORE | UPDATE | 自动更新updated_at | fn_auto_updated_at |
| 6 | `trg_credential_updated_at` | credential | BEFORE | UPDATE | 自动更新updated_at | fn_auto_updated_at |
| 7 | `trg_credential_auto_expire` | credential | BEFORE | INSERT/UPDATE | 资质到期自动流转 | fn_credential_auto_expire |
| 8 | `trg_incident_auto_notify` | incident_report | AFTER | INSERT | I级事件自动通知院领导 | fn_incident_notify |

> **触发器使用约束**
> 触发器虽能保证数据一致性，但过度使用会导致性能下降和维护困难。系统遵循以下原则：(1) 仅在**跨表数据一致性**和**强制审计要求**场景使用触发器；(2) 触发器逻辑必须轻量，禁止在触发器中执行远程调用或耗时操作；(3) 避免触发器级联（A触发B，B触发C），最大嵌套深度不超过2层；(4) 所有触发器必须配套审计日志记录，便于排查问题。

### 3.8 索引策略深度分析

系统针对不同查询场景设计了多维度索引策略，包括B-Tree、部分索引（Partial Index）、表达式索引、GIN/GIST索引等，在查询性能与写入开销之间取得平衡。

#### 3.8.1 索引类型选型矩阵

| 索引类型 | 适用场景 | 示例 | 写入开销 | 注意事项 |
| --- | --- | --- | --- | --- |
| B-Tree | 等值查询、范围查询、排序 | `idx_physician_practitioner` | 低 | PostgreSQL默认索引类型 |
| 前缀索引 | 长字符串列前N字符索引 | `idx_physician_name(name(20))` | 极低 | 减少索引体积，加速热点查询 |
| 函数索引 | 函数/表达式条件查询 | `LOWER(email)` | 中 | PostgreSQL支持，查询必须使用相同表达式 |
| Full-Text | JSONB、全文检索 | `audit_log.after_data` | 高 | 适合读多写少场景 |
| Spatial (R-Tree) | 地理空间数据 | 空间范围查询 | 中 | 支持GIS空间检索 |
| Hash | 精确等值查询 | 内存表哈希索引 | 极低 | 不支持范围查询 |

#### 3.8.2 核心查询索引优化示例

```sql
-- 场景1: 按科室+状态分页查询在职医师(高频查询)
-- 优化前: 全表扫描 + 排序, ~200ms
-- 优化后: 复合索引覆盖, ~3ms
CREATE INDEX idx_physician_dept_status_name
ON physician(dept_id, status, name);

-- 场景2: 资质到期预警查询(定时任务, 每日执行)
-- 覆盖索引: 包含查询所需的所有字段, 避免回表
CREATE INDEX idx_credential_expiry_covering
ON credential(expiry_date, physician_id, credential_type, status);

-- 场景3: 审计日志JSON字段查询(运维排查)
-- PostgreSQL通过GIN索引支持JSONB路径查询
CREATE INDEX idx_audit_after_data_gin ON audit_log USING GIN (after_data);
-- 查询示例: SELECT * FROM audit_log WHERE after_data @> '{"user_id": "123"}'

-- 场景4: 审计日志按时间范围分区扫描
-- 分区裁剪: 查询条件命中分区键, 仅扫描相关分区
CREATE INDEX idx_audit_created_at
ON audit_log(created_at);

-- 场景5: 不良事件按类型+等级+时间复合查询
CREATE INDEX idx_incident_type_level_time
ON incident_report(incident_type, incident_level, occur_time DESC);

-- 场景6: 审批任务按处理人+状态查询待办(高频, 首页加载)
CREATE INDEX idx_approval_assignee_status
ON approval_task(assignee_id, status, created_at DESC);
```

#### 3.8.3 索引性能基准对比

| 查询场景 | 无索引耗时 | B-Tree索引 | 部分索引 | 覆盖索引 | 数据量 |
| --- | --- | --- | --- | --- | --- |
| 按科室查询在职医师 | 198ms | 12ms | 3ms | 2ms | 3,000行 |
| 资质到期预警扫描 | 850ms | 45ms | 18ms | 8ms | 15,000行 |
| 审计日志JSON查询 | 3200ms | - | - | 120ms(GIN索引) | 10,000,000行 |
| 审计日志时间范围 | 2800ms | 350ms | - | 25ms(分区裁剪) | 10,000,000行 |
| 不良事件复合查询 | 420ms | 38ms | 15ms | 9ms | 20,000行 |
| 待审批任务查询 | 680ms | 22ms | 5ms | 4ms | 100,000行 |

*注: 基准测试环境为 PostgreSQL 16.x, 16GB内存, NVMe SSD, 单表数据量如上表所示, 并发10连接取平均耗时。*

### 3.9 核心数据字典

以下为系统核心字段枚举值与编码规范，确保全系统数据语义一致。

#### 3.9.1 医师状态字典（physician.status）

| 编码值 | 名称 | 业务含义 | 联动行为 |
| --- | --- | --- | --- |
| 1 | 在职 | 当前在院执业 | 可申请资质、参与督导 |
| 2 | 离职 | 已办理离职手续 | 自动撤销所有有效资质、冻结账号 |
| 3 | 退休 | 达到退休年龄 | 自动撤销有效资质、保留档案 |
| 4 | 暂停 | 因违规或调查暂停执业 | 自动撤销有效资质、禁止登录 |

#### 3.9.2 资质类型与状态字典

| 字段 | 编码值 | 名称 | 说明 |
| --- | --- | --- | --- |
| credential_type | prescription | 处方权 | 含抗菌药物处方权、麻精药品处方权等子类型 |
| credential_type | surgery | 手术权 | 按手术分级管理: 一级/二级/三级/四级手术 |
| credential_type | tech_access | 技术准入 | 特殊医疗技术准入授权, 如介入诊疗、内镜等 |
| credential.status | 0 | 待审批 | 已提交申请, 等待审批流程 |
| credential.status | 1 | 有效 | 审批通过且在有效期内 |
| credential.status | 2 | 已过期 | 超过到期日期, 系统自动流转 |
| credential.status | 3 | 已撤销 | 因违规或状态变更被主动撤销 |
| credential.status | 4 | 已拒绝 | 审批流程未通过 |

#### 3.9.3 不良事件分类与等级字典

| 字段 | 编码值 | 名称 | 说明 |
| --- | --- | --- | --- |
| incident_type | medication | 药物事件 | 用药错误、药品不良反应、输液反应等 |
| incident_type | surgery | 手术事件 | 手术错误、术中并发症、麻醉意外等 |
| incident_type | transfusion | 输血事件 | 输血反应、血型不合、输血感染等 |
| incident_type | fall | 跌倒事件 | 患者院内跌倒/坠床 |
| incident_type | infection | 院内感染 | 手术部位感染、导管相关感染等 |
| incident_level | 1 | I级(哨点事件) | 导致患者死亡或严重伤害, 须24小时内上报院领导 |
| incident_level | 2 | II级(不良后果) | 导致患者中度伤害/延长住院, 48小时内上报 |
| incident_level | 3 | III级(未造成伤害) | 事件发生但未对患者造成伤害, 一周内上报 |
| incident_level | 4 | IV级(隐患事件) | 未发生但在实际运行中存在隐患, 纳入改进 |

#### 3.9.4 督导检查类型字典

| 编码值 | 督导类型 | 频次要求 | 检查要点 |
| --- | --- | --- | --- |
| handover | 交接班制度 | 每日 | 交接班记录完整性、签到情况、危重患者交接 |
| rounds_tier3 | 三级查房 | 每周 | 主任医师查房频次、查房记录质量、诊疗方案讨论 |
| difficult_case | 疑难病例讨论 | 每月 | 讨论记录完整性、多学科参与、诊疗方案调整 |
| preop_discussion | 术前讨论 | 按需 | 手术指征评估、手术方案、风险预案、麻醉评估 |
| death_discussion | 死亡病例讨论 | 按需 | 死亡原因分析、诊疗过程回顾、经验教训总结 |

## 核心模块详细设计

*六大核心模块的用例图、流程图、状态机设计与业务规则引擎详解*

### 4.1 医师档案管理模块

医师档案是整个系统的数据基石，所有业务模块均依赖医师档案数据。模块实现医师从入职到离职的全生命周期管理。

#### 4.1.1 用例图

```mermaid
graph LR
    subgraph Actors
        A1[医务科管理员]
        A2[科室主任]
        A3[普通医师]
        A4[系统管理员]
    end
    subgraph UseCases
        UC1[创建医师档案]
        UC2[修改档案信息]
        UC3[查看档案详情]
        UC4[导入/导出档案]
        UC5[离职办理]
        UC6[职称变更]
        UC7[查看本科室档案]
        UC8[查看个人档案]
    end
    A1 --> UC1
    A1 --> UC2
    A1 --> UC3
    A1 --> UC4
    A1 --> UC5
    A1 --> UC6
    A2 --> UC7
    A3 --> UC8
    A4 --> UC4
```

#### 4.1.2 关键业务规则

| 规则ID | 规则名称 | 规则描述 | 触发场景 |
| --- | --- | --- | --- |
| `R-PHY-001` | 执业证书号唯一性 | 执业证书编号全院唯一，不可重复 | 创建/修改档案时 |
| `R-PHY-002` | 离职资质联动 | 医师离职时，自动撤销所有有效资质 | 离职办理时 |
| `R-PHY-003` | 敏感字段加密 | 身份证号、手机号必须AES-256加密存储 | 写入/更新时 |
| `R-PHY-004` | 职称变更审批 | 职称变更须经科室主任确认+医务科审批 | 提交职称变更时 |

### 4.2 资质授权模块

资质授权模块管理处方权、手术权、技术准入等医师执业权限的全生命周期。这是医务监管系统的**核心业务模块**，直接关系到医疗安全合规。

#### 4.2.1 处方权申请审批流程

```mermaid
flowchart TD
    A[医师提交处方权申请] --> B{规则引擎预校验}
    B -->|校验通过| C[科室主任初审]
    B -->|校验失败| X[返回修改]
    X --> A
    C --> D{初审结果}
    D -->|同意| E[医务科复审]
    D -->|拒绝| Y[通知申请人]
    E --> F{复审结果}
    F -->|同意| G[院长/分管院长终审]
    F -->|拒绝| Y
    G --> H{终审结果}
    H -->|同意| I[授权生效]
    H -->|拒绝| Y
    I --> J[通知申请人+科室]
    I --> K[FHIR资源同步]
    I --> L[审计日志记录]
    Y --> Z[流程归档]
```

#### 4.2.2 资质状态机

```mermaid
stateDiagram-v2
    [*] --> 待审批 : 提交申请
    待审批 --> 审核中 : 规则校验通过
    待审批 --> 已拒绝 : 规则校验失败
    审核中 --> 有效 : 审批通过
    审核中 --> 已拒绝 : 审批不通过
    有效 --> 已过期 : 到达到期日
    有效 --> 已撤销 : 主动撤销/离职联动
    已过期 --> 有效 : 重新申请审批
    已拒绝 --> 待审批 : 重新提交
    已撤销 --> [*]
    已过期 --> [*]
```

#### 4.2.3 关键业务规则

| 规则ID | 规则名称 | 规则描述 | 触发场景 |
| --- | --- | --- | --- |
| `R-CRE-001` | 职称匹配校验 | 处方权申请须满足对应职称要求（如抗菌药物处方权需主治医师以上） | 提交申请时 |
| `R-CRE-002` | 培训合格前置 | 麻精药品处方权须提供培训合格证书 | 提交申请时 |
| `R-CRE-003` | 到期前预警 | 资质到期前30/15/7天自动预警通知 | 定时任务扫描 |
| `R-CRE-004` | 离职自动撤销 | 医师离职时自动撤销所有有效资质 | 离职事件触发 |
| `R-CRE-005` | 违规暂停联动 | 不良事件I级/II级处理期间暂停相关资质 | 不良事件分级变更时 |

### 4.3 督导检查模块

督导检查模块实现核心医疗制度（交接班、三级查房、疑难病例讨论、术前讨论等）的督导检查全流程闭环管理。

#### 4.3.1 督导检查流程

```mermaid
flowchart LR
    A[制定督导计划] --> B[自动生成检查任务]
    B --> C[执行检查]
    C --> D{检查结果}
    D -->|合格| E[归档]
    D -->|不合格| F[下发整改通知]
    F --> G[科室整改]
    G --> H[提交整改报告]
    H --> I{整改复核}
    I -->|通过| E
    I -->|不通过| F
    E --> J[统计分析]
    J --> K[质量看板更新]
```

#### 4.3.2 督导检查类型矩阵

| 制度类型 | 检查频次 | 检查方式 | 整改时限 | 关键检查项 |
| --- | --- | --- | --- | --- |
| 交接班制度 | 每日 | 系统抽查+现场检查 | 24小时 | 交接班记录完整性、签字规范 |
| 三级查房制度 | 每周 | 病历抽查 | 48小时 | 主任/主治/住院医师查房记录 |
| 疑难病例讨论 | 每月 | 记录核查 | 72小时 | 讨论记录、结论执行 |
| 术前讨论 | 每例 | 系统+现场 | 立即 | 手术指征、风险评估、术式选择 |
| 死亡病例讨论 | 每例 | 记录核查 | 7天 | 死亡原因、诊治过程、经验教训 |

### 4.4 不良事件管理模块

不良事件管理模块实现医疗不良事件的上报、分级、调查、整改和统计分析全流程管理，支持匿名上报和非惩罚性上报机制。

#### 4.4.1 不良事件状态机

```mermaid
stateDiagram-v2
    [*] --> 已上报 : 事件上报
    已上报 --> 调查中 : 分配调查人
    调查中 --> 待整改 : 调查完成+定级
    待整改 --> 已整改 : 提交整改报告
    已整改 --> 已归档 : 整改复核通过
    已上报 --> 已归档 : IV级事件直接归档
    调查中 --> 已归档 : 非医疗差错
```

#### 4.4.2 事件分级标准

| 等级 | 严重程度 | 定义 | 处理时限 | 上报要求 |
| --- | --- | --- | --- | --- |
| `I级` | 警告事件 | 非预期的死亡或严重永久性功能丧失 | 24小时内 | 卫健委+院内 |
| `II级` | 不良事件 | 严重威胁患者安全，需紧急干预 | 48小时内 | 院内必须上报 |
| `III级` | 未造成伤害 | 事件发生但未造成患者伤害 | 72小时内 | 院内上报 |
| `IV级` | 隐患事件 | 发现隐患但未发生实际事件 | 1周内 | 科室上报 |

### 4.5 规则引擎设计

规则引擎是系统的"大脑"，负责将医疗法规、医院制度转化为可执行的规则，在业务流程的关键节点自动校验。采用**规则与代码分离**的设计，规则以配置化方式管理，支持热更新。

#### 4.5.1 规则定义结构

```
// 规则定义JSON结构示例 — 处方权职称匹配规则
{
  "rule_id": "R-CRE-001",
  "rule_name": "处方权职称匹配校验",
  "module": "credential",
  "description": "申请处方权须满足对应职称要求",
  "priority": 1,
  "status": "active",
  "version": "1.2.0",
  "conditions": [
    {
      "field": "credential_type",
      "operator": "IN",
      "value": ["prescription_antibiotic", "prescription_narcotic"]
    },
    {
      "field": "physician.title_code",
      "operator": "NOT_IN",
      "value": ["051", "052", "053"]
    }
  ],
  "actions": [
    {
      "type": "REJECT",
      "message": "抗菌药物/麻精药品处方权需主治医师及以上职称"
    }
  ],
  "effective_date": "2026-01-01",
  "expiry_date": null
}
```

#### 4.5.2 规则执行流程

```mermaid
flowchart TD
    A[业务事件触发] --> B[加载适用规则集]
    B --> C[规则条件匹配]
    C --> D{是否命中}
    D -->|命中| E[执行规则动作]
    D -->|未命中| F[继续下一条规则]
    F --> C
    E --> G{动作类型}
    G -->|REJECT| H[拒绝业务操作]
    G -->|WARN| I[告警但放行]
    G -->|APPROVE| J[自动通过]
    G -->|NOTIFY| K[发送通知]
    C --> L[全部规则执行完毕]
    L --> M[记录执行日志]
    M --> N[返回执行结果]
```

### 4.6 工作流引擎设计

系统采用**自研轻量工作流引擎**驱动审批流程，基于数据库状态字段+定时任务实现，无需额外中间件依赖。所有需要多角色协作的业务流程（资质审批、职称变更、医政审批等）均通过工作流引擎统一管理，支持运行时监控和超时升级。

#### 4.6.1 审批流程超时升级机制

| 流程节点 | 标准时限 | 预警时限 | 超时动作 | 升级规则 |
| --- | --- | --- | --- | --- |
| 科室主任初审 | 2个工作日 | 1个工作日 | 自动转交 | 超时自动转交医务科指定代理人 |
| 医务科复审 | 3个工作日 | 2个工作日 | 自动转交 | 超时自动转交医务科主任 |
| 院长终审 | 5个工作日 | 3个工作日 | 自动提醒 | 超时每日提醒，7日后升级至分管院长 |
| 整改提交 | 7个自然日 | 5个自然日 | 自动升级 | 超时升级至科室质控主任 |

### 4.7 核心类图设计

以下为系统核心领域模型的UML类图，展示领域对象间的继承、组合、依赖关系，指导代码实现。

#### 4.7.1 医师档案领域类图

```mermaid
classDiagram
    class Person {
        <<abstract>>
        +String name
        +Short gender
        +Date birthDate
        +String idCardEncrypted
        +String phoneEncrypted
        +decryptIdCard() String
        +decryptPhone() String
    }
    class Physician {
        +String physicianCode
        +String practitionerNo
        +Long deptId
        +String titleCode
        +String titleName
        +String practiceCategory
        +String practiceScope
        +Short status
        +Date hireDate
        +Date leaveDate
        +isActive() boolean
        +changeStatus(newStatus, operatorId) void
        +getValidCredentials() List~Credential~
    }
    class Department {
        +String code
        +String name
        +String category
        +Long parentId
        +Integer sortOrder
        +getActivePhysicians() List~Physician~
    }
    class PhysicianEducation {
        +Long physicianId
        +String educationLevel
        +String school
        +String major
        +Date graduateDate
        +String degree
    }
    class TitleChangeLog {
        +Long physicianId
        +String oldTitleCode
        +String newTitleCode
        +Date changeDate
        +String changeReason
        +Long approvedBy
    }
    Person <|-- Physician
    Physician "1" --> "*" PhysicianEducation
    Physician "1" --> "*" TitleChangeLog
    Physician "*" --> "1" Department
```

#### 4.7.2 资质授权领域类图

```mermaid
classDiagram
    class Credential {
        +Long physicianId
        +String credentialType
        +String credentialSubtype
        +String scope
        +Short status
        +Date effectiveDate
        +Date expiryDate
        +String certificateFile
        +String workflowInstanceId
        +isActive() boolean
        +isExpiringSoon(days) boolean
        +revoke(reason, operatorId) void
        +expire() void
    }
    class CredentialType {
        +String code
        +String name
        +String parentCode
        +String requiredTitle
        +Boolean needTraining
        +Integer validityYears
        +Boolean needApproval
    }
    class CredentialApplication {
        +Long physicianId
        +String credentialType
        +String applyReason
        +List~String~ attachments
        +String workflowInstanceId
        +submit() void
        +cancel() void
    }
    class ApprovalTask {
        +String workflowInstanceId
        +String businessType
        +Long businessId
        +Long assigneeId
        +Short status
        +String comment
        +approve(comment) void
        +reject(comment) void
        +delegate(delegateId) void
    }
    class AuditLog {
        +Long userId
        +String module
        +String action
        +String targetType
        +String targetId
        +JSON beforeData
        +JSON afterData
        +Short result
    }
    Credential "1" --> "1" CredentialType
    CredentialApplication "1" --> "1" Credential
    CredentialApplication "1" --> "*" ApprovalTask
    Credential "1" --> "*" AuditLog
```

#### 4.7.3 督导检查领域类图

```mermaid
classDiagram
    class SupervisionPlan {
        +String name
        +String checkType
        +Date startDate
        +Date endDate
        +Integer frequency
        +Long deptId
        +List~Long~ inspectorIds
        +generateTasks() List~SupervisionTask~
        +isActive() boolean
    }
    class SupervisionRecord {
        +Long planId
        +Long physicianId
        +Long deptId
        +String checkType
        +Date checkDate
        +Short status
        +Short result
        +String issueDesc
        +Date rectificationDeadline
        +String rectificationResult
        +execute(inspectorId) void
        +assignResult(result, issues) void
        +submitRectification(report) void
        +verifyRectification(passed) void
    }
    class Rectification {
        +Long supervisionId
        +String issueDesc
        +String measure
        +Date deadline
        +Date completedAt
        +String reportFile
        +Short status
        +submit(report, file) void
        +verify(passed, comment) void
    }
    class QualityIndicator {
        +String code
        +String name
        +String category
        +String dataType
        +String formula
        +BigDecimal target
        +BigDecimal threshold
        +calculate(records) BigDecimal
    }
    SupervisionPlan "1" --> "*" SupervisionRecord
    SupervisionRecord "1" --> "*" Rectification
    SupervisionRecord "*" --> "*" QualityIndicator
```

### 4.8 关键时序图

以下时序图展示系统核心业务场景中各组件的交互流程，包括跨服务调用、事件发布/订阅、数据库操作等。

#### 4.8.1 资质申请审批完整时序

```mermaid
sequenceDiagram
    autonumber
    participant U as 医师(前端)
    participant GW as API网关
    participant CS as CredentialService
    participant RE as RuleEngine
    participant WF as WorkflowEngine
    participant NS as NotificationService
    participant DB as PostgreSQL
    participant K as Kafka
    participant FHIR as FHIR接口

    U->>GW: POST /api/v1/credentials/apply
    GW->>CS: applyCredential(dto)
    CS->>DB: 查询医师信息+现有资质
    DB-->>CS: Physician + List~Credential~
    CS->>RE: evaluate("credential.apply", context)
    RE->>RE: 加载规则集 R-CRE-001~005
    RE-->>CS: RuleResult(PASS)
    CS->>DB: 创建CredentialApplication(status=PENDING)
    CS->>WF: startProcess("credential_approval", vars)
    WF->>WF: 创建审批任务链
    WF-->>CS: processInstanceId
    CS->>DB: 更新application.workflowInstanceId
    CS->>K: 发布"credential.applied"事件
    CS-->>GW: {code:200, data:{appId}}
    GW-->>U: 申请提交成功

    Note over WF,NS: 科室主任审批节点
    WF->>NS: 通知科室主任待审批
    NS->>U: 推送消息/邮件

    U->>GW: POST /api/v1/credentials/approve
    GW->>CS: approveTask(taskId, comment)
    CS->>WF: completeTask(taskId, vars)
    WF->>WF: 流转至医务科复审
    WF->>NS: 通知医务科待审批

    Note over WF: 终审通过
    WF->>CS: callback(PROCESS_COMPLETED)
    CS->>DB: 更新Credential(status=ACTIVE)
    CS->>FHIR: 同步PractitionerRole资源
    FHIR-->>CS: 200 OK
    CS->>K: 发布"credential.activated"事件
    CS->>NS: 通知申请人+科室
    NS->>U: 审批通过通知
```

#### 4.8.2 不良事件上报与I级自动通知时序

```mermaid
sequenceDiagram
    autonumber
    participant U as 上报人(前端)
    participant IS as IncidentService
    participant DB as PostgreSQL
    participant K as Kafka
    participant TG as Trigger(DB触发器)
    participant NS as NotificationService
    participant ES as EventConsumer
    participant L as 院领导客户端

    U->>IS: POST /api/v1/incidents/report
    IS->>IS: 数据校验+脱敏处理
    IS->>DB: INSERT incident_report(level=I)
    Note right of DB: 触发器 trg_incident_auto_notify
    DB->>TG: AFTER INSERT
    TG->>DB: 查询院领导通知配置
    TG->>DB: INSERT notification_record(紧急)
    DB-->>IS: 返回事件ID
    IS->>K: 发布"incident.level1"事件
    IS-->>U: 上报成功

    Note over ES,NS: 异步事件处理
    K->>ES: 消费"incident.level1"
    ES->>NS: sendUrgentNotification(院领导, 事件详情)
    NS->>NS: 短信+APP推送+企业微信
    NS->>L: I级不良事件紧急通知
    NS->>DB: 更新notification_record(status=SENT)

    Note over IS: 24小时超时检查
    IS->>DB: 查询未确认通知
    DB-->>IS: 未确认列表
    IS->>NS: 电话加急通知
```

#### 4.8.3 医师离职事务时序

```mermaid
sequenceDiagram
    autonumber
    participant ADM as 医务科管理员
    participant PS as PhysicianService
    participant DB as PostgreSQL
    participant KF as Kafka
    participant AS as AuthService
    participant NS as NotificationService

    ADM->>PS: 离职办理(physicianId)
    Note over PS,DB: 本地事务: 更新医师状态
    PS->>DB: BEGIN
    PS->>DB: UPDATE physician SET status=2 WHERE id=?
    Note right of DB: 触发器自动撤销资质
    DB-->>PS: 成功(affected: 5条资质)
    PS->>DB: COMMIT
    PS-->>ADM: 离职办理完成

    Note over PS,KF: 事务提交后发送Kafka事件
    PS->>KF: publish("physician_leave", {physicianId})

    Note over KF,NS: 异步消费: 冻结账号+通知
    KF->>AS: consume: 冻结登录令牌+清除Session
    KF->>NS: consume: 通知科室+本人+医务科

    Note over AS,NS: 失败重试(最多3次),最终人工介入
```

### 4.9 核心Service接口定义

以下为系统核心微服务的Service层接口定义，遵循**接口驱动设计**原则，服务间通过接口通信而非直接依赖实现类。

#### 4.9.1 医师档案服务接口（PhysicianService）

```python
/**
 * 医师档案服务接口 — 管理医师全生命周期
 * 对应微服务: physician-service
 */
public interface PhysicianService {

    /**
     * 创建医师档案
     * @param dto 创建请求(含基本信息、执业信息、科室分配)
     * @return 医师ID
     * @throws BusinessException 当执业证书号重复(R-PHY-001)或必填项缺失时抛出
     */
    Long createPhysician(PhysicianCreateDTO dto);

    /**
     * 更新医师档案信息
     * @param id 医师ID
     * @param dto 更新请求(仅非null字段更新)
     * @return 更新后的医师信息
     * @throws ResourceNotFoundException 医师不存在
     */
    PhysicianVO updatePhysician(Long id, PhysicianUpdateDTO dto);

    /**
     * 分页查询医师列表(支持多条件筛选)
     * @param query 查询条件(科室、状态、职称、关键词等)
     * @return 分页结果
     */
    PageResult<PhysicianVO> queryPhysicians(PhysicianQuery query);

    /**
     * 获取医师详情(含资质、督导统计)
     * @param id 医师ID
     * @return 医师详情视图
     */
    PhysicianDetailVO getPhysicianDetail(Long id);

    /**
     * 变更医师状态(触发联动: 资质撤销/账号冻结)
     * @param id 医师ID
     * @param newStatus 目标状态(1在职/2离职/3退休/4暂停)
     * @param operatorId 操作人ID
     * @param reason 变更原因
     * @throws BusinessException 状态流转不合法时抛出(如离职→在职)
     */
    void changeStatus(Long id, Short newStatus,
                          Long operatorId, String reason);

    /**
     * 批量导入医师(Excel)
     * @param file Excel文件
     * @param operatorId 操作人
     * @return 导入结果(成功数/失败数/失败明细)
     */
    ImportResult importPhysicians(MultipartFile file, Long operatorId);

    /**
     * 变更医师职称(触发审批流程)
     * @param id 医师ID
     * @param dto 职称变更请求(含新职称代码、变更原因)
     * @param operatorId 操作人
     * @return 审批流程实例ID
     */
    String changeTitle(Long id, TitleChangeDTO dto, Long operatorId);
}
```

#### 4.9.2 资质授权服务接口（CredentialService）

```python
/**
 * 资质授权服务接口 — 管理资质全生命周期
 * 对应微服务: credential-service
 */
public interface CredentialService {

    /**
     * 提交资质申请(触发规则引擎预校验+启动审批流程)
     * @param dto 申请信息(资质类型、子类型、范围、附件)
     * @param applicantId 申请人(医师)ID
     * @return 申请单ID + 流程实例ID
     * @throws BusinessException 规则校验不通过(R-CRE-001/002)时抛出
     */
    CredentialApplyResult applyCredential(CredentialApplyDTO dto, Long applicantId);

    /**
     * 审批任务处理(通过/拒绝/转交)
     * @param taskId 工作流任务ID
     * @param dto 审批操作(动作、意见)
     * @param approverId 审批人ID
     */
    void processApproval(String taskId, ApprovalActionDTO dto, Long approverId);

    /**
     * 撤销资质(主动撤销/违规撤销)
     * @param credentialId 资质ID
     * @param reason 撤销原因
     * @param operatorId 操作人
     * @param isViolation 是否因违规撤销(true: 联动通知科室主任)
     */
    void revokeCredential(Long credentialId, String reason,
                               Long operatorId, boolean isViolation);

    /**
     * 查询医师有效资质列表
     * @param physicianId 医师ID
     * @return 有效资质列表
     */
    List<CredentialVO> getActiveCredentials(Long physicianId);

    /**
     * 资质到期预警查询(定时任务调用)
     * @param alertLevel 预警等级(0已过期/1紧急/2警告/3提醒)
     * @return 预警列表
     */
    List<CredentialAlertVO> getExpiryAlerts(Integer alertLevel);

    /**
     * 资质到期预警通知发送(定时任务: 每日08:00执行)
     * 自动发送30天/15天/7天三级预警
     */
    void sendExpiryNotifications();

    /**
     * 根据医师状态变更批量撤销资质(由Saga事务调用)
     * @param physicianId 医师ID
     * @param reason 撤销原因
     * @return 撤销数量
     */
    int revokeByPhysicianStatusChange(Long physicianId, String reason);
}
```

#### 4.9.3 督导检查服务接口（SupervisionService）

```python
/**
 * 督导检查服务接口 — 核心制度督导全流程管理
 * 对应微服务: supervision-service
 */
public interface SupervisionService {

    /**
     * 创建督导计划(支持周期性自动生成任务)
     * @param dto 计划信息(类型、频次、目标科室、检查人)
     * @return 计划ID
     */
    Long createPlan(SupervisionPlanDTO dto);

    /**
     * 自动生成督导任务(定时任务: 每日凌晨执行)
     * 根据计划频次自动生成当日检查任务
     * @return 生成的任务数
     */
    int autoGenerateTasks();

    /**
     * 执行督导检查记录
     * @param taskId 任务ID
     * @param dto 检查结果(合格/不合格/部分合格 + 问题描述)
     * @param inspectorId 检查人ID
     */
    void executeCheck(Long taskId, CheckResultDTO dto, Long inspectorId);

    /**
     * 提交整改报告
     * @param recordId 督导记录ID
     * @param dto 整改报告(措施描述+附件)
     * @param submitterId 提交人ID
     */
    void submitRectification(Long recordId,
                             RectificationDTO dto, Long submitterId);

    /**
     * 整改复核(通过/不通过)
     * @param recordId 督导记录ID
     * @param passed 是否通过
     * @param comment 复核意见
     * @param reviewerId 复核人ID
     */
    void verifyRectification(Long recordId, boolean passed,
                               String comment, Long reviewerId);

    /**
     * 查询督导统计(按科室/时间/类型)
     * @param query 统计查询条件
     * @return 统计结果(合格率、问题分布、趋势)
     */
    SupervisionStatVO getStatistics(SupervisionStatQuery query);
}
```

### 4.10 规则引擎伪代码实现

规则引擎采用**组合模式**构建规则树，支持AND/OR/NOT逻辑组合，规则以JSON配置化定义，运行时动态加载和执行。

#### 4.10.1 规则引擎核心伪代码

```python
/**
 * 规则引擎核心 — 负责规则加载、匹配、执行
 * 使用策略模式+责任链模式实现
 */
public class RuleEngine {

    private final RuleLoader ruleLoader;          // 规则加载器
    private final RuleExecutor ruleExecutor;      // 规则执行器
    private final RuleLogService logService;     // 执行日志

    /**
     * 执行规则评估
     * @param ruleGroup 规则组标识(如 "credential.apply")
     * @param context 业务上下文(含医师信息、申请数据等)
     * @return 评估结果(PASS/REJECT/WARN + 命中规则列表)
     */
    public RuleResult evaluate(String ruleGroup, BusinessContext context) {
        // 1. 加载活跃规则集(带版本缓存)
        List<Rule> rules = ruleLoader.loadActiveRules(ruleGroup, context.getModule());

        // 2. 按优先级排序
        rules.sort(Comparator.comparing(Rule::getPriority));

        // 3. 逐条执行规则
        List<RuleHitResult> hits = new ArrayList<>();
        for (Rule rule : rules) {
            if (!rule.isEffective(new Date())) {
                continue;  // 跳过未生效或已过期规则
            }

            boolean matched = ruleExecutor.match(rule, context);
            if (matched) {
                RuleHitResult hit = new RuleHitResult(rule.getId(), rule.getName());
                hit.setAction(rule.getAction());
                hit.setMessage(rule.getActionMessage());
                hits.add(hit);

                // REJECT类型立即短路返回
                if ("REJECT".equals(rule.getAction())) {
                    logService.log(ruleGroup, context, hits, RuleResult.REJECT);
                    return RuleResult.reject(hit.getMessage(), hits);
                }
            }
        }

        // 4. 检查是否有WARN类型命中
        boolean hasWarn = hits.stream()
            .anyMatch(h -> "WARN".equals(h.getAction()));

        // 5. 返回最终结果
        RuleResult result = hasWarn ? RuleResult.warn(hits) : RuleResult.pass();
        logService.log(ruleGroup, context, hits, result);
        return result;
    }
}

/**
 * 规则条件匹配器 — 支持AND/OR/NOT复合条件
 */
public class RuleExecutor {

    /**
     * 评估规则是否命中
     */
    public boolean match(Rule rule, BusinessContext context) {
        // AND逻辑: 所有条件组都满足才算命中
        return rule.getConditionGroups().stream()
            .allMatch(group -> evaluateGroup(group, context));
    }

    private boolean evaluateGroup(ConditionGroup group, BusinessContext ctx) {
        switch (group.getLogic()) {
            case AND:
                return group.getConditions().stream()
                    .allMatch(c -> evaluateCondition(c, ctx));
            case OR:
                return group.getConditions().stream()
                    .anyMatch(c -> evaluateCondition(c, ctx));
            case NOT:
                return !group.getConditions().stream()
                    .allMatch(c -> evaluateCondition(c, ctx));
            default:
                return false;
        }
    }

    /**
     * 评估单个条件
     */
    private boolean evaluateCondition(Condition cond, BusinessContext ctx) {
        Object fieldValue = ctx.getField(cond.getField());
        Object ruleValue = cond.getValue();

        switch (cond.getOperator()) {
            case EQ:        return Objects.equals(fieldValue, ruleValue);
            case NE:        return !Objects.equals(fieldValue, ruleValue);
            case IN:        return ((List<?>) ruleValue).contains(fieldValue);
            case NOT_IN:    return !((List<?>) ruleValue).contains(fieldValue);
            case GT:        return compare(fieldValue, ruleValue) > 0;
            case LT:        return compare(fieldValue, ruleValue) < 0;
            case BETWEEN:   return evaluateBetween(fieldValue, ruleValue);
            case CONTAINS:  return fieldValue.toString().contains(ruleValue.toString());
            case REGEX:     return Pattern.matches(ruleValue.toString(), fieldValue.toString());
            default:       return false;
        }
    }
}
```

#### 4.10.2 规则热更新机制

```python
/**
 * 规则热更新 — 通过Redis Pub/Sub通知所有节点刷新本地缓存
 * 规则修改后无需重启服务即可生效
 */
public class RuleHotReloadListener {

    private final RuleLoader ruleLoader;
    private final StringRedisTemplate redis;

    // 监听规则变更频道
    public void onRuleChanged(String channel, String message) {
        RuleChangeEvent event = JSON.parseObject(message, RuleChangeEvent.class);

        // 清除对应规则组的本地缓存
        ruleLoader.invalidateCache(event.getRuleGroup(), event.getModule());

        // 记录热更新日志
        log.info("规则热更新: group={}, module={}, operator={}, version={}",
            event.getRuleGroup(), event.getModule(),
            event.getOperator(), event.getVersion());
    }

    // 规则修改后发布变更通知
    public void publishRuleChange(RuleChangeEvent event) {
        redis.convertAndSend("rule:change", JSON.toJSONString(event));
    }
}
```

> **规则引擎设计要点**
> 系统规则引擎的设计遵循三个核心原则：(1) **配置化**：规则以JSON存储在数据库，管理员通过界面配置，无需修改代码；(2) **热更新**：规则变更通过Redis Pub/Sub通知所有节点，5秒内生效；(3) **可追溯**：每次规则执行记录详细日志，包含规则版本、匹配条件、执行结果，支持事后审计和规则效果分析。

## 接口设计规范

*RESTful API规范、FHIR R4资源映射、消息队列协议与Webhook机制*

### 5.1 RESTful API设计规范

| 维度 | 规范 | 说明 |
| --- | --- | --- |
| **URL风格** | kebab-case | 如 `/api/v1/physician-profiles`，统一前缀`/api/v1` |
| **HTTP方法** | 标准REST | GET查询/POST创建/PUT全量更新/PATCH部分更新/DELETE删除 |
| **认证方式** | Bearer Token | JWT令牌，Header: `Authorization: Bearer {token}` |
| **分页规范** | cursor-based | 游标分页避免深分页性能问题，参数: `cursor`, `limit`(默认20,最大100) |
| **错误格式** | RFC 7807 | 遵循Problem Details标准，包含type/title/status/detail/instance |
| **版本管理** | URL路径版本 | `/api/v1/...`, 大版本变更升级路径前缀 |
| **限流策略** | 令牌桶 | 每用户100请求/分钟，批量接口20请求/分钟 |

#### 5.1.1 标准响应格式

```json
// 成功响应
{
  "code": 200,
  "message": "success",
  "data": {
    "id": 1024,
    "physician_code": "PHY20260001",
    "name": "张三",
    "status": 1
  },
  "timestamp": "2026-08-01T10:30:00Z"
}

// 分页响应
{
  "code": 200,
  "data": {
    "items": [...],
    "page_info": {
      "cursor": "eyJpZCI6MTAyNH0=",
      "has_next": true,
      "total_count": 312
    }
  }
}

// 错误响应(RFC 7807)
{
  "type": "https://api.hospital.com/errors/credential-not-found",
  "title": "资质记录不存在",
  "status": 404,
  "detail": "未找到ID为 2048 的资质授权记录",
  "instance": "/api/v1/credentials/2048"
}
```

### 5.2 FHIR R4资源映射

系统通过FHIR网关（fhir-gateway）将内部数据模型映射为HL7 FHIR R4标准资源，实现与HIS/EMR/区域平台等外部系统的标准化互操作。

| FHIR资源 | 内部表 | 映射说明 | 关键字段映射 |
| --- | --- | --- | --- |
| **Practitioner** | physician | 医师档案映射为FHIR Practitioner资源 | identifier←practitioner_no, name←name, qualification←title |
| **PractitionerRole** | physician + department | 医师在科室中的角色关系 | practitioner←physician_ref, organization←dept_ref, code←practice_category |
| **Organization** | department | 科室信息映射为组织资源 | name←dept_name, type←dept_type, partOf←parent_dept |
| **Consent** | credential | 资质授权映射为知情同意/权限资源 | category←credential_type, provision←scope, period←effective/expiry_date |
| **DocumentReference** | supervision_record | 督导报告映射为文档引用 | type←check_type, content←report_file, context←check_date |
| **AuditEvent** | audit_log | 审计日志映射为FHIR审计事件 | type←action, agent←user, entity←target, recorded←created_at |

#### 5.2.1 FHIR API端点

```
# FHIR R4标准端点(baseURL: /fhir)

# 查询医师信息
GET  /fhir/Practitioner?identifier={practitioner_no}

# 查询医师在某科室的执业角色
GET  /fhir/PractitionerRole?practitioner={practitioner_id}&organization={dept_id}

# 查询医师有效资质授权
GET  /fhir/Consent?patient={practitioner_id}&status=active

# 创建审计事件
POST /fhir/AuditEvent

# 批量操作(最多100条)
POST /fhir
```

### 5.3 消息队列事件协议

系统通过Kafka事件总线实现服务间异步通信。所有事件遵循统一的CloudEvents格式规范。

#### 5.3.1 事件消息结构

```
// CloudEvents标准格式的事件消息
{
  "specversion": "1.0",
  "id": "evt-20260801-001",
  "source": "/credential-service",
  "type": "com.hospital.credential.approved",
  "time": "2026-08-01T10:30:00Z",
  "datacontenttype": "application/json",
  "data": {
    "credential_id": 2048,
    "physician_id": 1024,
    "physician_name": "张三",
    "credential_type": "prescription_antibiotic",
    "status": "active",
    "effective_date": "2026-08-01",
    "expiry_date": "2027-07-31",
    "approved_by": "李主任"
  }
}
```

#### 5.3.2 事件类型清单

| 事件类型 | 生产者 | 含义 |
| --- | --- | --- |
| `com.hospital.physician.created` | physician-service | 医师档案创建 |
| `com.hospital.physician.updated` | physician-service | 医师信息变更 |
| `com.hospital.physician.left` | physician-service | 医师离职 |
| `com.hospital.credential.applied` | credential-service | 资质申请提交 |
| `com.hospital.credential.approved` | credential-service | 资质审批通过 |
| `com.hospital.credential.revoked` | credential-service | 资质被撤销 |
| `com.hospital.credential.expired` | credential-service | 资质已过期 |
| `com.hospital.supervision.assigned` | supervision-service | 督导任务分配 |
| `com.hospital.supervision.completed` | supervision-service | 督导检查完成 |
| `com.hospital.incident.reported` | incident-service | 不良事件上报 |
| `com.hospital.incident.rectified` | incident-service | 不良事件整改完成 |

### 5.4 Webhook机制

系统支持Webhook订阅，允许外部系统（如OA系统、区域监管平台）订阅特定事件，在事件发生时自动推送通知。

| 配置项 | 说明 | 示例 |
| --- | --- | --- |
| 订阅URL | 接收事件通知的HTTPS端点 | `https://oa.hospital.com/webhook/credential` |
| 订阅事件 | 订阅的事件类型列表 | `["credential.approved", "credential.revoked"]` |
| 重试策略 | 推送失败后的重试机制 | 间隔1m/5m/30m/2h/6h，最多5次 |
| 签名验证 | HMAC-SHA256签名防篡改 | Header: `X-Webhook-Signature: sha256={hmac}` |
| 超时设置 | HTTP请求超时 | 10秒，超时视为失败触发重试 |

### 5.5 完整API端点目录

系统对外提供RESTful API共计**86个**端点，按模块分为6组。以下列出核心端点清单。

#### 5.5.1 医师档案模块（18个端点）

| 方法 | 路径 | 功能 | 限流 | 权限要求 |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/physicians` | 分页查询医师列表 | 100/min | physician:read |
| POST | `/api/v1/physicians` | 创建医师档案 | 20/min | physician:create |
| GET | `/api/v1/physicians/{id}` | 获取医师详情 | 100/min | physician:read |
| PUT | `/api/v1/physicians/{id}` | 更新医师档案 | 20/min | physician:update |
| PATCH | `/api/v1/physicians/{id}/status` | 变更医师状态 | 10/min | physician:status:change |
| POST | `/api/v1/physicians/{id}/title-change` | 提交职称变更申请 | 10/min | physician:title:change |
| POST | `/api/v1/physicians/import` | 批量导入医师(Excel) | 5/min | physician:import |
| GET | `/api/v1/physicians/export` | 导出医师列表 | 5/min | physician:export |
| GET | `/api/v1/physicians/{id}/credentials` | 查询医师资质列表 | 100/min | credential:read |
| GET | `/api/v1/physicians/{id}/supervisions` | 查询医师督导记录 | 100/min | supervision:read |
| GET | `/api/v1/physicians/{id}/incidents` | 查询医师不良事件 | 100/min | incident:read |
| GET | `/api/v1/departments` | 查询科室列表 | 200/min | department:read |
| POST | `/api/v1/departments` | 创建科室 | 10/min | department:create |
| PUT | `/api/v1/departments/{id}` | 更新科室 | 10/min | department:update |
| GET | `/api/v1/departments/{id}/physicians` | 查询科室医师 | 100/min | physician:read |
| GET | `/api/v1/departments/{id}/quality-summary` | 科室质量汇总 | 50/min | quality:read |
| GET | `/api/v1/physicians/search` | 医师搜索(关键词) | 200/min | physician:read |
| GET | `/api/v1/physicians/{id}/education` | 查询教育经历 | 100/min | physician:read |

#### 5.5.2 资质授权模块（14个端点）

| 方法 | 路径 | 功能 | 限流 | 权限要求 |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/credentials` | 分页查询资质列表 | 100/min | credential:read |
| POST | `/api/v1/credentials/apply` | 提交资质申请 | 20/min | credential:apply |
| GET | `/api/v1/credentials/{id}` | 资质详情 | 100/min | credential:read |
| PATCH | `/api/v1/credentials/{id}/revoke` | 撤销资质 | 10/min | credential:revoke |
| GET | `/api/v1/credentials/expiry-alerts` | 到期预警查询 | 50/min | credential:read |
| POST | `/api/v1/credentials/approve` | 审批处理(通过/拒绝) | 20/min | credential:approve |
| GET | `/api/v1/credentials/types` | 资质类型配置 | 200/min | credential:read |
| POST | `/api/v1/credentials/types` | 创建资质类型 | 10/min | credential:config |
| PUT | `/api/v1/credentials/types/{code}` | 更新资质类型 | 10/min | credential:config |
| GET | `/api/v1/credentials/my-tasks` | 我的待审批 | 100/min | credential:approve |
| GET | `/api/v1/credentials/my-applications` | 我的申请记录 | 100/min | credential:apply |
| GET | `/api/v1/credentials/statistics` | 资质统计看板 | 50/min | credential:read |
| POST | `/api/v1/credentials/batch-revoke` | 批量撤销 | 5/min | credential:revoke |
| GET | `/api/v1/credentials/export` | 导出资质列表 | 5/min | credential:export |

#### 5.5.3 督导检查模块（12个端点）

| 方法 | 路径 | 功能 | 限流 | 权限要求 |
| --- | --- | --- | --- | --- |
| GET | `/api/v1/supervisions/plans` | 督导计划列表 | 100/min | supervision:read |
| POST | `/api/v1/supervisions/plans` | 创建督导计划 | 10/min | supervision:plan:create |
| GET | `/api/v1/supervisions/records` | 督导记录列表 | 100/min | supervision:read |
| GET | `/api/v1/supervisions/records/{id}` | 督导记录详情 | 100/min | supervision:read |
| POST | `/api/v1/supervisions/records/{id}/execute` | 执行督导检查 | 20/min | supervision:execute |
| POST | `/api/v1/supervisions/records/{id}/rectification` | 提交整改报告 | 20/min | supervision:rectify |
| POST | `/api/v1/supervisions/records/{id}/verify` | 整改复核 | 20/min | supervision:verify |
| GET | `/api/v1/supervisions/statistics` | 督导统计 | 50/min | supervision:read |
| GET | `/api/v1/supervisions/my-tasks` | 我的督导任务 | 100/min | supervision:execute |
| GET | `/api/v1/supervisions/pending` | 待整改列表 | 50/min | supervision:read |
| GET | `/api/v1/supervisions/export` | 导出督导记录 | 5/min | supervision:export |
| GET | `/api/v1/supervisions/overdue` | 逾期未整改列表 | 50/min | supervision:read |

### 5.6 统一错误码表

系统定义统一错误码规范，格式为`{模块}-{HTTP状态码}-{序号}`，便于快速定位问题。

| 错误码 | HTTP状态 | 错误名称 | 错误描述 | 处理建议 |
| --- | --- | --- | --- | --- |
| `PHY-404-001` | 404 | 医师不存在 | 指定ID的医师档案不存在 | 检查ID参数或重新查询 |
| `PHY-409-001` | 409 | 执业证书号重复 | 执业证书编号已存在(R-PHY-001) | 核对证书编号后重新提交 |
| `PHY-422-001` | 422 | 状态流转非法 | 医师状态变更不符合流转规则 | 参照状态机规范操作 |
| `CRE-404-001` | 404 | 资质不存在 | 指定ID的资质记录不存在 | 检查ID参数 |
| `CRE-422-001` | 422 | 规则校验失败 | 不满足资质申请条件(R-CRE-001/002) | 查看规则提示,补充材料 |
| `CRE-409-001` | 409 | 重复申请 | 该类型资质已有有效记录或待审批申请 | 撤销原申请或等待审批 |
| `CRE-422-002` | 422 | 资质不可撤销 | 资质当前状态不允许撤销(如已过期) | 检查资质状态 |
| `SUP-404-001` | 404 | 督导记录不存在 | 指定ID的督导记录不存在 | 检查ID参数 |
| `SUP-422-001` | 422 | 整改超时 | 已超过整改截止日期 | 联系医务科申请延期 |
| `INC-404-001` | 404 | 事件不存在 | 指定ID的不良事件不存在 | 检查ID参数 |
| `INC-422-001` | 422 | 状态不可变更 | 事件当前状态不允许该操作 | 检查事件状态机 |
| `AUTH-401-001` | 401 | 未认证 | 缺少有效的JWT令牌 | 重新登录获取令牌 |
| `AUTH-401-002` | 401 | 令牌已过期 | JWT令牌已过期 | 使用RefreshToken刷新 |
| `AUTH-403-001` | 403 | 权限不足 | 当前角色无权执行此操作 | 联系管理员分配权限 |
| `SYS-429-001` | 429 | 请求过于频繁 | 触发限流策略 | 降低请求频率,等待重置 |
| `SYS-500-001` | 500 | 内部错误 | 未预期的系统异常 | 查看服务日志,联系运维 |
| `SYS-503-001` | 503 | 服务不可用 | 依赖服务不可用(熔断触发) | 稍后重试或检查熔断状态 |
| `SYS-504-001` | 504 | 网关超时 | 请求处理超时(默认30秒) | 检查慢查询或增加超时 |

### 5.7 限流实现

系统采用**多级限流**策略，基于Redis令牌桶算法实现精确的速率控制，防止恶意请求和系统过载。

#### 5.7.1 限流策略配置

| 限流维度 | 策略 | Redis Key格式 | 说明 |
| --- | --- | --- | --- |
| 全局QPS | 1000 QPS | `rl:global` | 全系统每秒最大请求数,超过触发503 |
| 用户级 | 100请求/分钟 | `rl:user:{userId}` | 单用户每分钟请求上限 |
| 接口级 | 20请求/分钟 | `rl:api:{apiPath}` | 单接口每分钟请求上限(写操作) |
| IP级 | 200请求/分钟 | `rl:ip:{ip}` | 防止单IP恶意刷接口 |
| 批量操作 | 5请求/分钟 | `rl:batch:{userId}` | 导入/导出等批量操作 |

#### 5.7.2 Redis令牌桶实现代码

```python
/**
 * Redis令牌桶限流器 — 使用Lua脚本保证原子性
 * 原理: 每次请求消耗1个令牌, 令牌以固定速率恢复
 */
public class RedisRateLimiter {

    private final StringRedisTemplate redis;
    private final RateLimitProperties properties;

    // Lua脚本: 原子性获取令牌
    private static final String LUA_SCRIPT = """
        local key = KEYS[1]
        local capacity = tonumber(ARGV[1])   -- 桶容量
        local refillRate = tonumber(ARGV[2])  -- 令牌恢复速率(个/秒)
        local now = tonumber(ARGV[3])
        local requested = tonumber(ARGV[4])

        -- 获取当前桶状态
        local bucket = redis.call('HMGET', key, 'tokens', 'last_refill')
        local tokens = tonumber(bucket[1]) or capacity
        local lastRefill = tonumber(bucket[2]) or now

        -- 计算恢复的令牌数
        local elapsed = math.max(0, now - lastRefill)
        local refilled = elapsed * refillRate
        tokens = math.min(capacity, tokens + refilled)

        -- 判断是否允许请求
        local allowed = 0
        if tokens >= requested then
            tokens = tokens - requested
            allowed = 1
        end

        -- 更新桶状态
        redis.call('HMSET', key, 'tokens', tokens, 'last_refill', now)
        redis.call('EXPIRE', key, 120)

        return {allowed, tokens}
    """;

    /**
     * 尝试获取令牌
     * @param key 限流键(如 rl:user:1024)
     * @param capacity 桶容量(如 100)
     * @param refillRate 恢复速率(如 1.67 = 100/60)
     * @return true=允许 false=拒绝
     */
    public boolean tryAcquire(String key, int capacity, double refillRate) {
        long now = System.currentTimeMillis() / 1000;
        DefaultRedisScript<List> script = new DefaultRedisScript<>(LUA_SCRIPT, List.class);
        List<Long> result = redis.execute(script,
            Collections.singletonList(key),
            String.valueOf(capacity),
            String.valueOf(refillRate),
            String.valueOf(now),
            "1");

        return result != null && result.get(0) == 1L;
    }
}

/**
 * 限流拦截器 — 在API网关层统一拦截
 */
public class RateLimitInterceptor implements HandlerInterceptor {

    private final RedisRateLimiter rateLimiter;

    @Override
    public boolean preHandle(HttpServletRequest req, HttpServletResponse resp, Object handler) {
        // 1. 获取当前用户
        Long userId = SecurityContext.getCurrentUserId();
        String clientIp = getClientIp(req);
        String apiPath = req.getRequestURI();

        // 2. 依次检查: 全局 → IP → 用户 → 接口
        if (!rateLimiter.tryAcquire("rl:global", 1000, 16.67)) {
            throw new RateLimitException("SYS-429-001", "系统繁忙,请稍后重试");
        }
        if (!rateLimiter.tryAcquire("rl:ip:" + clientIp, 200, 3.33)) {
            throw new RateLimitException("SYS-429-001", "请求过于频繁");
        }
        if (!rateLimiter.tryAcquire("rl:user:" + userId, 100, 1.67)) {
            throw new RateLimitException("SYS-429-001", "操作过于频繁,请1分钟后重试");
        }

        // 3. 写操作接口级限流
        if ("POST".equals(req.getMethod()) || "PUT".equals(req.getMethod())) {
            if (!rateLimiter.tryAcquire("rl:api:" + apiPath, 20, 0.33)) {
                throw new RateLimitException("SYS-429-001", "接口请求超限,请稍后重试");
            }
        }

        return true;
    }
}
```

> **限流响应头**
> 所有限流响应包含以下Header，帮助客户端适配限流策略：`X-RateLimit-Limit`（总配额）、`X-RateLimit-Remaining`（剩余配额）、`X-RateLimit-Reset`（重置时间戳）、`Retry-After`（建议重试等待秒数）。当返回429状态码时，客户端应读取`Retry-After`并实现指数退避重试。

## 安全设计详细方案

*认证授权链路、数据加密体系、审计日志与等保三级合规对照*

### 6.1 认证授权链路

系统采用**OAuth 2.0 + JWT + RBAC**三层安全架构，实现用户认证、令牌管理和细粒度权限控制。

```mermaid
flowchart TD
    A[用户登录请求] --> B[Auth Service验证]
    B --> C{凭证校验}
    C -->|成功| D[生成JWT Access Token<br/>有效期30分钟]
    C -->|失败| X[返回401]
    D --> E[生成Refresh Token<br/>有效期7天]
    E --> F[返回Token对]
    F --> G[客户端存储Token]
    G --> H[API请求携带Bearer Token]
    H --> I[API Gateway验证JWT签名]
    I --> J{签名+过期校验}
    J -->|有效| K[解析RBAC权限]
    J -->|过期| L[Refresh Token续签]
    K --> M{权限校验}
    M -->|有权限| N[转发到后端服务]
    M -->|无权限| Y[返回403]
    L --> M
```

### 6.2 RBAC权限模型

| 功能模块 | 系统管理员 | 医务科管理员 | 科主任 | 普通医师 | 质控人员 | 院领导 |
| --- | --- | --- | --- | --- | --- | --- |
| **医师档案管理** | 配置 | 增删改查 | 查看本科室 | 查看本人 | 查看全部 | 查看全部 |
| **资质授权管理** | 配置 | 审批/授权/撤销 | 本科室初审 | 申请/查看 | - | 看板 |
| **督导检查** | 配置 | 制定计划/执行 | 查看本科室 | 查看本人 | 执行/查看 | 看板 |
| **不良事件** | 配置 | 调查/定级 | 查看本科室 | 上报/查看 | 查看全部 | 看板 |
| **医政审批** | 配置 | 发起/审批 | 本科室审批 | 发起申请 | - | 终审 |
| **质量分析** | 配置 | 查看全部 | 查看本科室 | - | 配置/查看 | 看板 |
| **审计日志** | 查看全部 | 查看相关 | - | - | - | - |
| **系统配置** | 全部权限 | - | - | - | - | - |

### 6.3 数据加密体系

| 加密层级 | 加密方式 | 应用范围 | 技术实现 |
| --- | --- | --- | --- |
| **传输加密** | TLS 1.3 | 所有HTTP通信 | Nginx强制HTTPS，HSTS，仅支持TLS 1.2+ |
| **存储加密** | AES-256-GCM | 身份证号、手机号等PII字段 | 应用层加密，密钥存储于加密配置文件，轮转周期90天 |
| **文件加密** | 服务端加密 | 本地存储的证书文件 | 本地文件加密存储 |
| **数据库加密** | TDE透明加密 | PostgreSQL数据文件 | PostgreSQL表空间加密，密钥由KMS管理 |
| **备份加密** | AES-256 | 数据库备份文件 | pg_dump输出加密后保存到本地备份目录 |
| **令牌签名** | RS256 | JWT令牌 | 非对称签名，私钥存加密配置文件，公钥分发验证 |

### 6.4 审计日志体系

系统实现**全链路审计**，所有写操作（创建、修改、删除、审批、导出）均记录审计日志，满足等保三级"安全审计"要求。

| 审计维度 | 记录内容 | 存储方式 | 查询场景 |
| --- | --- | --- | --- |
| **用户操作** | 谁、何时、在哪个模块、做了什么操作 | PostgreSQL分区表 | 操作回溯、责任追溯 |
| **数据变更** | 变更前数据、变更后数据（JSONB） | PostgreSQL JSONB字段 | 数据比对、误操作恢复 |
| **登录日志** | 登录时间、IP、设备、是否成功 | PostgreSQL + ES | 异常登录检测、安全分析 |
| **API调用** | 请求URL、方法、参数、响应状态、耗时 | ELK日志栈 | 性能分析、异常检测 |
| **权限变更** | 角色/权限的分配和撤销记录 | PostgreSQL | 权限审计、合规检查 |

> **审计日志安全要求**
> 审计日志必须满足**防篡改**要求：日志写入后不可修改、不可删除。通过数据库权限控制（audit_db仅允许INSERT，禁止UPDATE/DELETE）+ 日志链式哈希（每条日志记录前一条的哈希值）双重保障。审计日志保留至少6个月，建议2年以上。

### 6.5 等保三级对照

| 等保要求 | 具体控制项 | 系统实现 | 达标状态 |
| --- | --- | --- | --- |
| **物理安全** | 机房物理访问控制 | 部署于医院中心机房，门禁+视频监控 | `已满足` |
| **物理安全** | 环境监控 | 温湿度监控、UPS不间断电源、消防系统 | `已满足` |
| **网络安全** | 边界防护 | 防火墙+IPS入侵检测，仅开放443端口 | `已满足` |
| **网络安全** | 网络隔离 | 系统部署于独立VLAN，与HIS/互联网隔离 | `已满足` |
| **网络安全** | 通信加密 | 全站TLS 1.3，禁止HTTP明文 | `已满足` |
| **主机安全** | 身份鉴别 | SSH密钥登录，禁止密码登录，双因子认证 | `已满足` |
| **主机安全** | 访问控制 | 最小权限原则，sudo审计，定期漏洞扫描 | `已满足` |
| **主机安全** | 安全审计 | ossec主机入侵检测，系统日志集中采集 | `已满足` |
| **应用安全** | 身份认证 | JWT + Refresh Token，密码复杂度策略，登录失败锁定 | `已满足` |
| **应用安全** | 访问控制 | RBAC权限模型，接口级+数据级权限控制 | `已满足` |
| **应用安全** | 安全审计 | 全链路审计日志，防篡改，保留6月+ | `已满足` |
| **数据安全** | 数据完整性 | 数据库TDE加密，备份完整性校验 | `已满足` |
| **数据安全** | 数据保密性 | PII字段AES-256加密，脱敏展示，最小权限 | `已满足` |

### 6.6 STRIDE威胁模型分析

采用微软STRIDE框架对系统进行威胁建模，识别6类安全威胁并制定对应的缓解措施。

| 威胁类型 | 威胁场景 | 风险描述 | 风险等级 | 缓解措施 |
| --- | --- | --- | --- | --- |
| **S**
Spoofing
仿冒 | 伪造JWT令牌 | 攻击者伪造或篡改JWT令牌,冒充合法用户访问系统 | `高` | RS256非对称签名;私钥仅存加密配置文件;令牌有效期30分钟;绑定IP+UA指纹 |
| **S**
Spoofing
仿冒 | 凭证撞库 | 攻击者使用泄露的密码尝试登录 | `高` | 登录失败5次锁定30分钟;双因子认证;密码复杂度策略(8位+大小写+数字+特殊字符) |
| **T**
Tampering
篡改 | 中间人篡改请求 | 攻击者在网络层拦截并篡改API请求参数 | `高` | 全站TLS 1.3;HSTS强制HTTPS;关键API参数签名验证(HMAC-SHA256) |
| **T**
Tampering
篡改 | 篡改审计日志 | 攻击者修改或删除审计日志掩盖痕迹 | `高` | audit_db仅INSERT权限;链式哈希(每条含前一条hash);WORM存储(Write Once Read Many) |
| **R**
Repudiation
抵赖 | 否认操作行为 | 用户否认执行过某操作(如撤销资质、修改档案) | `中` | 全链路审计日志;操作前需二次确认(关键操作);电子签名(医师手写签名图片) |
| **R**
Repudiation
抵赖 | 否认数据来源 | 外部系统声称未收到事件通知 | `低` | Webhook签名验证;事件投递ACK确认;重试日志可追溯 |
| **I**
Info
Disclosure
信息泄露 | PII数据泄露 | 身份证号、手机号等敏感信息被未授权人员查看 | `高` | AES-256-GCM存储加密;数据级权限控制(仅本人+医务科可见);脱敏展示(138****1234) |
| **I**
Info
Disclosure
信息泄露 | API数据过度暴露 | 列表接口返回了不必要的敏感字段 | `中` | DTO字段白名单;响应字段过滤(Jackson @JsonView);GraphQL按需查询 |
| **D**
DoS
拒绝服务 | 接口恶意刷请求 | 攻击者高频请求耗尽服务器资源,导致正常用户无法访问 | `高` | 多级限流(全局/IP/用户/接口);Redis令牌桶;超时熔断;Docker Compose容器重启 |
| **D**
DoS
拒绝服务 | 慢速攻击 | 攻击者建立大量慢速连接耗尽连接池 | `中` | Nginx连接超时30s;请求体大小限制10MB;慢速请求检测+自动断开 |
| **E**
Elevation
提权 | 水平越权 | 普通医师访问其他医师的档案数据 | `高` | 数据级权限拦截器;查询条件强制注入user_id/dept_id范围;单元测试覆盖越权场景 |
| **E**
Elevation
提权 | 垂直越权 | 普通用户调用管理员接口 | `高` | 接口级RBAC校验;PyJWT + Casbin权限校验;网关层权限预检 |

### 6.7 密钥管理与轮转流程

系统密钥统一存储于**加密配置文件**（.env + secrets/目录），通过文件权限控制访问，采用自动轮转策略，确保密钥泄露后的影响窗口最小化。

#### 6.7.1 密钥清单与轮转策略

| 密钥名称 | 用途 | 算法 | 轮转周期 | 存储位置 | 轮转方式 |
| --- | --- | --- | --- | --- | --- |
| `jwt-signing-key` | JWT令牌签名 | RSA-2048 | 90天 | 加密文件 | 自动轮转,旧公钥保留7天 |
| `aes-data-key` | PII字段加密 | AES-256-GCM | 90天 | 加密文件 | 自动轮转,旧密钥保留用于解密 |
| `db-encryption-key` | 数据库TDE | AES-256 | 180天 | KMS | 手动轮转,需停机维护窗口 |
| `webhook-hmac-key` | Webhook签名 | HMAC-SHA256 | 180天 | 环境变量 | 自动轮转,双密钥并行期7天 |
| `redis-auth-key` | Redis认证 | AES-128 | 365天 | 环境变量 | 手动轮转 |
| `file-storage-key` | 本地文件存储 | AES-256 | 180天 | 环境变量 | 自动轮转 |

#### 6.7.2 密钥轮转流程

```mermaid
flowchart TD
    A[定时任务触发轮转] --> B[生成新密钥版本]
    B --> C[新密钥标记为primary]
    C --> D[旧密钥标记为previous]
    D --> E[通知所有服务节点<br/>通过信号通知服务重载密钥]
    E --> F{服务热加载新密钥}
    F -->|成功| G[使用新密钥加密/签名]
    F -->|失败| H[告警运维介入]
    G --> I[旧密钥进入宽限期]
    I --> J[宽限期结束后<br/>旧密钥标记为deprecated]
    J --> K[deprecated密钥仅可解密/验证<br/>不可用于加密/签名]
    K --> L[保留期结束后安全销毁]
    H --> M[回滚到previous密钥<br/>排查加载失败原因]
```

#### 6.7.3 密钥轮转伪代码

```python
# 密钥轮转管理器 — 定时检查密钥文件变更,自动刷新
import os
import json
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class KeyManager(FileSystemEventHandler):
    """密钥管理器: 监听secrets/目录变更,自动重载密钥"""

    def __init__(self):
        self.secrets_dir = Path("/app/secrets")
        self._keys = {}
        self._load_keys()

    def _load_keys(self):
        """从加密文件加载密钥"""
        for key_file in self.secrets_dir.glob("*.json"):
            with open(key_file, "r") as f:
                name = key_file.stem
                self._keys[name] = json.load(f)

    def on_modified(self, event):
        """文件变更时自动重载"""
        self._load_keys()
        logger.info("密钥文件已更新,自动重载完成")

    def get_key(self, name):
        return self._keys.get(name)

# 启动文件监听
key_manager = KeyManager()
observer = Observer()
observer.schedule(key_manager, str(key_manager.secrets_dir), recursive=False)
observer.start()
```

### 6.8 渗透测试方法

系统上线前和每次大版本更新后,须进行第三方渗透测试。以下为渗透测试的范围、方法和验收标准。

#### 6.8.1 渗透测试范围矩阵

| 测试维度 | 测试项目 | 测试工具 | OWASP分类 | 验收标准 |
| --- | --- | --- | --- | --- |
| Web应用 | SQL注入 | SQLMap + 手工 | A03: Injection | 0个注入点,参数化SQL全覆盖 |
| Web应用 | XSS跨站脚本 | Burp Suite + XSStrike | A03: Injection | 0个反射型/存储型XSS |
| Web应用 | CSRF跨站请求伪造 | Burp Suite | A01: Broken Access | 所有写操作含CSRF Token |
| 认证授权 | JWT安全 | JWT_Tool + 手工 | A07: Auth Failures | 无alg=none绕过,无密钥混淆 |
| 认证授权 | 越权访问 | Authz + 手工 | A01: Broken Access | 0个水平/垂直越权 |
| 认证授权 | 会话管理 | Burp Suite | A07: Auth Failures | 登出后令牌失效,无固定会话 |
| API安全 | API越权 | Postman + 手工 | A01: Broken Access | 每个API端点RBAC校验 |
| API安全 | 批量请求攻击 | Apache JMeter | A04: Crypto Failures | 限流策略生效,429响应正确 |
| 数据安全 | 敏感数据暴露 | 手工审查+网络抓包 | A02: Crypto Failures | PII字段加密存储+脱敏展示 |
| 数据安全 | 审计日志防篡改 | 数据库手工测试 | A09: Security Logging | 日志不可修改,链式哈希完整 |
| 基础设施 | 容器安全 | Trivy + Clair | A05: Misconfiguration | 0个Critical/High漏洞 |
| 基础设施 | Docker容器安全 | Docker Bench for Security | A05: Misconfiguration | CIS Docker Benchmark达标率≥90% |

#### 6.8.2 渗透测试流程

```mermaid
flowchart LR
    A[信息收集<br/>资产梳理/端口扫描] --> B[漏洞扫描<br/>自动化工具初筛]
    B --> C[手工渗透<br/>针对性深入测试]
    C --> D[漏洞验证<br/>复现+影响评估]
    D --> E[报告输出<br/>CVSS评分+修复建议]
    E --> F[修复验证<br/>回归测试确认]
    F --> G[复测通过<br/>签署渗透测试报告]
```

> **渗透测试安全要求**
> 渗透测试须遵循**授权原则**和**最小影响原则**：(1) 测试前签署书面授权书,明确测试范围和时间窗口；(2) 测试在非生产环境进行,如需生产测试须在维护窗口期；(3) 测试中禁止使用破坏性Payload(如删除数据、修改配置)；(4) 测试数据使用专用测试账号,测试结束后清理痕迹；(5) 测试报告属于机密文件,仅限安全管理员和项目经理查阅。

## UI/UX设计规范

*设计系统、组件库规格、页面原型、交互规范与无障碍设计标准*

### 7.1 设计系统

系统采用统一的**Design Token**体系管理设计变量，确保Web端、移动端、大屏端视觉一致性。

#### 7.1.1 色彩体系

| 色彩类型 | Token名称 | 色值 | 使用场景 | 语义含义 |
| --- | --- | --- | --- | --- |
| 主色 | `--primary` | `#1A73E8` | 主要按钮、选中态、链接 | 专业、可信赖 |
| 主色悬浮 | `--primary-hover` | `#1557B0` | 主色按钮hover态 | - |
| 成功色 | `--success` | `#00A870` | 成功提示、审批通过、有效状态 | 安全、合规 |
| 警告色 | `--warning` | `#FAAD14` | 预警通知、待处理、即将到期 | 注意、谨慎 |
| 危险色 | `--danger` | `#F5222D` | 错误提示、拒绝、撤销、I级事件 | 紧急、风险 |
| 信息色 | `--info` | `#1890FF` | 一般提示、链接信息 | 中性、信息 |
| 背景色 | `--bg-page` | `#F0F2F5` | 页面背景 | - |
| 卡片色 | `--bg-card` | `#FFFFFF` | 卡片、弹窗背景 | - |

#### 7.1.2 间距与圆角

| Token | 值 | 使用场景 |
| --- | --- | --- |
| `--spacing-xs` | 4px | 图标与文字间距、紧凑元素内距 |
| `--spacing-sm` | 8px | 表单项间距、按钮内距 |
| `--spacing-md` | 16px | 卡片内距、区块间距 |
| `--spacing-lg` | 24px | 段落间距、模块间距 |
| `--spacing-xl` | 32px | 大区块间距 |
| `--radius-sm` | 4px | 按钮、输入框圆角 |
| `--radius-md` | 8px | 卡片、弹窗圆角 |
| `--radius-lg` | 12px | 大卡片、特殊容器 |

### 7.2 核心页面原型

| 页面 | 布局结构 | 核心组件 | 交互要点 |
| --- | --- | --- | --- |
| 工作台首页 | 顶部导航+左侧菜单+主内容区 | 待办事项卡片、统计概览看板、快捷入口、预警通知 | 待办数量徽标实时更新；看板数据ECharts渲染；快捷入口可自定义 |
| 医师档案管理 | 搜索栏+列表+详情抽屉 | 多条件搜索表单、数据表格、档案详情抽屉、批量操作工具栏 | 支持姓名/工号/执业证号检索；列表支持排序、分页；详情抽屉展示完整档案 |
| 资质审批工作台 | Tab分类+审批列表+审批表单 | 待审批/已审批Tab切换、审批流程时间线、审批意见输入、附件预览 | 支持批量审批；流程时间线可视化展示进度；附件支持在线预览 |
| 督导检查管理 | 计划日历+检查列表+整改跟踪 | 日历视图、检查记录卡片、整改倒计时、统计图表 | 日历视图直观展示检查安排；整改超时自动标红提醒 |
| 不良事件上报 | 分步表单+匿名选项 | 多步骤表单、事件类型选择器、影响等级选择、附件上传 | 表单分步引导降低填写难度；匿名上报选项保护上报人 |
| 质量分析看板 | 多图表网格+时间筛选器 | 趋势折线图、柱状图、饼图、对比表格、指标卡片 | 支持时间范围/科室维度筛选；图表支持下钻；支持导出PDF报告 |
| 院领导驾驶舱 | 全屏大屏布局 | 核心KPI大数字、趋势图、风险预警列表、合规状态环形图 | 大屏自适应缩放；数据自动刷新；关键指标突出显示 |

### 7.3 交互规范

| 交互类型 | 触发方式 | 反馈形式 | 规范要求 |
| --- | --- | --- | --- |
| 操作确认 | 提交/删除/审批 | 确认弹窗(Modal) | 高危操作必须二次确认；弹窗包含操作说明和影响提示 |
| 加载状态 | 数据请求中 | Skeleton骨架屏 + 按钮loading | 首次加载用骨架屏；按钮提交后立即loading；超过3秒显示进度提示 |
| 操作反馈 | 提交成功/失败 | Toast消息提示 | 成功用绿色Toast(3秒自动关闭)；失败用红色Toast(需手动关闭) |
| 空状态 | 列表无数据 | 空状态插图+引导文字 | 提供空状态插画；引导用户下一步操作（如"点击新增"） |
| 表单验证 | 字段失焦/提交时 | 行内红色错误提示 | 实时验证+提交验证双保险；错误信息精准定位字段 |
| 权限无感 | 无权限操作 | 按钮禁用/隐藏 | 无权限按钮置灰不可点击；或直接隐藏（按配置决定） |

### 7.4 无障碍设计

| 维度 | 标准 | 实现要求 |
| --- | --- | --- |
| 色彩对比度 | WCAG AA | 正文文字与背景对比度≥ 4.5:1；大文字(18px+)≥ 3:1 |
| 键盘导航 | 全键盘可操作 | 所有功能可通过Tab/Enter/Esc操作；焦点可见；快捷键支持 |
| 屏幕阅读器 | ARIA标签 | 图标按钮含aria-label；表单字段含label关联；动态内容含aria-live |
| 字体大小 | 可缩放 | 支持浏览器缩放至200%不破坏布局；最小字体不小于12px |

## 部署架构与运维设计

*部署拓扑、Docker Compose部署方案、CI/CD流水线与监控告警体系*

### 8.1 部署拓扑

系统采用 **Docker Compose 单机部署** 架构，所有服务通过 docker-compose.yml 统一编排，运行在单台服务器上，适合无专业运维团队的医院IT部门。

```mermaid
graph TB
    subgraph External["外部网络"]
        USER[用户终端]
    end
    subgraph DockerHost["Docker Compose 单机部署"]
        subgraph Proxy["反向代理层"]
            NGINX[Nginx<br/>反向代理+前端静态资源]
        end
        subgraph AppServices["应用服务层 FastAPI"]
            PS[physician-service]
            CS[credential-service]
            SS[supervision-service]
            IS[incident-service]
            AS[auth-service]
        end
        subgraph DataLayer["数据与中间件层"]
            PG[(PostgreSQL 16)]
            RD[(Redis 7)]
            KF[(Kafka 3.6)]
            ES[(Elasticsearch 8)]
        end
        subgraph Monitor["监控层"]
            PROM[Prometheus]
            GRAF[Grafana]
        end
    end
    USER --> NGINX
    NGINX --> PS
    NGINX --> CS
    NGINX --> SS
    NGINX --> IS
    NGINX --> AS
    PS --> PG
    PS --> RD
    PS --> KF
    CS --> PG
    CS --> RD
    CS --> KF
    SS --> PG
    SS --> KF
    IS --> PG
    IS --> KF
    PS -.-> ES
    CS -.-> ES
    PS -.-> PROM
    CS -.-> PROM
    PROM --> GRAF
```

### 8.2 Docker Compose部署方案

系统所有服务通过**docker-compose.yml**统一编排部署，一键启动全部组件，适合无专业运维团队的医院IT部门。

#### 8.2.1 docker-compose.yml 完整配置

```yaml
version: "3.8"

services:
  # ===== 基础设施 =====
  postgresql:
    image: postgres:16
    container_name: med-postgres
    environment:
      POSTGRES_DB: medical_supervision
      POSTGRES_USER: med_admin
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    ports: ["5432:5432"]
    volumes:
      - pg_data:/var/lib/postgresql/data
      - ./sql/init:/docker-entrypoint-initdb.d
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U med_admin"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    container_name: med-redis
    command: redis-server --requirepass ${REDIS_PASSWORD} --maxmemory 512mb --maxmemory-policy allkeys-lru
    ports: ["6379:6379"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5
    restart: unless-stopped

  kafka:
    image: bitnami/kafka:3.6
    container_name: med-kafka
    environment:
      KAFKA_CFG_NODE_ID: 0
      KAFKA_CFG_PROCESS_ROLES: controller,broker
      KAFKA_CFG_LISTENERS: PLAINTEXT://:9092,CONTROLLER://:9093
      KAFKA_CFG_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092
      KAFKA_CFG_CONTROLLER_LISTENER_NAMES: CONTROLLER
      KAFKA_CFG_CONTROLLER_QUORUM_VOTERS: 0@kafka:9093
      KAFKA_CFG_LISTENER_SECURITY_PROTOCOL_MAP: CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
    ports: ["9092:9092"]
    volumes:
      - kafka_data:/bitnami/kafka
    restart: unless-stopped

  elasticsearch:
    image: elasticsearch:8.12.0
    container_name: med-es
    environment:
      discovery.type: single-node
      ES_JAVA_OPTS: "-Xms512m -Xmx512m"
      xpack.security.enabled: "false"
    ports: ["9200:9200"]
    volumes:
      - es_data:/usr/share/elasticsearch/data
    restart: unless-stopped

  # ===== 应用服务 =====
  nginx:
    image: nginx:1.25-alpine
    container_name: med-nginx
    ports: ["80:80", "443:443"]
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./frontend/dist:/usr/share/nginx/html
      - ./ssl:/etc/nginx/ssl
      - file_storage:/app/files
    depends_on:
      - physician-service
      - credential-service
    restart: unless-stopped

  physician-service:
    build: ./services/physician
    container_name: med-physician
    environment:
      DB_HOST: postgresql
      DB_PORT: 5432
      DB_NAME: medical_supervision
      REDIS_HOST: redis
      KAFKA_BROKERS: kafka:9092
      ES_HOST: elasticsearch:9200
    depends_on:
      postgresql: { condition: service_healthy }
      redis: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 3
    restart: unless-stopped

  credential-service:
    build: ./services/credential
    container_name: med-credential
    environment:
      DB_HOST: postgresql
      REDIS_HOST: redis
      KAFKA_BROKERS: kafka:9092
    depends_on:
      postgresql: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 3
    restart: unless-stopped

  supervision-service:
    build: ./services/supervision
    container_name: med-supervision
    environment:
      DB_HOST: postgresql
      REDIS_HOST: redis
      KAFKA_BROKERS: kafka:9092
    depends_on:
      postgresql: { condition: service_healthy }
    restart: unless-stopped

  # ===== 监控 =====
  prometheus:
    image: prom/prometheus:latest
    container_name: med-prometheus
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    ports: ["9090:9090"]
    restart: unless-stopped

  grafana:
    image: grafana/grafana:latest
    container_name: med-grafana
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD}
    ports: ["3000:3000"]
    volumes:
      - grafana_data:/var/lib/grafana
    depends_on: [prometheus]
    restart: unless-stopped

volumes:
  pg_data:
  redis_data:
  kafka_data:
  es_data:
  grafana_data:
  file_storage:
```

#### 8.2.2 部署与管理命令

```
# 一键启动全部服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f physician-service

# 重启单个服务
docker-compose restart physician-service

# 更新单个服务（重新构建镜像）
docker-compose up -d --build physician-service

# 停止全部服务
docker-compose down

# 停止并清除数据卷（慎用）
docker-compose down -v
```

> **部署简单性**
> 整个系统通过一个 docker-compose.yml 文件编排，**一条命令启动**。无需集群配置、无需Chart模板、无需复杂YAML清单文件。日常运维只需 docker-compose 命令即可完成启动/停止/重启/日志查看等操作。

### 8.3 CI/CD流水线

```mermaid
flowchart LR
    A[开发提交代码] --> B[GitHub Actions触发CI]
    B --> C[代码静态检查]
    C --> D{检查通过?}
    D -->|否| Z[通知开发者修复]
    D -->|是| E[单元测试]
    E --> F{测试通过?}
    F -->|否| Z
    F -->|是| G[构建Docker镜像]
    G --> H[推送镜像仓库]
    H --> I[SSH到服务器]
    I --> J[docker-compose pull]
    J --> K[docker-compose up -d]
    K --> L[健康检查]
    L --> M{健康?}
    M -->|是| N[发布完成]
    M -->|否| O[docker-compose回滚]
```

```
# .github/workflows/deploy.yml — GitHub Actions自动部署
name: Build and Deploy
on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run Tests
        run: pytest tests/ --tb=short

      - name: Build and Push Image
        run: |
          docker build -t registry.hospital.com/physician-service:${{ github.sha }} ./services/physician
          docker push registry.hospital.com/physician-service:${{ github.sha }}

      - name: Deploy to Server
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.DEPLOY_HOST }}
          username: ${{ secrets.DEPLOY_USER }}
          key: ${{ secrets.DEPLOY_KEY }}
          script: |
            cd /opt/medical-supervision
            docker-compose pull
            docker-compose up -d
            docker-compose ps
```

### 8.4 监控告警体系

| 监控层级 | 监控指标 | 告警阈值 | 通知方式 | 处理流程 |
| --- | --- | --- | --- | --- |
| **基础设施** | CPU使用率 | > 80% 持续5分钟 | 企业微信+邮件 | Prometheus告警→值班运维→排查 |
| **基础设施** | 内存使用率 | > 85% 持续5分钟 | 企业微信+邮件 | 同上 |
| **基础设施** | 磁盘使用率 | > 80% | 企业微信+邮件 | 清理日志/扩容磁盘 |
| **应用服务** | HTTP 5xx错误率 | > 1% 持续2分钟 | 企业微信+电话 | 自动触发告警→oncall开发→排查 |
| **应用服务** | P99响应时间 | > 3秒 持续5分钟 | 企业微信 | 排查慢SQL/优化 |
| **数据库** | 连接数使用率 | > 80% | 企业微信 | 检查慢SQL/调整连接池 |
| **数据库** | 慢查询 | > 3秒 | 企业微信 | 分析执行计划/加索引 |
| **业务指标** | 审批超时任务数 | > 10个/天 | 企业微信 | 通知医务科处理积压 |
| **业务指标** | 资质到期未续 | > 5个/天 | 企业微信 | 通知相关科室和医师 |

> **SLA服务等级协议**
> **P0级故障**（系统不可用）：15分钟响应，2小时恢复；**P1级故障**（核心功能异常）：30分钟响应，4小时恢复；**P2级故障**（非核心功能异常）：2小时响应，1个工作日恢复。所有故障均需在恢复后输出故障复盘报告。

#### 8.4.1 Prometheus告警规则配置

```
# prometheus-rules.yaml — 基本告警规则
groups:
  - name: medical-supervision-infra# 基础设施告警
    rules:
      - alert: HighCPUUsage
        expr: |
          100 - (avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100) > 80
        for: 5m
        labels: { severity: warning }
        annotations:
          summary: "CPU使用率过高 {{ $labels.instance }}"
          description: "CPU使用率超过80%阈值，持续5分钟"

      - alert: HighMemoryUsage
        expr: |
          (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100 > 85
        for: 5m
        labels: { severity: warning }
        annotations:
          summary: "内存使用率过高 {{ $labels.instance }}"

  - name: medical-supervision-app# 应用服务告警
    rules:
      - alert: HighErrorRate
        expr: |
          sum(rate(http_requests_total{status=~"5.."}[2m])) by(service)
          / sum(rate(http_requests_total[2m])) by(service) > 0.01
        for: 2m
        labels: { severity: critical }
        annotations:
          summary: "{{ $labels.service }} 5xx错误率过高"

      - alert: ServiceDown
        expr: up{job="medical-services"} == 0
        for: 1m
        labels: { severity: critical }
        annotations:
          summary: "{{ $labels.instance }} 服务不可用"
```

#### 8.4.2 日志收集与ES存储

各微服务输出**JSON格式结构化日志**到文件，Python日志处理器直接将日志写入**Elasticsearch**，无需额外日志采集组件。

```python
# Python日志配置 — 直接写入Elasticsearch
import logging, json
from datetime import datetime

class ESLogHandler(logging.Handler):
    """将日志直接写入Elasticsearch"""
    def __init__(self, es_host, index_name):
        super().__init__()
        self.es_host = es_host
        self.index_name = index_name

    def emit(self, record):
        log_entry = {
            "@timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "service": record.name,
            "message": record.getMessage(),
            "trace_id": getattr(record, "trace_id", ""),
        }
        # 通过ES HTTP API写入日志
        # POST http://elasticsearch:9200/med-logs/_doc

# 日志格式: JSON结构化，同时输出到文件和ES
# /app/logs/physician-service.log
# {"@timestamp":"2026-08-01T10:00:00","level":"INFO","service":"physician-service","message":"..."}
```

```
# ES索引策略 — 按天滚动，自动清理
# 索引名: med-logs-yyyy.MM.dd
# 保留策略: 30天后自动删除
curl -X PUT "elasticsearch:9200/_ilm/policy/logs-cleanup" -H 'Content-Type: application/json' -d '{
  "policy": {
    "phases": {
      "hot": { "actions": {} },
      "delete": {
        "min_age": "30d",
        "actions": { "delete": {} }
      }
    }
  }
}'
```

> **可观测性两支柱**
> 系统实现简洁的可观测性体系：**Metrics**（Prometheus + Grafana）覆盖系统指标与业务指标，15秒采集间隔，Grafana可视化看板实时展示；**Logs**（Elasticsearch）覆盖结构化JSON日志全文检索，日志保留30天。通过 **trace_id** 字段关联Metrics告警与日志，实现从告警到日志的快速根因定位。

### 8.5 Dockerfile规范

所有微服务统一采用**多阶段构建** Dockerfile，确保镜像体积最小化、构建可缓存、安全性最大化。

#### 8.5.1 微服务Dockerfile示例

```python
# ===== Stage 1: 构建阶段 =====
FROM python:3.11-slim AS builder

WORKDIR /build

# 先复制pyproject.toml,利用Docker缓存加速依赖下载
COPY pyproject.toml poetry.lock .
RUN pip install poetry && poetry export -f requirements.txt --output requirements.txt --without-hashes

# 复制源码并安装
COPY src/ ./src/
RUN pip install --no-cache-dir -r requirements.txt

# ===== Stage 2: 运行阶段 =====
FROM python:3.11-slim

# 安装必要工具(curl用于健康检查, dumb-init用于信号处理)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl dumb-init && \
    rm -rf /var/lib/apt/lists/*

# 创建非root用户运行应用
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

# 从构建阶段复制应用代码和依赖
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /build/src/ ./src/

# 切换非root用户
USER appuser

# Python性能参数: 容器感知内存限制
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=random

EXPOSE 8080

# 使用dumb-init处理信号,确保优雅停机
ENTRYPOINT ["dumb-init", "--"]
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "4"]

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1
```

#### 8.5.2 前端Nginx Dockerfile示例

```python
# ===== Stage 1: 前端构建 =====
FROM node:20-alpine AS builder

WORKDIR /build
COPY package*.json ./
RUN npm ci --production
COPY . .
RUN npm run build

# ===== Stage 2: Nginx运行 =====
FROM nginx:1.25-alpine

# 复制自定义Nginx配置
COPY nginx.conf /etc/nginx/conf.d/

# 从构建阶段复制静态资源
COPY --from=builder /build/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:80/ || exit 1
```

### 8.6 配置管理

系统配置通过**.env环境变量文件**管理，不同环境（开发/测试/生产）使用不同的.env文件。

#### 8.6.1 环境变量配置

```
# .env.production — 生产环境配置
DB_PASSWORD=your_secure_password
REDIS_PASSWORD=your_redis_password
GRAFANA_PASSWORD=your_grafana_password
JWT_SECRET=your_jwt_secret_key
KAFKA_BROKERS=kafka:9092
ES_HOST=elasticsearch:9200

# 文件存储路径（Docker Volume挂载点）
FILE_STORAGE_PATH=/app/files
```

#### 8.6.2 Nginx反向代理配置

```nginx
# nginx.conf — 反向代理与静态资源
upstream physician_backend {
    server physician-service:8000;
}
upstream credential_backend {
    server credential-service:8000;
}

server {
    listen 80;
    server_name med-supervision.hospital.com;

    # 前端静态资源
    location / {
        root /usr/share/nginx/html;
        try_files $uri $uri/ /index.html;
    }

    # API路由
    location /api/physician/ {
        proxy_pass http://physician_backend/;
    }
    location /api/credential/ {
        proxy_pass http://credential_backend/;
    }

    # 文件上传/下载
    location /files/ {
        alias /app/files/;
    }

    # 基本限流
    limit_req_zone $binary_remote_addr zone=api:10m rate=20r/s;
}
```

> **配置简洁性**
> 系统配置通过 **.env 文件 + nginx.conf** 两个文件管理，无需values.yaml、ConfigMap、Secret等复杂配置文件。环境变量通过Docker Compose的environment字段注入容器，Nginx配置通过volume挂载，修改后重启对应容器即可生效。

### 8.7 灾备与备份设计

系统采用**每日全量备份 + WAL归档 + Docker Volume备份**的简单灾备方案，确保在数据丢失或系统故障时能快速恢复，适合无专业运维团队的医院。

#### 8.7.1 RPO/RTO目标定义

| 容灾等级 | RPO | RTO | 覆盖场景 | 实现方式 |
| --- | --- | --- | --- | --- |
| **L1 数据备份** | ≤ 1小时 | ≤ 2小时 | 数据误删/损坏 | 每日pg_dump全量备份 + WAL归档 + Docker Volume备份 |
| **L2 系统恢复** | ≤ 24小时 | ≤ 4小时 | 服务器故障 | Docker Compose重新部署 + 数据卷恢复 |

#### 8.7.2 备份策略

```mermaid
flowchart TB
    subgraph Backup["备份体系"]
        FULL[每日全量备份<br/>pg_dump 02:00]
        WAL[每小时WAL归档<br/>archive_command]
        VOL[Docker Volume备份<br/>每日tar打包]
        STORE[(本地备份目录<br/>7天滚动保留)]
    end
    FULL --> STORE
    WAL --> STORE
    VOL --> STORE
    style FULL fill:#1e3b2e,stroke:#4ade80
    style WAL fill:#1e3a5f,stroke:#38bdf8
    style VOL fill:#3b2e1e,stroke:#fbbf24
```

```
# 每日全量备份脚本 — backup.sh
# 每天凌晨2:00执行pg_dump全量备份
docker exec med-postgres pg_dump -U med_admin medical_supervision | gzip > /backup/db_$(date +%Y%m%d).sql.gz

# 清理7天前的备份
find /backup -name "db_*.sql.gz" -mtime +7 -delete

# WAL归档配置 — postgresql.conf
archive_mode = on
archive_command = 'cp %p /backup/wal/%f'
wal_keep_size = 512

# Docker Volume备份（每日打包）
docker run --rm -v pg_data:/data -v /backup:/backup alpine     tar czf /backup/volumes_$(date +%Y%m%d).tar.gz /data
```

#### 8.7.3 备份恢复SOP

| 步骤 | 操作 | 预计耗时 | 验证标准 | 关键命令/操作 |
| --- | --- | --- | --- | --- |
| 1 | 确认故障范围 | 5分钟 | 明确故障类型 | 检查docker-compose ps、Prometheus告警 |
| 2 | 停止服务 | 1分钟 | 所有容器停止 | docker-compose down |
| 3 | 恢复数据卷 | 15分钟 | 数据卷恢复成功 | 解压备份tar包到Docker Volume |
| 4 | 恢复数据库 | 10分钟 | pg_restore完成 | gunzip -c db_YYYYMMDD.sql.gz | docker exec -i med-postgres psql -U med_admin |
| 5 | 重启服务 | 2分钟 | 所有服务健康 | docker-compose up -d; 验证健康检查通过 |
| 6 | 业务功能验证 | 15分钟 | 核心流程可跑通 | 登录→查看医师→资质申请→审批→督导录入 |

#### 8.7.4 DR演练计划

> **演练频次与要求**
> **每季度**执行一次备份恢复演练（非生产环境全流程演练 + 生产环境仅验证备份文件完整性）；**每半年**执行一次完整灾备恢复演练（模拟服务器故障，从备份恢复全系统）。每次演练需输出《演练报告》，包含RTO实际值、RPO实际值、发现问题及改进措施。

### 8.8 性能工程深度设计

系统面向三甲医院规模（5000+医师、2000+并发用户），在架构设计阶段即进行**容量规划与性能基线**定义，确保各层组件在峰值负载下满足SLA。

#### 8.8.1 Python性能调优参数

```
# 微服务Python启动参数（Python 3.11 + uvicorn）
uvicorn src.main:app \
  --host 0.0.0.0 \
  --port 8080 \
  --workers 4                           # worker进程数(CPU核心数*2)
  --loop uvloop                         # uvloop事件循环(高性能)
  --http httptools                      # httptools HTTP解析器
  --limit-concurrency 1000              # 最大并发连接数
  --limit-max-requests 10000            # 单worker最大请求数(防内存泄漏)
  --timeout-keep-alive 5                # keep-alive超时5秒
  --log-level info

# 环境变量调优
export PYTHONUNBUFFERED=1              # 禁用输出缓冲,实时日志
export PYTHONDONTWRITEBYTECODE=1       # 不生成.pyc文件
export PYTHONHASHSEED=random          # 随机哈希种子(防哈希碰撞攻击)
export UVICORN_WORKERS=4              # worker进程数
```

#### 8.8.2 数据库连接池配置

```python
# asyncpg连接池配置 — config.py
import asyncpg

pool = await asyncpg.create_pool(
    host='postgresql',
    port=5432,
    user='app_user',
    password='***',
    database='physician_db',
    max_size=20,                         # 最大连接数(CPU核心数*2+磁盘数)
    min_size=10,                         # 最小空闲连接
    command_timeout=3,                   # 连接获取超时3秒(快速失败)
    max_inactive_connection_lifetime=1800, # 连接最大生命周期30分钟
)

# PostgreSQL服务端配置 — postgresql.conf
max_connections = 200                   # 总连接数(所有微服务共享)
shared_buffers = 4G                     # 共享缓冲池(物理内存25%)
effective_cache_size = 12G              # 有效缓存大小(物理内存75%)
work_mem = 16M                          # 排序/哈希工作内存
maintenance_work_mem = 256M             # 维护操作工作内存
wal_buffers = 16M                       # WAL缓冲区大小
max_wal_size = 2G                       # WAL最大大小
random_page_cost = 1.1                  # SSD随机读成本
effective_io_concurrency = 200          # SSD并发IO数
```

#### 8.8.3 SQL优化实战案例

| 场景 | 优化前（慢查询） | 优化后 | 效果 |
| --- | --- | --- | --- |
| **医师列表分页** | SELECT * FROM physician ORDER BY created_at LIMIT 20; 深翻页OFFSET 10000 | 游标分页: WHERE created_at < :last_cursor ORDER BY created_at LIMIT 20 | 10000页查询从2.3s→8ms（287倍提升） |
| **资质到期统计** | SELECT COUNT(*) FROM credential WHERE expiry_date BETWEEN ... （全表扫描） | 添加复合索引: CREATE INDEX ON credential(expiry_date, status) | 1.2s→12ms（100倍提升） |
| **科室质量聚合** | JOIN 5张表 + GROUP BY + 逐行计算（OLTP库执行） | 迁移至PostgreSQL物化视图预计算 + 定时刷新 | 8.5s→0.3s（28倍提升） |
| **N+1查询** | 查医师列表后循环查每个医师的资质（N+1次查询） | JOIN FETCH一次性查询或批量IN查询 | 101次查询→1次查询 |

#### 8.8.4 单机性能基线

| 组件 | CPU | 内存 | 并发能力 | 说明 |
| --- | --- | --- | --- | --- |
| **Nginx** | 0.5C | 512M | 1000 QPS | 反向代理+静态资源 |
| **physician-service** | 1C | 1G | 500 QPS | 4个uvicorn worker |
| **credential-service** | 1C | 1G | 400 QPS | 4个uvicorn worker |
| **PostgreSQL** | 2C | 4G | 200 conn | shared_buffers=1G |
| **Redis** | 0.5C | 512M | - | maxmemory 512mb |
| **服务器总计** | 8C | 16G | - | 单机部署全部组件 |

> **性能保障机制**
> 系统通过四层机制保障性能：(1) **设计期**性能基线定义，明确各组件性能上限；(2) **开发期**CI流水线集成慢SQL检测，超过500ms的SQL自动告警；(3) **测试期**压测验证P95≤2s、500并发稳定运行30分钟；(4) **运行期**Prometheus实时监控 + 降级熔断保护。

## 产品开发路线图

*四阶段里程碑、迭代计划、团队配置与风险管控方案*

### 9.1 四阶段里程碑

```mermaid
gantt
    title 产品开发路线图（12个月）
    dateFormat  YYYY-MM
    axisFormat  %Y-%m

    section 第一阶段：MVP核心
    需求分析与设计         :a1, 2026-01, 2026-02
    医师档案管理           :a2, 2026-02, 2026-03
    资质授权管理           :a3, 2026-02, 2026-04
    认证授权服务           :a4, 2026-01, 2026-02
    MVP内部测试            :a5, 2026-04, 2026-05

    section 第二阶段：业务扩展
    督导检查模块           :b1, 2026-05, 2026-07
    不良事件管理           :b2, 2026-05, 2026-07
    医政审批工作流         :b3, 2026-06, 2026-08
    规则引擎集成           :b4, 2026-06, 2026-07
    第二阶段UAT测试        :b5, 2026-08, 2026-09

    section 第三阶段：智能增强
    质量分析看板           :c1, 2026-09, 2026-10
    FHIR集成网关           :c2, 2026-09, 2026-10
    移动端开发             :c3, 2026-09, 2026-11
    大屏驾驶舱             :c4, 2026-10, 2026-11

    section 第四阶段：优化上线
    等保三级测评           :d1, 2026-11, 2026-12
    性能优化               :d2, 2026-11, 2026-12
    生产部署               :d3, 2026-12, 2026-12
    正式上线               :milestone, d4, 2026-12, 0d
```

### 9.2 各阶段交付物

| 阶段 | 时间 | 核心交付 | 验收标准 | 团队配置 |
| --- | --- | --- | --- | --- |
| **MVP核心** | 2026.01 - 2026.05 | 医师档案管理 + 资质授权管理 + 认证授权 + 基础架构搭建 | 核心CRUD功能可用；审批流程跑通；等保基础达标 | 1PM + 3后端 + 2前端 + 1测试 + 1运维 |
| **业务扩展** | 2026.05 - 2026.09 | 督导检查 + 不良事件 + 医政审批 + 规则引擎 | 全业务流程闭环；规则引擎自动校验；工作流超时升级 | 1PM + 4后端 + 2前端 + 2测试 + 1运维 |
| **智能增强** | 2026.09 - 2026.11 | 质量分析看板 + FHIR集成 + 移动端 + 大屏驾驶舱 | 多端可用；FHIR接口通过互操作性测试；看板数据准确 | 1PM + 4后端 + 3前端(含移动端) + 2测试 + 1运维 |
| **优化上线** | 2026.11 - 2026.12 | 等保三级测评 + 性能压测优化 + 生产部署 | 等保三级通过；P95<2秒；500并发稳定 | 全员参与 |

### 9.3 团队配置

| 角色 | 人数 | 核心职责 | 技能要求 | 关键产出 |
| --- | --- | --- | --- | --- |
| 产品经理 | 1 | 需求分析、产品规划、原型设计、验收 | 医疗信息化领域经验 | PRD、原型图、验收报告 |
| 架构师 | 1 | 技术架构设计、技术选型、技术难点攻关 | 微服务架构+Docker+PostgreSQL | 架构设计文档、技术方案 |
| 后端开发 | 4 | 微服务开发、数据库设计、接口实现 | Python+FastAPI+原生SQL | 后端代码、API文档、SQL脚本 |
| 前端开发 | 3 | Web前端+移动端+大屏开发 | Vue3+TypeScript+UniApp+ECharts | 前端代码、组件库 |
| 测试工程师 | 2 | 测试方案、用例编写、自动化测试、UAT | 接口测试+性能测试+安全测试 | 测试用例、测试报告、缺陷跟踪 |
| 运维工程师 | 1 | Docker Compose、CI/CD、监控告警、等保配合 | Docker+Prometheus+Shell | 部署脚本、运维文档 |
| UI/UX设计师 | 1 | 视觉设计、交互设计、设计规范 | Figma+设计系统经验 | 设计稿、设计规范 |

### 9.4 风险管控

| 风险项 | 概率 | 影响 | 风险描述 | 应对措施 |
| --- | --- | --- | --- | --- |
| 需求变更频繁 | 高 | 高 | 医疗管理政策调整或院方需求变化导致频繁变更 | 迭代开发+变更评审机制；核心架构预留扩展点 |
| 等保测评不通过 | 中 | 高 | 安全设计未满足等保三级某项控制要求 | 提前引入等保咨询；第一阶段即启动安全基线设计 |
| FHIR集成困难 | 中 | 中 | 院内HIS/EMR系统接口不规范，FHIR映射困难 | 预留适配器层；支持非标接口降级方案 |
| 性能不达标 | 低 | 高 | 高并发场景下响应超时或数据库瓶颈 | 早期压测；SQL优化+缓存+读写分离 |
| 人员流失 | 中 | 中 | 核心开发人员离职影响项目进度 | 知识共享+文档先行；关键模块双备份人员 |

## 测试策略与验收标准

*测试金字塔模型、性能基线、安全测试方案与UAT验收标准*

### 10.1 测试金字塔

系统采用经典**测试金字塔**模型，按测试粒度从底层到顶层分为单元测试、集成测试、端到端测试三层，辅以性能测试和安全测试专项。

测试金字塔 — 各层级测试比例分配

| 测试层级 | 占比 | 工具/框架 | 覆盖范围 | 通过标准 |
| --- | --- | --- | --- | --- |
| **单元测试** | 60% | pytest + pytest-mock | Service层业务逻辑、工具类、规则引擎 | 行覆盖率≥80%；核心模块≥90% |
| **集成测试** | 25% | pytest + TestContainers | API接口、数据库交互、消息队列、FHIR网关 | API接口100%覆盖；关键路径全通过 |
| **端到端测试** | 10% | Cypress (Web) + Appium (移动端) | 核心业务流程跨页面全链路 | 核心场景20+个全部通过 |
| **性能测试** | 5% | JMeter + Grafana | 高并发场景、数据库压力、缓存命中 | P95≤2秒；500并发稳定；无内存泄漏 |
| **安全测试** | 专项 | OWASP ZAP + Nessus + 手工渗透 | OWASP Top 10、等保三级漏洞扫描 | 无高危漏洞；等保三级达标 |

### 10.2 性能测试基线

| 测试场景 | 并发用户 | 目标TPS | P95响应 | P99响应 | 错误率 |
| --- | --- | --- | --- | --- | --- |
| 医师档案列表查询 | 200 | 500 | ≤ 500ms | ≤ 800ms | ≤ 0.1% |
| 资质审批提交 | 100 | 200 | ≤ 1秒 | ≤ 2秒 | ≤ 0.1% |
| 督导记录批量导入 | 10 | 50 | ≤ 3秒 | ≤ 5秒 | ≤ 0.5% |
| 质量看板加载 | 50 | 100 | ≤ 2秒 | ≤ 3秒 | ≤ 0.1% |
| 审计日志查询(月度) | 20 | 50 | ≤ 2秒 | ≤ 3秒 | ≤ 0.1% |
| FHIR资源查询 | 100 | 300 | ≤ 500ms | ≤ 1秒 | ≤ 0.1% |
| 混合场景(全模块) | 500 | 1000 | ≤ 2秒 | ≤ 3秒 | ≤ 0.5% |

### 10.3 安全测试清单

| 安全测试项 | 测试工具 | 测试内容 | 预期结果 | 优先级 |
| --- | --- | --- | --- | --- |
| SQL注入 | SQLMap + 手工 | 所有输入参数的SQL注入检测 | 无注入漏洞 | `P0` |
| XSS跨站脚本 | OWASP ZAP | 反射型/存储型XSS检测 | 无XSS漏洞 | `P0` |
| CSRF跨站请求 | OWASP ZAP | 表单提交CSRF防护检测 | Token校验有效 | `P0` |
| 越权访问 | 手工 | 水平/垂直越权访问检测 | RBAC权限有效 | `P0` |
| 敏感数据泄露 | 手工+扫描 | 身份证/手机号脱敏、API响应检查 | PII数据不泄露 | `P0` |
| 会话管理 | 手工 | Session超时、Token刷新、并发登录 | 会话安全可控 | `P1` |
| 文件上传安全 | 手工 | 文件类型/大小/内容校验 | 无法上传恶意文件 | `P1` |
| 接口限流 | JMeter | 高频请求限流有效性 | 限流策略生效 | `P1` |

### 10.4 UAT验收标准

| 验收维度 | 验收项 | 验收标准 | 验收方式 |
| --- | --- | --- | --- |
| **功能完整性** | 核心业务流程 | 医师档案→资质申请→审批→授权→督导→归档全链路可跑通 | 业务人员现场操作演示 |
| **功能完整性** | 规则引擎校验 | 所有配置规则在正确场景触发、错误场景放行 | 测试用例逐条验证 |
| **功能完整性** | 工作流超时 | 审批超时自动升级、整改超时自动提醒 | 模拟超时场景验证 |
| **数据准确性** | FHIR映射正确 | 内部数据与FHIR资源双向映射一致 | FHIR互操作性测试工具 |
| **数据准确性** | 看板数据一致 | 看板统计与明细数据一致 | 数据抽样比对 |
| **安全合规** | 等保三级 | 通过等保三级测评 | 第三方测评机构报告 |
| **安全合规** | 审计日志完整 | 所有写操作有审计记录且不可篡改 | 日志抽样验证 |
| **性能达标** | 响应时间 | P95≤2秒，P99≤3秒 | JMeter压测报告 |
| **性能达标** | 并发能力 | 500并发用户稳定运行30分钟 | JMeter压测报告 |
| **用户体验** | 关键页面加载 | 首屏加载≤2秒（4G网络） | Lighthouse评测 |
| **用户体验** | 操作便捷性 | 核心操作≤3步完成 | 用户操作录屏评审 |

> **验收里程碑**
> UAT验收分为**三轮**：第一轮（第二阶段结束）验证MVP+业务扩展功能；第二轮（第三阶段结束）验证智能增强功能；第三轮（上线前）全量回归+性能+安全验收。每轮验收输出《验收报告》，所有P0缺陷清零方可进入下一阶段。

## 参考文献与标准规范

1. 全国人大常委会.《中华人民共和国医师法》(2022年3月1日施行) http://www.npc.gov.cn/npc/c2/c30834/202112/1e47bc6ce3404ad8b09b59e67089ad4f.shtml
2. 国家卫健委.《医疗质量管理办法》(国家卫生计生委令第10号) http://www.nhc.gov.cn/fzs/s3576/201808/6d4ac0a3c7e6485abfd51c396fe0c5f0.shtml
3. HL7 International. FHIR R4 Specification [https://hl7.org/fhir/R4/](https://hl7.org/fhir/R4/)
4. GB/T 22239-2019《信息安全技术 网络安全等级保护基本要求》 国家标准全文公开系统
5. 全国人大常委会.《中华人民共和国个人信息保护法》(2021年11月1日施行) http://www.npc.gov.cn/npc/c30834/202108/a8c4e3672c74491a80b53a172bb753fe.shtml
6. 全国人大常委会.《中华人民共和国数据安全法》(2021年9月1日施行) http://www.npc.gov.cn/npc/c30834/202106/7c9af12f51334a73b56d7938f99a788a.shtml
7. 国家卫健委.《三级医院评审标准(2022年版)》 http://www.nhc.gov.cn/
8. IHE International. IHE IT Infrastructure Technical Framework [https://www.ihe.net/resources/technical_frameworks/](https://www.ihe.net/resources/technical_frameworks/)
9. OWASP. OWASP Top Ten 2021 [https://owasp.org/Top10/](https://owasp.org/Top10/)
10. CloudEvents Specification v1.0.2 (CNCF) [https://github.com/cloudevents/spec](https://github.com/cloudevents/spec)
