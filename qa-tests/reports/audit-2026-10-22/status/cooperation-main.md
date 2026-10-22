# cooperation-main 复核状态台账（2026-10-22 复核阶段）

> 复核方式：只读。以 B2 fix-log（`fix-log/cooperation-main-fix.md`）声明为索引，逐条读当前 `services/cooperation-main/**` 与 `packages/shared*` 代码 + `git diff @50eca8b` 比对；live 仅执行 GET / SELECT（8001 + MySQL med_admin）。写路径类修复（create/delete 的 422/404）不做 live 复跑，按代码路径判定并在依据中注明。
> 跨批事实：B1 已改 `packages/shared-python`、`packages/shared`；B3 于 10:48 应用 `services/uaca-pre/.../V3__audit_mask_and_role_perm_audit.sql`，**重建了同名的 `public.sp_audit_log`**（覆盖 B2 于 10:19 应用的 V3），这是 CM-010 判"复核不符"的直接原因。
> 迁移登记实况（SELECT）：复核阶段 `schema_migrations_cooperation_main` = 1,2,3；A0 修复批追加 4（`unify_audit_context`）；`sys_permission` 已由 uaca V4 播种 111 行。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 复核通过 | 13 | CM-004 005 007 008 009 014 016 018 020 022(部分) 023 031 032 |
| 声明已修(未复核) | 0 | — |
| 已修✅(A0 修复批) | 1 | CM-010 |
| 已修✅(B1 二轮 / B1e 转呈闭口) | 5 | CM-006 027 029（B1e）、CM-011 028（B1 二轮，CM-028 与 SHR-035 同因） |
| 复核不符 | 0 | —（原 CM-010 已在 A0 收口） |
| 未修（本单元残余/未动） | 4 | CM-019 025 026 030 |
| 延后-其他批 | 6 | CM-001 002 003 012 013 021（原 10 条中的 006/027/028/029 已由 B1 兑现，见上两行） |
| 延后-产品 | 3 | CM-015 017 024 |

合计 13 + 0 + 1 + 5 + 0 + 4 + 6 + 3 = **32**（全部条目已逐条复核，无"声明已修(未复核)"）。

## 逐条状态表

