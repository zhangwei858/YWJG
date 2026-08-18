# AI 改动日志（CHANGELOG-AI.md）

> **强制登记制度**：任何 AI Agent（Trae / Claude Code / 其他模型）在本仓库产生的每次文件改动，
> 必须在下述日志追加条目后才能提交。`git pre-commit` 钩子强制校验：**改动未登记 = 拒绝提交**。
>
> - 条目按时间倒序（最新在最上）
> - 一个任务/一次修复一条条目；跨服务同因改动合并为一条
> - "未动声明"必填：明确写出本次**没有**触碰的范围，用于收尾自查是否越界
> - 验证证据必须真实（命令 + 实际输出结论），禁止"应该没问题"式表述

## 条目模板

```markdown
## YYYY-MM-DD HH:mm | 类型(修复/功能/重构/配置) | 一句话主题
- 原因：（为什么要改，bug 根因或需求来源）
- 改动：（文件路径 + 每处一句话摘要）
- 验证：（命令 + 结果，如 pytest 25/25、浏览器实测截图说明）
- 未动：（明确声明未触碰的模块/文件/配置）
```

---

## 2026-08-18 12:30 | 功能 | 新建"部署规范/"文档体系（3 份规范）+ 部署指南迁移
- 原因：用户要求沉淀 Docker 镜像版本管理/数据库管理/升级迭代方案，建立统一部署规范目录
- 改动：
  - 部署规范/01-镜像Tag命名规范.md（新建：V1.0，10 镜像清单、`vX.Y.Z-<hash>` tag 结构、语义版本规则、OCI label 六项含 ywjg.migration-max、基础镜像 digest 锚定、构建上下文强制规则、检查清单）
  - 部署规范/02-升级迭代与迁移回滚编排流程.md（新建：六步标准升级流程（备份→迁移先行→按 schema owner 顺序滚后端→前端→三层验证→收尾）、回滚决策树、破坏性 DDL 两步走、compose 编排约定、纪律红线）
  - 部署规范/03-CI镜像构建发布流水线设计.md（新建：GitHub Actions 五 Job 设计（lint-test/构建矩阵/冒烟/推 registry/release-notes）、触发矩阵、缓存策略、Secrets 分级、qa-tests self-hosted、验收标准；仅设计不含 YAML）
  - docs/部署指南.md → 部署规范/部署指南.md（迁移；git mv 因该文件未跟踪失败，改用 mv；文件内目录树自引用同步更新）
- 验证：`ls 部署规范/ docs/` 确认 4 文件就位、docs/ 下部署指南已移除；grep 复核 qa-tests/reports 中历史报告对 docs/部署指南.md 的引用（属历史记录，按最小改动原则不改）
- 未动：docs/ 其余文档（数据库Schema所有权与变更约定.md 等）、deploy/ 目录全部配置、全部业务代码与 Dockerfile/compose、共享包；未跑 E2E（纯文档变更，无构建/配置/认证代码改动）

---

## 2026-08-18 10:30 | 优化 | 更新服务架构全景图 HTML，同步 Markdown 最新内容
- 原因：用户指出 docs/服务架构全景图.html 未跟上 Markdown 更新（新增第五/六/七节内容缺失）
- 改动：
  - docs/服务架构全景图.html（新增三大板块：数据库结构变更管理 Migration Runner、AI 协作治理、认证与会话管理（401 三层递进）；技术约束区补充 4 项新卡片；页脚日期更新为 2026-08-18）
- 验证：HTML 文件结构完整，新增章节与 Markdown 内容对齐
- 未动：Markdown 原文、docs/ 下其余文档、项目代码逻辑

---

## 2026-08-18 10:00 | 优化 | 重构 README.md 为项目导航首页
- 原因：用户要求将 README.md 改为类似开源项目的超链接模式，方便快速访问核心文档
- 改动：
  - README.md（重构：添加了徽章、项目简介、核心特性、快速开始、项目结构等标准板块；新增“📚 文档索引”表格，将 CHANGELOG-AI.md、服务架构全景图、数据库结构说明等关键文档以超链接形式串联）
