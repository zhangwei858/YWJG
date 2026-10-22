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

---

# 第二轮 · B2 收尾（2026-10-22 20:1x 起 · 复核台账 4 条未修 + T-1 发送侧清零）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ 7aaf6ab（B1 之后）
范围：`services/cooperation-main/**` 本单元四项 + 三处**必要越界**（① 文档暴露策略落共享 config，因六服务同病同修；② 登出请求头落共享 auth store，因缺陷在共享层且六 SPA 共用；③ 登录 AT 的 epoch 落共享 auth_service，系 B1 fix-log §四.6 与 UACA-006 明确转呈本批的遗留）
环境：`.logs/qa/restart-backends.sh` 六后端整树重启（加载本批代码）· MySQL 3308 · vite 门户 3001 + 子应用 3002 · `REDIS_ENABLED=false` 键文件

## 一、逐条修复与证据

### CM-019 【P2】门户读后端不存在的 dept_name ✅（闭第一轮"incident 仍硬编码空串"残余）
- 文件：`backend/src/services/dashboard_service.py:379-396`（incident 分支 SELECT 加 `d.dept_name`、`LEFT JOIN department d ON ir.dept_id = d.id`，输出 `r["dept_name"] or ""`）、`frontend/src/api/dashboard.ts:64`（`AlertItem` 声明 `dept_name: string`，原以 any 消费）。
- 验证（live + 真表独立重算，期望值取自 pymysql 直查而非被测代码）：三条 `qa_b2_` 探针不良事件——等级3/dept_id=901 → `SEED_种子科室一`、等级2/dept_id=902 → `SEED_种子科室二`、悬挂 dept_id=999999 → `""`；`GET /dashboard/alerts?alert_type=incident` 返回值与 `LEFT JOIN public.department` 重算逐条相等（B1–B5 共 5 项 PASS，其中 B3 断言"至少一条非空"专用于排除硬编码空串）。

### CM-025 【P3】登录页 APP 扫码死功能 + 公网二维码 ✅
- 文件：`frontend/src/views/Login.vue`（-53 行）：删除 `login-tabs` 切换、`activeTab/tabs` 状态、`qr-panel/qr-frame/qr-img` 面板与样式，账号密码表单去掉 `v-if="activeTab==='account'"`；对公网 `api.qrserver.com` 的引用一并移除（该 URL 内含院内域名，等于把内部地址交给第三方二维码服务渲染）。
- 验证：源码闸门 D8（无 `api.qrserver.com`）/D9（qr-panel、login-tabs、activeTab 等实体全部不存在）/D10（`prop="username"` 与 `handleLogin` 仍在，登录入口未被误删）；真实浏览器 P1 走表单登录成功进首页——证明删 tab 没把唯一登录入口一起删掉。

### CM-026 【P3】/docs、/openapi.json 未鉴权暴露 ✅
- 文件：`packages/shared-python/ywjg_common/config.py:34-46` 新增 `docs_urls(app_env)`（唯一权威：仅 `_DEV_ENVS` 放行，返回可直接 `**` 展开的三个 kwargs；`None` 才是不注册路由，空串会得到 200 的空文档端点，故显式判 `is None`）；六份 `services/*/backend/src/main.py` 的 `FastAPI(...)` 把三行硬编码换成 `**docs_urls(settings.app_env)`。
- 验证（真起实例，非静态）：以 `APP_ENV=production` 在同仓另端口 :8009 真起 cooperation-main → `/openapi.json` 404、`/docs` 404、`/redoc` 404、`/health` 200、业务路由未鉴权 401（路由仍注册，只是文档没了）；开发实例 8001 `/openapi.json` 仍 200（A1–A6 全 PASS）。单元闸门 `qa-tests/unit/test_shared_token_policy.py` **14 passed**：4 个开发环境放行 / 3 个非开发环境关闭 / 空 APP_ENV 不得当成开发环境 / 六份 `main.py` 仍走共享策略且没被改回硬编码。
- 残余（环境项，非代码）：`env.conf` 仍 `APP_ENV=development`，开关生效前提是部署侧设为 production → 归 B8（与 CM-022 的 `APP_DEBUG` 同一条部署决策）。