| 编号 | 级别 | 标题(短) | 状态 | 复核依据 |
|---|---|---|---|---|
| CM-001 | P0 | /auth/me 取不存在的 org_logo_url | 延后-其他批 | 根因在共享件，B1 SHR-001 已修并核实：`auth_service.py:281` 现取 `org_row["logo_url"]`；live `GET /auth/me` → 200（org=None，因 user_admin.org_id=1 悬挂，见 CM-014） |
| CM-002 | P0 | 审计 API 明文返回 password_hash/密文 | 延后-其他批 | 查询侧：`audit_service.py:22-39 _mask_audit_data` 白名单脱敏（live `GET /audit-logs` 见 `phone_encrypted:"******(已脱敏)"`）；写入侧+历史清洗：B3 `uaca V3` 已生效，SELECT `JSON_CONTAINS_PATH(before_data,'$.password_hash')` 计数 = 0（450 行全库）→ 跨批实质闭环 |
| CM-003 | P1 | 审计 end_date 漏当天全天 | 延后-其他批 | `audit_service.py:56-60` 改 `created_at < DATE_ADD($n, INTERVAL 1 DAY)`；live `?end_date=2026-10-22` total=449（审计原为 0） |
| CM-004 | P1 | overview?dept_id= 必 500 | 复核通过 | `dashboard_service.py:69-79` 改 `EXISTS (… t_admin_physician dp WHERE dp.id=c.physician_id AND dp.dept_id=$n AND dp.is_deleted=0)`；live `?dept_id=901` → 200 |
| CM-005 | P1 | 软删同码重建 500 + 错误外泄 | 复核通过 | `sql/institutions.py:25-27` EXISTS_BY_CODE 去 `is_deleted=0` 并回传该列；`institution_service.py:64-74` 区分"已存在/已被历史机构占用"→422。写路径不做 live 复跑，代码路径与文案一致 |
| CM-006 | P1 | refresh 签发的 token 丢 org_id | 延后-其他批(B1未兑现)→**已修✅(B1e)** | **仍未修**：`auth_service.py:192-207` refresh 的 SELECT 未取 `u.org_id`、`create_access_token(...)` 无 `extra`，而 login 侧 `:113-118` 仍带 `extra={"org_id"}`。B2 声明"归 B1"，B1 fix-log 未列该项 → 转呈 B1 补修 → **B1e 已修**：共享 `packages/shared-python/ywjg_common/auth/auth_service.py:203-226` 与 uaca 本地副本 `services/uaca-pre/backend/src/services/auth_service.py:246-269` 两处 refresh 的 SELECT 都补 `u.org_id`，并 `extra={"org_id":…, "epoch":current_epoch}`（epoch 是同一处收敛带出的第三个缺口：刷新签出的 AT 原本无世代声明，改密吊销链只覆盖登录 AT）。live：8001/8002 各刷一次，新 AT `org_id=1` 与真表 `sys_user.org_id` 逐值相等、与登录 AT 无漂移，且新 AT 仍可 `GET /auth/me` 200（`.logs/qa/b1e_verify.py` 27/27 PASS）；单元 `qa-tests/unit/test_shared_refresh_claims.py` 9 passed |
| CM-007 | P1 | 驾驶舱/门户展示伪造数据 | 复核通过 | `LeaderDashboard.vue` mock 待办数组/94.5·97.2·88.6·3.2 硬编码/6 组假趋势/三个假环形柱图/`['1月'..'6月']` 假轴全部删除，待办改 `loadTasks()` 调 `getPendingTasks({limit:8})`，失败/空走空态与"—（数据建设中）"；`Portal.vue:200-235,346-354` 同步（mock 预警数组 → `ref([])` + `el-empty`） |
| CM-008 | P2 | "核心制度执行率"实为资质合规率 | 复核通过 | 两处该卡标签均改为"资质合规率"，与所绑 `credential_compliance_rate` 一致；`supervision_pass_rate` 仍未上卡（fix-log 已声明不重算口径，一致） |
| CM-009 | P2 | 机构 CRUD 审计记 system/0 | 复核通过 | `institution_service.py:44-62 _run_write`：事务内 `db.set_user_context(conn, operator_id, None, "institution")` + 请求上下文，create/update/delete 三条写全部经它；路由传 `user.user_id`。DB 最新 institution 行(id=368)仍 0/system，但该 institution（id=18 TESTFIX1022）`created_by IS NULL`，为 B3 直连 SQL 写入，非本服务 API → 不作反证；写路径未复跑 |
| CM-010 | P2 | 审计触发器不回填 url/method/ip/ua/role | **已修✅(A0)** | 复核阶段判"复核不符"的依据（B3 uaca V3 重建同一 `public.sp_audit_log`，现体不写 request_url/request_method 且只读 `@app_role/@app_ip/@app_user_agent`，本服务应用层 `@app_url/@app_method/@app_ua/@app_user_role` 无消费方）成立。**A0 修复**：会话变量命名以 `packages/shared-python/ywjg_common/audit_context.py::AUDIT_CONTEXT_VARS` 八项为唯一权威，请求侧上下文改由共享中间件采集（本服务 `institution_service.py` 的 `_set_request_context`/`_REQUEST_CTX_VARS` 与 `api/v1/institutions.py::_request_ctx` 已删除，写路径只调 `set_user_context`）；六服务分发逐字相同的 tail 迁移（cooperation V4 等，校验和同为 `86537659ca98…`）重建 `sp_audit_log` 补齐 request_url/request_method。live 复验见下方"依据"补记 |
| CM-011 | P2 | 黑名单只写不读，登出后 AT 仍可用 | 未修(读侧本单元)→**已修✅(B1 二轮)** | 写侧 B1 已修（`login_router.py:35-51` 解析 access jti → `auth_service.py:240-242` 落 `blacklist:{jti}`）；读侧仍缺：`services/cooperation-main/backend/src/core/dependencies.py` 全文无 blacklist 查询（grep 全仓仅 2 处命中均在共享写侧）。B2 把它整体归 B1 不准确——消费点属本单元 → **B1 二轮已闭**：六个 `core/dependencies.py` 收敛为 `ywjg_common/auth/guard.py` 的 shim（本文件现 27 行，仅 `configure()` + 转发），吊销判定落在共享 `guard.py:120` 对 `blacklist:{jti}` 的读取；live（8001，本单元端口）：登录→刷新→登出（带 Authorization）→同一 AT `GET /auth/me` 401（`.logs/qa/b1e_cm029_verify.py` "登出后同一 AT 被拒" PASS），六服务 6/6 同口径复验见 `status/shared-packages.md` 待修项 3 |
| CM-012 | P2 | postMessage 不校验 event.origin | 延后-其他批 | B1 SHR-010 已修并核实：`packages/shared/src/sso/index.ts:57-101` 新增 `SSO_ALLOWED_ORIGINS` + `isTrustedSsoMessage(event)`（origin 白名单且 `event.source === window.opener/window.parent`），`initSSOLogin` 先校验后消费 |
| CM-013 | P2 | 登录失败计数非原子 | 延后-其他批 | B1 SHR-004 已修并核实：`auth_service.py:78-96` 单条 `SET locked_until=IF(login_fail_count+1>=N,…), login_fail_count=login_fail_count+1` 后回读真实计数 |
| CM-014 | P2 | 悬挂 org_id 静默兜底第一个机构 | 复核通过 | `institution_service.py:147-161`："第一个启用机构"兜底已删除，悬挂时 WARN 并返回 None；live `/auth/me` org=null 与之一致。注：`sys_user.org_id=1` 悬挂本身（institution 无 id=1）仍在，属数据一致性/ uaca 侧 |
| CM-015 | P2 | `_org_where` 用 OR org_id IS NULL | 延后-产品 | `dashboard_service.py:53-57` 原样：`AND (t.org_id = $n OR t.org_id IS NULL)`，NULL 行对全部机构可见；口径需产品定（fix-log 归类一致） |
| CM-016 | P2 | alerts severity 过滤在 LIMIT 后 + expired 丢失 | 复核通过 | `dashboard_service.py:290-398`：credential 分档 CASE 下推 WHERE、supervision 在非 urgent 档跳过、incident 用 `(ir.incident_level>=3)=$n` 布尔下推，`severity_order={"expired":0,"urgent":1,"warning":2,"notice":3}`；前端 `dashboard.ts:63` 注释与 Portal/LeaderDashboard 的 expired→红 已同步。live `?severity=urgent` → 200 []（当前无匹配数据，未做数据级复现） |
| CM-017 | P2 | 督导合格率分母剔除未完成 + 空数显示 100% | 延后-产品 | `dashboard_service.py:130-146` 分母仍 `SUM(CASE WHEN result IS NOT NULL …)`；`:547` `compliance_rate = 100.0`（空数据）仍在 → 与声明一致，待产品口径 |
| CM-018 | P2 | pending-tasks status 收而不实现 | 复核通过 | `dashboard_service.py:173-277`：四路查询均按 `req.status` 生成 `st_cond` 并同步 LIMIT 占位（`${len(final_args)+1}` / physician 路 `${2+1}`）；live `?status=0&limit=3` → 200 |
| CM-019 | P2 | 门户读后端不存在的 dept_name | 未修(部分残余) | 已补：credential 预警 `LEFT JOIN department d ON p.dept_id=d.id` + 输出 `dept_name`、supervision 同（`dashboard_service.py:296-366`）；**残余**：incident 预警仍硬编码 `"dept_name": ""`（:388），且 `frontend/src/api/dashboard.ts:58-66` 的 `AlertItem` 接口仍未声明 `dept_name`（Portal 以 any 消费）→ 归本单元 |
| CM-020 | P2 | 删除不存在机构返回 200 假成功 | 复核通过 | `api/v1/institutions.py:74-84`：`delete_institution` 返回值 False → `raise NotFoundError("机构不存在或已删除")`（404）。DELETE 属写路径，未 live 复跑 |
| CM-021 | P2 | REDIS_ENABLED=false 致吊销跨服务失效 | 延后-其他批 | B1 SHR-005 把降级实现由进程内存改为同机共享文件存储（`redis_client.py:26-81`，原子替换 + mtime 拉新 + `_persist_file` 落盘时剔过期键）→ 原"重启失忆/多 worker 各存一份/跨服务 epoch 不通"已消解。**残余**：`env.conf:23 REDIS_ENABLED=false` 未变、auth 模块无 fail-fast（仅 `connect()` WARN :88-91）→ 归 B8 部署 |
| CM-022 | P2 | APP_DEBUG=true 外泄 SQL 细节 | 复核通过(部分) | `core/exceptions.py:110-118`：`debug_effective = app_debug and app_env != "production"`，生产固定"服务器内部错误"+ 单行 logger.error。残余：`env.conf` 仍 `APP_DEBUG=true`/`APP_ENV=development`，需 B8 保证生产 APP_ENV |
| CM-023 | P2 | LIKE 通配符未转义致全量外泄 | 复核通过 | `dashboard_service.py:428-430` 依次转义 `\ % _`；live `search?keyword=%` → total=0（修前 12 全量），关键词正常。**残余**：共享 `audit_service.py:60` `user_name LIKE %…%` 仍未转义（归 B1） |
| CM-024 | P3 | global_search 无机构/科室权限过滤 | 延后-产品 | `dashboard_service.py:436-460` 医师子查询仍只有 `p.is_deleted=0 AND (name LIKE …)`，无 `_org_where`；科室/制度同（与 fix-log"口径待产品定"一致） |
| CM-025 | P3 | 登录页 APP 扫码死功能 + 公网二维码 | 未修 | `frontend/src/views/Login.vue` 无任何改动（git status 干净），仍 `api.qrserver.com` 静态图 + 无校验接口 |
| CM-026 | P3 | /docs、/openapi.json 未鉴权暴露 | 未修 | `main.py:64-66` 仍无条件 `docs_url/redoc_url/openapi_url`；live 无 token `GET :8001/openapi.json` → 200 |
| CM-027 | P3 | refresh 不校验角色已软删 | 延后-其他批(B1未列)→**已修✅(B1e)** | **仍未修**：`auth_service.py:192-199` refresh 的 `JOIN sys_role r` 无 `AND r.is_deleted = 0`（login `:54` 有）→ B1 fix-log 未收录，转呈 B1 → **B1e 已修**：两处 refresh 改 `LEFT JOIN … AND r.is_deleted = 0`，`role_code IS NULL` 即 `AuthError("角色已失效，请联系管理员")`（401），报错点从 guard 前移到刷新现场。live：专用探针角色软删后 8001/8002 refresh 均 401 且 message 逐字为"角色已失效，请联系管理员"（不是"用户不存在"），软删前签出的旧 AT 在 guard 侧同样 401 → 两侧口径一致；修复前基线在同一探针上返回 200 并照常签出带 role 的 AT（`.logs/qa/b1e_before.out`） |
| CM-028 | P3 | rejectedTokens 名单只增不减 | 延后-其他批(B1未列)→**已修✅(B1 二轮)** | **仍未修**：`packages/shared/src/sso/index.ts:25 const rejectedTokens = new Set<string>()`，`markTokenRejected` 无 N 上限/无时间清理；且因 Portal 未发 SSO_LOGOUT（见待办 T-1），该名单实际仅由 /auth/me 401 路径填充 → 转呈 B1 → **B1 二轮已修**（与 SHR-035 同因同修）：新增 `packages/shared/src/sso/token-reject.ts`（`:14 REJECT_MAX_ENTRIES=200` 环形上限 + 按 JWT `exp` 记 TTL、无 exp 兜底 30min），`sso/index.ts:28/:123` 接入；单元 12 passed + 浏览器实测死 token 连续重发被否决、新 token 仍被采纳。发送侧（T-1 Portal）仍归 B2 |
| CM-029 | P3 | Redis 降级内存存储无容量上限 | 延后-其他批→**已修✅(B1e)** | B1 重写后 `_persist_file`（:66-81）落盘时过滤 `e<=now`，跨进程重载亦丢弃过期键；但本进程 `_memory` 仍只在 `_mem_get` 命中时惰性删（:114-121），无容量上限/LRU → 缓解但未彻底修，归 B1 → **B1e 已修**：`redis_client.py:29-36` 新增 `_MEMORY_MAX_KEYS=5000` 与 `_NO_EVICTION_PREFIX="blacklist:"`，`:72-92 _prune()` 在每次落盘前"先扫过期 → 仍超限再按插入序淘汰"，且**黑名单键不参与常规淘汰**（提前淘汰一条 `blacklist:{jti}` 等于让已登出的 access token 复活）；六个 `src/redis_client.py` 均为共享件 re-export，无副本需要跟修。live：注入 200 条已过期探针键后由服务端自身写入路径扫净（残留 0）、未过期活键集合逐条保留、本次登录 `rt:{jti}` 仍在册、登出后同一 AT 仍 401（`.logs/qa/b1e_cm029_verify.py` 10/10 PASS）；单元 `qa-tests/unit/test_local_key_store_cap.py` 5 passed |
| CM-030 | P3 | AppSidebar/AppLayout 死导航 | 未修 | `frontend/src/components/Layout/AppSidebar.vue`、`AppLayout.vue` 无改动（git status 干净），菜单仍指向 /physicians、/incidents（无路由 → 通配 404） |
| CM-031 | P3 | CSV 导出公式注入 | 复核通过 | `frontend/src/utils/export.ts:6-14`：首字符 `/^[=+\-@]/` 前置 `'` 后再做引号/逗号/换行转义 |
| CM-032 | P3 | 机构列表不过滤 status=0 | 复核通过 | `sql/institutions.py:12` 加 `AND i.status = 1`；live `GET /institutions` 仅返回 status=1 行（TESTFIX1022），软删 TEST01 未出现 |

