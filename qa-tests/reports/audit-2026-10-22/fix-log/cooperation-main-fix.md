# cooperation-main 修复记录（2026-10-22，B2 批）

执行者：修复子代理 · 范围：仅 `services/cooperation-main/**`（含本服务 `db/migration` 新增）
验证基线：master @ 50eca8b · 8001 uvicorn reload · MySQL public/admin · token user_admin

## 已修复（每条先 live 复核属实再修）

### CM-004 【P1】/dashboard/overview?dept_id= 必 500 ✅
- 文件：`backend/src/services/dashboard_service.py`（get_overview 待审批查询）
- 复核：修前 `?dept_id=901` → 500 `(1054, Unknown column 'c.dept_id')`（information_schema 证实 t_admin_credential 无 dept_id、有 physician_id，t_admin_physician 有 dept_id）。
- 修复：dept_id 过滤改为 `EXISTS (SELECT 1 FROM admin.t_admin_physician dp WHERE dp.id=c.physician_id AND dp.dept_id=$n AND dp.is_deleted=0)`，科室口径经医师落实。
- 验证：`?dept_id=901` 与无参均 200；qa-tests/api 中 get-endpoint 全量扫描不再出现该端点 5xx。

### CM-005 【P1】机构软删同码重建 500 + 错误外泄 ✅
- 文件：`backend/src/sql/institutions.py`（EXISTS_BY_CODE 含软删行）、`backend/src/services/institution_service.py`（区分"已存在/已被历史机构占用"）、`backend/src/core/exceptions.py`（生产环境禁用 APP_DEBUG 透传，相应 APP_ENV=production 时 500 固定文案 + 日志单行记录）。
- 复核：修前 create(TEST01 同码) → 500 `(1062, Duplicate entry ...)`；修后 create → **422 "机构编码 … 已被历史机构占用，不可重复使用"**。live 三连（create 200 → delete 200 → create 422）通过。

### CM-006 【P1】refresh 丢失 org_id claim ⚠️ 转介
- 复核属实（login payload 含 org_id、refresh payload 无）。
- **不改**：根因在 `packages/shared-python/ywjg_common/auth/auth_service.py:201-203`（refresh 重建 payload 未带 extra），归 **B1 批**处理。本批未触碰 packages。

### CM-003 end_date / CM-001 / CM-002 ⚠️ 均在共享包（audit_service / auth_service），归 **B1**，本批未改。

### CM-007 【P1】驾驶舱伪造数据（最小修复=空态/占位，不引入新假数据）✅
- 文件：`frontend/src/views/LeaderDashboard.vue`、`frontend/src/views/Portal.vue`
- 待办：接真实 `/dashboard/pending-tasks`（limit 8），priority → el-tag 映射；失败与空数据均显示"暂无待办事项"。
- loadAlerts catch：mock 数组 → 空数组 + 空态（Portal 同：初始数组假数据删除，成功/失败均真实渲染，空态 el-empty）。
- KPI：病历甲级率 94.5 / 手术安全核查率 97.2 / 指标达标率 88.6 / 不合理用药率 3.2 等硬编码 → **"—"占位 + "数据建设中"**；伪造 trend 徽章（+1.2%/+0.3%/-0.8%/+0.5% 等）全部移除。
- 图表：renderTrendChart 硬编码"资质合规率/督导合格率"6 月假曲线 → 空态文案"数据建设中（历史趋势口径暂未接入）"；三个环形/柱状图（78/15/7、94/6、856/112/18）→ 同款空态；月份轴兜底 `['1月'..'6月']` 假轴改空轴。
- 验证：`npm run build:local --workspace services/cooperation-main/frontend` 绿（vite build 成功，见 dist 产物更新）。

### CM-008 【P2】"核心制度执行率"卡实际展示资质合规率 ✅（顺修，属 CM-007 同一片区）
- 两处（Portal/LeaderDashboard）该卡改名"资质合规率"，与所绑 `credential_compliance_rate` 口径一致；不做口径重算（原建议的 supervision 重算口径未定空数语义，改标签为最小诚实修复）。

### CM-009 【P2】机构 CRUD 审计丢真实操作人 ✅
- 文件：`backend/src/services/institution_service.py`（create/update/delete 统一走 `_run_write`：事务内 `db.set_user_context(conn, operator_id, ...)`）、`backend/src/api/v1/institutions.py`。
- 修前证据：audit_log id=145/154 记 user_id=0/'system'。
- 修后验证：live 创建/更新/删除机构 → audit_log 记 `user_id=9002, user_name=user_admin`。

### CM-010 【P2】审计触发器不回填 request_url/method/ip/ua，user_role 恒 NULL ✅
- 迁移新增：`backend/db/migration/V3__audit_request_context.sql`（仅重建 `public.sp_audit_log`，不改已应用版本；新增读取 @app_ip/@app_ua/@app_url/@app_method/@app_user_role，未设置方字段落 NULL，兼容其他服务）。
- 应用层：institutions 路由传请求上下文（ip/ua/path/method/role），服务事务内 SET、事件后复位防串号。
- 已由服务迁移 runner 自动登记（日志：共 3 个版本）。
- 修后验证：新审计行 `request_ip=127.0.0.1, ua=curl/8.7.1, url=/api/v1/cooperation/institutions/17, method=DELETE, user_role=admin`。
- 注：迁移落 `public` 库为全服务共享，其他服务 B3-B7 批可按同约定写入各自上下文。