### CM-030 【P3】AppSidebar/AppLayout 死导航 ✅
- 处置：删除 `frontend/src/components/Layout/{AppSidebar,AppLayout,AppHeader}.vue`（菜单指向 `/physicians`、`/incidents` 等本服务不存在的路由，通配符落 404；门户实际用的是 `Portal.vue` + `LeaderDashboard.vue`，这三个组件全仓零引用）。
- 验证：闸门 D7（目录现状"已移除"）；`grep -rn "AppSidebar|AppLayout|AppHeader|components/Layout" services/cooperation-main` 无命中；`services/administration/frontend/**` 的同名组件属另一单元、未动；六 SPA `vue-tsc --noEmit` 全 exit=0（若仍有 import 残留会在 cooperation-main 直接报 TS2307）。

### T-1（=SHR-010/011 发送侧）Portal.vue 登出广播 + 500ms 重发停发 ✅
- 文件：`frontend/src/views/Portal.vue:266-346`。四处改动：
  1. `serviceWindows` 由响应式容器改为**普通 `Map`**——子窗口与门户跨源（:3001 ↔ :3002），Vue 读写响应式值时会对 `Window` 做 `__v_isRef`/`__v_raw` 探测，读跨源 Window 任意属性即抛 SecurityError，复用与广播整条链路会静默炸掉（本批浏览器实测踩过并已改回）。
  2. 新增 `serviceTimers: Map<key, intervalId>` + `stopAuthTimer/stopAllAuthTimers`：重发循环可按路停，登出与 `onUnmounted` 都停。
  3. `sendAuth` 只读 `localStorage` 当前值，**读不到就停表**，不再回退到打开窗口时捕获的旧 token（原 `localStorage.getItem('access_token') || token`）。
  4. `handleLogout` 顺序：停发 → `broadcastLogoutToChildren` → 清窗口表 → 发吊销 → `auth.reset()` → `router.push('/login')`；`openService` 前校验本地凭据，无 token 直接引导登录。
- 验证（真实浏览器，Playwright chromium 完整渠道，全链路无 mock）`.logs/qa/b2_portal_sso_verify.py` **15/15 PASS**：登出前 1.6s 内子窗口收到 3 条 `SSO_AUTH`（证明 500ms 循环确在跑）→ 点"退出"后收到 1 条 `SSO_LOGOUT` 且此后 `SSO_AUTH` 为 0 条 → 子窗口 `access_token/refresh_token` 双双清空且观察窗内未被复活 → 登出前那枚 AT 打 8001 `/auth/me` **401「令牌已注销，请重新登录」**（走黑名单，非过期/世代）→ 重新登录后同一子窗口采纳新 token（否决名单不把人永久锁死）→ 全程门户无未捕获异常/控制台错误。复用路径另设 P3b：已开子窗口再点一次卡片，`focus + 重启重发` 不报错且继续补发。

## 二、本批 live 复验推翻并当场闭口的一处共享缺口（新登记）

**登出请求不带 Authorization → 后端写不出 `blacklist:{jti}` → 旧 AT 继续可用。**
首轮浏览器实测 P9b/P9c 两条 **FAIL**（`status=200 msg=success`），根因不在 Portal 侧：`packages/shared/src/request/index.ts:130-139` 的请求拦截器在**微任务**里才从 `localStorage` 现取 access token，而门户为绕开"已登录访问 /login 被守卫弹回 /"必须在**同一轮同步代码**里先清本地凭据——清在前、发在后，登出请求就带着空头出去，`login_router.py:41-49` 解析不出 access jti，RT 虽被消费、AT 黑名单却没写，登出对旧 AT 形同无效。
- 修法（落共享层，六个 SPA 同时受益）：`packages/shared/src/auth/index.ts:48-57` `logoutApi` 增第二参并把 `Authorization` 显式写进该请求的 headers（拦截器只在读得到 token 时覆盖，读不到即沿用，两种情况都是当前这枚）；`:163-172` `logout()` 在 `await` 之前同步取走 AT/RT 两枚令牌。
- 复验：同一 harness 改前 13/15（P9b/P9c FAIL）→ 改后 **15/15**，P9b 401、文案逐字为"令牌已注销，请重新登录"。台账登记见 `status/shared-packages.md` 待修项 12。