## A0 修复复验（2026-10-22 15:37-15:41，MySQL localhost:3308）

修前（同一路径复现）：`POST /api/v1/cooperation/institutions` → `audit_log id=38`：`request_url/request_method/user_role/user_agent` 四列全 NULL，仅 `request_ip` 有值。

修后（live + 真表重算）：
- `POST /api/v1/cooperation/institutions` → `audit_log id=39`：`user_role=admin`、`request_method=POST`、`request_url=http://127.0.0.1:8001/api/v1/cooperation/institutions`、`user_agent=curl/8.21.0`、`request_ip=127.0.0.1` 五列全非空。
- 同一连接池随后 `PUT …/institutions/2`（curl 抑制 UA）→ `id=40`：`user_agent=NULL` 而其余四列有值 → 证明请求间不继承、不复位残留（原 `_CTX_VARS` 三项复位缺口已闭）。
- 库内 `sp_audit_log`：`information_schema.ROUTINES` 现体 `LIKE '%request_url%'=1`、`LIKE '%@app_role%'=1`、`LIKE '%@app_user_agent%'=1`、保留 `p_system = 1` 分支；六服务 `schema_migrations_*.unify_audit_context` 校验和同为 `86537659ca98…`。
- 探针数据已清理：`public.institution` 回到 0 行，`audit_log WHERE target_type='institution'` 0 行（上表 id=38/39/40 三条随探针一并删除，数值为本条复验当时读得）。

