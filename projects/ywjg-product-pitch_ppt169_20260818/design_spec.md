# YWJG 医院医务监管系统 — 产品讲解PPT 设计规格

## I. 项目信息

| 项目 | 值 |
|------|-----|
| **项目名称** | YWJG 医院医务监管系统 产品讲解PPT |
| **画布格式** | PPT 16:9 (1280×720) |
| **页数** | 13页 |
| **设计风格** | Glassmorphism 玻璃质感 + 医疗行业专业感 |
| **目标受众** | 医院管理层、医务管理人员、信息化决策者 |
| **使用场景** | 产品推介会 / 院内演示汇报 |
| **内容策略** | 平衡默认 — 从源文件提炼核心信息，重构为推荐叙事结构 |
| **创建日期** | 2026-08-18 |

---

## II. 画布规格

| 属性 | 值 |
|------|-----|
| **格式** | PPT 16:9 |
| **尺寸** | 1280×720 |
| **viewBox** | `0 0 1280 720` |
| **安全边距** | 左/右 60px，上 50px，下 50px |
| **内容区域** | 1160×620（去除边距后） |

---

## III. 视觉主题

### 主题风格

- **模式**：`pyramid`（金字塔式论证：价值结论→功能支撑→技术优势→差异化）
- **视觉风格**：`glassmorphism`（半透明玻璃面板、深色背景、渐变光感）
- **主题**：深色主题（dark theme）
- **基调**：专业、现代、可信赖、医疗科技感

### 配色方案

> 医疗行业标准色 — 深蓝传递信任，绿松传递关怀，青蓝强调科技感。

| 角色 | HEX | 用途 |
|------|-----|------|
| **Background（深场背景）** | `#0A1628` | 页面主背景（深色玻璃底座） |
| **Secondary bg（次级背景）** | `#122035` | 玻璃面板背景、章节分隔区 |
| **Primary（主色·深蓝）** | `#0D47A1` | 标题装饰、关键区块、品牌色 |
| **Accent（强调色·荧光青）** | `#00E5FF` | 数据高亮、核心数字、链接强调 |
| **Secondary accent（辅助强调）** | `#4DD0E1` | 次要强调、渐变过渡 |
| **Body text（正文文字）** | `#E8EDF5` | 主内容文字 |
| **Secondary text（次级文字）** | `#90A4AE` | 副标题、注解文字 |
| **Tertiary text（三级文字）** | `#607D8B` | 页脚、补充说明 |
| **Border/divider（边框/分隔）** | `#1E3A5F` | 卡片边框、分隔线 |
| **Success（成功态）** | `#4CAF50` | 正向指标、通过状态 |
| **Warning（警告态）** | `#FF9800` | 预警状态、注意标记 |

### 渐变方案

```xml
<!-- 标题渐变 -->
<linearGradient id="titleGradient" x1="0%" y1="0%" x2="100%" y2="0%">
  <stop offset="0%" stop-color="#0D47A1"/>
  <stop offset="100%" stop-color="#00E5FF"/>
</linearGradient>

<!-- 背景光晕装饰 -->
<radialGradient id="bgGlow1" cx="20%" cy="20%" r="40%">
  <stop offset="0%" stop-color="#0D47A1" stop-opacity="0.12"/>
  <stop offset="100%" stop-color="#0D47A1" stop-opacity="0"/>
</radialGradient>
<radialGradient id="bgGlow2" cx="85%" cy="85%" r="45%">
  <stop offset="0%" stop-color="#00E5FF" stop-opacity="0.08"/>
  <stop offset="100%" stop-color="#00E5FF" stop-opacity="0"/>
</radialGradient>
```

---

## IV. 字体系统

### 字体方案（方案B：统一无衬线，简洁专业）

**排版方向**：现代无衬线 CJK 统一风格，清晰专业，适合医疗科技产品

| 角色 | 中文 | 英文 | 回退尾部 |
|------|------|------|----------|
| **Title** | `"Microsoft YaHei", "PingFang SC"` | `Arial` | `sans-serif` |
| **Body** | `"Microsoft YaHei", "PingFang SC"` | `Arial` | `sans-serif` |
| **Emphasis** | `"Microsoft YaHei", "PingFang SC"` | `Arial` | `sans-serif` |
| **Code** | — | `Consolas, "Courier New"` | `monospace` |