## 三、B1 遗留转呈项闭口：登录签发的 AT 也带 epoch（UACA-006 残留）

- 文件：`packages/shared-python/ywjg_common/auth/auth_service.py:123-132`：`login()` 读 `rt-epoch:{uid}` 后随 AT 一起签出（`extra={"org_id","epoch"}`），与 B1e 的 refresh 侧对齐；`epoch` 读取上移到签 AT 之前（原代码在存 RT 时才读，顺序无用）。
- 为什么此前不动：补齐等于"改密即踢下线"跨全域生效，会打断非 uaca 域门户会话，B1 明确写"需 B2/B9 口径确认"。本批按"代码可修项全做"口径确认执行，并用 live 证明副作用可控（C12）。
- 验证（12 项 C1–C12 全 PASS）：8001 登录 AT 的 `epoch` 与键文件 `rt-epoch` 逐值相等且同带 `org_id`（C1–C3）→ 管理员 `POST /users/{uid}/reset-password` 后世代自增 0→1（C5）→ **同一 AT 立刻 401**，8001/8002 文案均为"登录凭证已失效（密码已变更），请重新登录"（C6–C8），不再是等 ≤30min 自然过期；旧 RT 同步失效（C9）；新密码重登拿到的 AT 带新 epoch 且可用（C10–C11）；探针改密不牵连管理员会话（C12，epoch 键按 uid 隔离）。

## 四、总验证账

- `.logs/qa/b2_verify.py` **38/38 PASS**（A1–A6 CM-026 / B1–B5 CM-019 / C1–C12 epoch / D1–D10 源码闸门 / E1–E3 收尾）。
- `.logs/qa/b2_portal_sso_verify.py` **15/15 PASS**（改前 13/15，两条 FAIL 见 §二）。
- 单元：`qa-tests/unit` **93 passed**（B1 的 79 + 本批 `test_shared_token_policy.py` 14）+ `node --test qa-tests/unit/shared_session_safety.test.ts` **12 passed**。
- 六个 SPA `vue-tsc --noEmit` 全 exit=0（共享 `auth/index.ts` 签名改动面由 cooperation-main 覆盖真实存在——B1 已做过注入类型错误的负控）。
- 探针回收：`sys_user / sys_role / admin.t_admin_incident / audit_log(user_name=qa_b2_probe)` 残留 **0/0/0/0**（E2）；临时生产实例 :8009 已退出（E3）。

## 五、未动与遗留

- 未动：`services/administration|bern-drg|data-front|quota|uaca-pre` 五域前端组件（含各自 `components/Layout/*`，同名不同物，属各单元）；`env.conf` 的 `APP_ENV/APP_DEBUG/REDIS_ENABLED`（B8 部署）；`docs/`、`qa-tests/reports/06-mysql-migration-deep-qa-report.md` 等非本批产物；本批无新增迁移，已应用迁移字节与校验和未动。
- 遗留（产品口径，未单方面改）：CM-015 `_org_where` 的 `OR org_id IS NULL` 语义、CM-017 督导合格率分母与空数 100%、CM-024 `global_search` 缺 org/dept 过滤——三条仍归产品决策后由本单元实现。
- 遗留（数据一致性）：`sys_user.org_id=1` 悬挂（institution 无 id=1）致 `/auth/me` 的 org 为 null，写侧在 uaca 域，CM-014 的服务侧兜底删除已复核通过。
- 未收敛的消息刷屏面：`request/index.ts` 5xx 分支未走 `throttledError`（B1 §四.5 已登记，非本批编号项）。