## 待办清单（未修项 + 转呈项，注明归属）

**T-1【转呈项·本单元 B2，P1-P2】Portal.vue 未接 SSO 登出广播与 interval 停发（SHR-011 发送侧 / SHR-010 配套）**
- 判定：**没接**。① `services/cooperation-main/frontend/src/views/Portal.vue` 全文无 `SSO_LOGOUT`、无 `broadcastLogoutToChildren` 引用；② 全仓 grep `broadcastLogoutToChildren|SSO_LOGOUT` 仅命中 `packages/shared/src/sso/index.ts`（接收端 + 导出工具），无任何调用方；③ `Portal.vue:309 handleLogout()` 只做 `auth.logout(); router.push('/login')`，不通知子窗口；④ `openService()` 的 `const timer = setInterval(() => … sendAuth(win), 500)`（:301-304）**仅以 `win.closed` 为停止条件**，登出与组件卸载（`onUnmounted` 只清 30s 的模块级 `timer`）都不清它，且 `sendAuth` 在 localStorage 清空后回退到捕获的旧 token（`localStorage.getItem('access_token') || token`，:281）→ 登出后仍每 500ms 向子窗口重发已登出 token；因 SSO_LOGOUT 从未送达，子窗口不会 `markTokenRejected`，注入照旧生效。
- 归属：cooperation-main（B2，Portal.vue）。依赖 B1 已就绪的接收端与 `broadcastLogoutToChildren`。
- 联动：与 CM-011（黑名单读侧未实现）叠加，登出后旧 access token 既能在后端继续用，又能被重新注入子窗口。