**Per-role font stacks（CSS font-family 字符串）**:
- Title: `"Microsoft YaHei", "PingFang SC", Arial, sans-serif`
- Body: `"Microsoft YaHei", "PingFang SC", Arial, sans-serif`
- Emphasis: `"Microsoft YaHei", "PingFang SC", Arial, sans-serif`
- Code: `Consolas, "Courier New", monospace`

### 字号层级

**基线**：Body font size = 20px（中等密度，兼顾图表与文字内容）

| 用途 | 相对比例 | 示例 @ body=20 | 权重 |
|------|---------|----------------|------|
| 封面标题（主视觉） | 3-4x | 60-80px | Bold |
| 章节开页标题 | 2-2.5x | 40-50px | Bold |
| 页面标题 | 1.6x | 32px | Bold |
| 核心数字（KPI） | 1.8-2.2x | 36-44px | Bold |
| 副标题 | 1.2x | 24px | SemiBold |
| **正文内容** | **1x** | **20px** | Regular |
| 注解/说明 | 0.75x | 15px | Regular |
| 页码/页脚 | 0.55x | 11px | Regular |

---

## V. 布局原则

### 页面结构

- **顶部区域**（高 60px）：页面标题 + 导航指示器
- **内容区域**（高 560px）：核心内容展示区
- **底部区域**（高 100px）：辅助信息、页码、品牌标识

### 布局模式库

| 模式 | 适用页面 |
|------|---------|
| 全屏背景 + 浮层文字 | 封面页、结论页 |
| 三列卡片网格 | 功能列表页、服务架构页 |
| 左右分屏（图左文右） | 对比页、优势页 |
| 流程步骤图 | 工作流程页、架构流向页 |
| 四象限矩阵 | 用户角色页 |
| KPI 卡片行 | 核心数据页 |
| 中心辐射图 | 核心价值页 |

### 间距规范

**通用**：
- 安全边距：60px（左右），50px（上下）
- 内容区块间距：32px
- 图标-文字间距：12px

**卡片布局**（dense 页面）：
- 卡片间距：24px
- 卡片内边距：28px
- 卡片圆角：16px
- 单行卡片高度：约 500px

---

## VI. 图标使用规范

### 来源

- **内置图标库**：`tabler-outline`（线条风格，轻盈精致）
- **使用方式**：SVG `<use data-icon="tabler-outline/ iconName" />`

### 图标清单

| 用途 | 图标路径 | 使用页面 |
|------|---------|---------|
| 门户/首页 | `tabler-outline/building-hospital` | 封面、门户页 |
| 医生/人员 | `tabler-outline/user-circle` | 医政管理页 |
| 质控/检查 | `tabler-outline/clipboard-check` | 质控页 |
| DRG分组 | `tabler-outline/chart-pie` | DRG页 |
| 权限/安全 | `tabler-outline/lock` | 用户中心页 |
| 登录/SSO | `tabler-outline/login` | 门户页 |
| 数据/图表 | `tabler-outline/chart-bar` | 驾驶舱页 |
| 预警/通知 | `tabler-outline/bell` | 驾驶舱页 |
| 诊断 | `tabler-outline/stethoscope` | 封面、DRG页 |
| 流程/管道 | `tabler-outline/git-branch` | 架构页 |
| 审计/日志 | `tabler-outline/file-text` | 审计页 |
| 数据库 | `tabler-outline/database` | 技术优势页 |
| 云/部署 | `tabler-outline/cloud` | 技术优势页 |
| 团队/AI | `tabler-outline/robot` | AI协作页 |
| 对勾/通过 | `tabler-outline/check` | 优势页 |
| 盾牌/安全 | `tabler-outline/shield-check` | 技术优势页 |

---

## VII. 可视化参考

Catalog read: 71 templates

| 页面 | 模板 | 路径 | 摘要引用（逐字） | 用途 |
|------|------|------|-----------------|------|
| P08 | kpi_cards | `templates/charts/kpi_cards.svg` | "Pick for 4-8 standalone numeric metrics shown as overview cards" | 核心数据指标卡片（6个KPI） |
| P10 | process_flow | `templates/charts/process_flow.svg` | "Pick for 3-8 sequential steps connected by simple arrows" | 双Agent协作流程（6步流程） |
| P12 | quadrant_text_bullets | `templates/charts/quadrant_text_bullets.svg` | "Pick for any 2×2 framework where each quadrant holds a titled bullet list" | 差异化优势矩阵（SWOT式） |