- 验证：无后端/前端代码改动；所有文档链接经人工复核路径正确
- 未动：CHANGELOG-AI.md 本体、docs/ 下所有文档、项目代码逻辑

---

## 2026-08-18 09:35 | 清理 | 磁盘垃圾与 git 索引规整：删 358M 重复浏览器 / 测试产物出库
- 原因：用户要求清理垃圾文件并规整 git 管理（测试产物/本地环境不入库），并质疑测试期间下载的多份 Chrome for Testing 是否都在使用
- 摸底结论（"三个 Chrome"真相）：
  - 全局缓存 ~/Library/Caches/ms-playwright 下 3 项（chromium-1234 356M / chromium_headless_shell-1234 196M / ffmpeg-1011 2.5M）是 Playwright 1.62 一次安装的正常组成，E2E 实际在用 → **保留**
  - qa-tests/.playwright-browsers/（356M chromium + 2.5M ffmpeg）为历史误装的项目内副本，全库零引用 PLAYWRIGHT_BROWSERS_PATH，实际运行始终走全局缓存 → **纯垃圾，已删除**（qa-tests 538M→179M）
- 改动：
  - 删除 qa-tests/.playwright-browsers/（磁盘清理，本就在 .gitignore，未涉及 git）
  - git rm --cached（仅出索引，本地保留）：qa-tests/e2e/screenshots 54 张 PNG（9.5M）、qa-tests/reports/screenshots 3 张 PNG、qa-tests/reports/*.json 8 个扫描输出、.vite/ 2 个文件——共 67 个测试运行产物/缓存移出 git 跟踪
  - .gitignore 新增 4 条：qa-tests/e2e/screenshots/、qa-tests/reports/screenshots/、qa-tests/reports/*.json、.vite/
- 保留跟踪的边界（未一刀切）：qa-tests 脚本 *.py（CI 资产）、qa-tests/api_endpoints.json（conftest.py/discover.py 的测试输入）、qa-tests/reports/*.md（人工沉淀的测试记录，被 CHANGELOG 引用为证据）
- 验证：git ls-files 复核 screenshots/.vite/reports JSON 归零；本地文件完好（54 截图、8 JSON 仍在磁盘）；qa-tests 目录 538M→179M；E2E 无需重跑（零代码改动，且今晨 59/59 基线即使用全局缓存浏览器）
- 未动：市场调研/（11 个 html，用户调研资料）、资料库/、归档文件/ 的历史 status 变更（48 条未提交变更属用户既有工作区状态，未触碰）；全局 Playwright 缓存（在用）；node_modules/.venv/dist（.gitignore 已覆盖且未跟踪）

---

## 2026-08-17 22:10 | 修复 | 认证 401 三层递进：静默刷新+重放 / 死会话跳登录 / 门户轮换传播
- 原因：用户实测 5 接口打开即 401（access 30 分钟过期），旧逻辑只静默清 token——页面空白干等，须手动关闭重开才恢复（refresh 通道存在但页面数据请求的 401 不走它）。用户提出"失效应直接跳 3001/login 重新登录"；评估后采用三层递进方案（30 分钟过期无感续期，7 天真到期才跳登录），**用户已确认采用并授权触碰保护清单 packages/shared/**。顺带暴露并修复"错误密码登录无任何提示"原有缺陷（Login.vue 依赖拦截器提示，而拦截器 401 对登录页从不弹消息）
- 改动：
  - packages/shared/src/request/index.ts（401 重构：①静默刷新——refresh_token 调 /auth/refresh 裸 axios 直调防递归 + 按 apiBase 单飞锁 + "他请求已刷新则直接重放"竞态优化 + 成功自动重放原请求；②刷新失败——markTokenRejected 阻断门户灌死 token（防 8/17 闪屏回归）+ 清令牌 + 跳门户登录页带 redirect 登录后跳回；③门户子窗口救援——等 portal 重发新值（SSO 监听器忽略已否决旧值）；/auth/login、/auth/refresh 自身 401 不参与重放并透出后端 message；_retried 标记杜绝循环；提示 2s 节流）
  - services/cooperation-main/frontend/src/views/Portal.vue（SSO_AUTH 500ms 心跳重发改为每次重读 localStorage 最新值——门户轮换后子窗口才能收到新 token，消除"门户活着子窗口被吊销"的轮换分歧）
  - docs/服务架构全景图.md（新增第七节"认证与会话管理——401 三层递进处理"：令牌时效表/三层流程图/特殊路径/验证结论；第四节技术约束表补会话管理行）
  - qa-tests/e2e/verify_token_layers.py（新建，保留为认证回归脚本：4 场景——坏access+有效refresh无感自愈 / 双令牌死跳登录带跳回 / 门户自身跳登录 / 错误密码正常报错）
  - 5 个前端 dist 重建（cooperation-main / uaca-pre / quota / administration / bern-drg）
- 验证：verify_token_layers 4/4（自愈场景表格 15 行上屏且 token 已轮换不跳转；死会话首跳 3001/login?redirect=http%3A%2F%2Flocalhost%3A3003%2Fqc%2Fhomepage-qc 完整跳回参数；错误密码显示"用户名或密码错误"停留登录页）；E2E 59/59（含门户卡片 SSO 6/6）。注：验证中发现的"落地 redirect=/"为测试注入副作用（add_init_script 跨域对 3001 也注入坏 token 触发门户守卫二次跳转），真实用户跨域隔离不存在，已用首跳 URL 断言规避；登录按钮文本"登 录"含空格且 tab 按钮同含"登"字，选择器须用 .login-btn
- 未动：后端令牌时效与轮换机制（30min/7 天配置、Redis 白名单、世代吊销）维持原状；shared 的 auth store tryRefresh（守卫兜底路径保留）；sso/index.ts、router/index.ts 守卫逻辑；各服务前端业务代码；登录失败锁定等安全逻辑

---

## 2026-08-17 21:05 | 测试 | 双重解包专项复查（全量）：确认无残留，8/8 页面数据上屏实测通过
- 原因：用户复核要求——确认"接口正常、库有数据、前端再剥一层 .data 导致空白"类问题已全部清零
- 改动：
  - qa-tests/reports/double-unwrap-recheck.json（新建：复查明细存档；验证脚本为临时件已按惯例删除）
- 复查方法与结论：
  - 静态全量扫描 5 前端（.ts 层 0 处 `.data` 二次访问；.vue 层 8 处候选逐一核对后端返回结构）：
    - 6 处 `cases.value = res.data`（HomepageQC/Defects/RecordQC/Dimensions/DrugUsage/WardRounds）——后端 service 实测返回分页信封 `{total,page,page_size,data:[...]}`（homepage_qc_service.py:170 / record_qc_service.py:217 / drug_usage_service.py:119 / ward_rounds_service.py:117），属业务信封合法访问
    - Accreditation.vue:219 `data.data`——el-tree 节点自定义 payload 属性，合法
    - LeaderDashboard.vue:232 `(res.data || res)`——防御式回退，后端 alerts 返回纯数组时走 `res` 分支，正常
  - 运行时实测（Playwright，user_admin 登录 + token 注入）：8/8 页面数据上屏正常——homepage-qc 15 行/共60条/3 图、defects 15 行/共60条、record-qc 20 行/共120条/3 图、dimensions 15 行/共120条/3 图、accreditation 3 行/2 图、drug-usage 15 行/共924条/2 图、ward-rounds 15 行/共60条/1 图、leader-dashboard 10 行/6 图
- 未动：全部业务代码零改动（复查性质，未发现新问题，无需修复/重建 dist/跑全量 E2E）；此前已修复的 CoreSystems.vue 与 QualityDashboard.vue 维持 20:50 版本

---

## 2026-08-17 20:50 | 修复 | P0 双修 + 双重解包专项：网关能力补齐 / 审计用户透传 / 4 处前端空白数据
- 原因：05 总报告 P0 项落地 + 用户要求专项排查"拦截器解包后前端又剥一层 .data 导致图表/KPI 空白"类问题
- 改动：
  - services/administration/frontend/src/views/CoreSystems.vue（3 处 `res?.data||[]`→`res||[]`：制度列表/统计/科室下拉，修复恒空）
  - services/bern-drg/frontend/src/views/QualityDashboard.vue（`(indRes as any)?.data||[]`→`(indRes as any)||[]`：指标恒空导致整页数据不加载）
  - deploy/nginx-gateway/nginx.conf（新增 gzip 文本压缩 / 哈希静态资源 30d immutable 缓存（index.html 不缓存）/ /healthz 探活 / auth_limit 5r/m + api_limit 60r/s 双档限流 429；正则路由行为经 Python 仿真验证）
  - services/uaca-pre/backend/src/services/auth_service.py（登录成功 UPDATE sys_user 改走 transaction + set_user_context，审计记录真实用户；实测 user_id=66/user_name=user_admin/module=auth，此前 100% 记 system）
  - 两个前端 dist 重建（administration / bern-drg）
- 验证：双重解包专项 Playwright 实测 core-systems 282→957 字符、quality-dashboard 180→552 字符且真实数据上屏；E2E 59/59；API 单测 25/25；登录审计行 user_name='user_admin' 落库确认；审计诊断结论——91.6% system 中约 92% 为历史批量导入（medical_record 73.5k+surgery_catalog 6.5k，语义上属系统导入，无需回改）
- 未动：其余 6 处 `res.data` 属融合模块业务信封（{data,total}）为合法访问；Accreditation.vue 树节点 data 属性合法；登录失败路径审计维持 system 语义（防暴力破解锁定属系统行为）；其余 4 服务 auth 无本地 UPDATE；数据库触发器与存量审计数据
---

## 2026-08-17 20:25 | 修复+测试 | 全系统回归冒烟测试执行完毕（T1~T6）：修复 2 处后端 BUG + 种子数据 + 总报告
- 原因：用户要求按 05 测试计划保质保量完成回归/冒烟（连通性、板块功能、空数据、冗余、架构、优化方向六项）
- 改动：
  - services/administration/backend/src/sql/assessments.py（ASSESSMENT_LIST/ASSESSMENT_BY_PHYSICIAN 补 LEFT JOIN physician_name/assessor_name/created_by_name 三列，修 asyncpg KeyError 500）
  - services/administration/backend/src/services/training_service.py（get_score_statistics fetchval→fetchrow 修 500；list_courses 空串 course_type/keyword 归一 None 修空列表）
  - qa-tests/seed_test_data.sql（新建：SEED_ 前缀幂等种子，13 张表覆盖 8 个空数据域，已注入本地库）
  - qa-tests/api/data_census.py、api/diag_security_extra.py、e2e/diag_quota_home.py、e2e/verify_seed_pages.py、e2e/diag_text_sample.py、e2e/diag_xhr_empty_pages.py（新建扫描/诊断脚本）
  - qa-tests/reports/05-system-regression-smoke-report.md（新建：总报告，含 T4 冗余清单与 T5 架构 A1~A10 定级、P0~P2 优化路线图）+ 7 份扫描 JSON 结果
- 验证：api-matrix 280 端点 0 BUG；GET 深测 140 端点 0 个 5xx；深扫 52 页 0 异常；E2E 59/59（种子数据后重跑）；data_census 复扫 36 板块全部有数据；pytest 45/45
- 未动：网关 nginx 配置（A4 缺口仅在报告登记）、前端代码与 dist、其余后端服务代码、共享包、数据库表结构（种子为 DML 非 DDL）
---

## 2026-08-18 10:35 | 文档 | 迁移历史表列名勘误（script→description，补 execution_ms）
- 原因：用户询问 schema_migrations_administration 是什么，实测（psql \d）发现实际列为 version/description/checksum/applied_at/execution_ms，与 2026-08-17 19:30 条目所写文档（script 列、无 execution_ms）不符，属当日文档笔误
- 改动：
  - docs/数据库结构说明.md（迁移历史表结构表：script→description（CHAR(64) 校正 checksum 类型）、补 execution_ms 行；运行机制表"脚本名"改"描述、执行时间与耗时"）
  - docs/服务架构全景图.md（5.2 核心机制表"历史表隔离"行同步勘误）
- 验证：psql -U med_admin -d medical_supervision -c "\d public.schema_migrations_administration" 实测列结构与修改后文档一致；migration.py L130-135（DDL）与 L163（INSERT）交叉核实
- 未动：migration.py 本体、其余 4 张历史表、两文档其他章节、业务代码

## 2026-08-17 21:30 | 功能 | 新增全系统回归+冒烟测试计划文档（05 号）
- 原因：用户要求系统性回归/冒烟测试，重点关注连通性、板块功能、空数据板块、代码冗余、架构问题、优化方向六项，先出测试步骤文档
- 改动：qa-tests/reports/05-system-regression-smoke-test-plan.md（新建：T1 连通性冒烟 → T2 五板块三层回归 → T3 数据充分性盘点与 SEED_ 种子方案 → T4 冗余审查（复核 04 报告 + Y1~Y6 新疑点）→ T5 架构健康度 10 项检查 → T6 优化路线图，含端口矩阵/资产复用表/通过标准）
- 验证：端口矩阵经 api_endpoints.json 与 run_e2e.py FRONTENDS 交叉核实（8001/8002/8003/8004/8006 ↔ 3001/3002/3003/3004/3006）；文档引用的既有脚本均实存于 qa-tests/
- 未动：一切业务代码、数据库、测试脚本本体（仅新增文档；T3 中 data_census.py 属计划项未创建）---

## 2026-08-17 19:30 | 文档 | 产品架构文档更新（自研 Runner / 表管理 / AI 治理入档）
- 原因：用户要求把当天确定的自研 Migration Runner、数据库表管理（Schema 所有权）、AI 协作治理制度写入产品架构文档
- 改动：
  - docs/服务架构全景图.md（更新日期与架构图统计；数据流向图标注各服务 owns/只读关系；技术约束表补"结构迁移/AI 协作治理"两行；新增第五节"数据库结构变更管理—自研 Migration Runner"：选型结论否决 Flyway/核心机制六项/目录与版本现状/所有权契约摘要/典型操作命令；新增第六节"AI 协作治理—强制登记制度"）
  - docs/数据库结构说明.md（头部统计补 5 张迁移历史表；全局约定补 Schema 所有权/跨 Schema 访问/结构变更管理三行；新增"附件前：结构变更管理"章节：运行机制/版本演进规则/迁移历史表结构）
- 验证：无代码变更，纯文档；结构化自查（标题层级、表格列数、交叉引用文件名）无误
- 未动：数据库Schema所有权与变更约定.md（内容仍为最新，仅被引用）、后端/前端代码、迁移脚本

## 2026-08-17 19:25 | 修复 | 排除Playwright大文件(226MB Chrome二进制)避免GitHub推送失败
- 原因：qa-tests/.playwright-browsers/ 包含226MB Chrome for Testing二进制，超出GitHub 100MB单文件限制导致push被拒
- 改动：.gitignore 新增 qa-tests/.playwright-browsers/ 和 qa-tests/.cache/ 排除规则；git rm --cached 从暂存区移除所有playwright浏览器文件
- 验证：git status 确认只剩 .gitignore 修改；无超100MB文件在暂存区
- 未动：后端、前端、数据库、任何业务代码

## 2026-08-17 19:20 | 功能 | 微服务架构落地 — SSO安全改造 + Dockerfile补齐 + 旧架构归档

- 原因：将原 medical-supervision 单体架构拆分为 5 个独立微服务（administration/cooperation-main/bern-drg/quota/uaca-pre），每个服务含独立前后端，统一 SSO 安全接入
- 改动：
  - 5 服务 Dockerfile 补齐（node-build → python-run 多阶段构建）
  - requirements.txt 补 openpyxl/python-magic 依赖
  - 5 服务后端 config/database/redis_client/security/main.py 统一接入 ywjg_common
  - 5 服务前端 router/guards/auth/request/sso-init 统一 SSO 安全改造
  - cooperation-main 前端 Login.vue 恢复（其他4服务移除旧Login.vue）
  - .github/workflows/build.yml + .dockerignore + start-dev.sh/start-prod.sh 新建
  - packages/shared-python/ywjg_common/migration.py 落地自研迁移 runner
  - 清理 old-architecture 归档目录、docs/superpowers 旧设计稿、医政监督原始文档
  - CHANGELOG-AI.md 新建、qa-tests/ 测试套件完善
  - 各服务 db/migration/V{1,2}__baseline.sql 补齐序列和search_path
- 验证：无（本次为架构拆分提交，功能验证见后续任务）
- 未动：.env.production、nginx配置、deploy/目录
- 原因：Login.vue 硬编码预填 user_admin/Test@123（该密码已作废），用户手点登录即 401；且违反"前端不得硬编码凭据"规则。用户指令确认正式密码为 Admin@2026! 且今后不得修改
- 改动：
  - services/cooperation-main/frontend/src/views/Login.vue（移除预填与 Demo 账号提示）
  - qa-tests/ 下 11 个文件（conftest.py、e2e/run_e2e.py、verify_sso_fix.py、verify_portal_only_login.py、deep_scan.py、diag_sso_fault.py、diag_sso_flash.py、diag_pages.py、verify_login_roundtrip.py、api/api_matrix.py、api/test_auth_security.py、api/test_refresh_rotation.py、backend/test_dimensions.py —— 测试密码统一 Test@123 → Admin@2026!，共 14 处）
- 验证：SSO 验证 3/3 通过（有效 token 免登进入 3003 业务页）；pytest qa-tests/api 25/25
- 未动：后端任何代码、数据库、shared 包、其他服务前端

## 2026-08-17 18:50 | 修复 | 门户功能卡片打开 404（子服务地址被生产 env 固化）
- 原因：部署准备引入的 .env.production 在 dist 构建时将子服务地址固化为 nginx 网关相对路径（/admin/medical-admin 等），而本地 start-dev.sh 托管的正是 dist、走独立端口 3002-3006，路径不存在 → 404；叠加当时 10 个服务仅 2 个存活
- 改动：
  - services/cooperation-main/frontend/.env.production.local（新建：本地 dist 构建覆盖为 localhost 绝对地址；不入 git）
  - services/cooperation-main/frontend/.gitignore（补 .env.*.local 忽略规则）
- 验证：dist 产物 grep 确认 6 个子服务地址均为 localhost:3002/3003/3004/3006；start-dev.sh status 10 服务 + PostgreSQL 全 ✓；SSO 3/3
- 未动：.env.production（生产网关配置保持原样）、后端、nginx 配置

## 2026-08-17 18:20 | 修复 | 门户首页仪表盘全空（不良事件趋势/KPI/预警不渲染）
- 原因：shared axios 拦截器已解包 response.data.data，Portal.vue 又取一层 .data → undefined → 整页落到空默认值。接口与数据库本身正常
- 改动：services/cooperation-main/frontend/src/views/Portal.vue（loadDashboard 两处二次解包修正）
- 验证：浏览器实测——不良事件趋势柱状图渲染 ✓、核心制度执行率 96.7 与接口一致 ✓、资质预警 3/16/17 ✓、最新预警真实条目 ✓、Console 无报错
- 未动：LeaderDashboard.vue（消费方式本就正确）、shared 拦截器、后端接口

## 2026-08-17 17:10 | 功能 | 自研 Migration Runner 落地（task-021，复审通过）
- 原因：替代 Flyway 容器方案，每服务一套 migration + 一张历史表，配合《数据库Schema所有权与变更约定》
- 改动：packages/shared-python/ywjg_common/migration.py；5 服务 main.py 接入 baseline_from_env；5 服务 V2 序列限定脚本；administration/cooperation-main V1 补序列（rebaseline 已备案约定文档 5.1）；docs/数据库Schema所有权与变更约定.md v1.2；qa-tests/schema_check.py
- 验证：空库 5 种轮转顺序 V1+V2 全过；真实库校验和+幂等 0 新应用；schema_check ERROR=0；pytest 25/25；复审 approved issues=[]
- 未动：生产部署配置、nginx、CI（后续任务）