**T-2【转呈·B1→已完成·B1e】CM-006 refresh 丢 org_id**：共享 `auth/auth_service.py:203-226` 与 uaca 本地副本 `services/uaca-pre/backend/src/services/auth_service.py:246-269` 两处 refresh 同时补 `u.org_id` + `extra={"org_id","epoch"}`；live 27/27（`.logs/qa/b1e_verify.py`）+ 单元 9 passed。
**T-3【转呈·B1→已完成·B1e】CM-027 refresh 不校验角色软删**：两处 JOIN 改 `LEFT JOIN … AND r.is_deleted=0` 并前置"角色已失效"401；live 探针（专用角色软删）8001/8002 双路径 401 且文案指向角色。
**T-4【转呈·B1→已完成·B1 二轮】CM-028 rejectedTokens 无上限**：`packages/shared/src/sso/token-reject.ts`（TTL + `REJECT_MAX_ENTRIES=200`），与 SHR-035 同因同修；浏览器实测死 token 连续重发被否决。
**T-5【转呈·B1→已完成·B1e】CM-029 残余**：`redis_client.py:72-92 _prune()` 加 `_MEMORY_MAX_KEYS=5000` 闸门 + 过期清扫，黑名单键免于淘汰；live 10/10（`.logs/qa/b1e_cm029_verify.py`）+ 单元 5 passed。六个服务皆为共享件 re-export，无副本漏修。
**T-6【本单元 B2→已完成·B1 二轮】CM-011 读侧黑名单**：消费点已由六个 `core/dependencies.py`（现为 shim）落到共享 `guard.py:120`；live 8001 登出后同一 AT `/auth/me` 401，六服务 6/6 同口径。本单元无需再改。
**T-7【已收口·A0】CM-010 回归**：`public.sp_audit_log` 被 cooperation V3 与 uaca V3 先后 DROP/CREATE、会话变量命名不一致的问题，已由 A0 统一：命名权威 = `packages/shared-python/ywjg_common/audit_context.py::AUDIT_CONTEXT_VARS`（8 项），请求侧采集 = 共享 `AuditContextMiddleware`（六服务 `main.py` 统一挂载），重建脚本 = 各服务 tail 迁移 `V*__unify_audit_context.sql`（六份逐字相同，幂等冗余分发，符合 `docs/数据库Schema所有权与变更约定.md`）。本单元应用层不再自行 `SET` 会话变量（`institution_service.py`/`api/v1/institutions.py` 相关代码已删）。
**T-8【本单元】CM-019 残余**：incident 预警补 `dept_name`（或前端按 title/detail 兜底）+ `api/dashboard.ts AlertItem` 声明 `dept_name`。
**T-9【产品口径】CM-015 / CM-017 / CM-024**：NULL 机构行可见语义、督导合格率分母与空数语义、global_search 的 org/dept 过滤 —— 决策后由本单元实现。
**T-10【页面/契约决策】CM-025 / CM-026 / CM-030**：扫码 tab 下线或接真实 API、docs/openapi 按 `app_env` 禁用（CM-026 亦可归 B8 部署开关）、删除或补齐 AppSidebar/AppLayout 死导航。
**T-11【B8 部署】CM-021 / CM-022 残余**：生产启用 Redis（或 auth fail-fast）、`APP_ENV=production` 下强制 `APP_DEBUG=false`。