**Runner-ups considered**:
- `bar_chart` | rejected for P08: 需要展示的是独立KPI卡片而非比较柱状图
- `funnel_chart` | rejected for P10: 流程是线性步骤而非转化漏斗
- `matrix_2x2` | rejected for P12: 每个象限包含文本列表而非点数据

---

## VIII. 图片资源清单

> 本PPT采用纯SVG矢量设计，无外部图片资源。封面与结束页使用SVG渐变光晕背景替代照片，确保视觉冲击力同时保持矢量可编辑性。

---

## IX. 内容大纲

### Part 1: 开场

#### 幻灯片 01 - 封面

- **布局**：全屏背景图 + 居中标题
- **标题**：医院医务监管系统
- **副标题**：Hospital Medical Supervision System — YWJG
- **信息**：版本 V1.0 | 2026年8月
- **核心信息**：以"驾驶舱+服务门户"为核心的医疗监管统一平台

#### 幻灯片 02 - 痛点与机遇

- **布局**：左右分屏（左侧问题，右侧机遇）
- **标题**：为什么需要医务监管系统？
- **核心信息**：传统医疗管理存在信息孤岛、数据分散、决策滞后三大痛点
- **内容**：
  - 痛点1：多系统独立运行，数据难以互通
  - 痛点2：院领导缺乏实时全局视图
  - 痛点3：质控与监管依赖人工，效率低下
  - 机遇：数字化转型推动医疗管理智能化升级

---

### Part 2: 产品概览

#### 幻灯片 03 - 产品定位

- **布局**：中心辐射图（核心价值在中心，功能在四周）
- **标题**：一站式医疗监管解决方案
- **核心信息**：以"驾驶舱+服务门户"为核心模式，统一入口，全景掌控
- **内容**：
  - 中心：统一监管平台
  - 四周：驾驶舱决策、医政管理、质控分析、DRG分组、用户权限

#### 幻灯片 04 - 核心用户与角色

- **布局**：四象限矩阵
- **标题**：为谁而生？
- **核心信息**：两大核心用户群体，共用同一登录入口，权限驱动功能可见性
- **内容**：
  - 院领导/管理层：驾驶舱核心指标、预警信息、运营质量总览
  - 医务管理人员：日常监管任务、审批流程、资质排班、质量分析

---

### Part 3: 核心功能

#### 幻灯片 05 - 驾驶舱决策中心

- **布局**：KPI卡片行（6个核心指标）
- **标题**：领导驾驶舱 — 登录即见全局
- **核心信息**：6大KPI实时展示，趋势图表联动，预警信息置顶
- **内容**：
  - KPI卡片：在院患者数、今日手术量、危重病例数、质控达标率、DRG入组率、平均住院日
  - 趋势图：不良事件月度趋势
  - 预警：资质到期预警、质控异常预警

#### 幻灯片 06 - 医政管理全景

- **布局**：三列功能卡片
- **标题**：医政管理 — 全流程数字化
- **核心信息**：覆盖医师全生命周期管理 + 医疗核心业务
- **内容**：
  - 人员管理：医师档案、科室管理、用户管理
  - 资质授权：依法执业动态授权、继续教育记录
  - 核心业务：会诊管理、手术分级、排班管理、三级查房
  - 风险管控：不良事件上报、预警管理、合理用药监管
  - 督导管理：督导检查、医德医风、通知公告

#### 幻灯片 07 - 质控与绩效监测

- **布局**：左右分屏（左侧功能，右侧数据示例）
- **标题**：智能质控 — 数据驱动质量提升
- **核心信息**：病历内涵质控 + 病案首页质控 + 等级评审 + 绩效考核
- **内容**：
  - 病历质控：4维度评分 + 雷达图可视化
  - 首页质控：甲乙丙级判定 + 缺陷分析
  - 等级评审：100+条款自动评审
  - 绩效考核：国考4大维度指标监测

#### 幻灯片 08 - DRG/DIP分组分析

- **布局**：中心辐射图（DRG为核心，四周为功能模块）
- **标题**：DRG/DIP智能分组
- **核心信息**：精准分组 + 入组分析 + 病组成本测算
- **内容**：
  - DRG查询：诊断/手术查入组
  - 入组异常检测：超限定/超限/DICOM异常
  - 病组分析：费用、权重、标准成本
  - 质量看板：质量指标聚合分析