### CM-014（相关项）get_user_current_org 悬挂 org_id 静默兜底 ✅（顺修）
- 删除"无机构 → 第一个启用机构"兜底（悬挂用户不再随新建机构换格），悬挂时 WARN + 返回 None。/user/org 合约为 success(null)。

### CM-016 【P2】alerts severity 过滤在 LIMIT 之后 + 'expired' 档丢失 ✅
- 文件：`backend/src/services/dashboard_service.py`；`frontend/src/api/dashboard.ts`（severity 注释扩展 expired）；Portal/LeaderDashboard 的 alert 颜色映射加 `expired → 红`。
- 修复：credential 分档 CASE 下推 WHERE；supervision（恒 urgent）非该档跳过；incident 等级布尔下推；排序映射 `{"expired":0,"urgent":1,"warning":2,"notice":3}`。

### CM-018 【P2】pending-tasks status 参数收而不实现 ✅
- 修复：status 显式传入时落到 SQL（approval 任意状态、supervision 默认 2、incident 默认 IN(0,1)、physician 自身申请），未传行为不变。
- 过程中发现首版 LIMIT 占位 参越界（get-endpoint 扫描 500 抓到），已修正（${len(final_args)+1}）并复测 25 passed —— 该扫描用例价值证明有效。

### CM-020 【P2】删除不存在机构 200 假成功 ✅
- 文件：`backend/src/api/v1/institutions.py`：delete 返回 False → 404 "机构不存在或已删除"。验证：`DELETE /institutions/999999` 200→**404**。

### CM-023 【P2】/dashboard/search LIKE 通配符未转义 ✅
- 修复：对 keyword 依次替换 `\` `%` `_` 后再拼 `%…%`（本服务侧）。
- 验证：`?keyword=%` 修前 total=12（全量）→ 修后 0；正常关键词（"医"）total=7 正常。shared audit_service LIKE 同病归 B1。

### CM-031 【P3】CSV 公式注入 ✅
- 文件：`frontend/src/utils/export.ts`：首字符 `= + - @` 前置 `'` 后做原有引号转义。

### CM-032 【P3】机构列表未按注释过滤禁用机构 ✅
- 文件：`backend/src/sql/institutions.py`：INSTITUTION_LIST 增 `AND i.status = 1`（服务前端/共享 institution 模块当前仅作切换用途，无管理页展示禁用机构的需求）。

## 未修复项与原因
- CM-001 / CM-002 / CM-003 / CM-006 / CM-011 / CM-013 / CM-021 / CM-027 / CM-028 / CM-029 / CM-012：根因均在 `packages/shared-*` → **B1 批**（本批纪律禁止越界改 packages；CM-006 已按要求转呈主会话）。
- CM-015 / CM-017 / CM-022(半,APP_DEBUG 生产侧已随 CM-005 修) / CM-024：业务口径（NULL 行语义、督查空数语义）需产品定，未单方面改动统计口径；其中 CM-017 的"空数返回 null"涉及后端契约与前端空态联动，超出本批"最小安全"边界，保留原状并在下批处理。
- CM-019：本次顺带给 credential/supervision 预警补了 dept_name（JOIN department）；incident 预警无医师归属仍返回空串由前端兜底"未知科室/全院"。
- CM-025 / CM-026 / CM-030：涉及页面/文档开关的对外契约决策（下线扫码 tab、docs 按环境禁用、删死导航），不在"可安全修复"清单内，未动。
- 登录失败锁定状态处理：验证期间账号被 qa-tests 的错误密码用例触发锁定，测试清理时对 `user_admin` 复位 `login_fail_count/locked_until`（数据复位，非代码）。

## 验证结果汇总
- `services/.venv/bin/python -m pytest qa-tests/api -q`：基线 25 passed → 修后 **25 passed**（未变差；中间一次因 status 占位符 bug 失败，已当场修复并复测）。
- curl 前后对比：见上各条（500→200、500→422、200→404、12→0 等）。
- 前端 `npm run build:local --workspace services/cooperation-main/frontend`：成功。
- 日志 `.logs/dev/cooperation-main-backend.log`：服务重启后无新 Traceback（历史 Traceback 均对应本次已修缺陷）。
- 接口回归：overview（≥5 个 GET 端点扫描）164 端点无 5xx（get-endpoint-scan.json errors_5xx=0）。
- 环境说明：验证中因 uvicorn reload worker 未随代码更新（老 worker 存活）一度将服务整体重启（同命令 `python run.py`，reload 模式不变），现服务运行正常。

## 测试数据清理
- institution 中 `TESTFIX*`/`DBGROLE*` 测试行已物理删除；audit_log 中保留 functional 验证痕迹（历史数据不清理）；`user_admin` 锁定状态已复位；预置软删行 TEST01（id=2）为审计阶段遗留，未动。