---

### Part 4: 技术架构

#### 幻灯片 09 - 服务架构

- **布局**：流程步骤图（5层架构）
- **标题**：微服务架构 — 5大服务独立部署
- **核心信息**：前后端分离，按业务域拆分，统一SSO认证
- **内容**：
  - 门户层（cooperation-main）：统一登录 + 驾驶舱
  - 用户中心（uaca-pre）：权限管理 + 基础配置
  - 医政服务（administration）：最大功能模块
  - 质控服务（quota）：质控 + 评审 + 绩效
  - DRG服务（bern-drg）：分组 + 分析
  - 底层：PostgreSQL 16 共享数据库

#### 幻灯片 10 - 技术优势

- **布局**：四象限矩阵
- **标题**：技术亮点 — 领先的企业级架构
- **核心信息**：5大技术优势，保障系统稳定可靠
- **内容**：
  - SSO单点登录：JWT RS256跨服务认证，30分钟Access + 7天Refresh
  - 全链路审计：触发器自动记录，支持用户上下文追溯
  - 自研迁移体系：Migration Runner版本化管理，无第三方依赖
  - AI治理机制：强制登记制度，pre-commit硬校验，可追溯

---

### Part 5: 差异化优势

#### 幻灯片 11 - 竞品对比

- **布局**：对比表格
- **标题**：为什么选择 YWJG？
- **核心信息**：相比传统方案，YWJG在架构先进性、开发效率、安全性三方面领先
- **内容**：
  | 维度 | 传统方案 | YWJG |
  |------|---------|------|
  | 架构 | 单体架构 | 微服务架构 |
  | 登录 | 多次登录 | SSO单点登录 |
  | 审计 | 手动记录 | 自动全链路审计 |
  | 迁移 | 手工操作 | 自研Runner自动迁移 |
  | 开发 | 人工编码 | AI双Agent协作 |

#### 幻灯片 12 - 开发模式创新

- **布局**：流程步骤图（6步流程）
- **标题**：AI双Agent协作开发模式
- **核心信息**：Claude Code（设计师）+ Trae（工程师），自动化流水线
- **内容**：
  1. Claude写设计稿 → Hook生成pending任务
  2. pipeline检测到任务 → 通知Trae
  3. Trae编码实现 → 生成done任务
  4. claude-watcher检测 → 触发审核
  5. Claude审核 → 生成review结果
  6. Hook通知Trae → 修复或结束

---

### Part 6: 结语

#### 幻灯片 13 - 结束页

- **布局**：全屏背景图 + 居中感谢语
- **标题**：让医疗监管更智慧
- **副标题**：Hospital Medical Supervision System — YWJG
- **信息**：感谢聆听 | 联系方式：zhangwei858@github.com
- **核心信息**：一站式医疗监管平台，让数据驱动决策，让管理更智能

---

## X. 演讲备注要求

- **文件格式**：每页对应一个md文件，保存在 `notes/` 目录
- **文件名规则**：与SVG文件名对应（如 `01_cover.md`）
- **总时长**：约15-20分钟
- **备注风格**：专业、简洁、数据驱动
- **演讲目的**：产品介绍 + 价值传递

---

## XI. 技术约束提醒

### SVG生成规范

1. viewBox: `0 0 1280 720`
2. 背景使用 `<rect>` 元素
3. 文字换行使用 `<tspan>`（禁止 `<foreignObject>`）
4. 透明度使用 `fill-opacity` / `stroke-opacity`（禁止 `rgba()`）
5. 禁止：`mask`、`<style>`、`class`、`foreignObject`
6. 禁止：`textPath`、`animate*`、`script`
7. 文字字符：使用原始Unicode（em dash `—`、en dash `–`、`©`、`®`、`→`、NBSP等）
8. XML保留字符必须转义：`&amp;` `&lt;` `&gt;` `&quot;` `&apos;`

### PPT兼容性规则

- `<g opacity="...">` 禁止（组透明度）；需设置在每个子元素上
- 图片透明度使用叠加遮罩层（`<rect fill="bg-color" opacity="0.x"/>`）
- 仅内联样式；禁止外部CSS和 `@font-face`
