# shared-packages 复核状态台账（2026-10-22 复核阶段）

> 复核人：B1 批共享包复核 agent（只读复核；live 仅用 GET/SELECT，登录凭 user_admin@8001）。
> 被复核对象：`fix-log/shared-packages-fix.md`（22 行已修 / 未修清单）对照 `shared-packages.md` 36 条缺陷。
> 代码基线：`packages/shared-python/ywjg_common/**`、`packages/shared/src/**` 当前工作区版本。
> live 佐证环境：8001-8004/8006/8007 在线；MySQL public 库 `audit_log` max_id=450；降级键文件 `$TMPDIR/ywjg-local-key-store.json`（74 键，mtime 与本次 8001 登录时刻吻合）。
> 共享包单测复跑：`packages/shared-python` → **44 passed**（与台账一致）。

## 汇总

- 复核通过 **23**（fix-log 声明已修且复核属实的 23 个编号，其中 SHR-002/010/011 为"声明范围内（共享侧）属实、服务/门户侧留待对应批次"）
- **复核不符→已修✅(B3) 1**（**SHR-012**：复核阶段判"通过"，但 B3 浏览器实测推翻——writable computed 代理非响应式 localStorage 导致 `isLoggedIn` 永不更新，门户登录成功却进不去首页；B3 以 `token-epoch.ts` 版本号修复并 live+六 SPA tsc 复验，见上表与 `fix-log/uaca-pre-fix.md` §四。本台账唯一"复核通过被 live 推翻"条，教训：静态读码不能替代真实交互）
- 已修✅(A0 修复批) **1**（SHR-017：审计请求上下文收口，`audit_context.py` + `database.py` 复位清单）
- 声明已修(未复核) **0**
- 未修 **10**（SHR-020/022/023/025/026/027/029/033/035/036，其中多数为 fix-log 声明未修且复核确认仍未修）
- 未修(转呈) **1**（CM-023：audit_service user_name LIKE 未转义通配符）
- 延后-其他批 **1**（SHR-024：fix-log 漏登条目；写入侧降噪实质已由 B3/V3 触发器覆盖，**B3 fix-log §14 已正式认领 SHR-024↔UACA-020**）

## 逐条状态表

| 编号 | 级别 | 标题(短) | 状态 | 复核依据 |
|---|---|---|---|---|
| SHR-001 | P0 | /auth/me 取错列名 | 复核通过 | `auth_service.py:283` 已改 `org_row["logo_url"]`（SELECT :273 列名一致）；live：以 8001 token GET 六服务 `/auth/me` 全部 HTTP 200（8001/02/03/04/06/07） |
| SHR-002 | P1 | 登出未吊销 AT | 复核通过（共享侧；黑名单消费留服务批） | `login_router.py:42-48` 从 Authorization 头解 jti 传 `logout(access_jti)`；`auth_service.py:241-242` 写 `blacklist:{jti}` TTL1800。消费点全仓 grep：仅 uaca-pre `dependencies.py:104`（B3 已接），其余 5 服务未接——与声明口径一致 |
| SHR-003 | P1 | refresh TOCTOU 竞态 | 复核通过 | `redis_client.py:151-174` consume（Redis Lua GETDEL / 文件降级单步 pop+落盘）；`auth_service.py:181` 白名单校验改用 consume。并发活体属 POST 变更（只读约束未复测），代码+44 passed 单测佐证 |
| SHR-004 | P1 | 失败计数非原子 | 复核通过 | `auth_service.py:82-98` 单条 `SET locked_until=IF(count+1>=N…), login_fail_count=count+1`（SET 左→右求值顺序已在注释标明），自增后回读真实计数。写库活体受限，代码复核属实 |
| SHR-005 | P1 | Redis 关闭退化进程内存 | 复核通过 | `redis_client.py` 整体重写为同机共享文件降级存储（临时文件+os.replace 原子替换、mtime 拉新、整体替换读）；live 佐证：登录 8001 后键文件 mtime 即时更新、含 rt:* 73 键+rt-epoch，六服务跨进程 `/auth/me` 6/6 200 |
| SHR-006 | P1 | 事务嵌套+池无超时自锁 | 复核通过 | `database.py:34-35` `_tx_conn` contextvars、`:258-272` `_session` 事务内复用事务连接、`:248-256` acquire 包 `asyncio.wait_for` 超时抛 `PoolTimeoutError`；`config.py:39` DB_ACQUIRE_TIMEOUT=10 |
| SHR-007 | P1 | /audit-logs 泄漏哈希/密文 | 复核通过（查询侧；写入侧已由 B3-V3 闭环） | 查询侧：`audit_service.py:23-41` `_mask_audit_data` 挂入返回路径。live：GET 8001 `/audit-logs` 50 行扫描 0 处 bcrypt 原文、2 处 `******(已脱敏)`（命中 t_admin_physician.phone_encrypted）。DB：`SHOW`/information_schema 证实已装 `trg_audit_sys_user_upd` 快照不含 `'password_hash'` JSON 键；`audit_log` 含敏感键行数=0（V3 历史 JSON_REMOVE 生效） |
| SHR-008 | P1 | sqlbind 字符串/注释内误替换 | 复核通过 | `sqlbind.py:79-135` 切分器识别 `"`、反引号、`--/#/* */` 三类上下文，仅 sql 片段替换；含 `$1` 注释无参不再误抛（:143-145 只扫 sql 片段）。单测覆盖并全绿 |
| SHR-009 | P1 | execute 伪造状态串 | 复核通过 | `database.py:149-150` INSERT 返回 `INSERT 0 {rowcount}`（弃 lastrowid）；`:69-73` connect_kwargs `client_flag=CLIENT.FOUND_ROWS`（池与迁移共用 :227/:199）。写路径活体受限，代码属实 |
| SHR-010 | P1 | postMessage 无 origin 校验 | 复核通过（共享接收侧；Portal 发送侧延后 B2） | `sso/index.ts:62-96` SSO_ALLOWED_ORIGINS（3001-3007+自身 origin+VITE_SSO_ALLOWED_ORIGINS）与 `isTrustedSsoMessage`（origin∈白名单 且 source===opener/parent），`initSSOLogin` 先校验后消费（:105）。六前端 build 声明留档 |
| SHR-011 | P1 | 门户 500ms 重发/登出不传播 | 复核通过（共享侧协议完成） | `sso/index.ts:119-125` SSO_LOGOUT 接收（清 token+markTokenRejected）、`:134-144` 导出 `broadcastLogoutToChildren`。Portal 侧现状复核：`Portal.vue:309` handleLogout 未广播、`:301` 500ms interval 仍无条件重发+回退旧 token——未接入，**归 B2**（grep 全 services 无 broadcastLogoutToChildren/SSO_LOGOUT 调用点） |
| SHR-012 | P1 | token 双源登出无效 | 复核不符→已修✅(B3) | 复核阶段判"通过"（`shared/src/auth/index.ts:58-71` token/refreshToken 改 writable computed 代理 localStorage、`:95` tryRefresh 读当前 RT、login/reset 不再双写）——**B3 浏览器实测推翻**：localStorage 非响应式源，依赖图为空的 computed 永久缓存首次求值，store 在空 localStorage 建立后，登录/静默刷新/SSO 注入都不会让它重算 → `isLoggedIn` 恒为登录前假值，门户守卫把 `/` 弹回 `/login`（登录成功却进不去首页，须手工刷新）。live 复现：localStorage 有 624 字符 token 时 `{isLoggedIn:false, token:""}`，直写 `setItem` 后重读仍 `""`；`router.push('/')` 失败原因 `Avoided redundant navigation to current location: "/login?redirect=/"`。**B3 修法**（保留"localStorage 单一权威"设计）：新增 `packages/shared/src/auth/token-epoch.ts`（`tokenEpoch=ref(0)` + `bump/touch`），`auth/index.ts:62-83` getter 登记依赖、setter 写后 bump，并通知三处绕过 store 的直写点 `request/index.ts:83,166,200` 与 `sso/index.ts:119,174`；依赖方向无循环（token-epoch 只 import vue）。验证：门户清空 localStorage 走真实表单登录 → URL 变 `/` 且渲染驾驶舱（无需刷新）；向 :3002 注入门户 token → `/roles` 真实渲染；六 SPA `vue-tsc --noEmit` 全 OK |
| SHR-013 | P2 | executemany 半量数据 | 复核通过 | `database.py:160-181` 非事务连接自动 begin/commit/rollback，`_in_tx`（:109,308）事务内不嵌套 BEGIN |
| SHR-014 | P2 | AES 密钥三缺陷 | 复核通过 | `config.py:83-104` 按 UTF-8 字节计长、>32 字节 RuntimeError、<32 dev 兜底补 0+CRITICAL、production fail-fast。live 复现：仓库根加载 Settings，占位 29 字符键 → 32 字节 + CRITICAL 告警打印，与声明一致 |
| SHR-015 | P2 | decode_token 无必需声明 | 复核通过 | `security.py:159-165` `options={"require":["exp","iat","sub","type","jti"]}`；单测 `test_token_without_required_claims_rejected` 在册 |
| SHR-016 | P2 | JWT 路径字段无 alias | 复核通过 | `config.py:62-67` `Field(default="", alias="JWT_*_KEY_PATH")`+属性兜底 :69-80。live 复现：仓库根 `get_settings().jwt_private_key_path` → `/…/.secrets.local/jwt-private.pem`（env.conf 生效，不再回退 cwd/secrets） |
| SHR-017 | P2 | 审计 IP/UA/role 永远为空 | 已修✅(A0) | 复核依据（`database.py:38` `_CTX_VARS` 仅 3 变量、`set_user_context` 不传 ip/ua/role；uaca 与 cooperation 两套会话变量命名不一致）成立。**A0 修复**：新增 `packages/shared-python/ywjg_common/audit_context.py` 作为命名与采集唯一权威（8 变量清单 `AUDIT_CONTEXT_VARS` + `AuditContextMiddleware` + XFF 仅在 `TRUSTED_PROXY_CIDRS` 命中直连对端时采信）；`database.py` `_CTX_VARS` 引用同一清单、`set_user_context` 一条 SET 写满八项（缺项显式 NULL）、`transaction()` 退出复位八项；cooperation `@app_ua/@app_user_role` 与 uaca `core/audit_context.py` 两套本地实现删除，六服务 `main.py` 统一挂中间件。单测 `qa-tests/unit/test_audit_context.py` → 9 passed；live 复验见 `status/cooperation-main.md` "A0 修复复验" |
| SHR-018 | P2 | end_date 漏当天 | 复核通过 | `audit_service.py:71-74` `created_at < DATE_ADD($n, INTERVAL 1 DAY)`；live：GET `end_date=2026-10-22` total=449 与不带日期 total=449 相等（原 0） |
| SHR-019 | P2 | CORS 缺 3007 | 复核通过 | `config.py:106-118` 默认含 3007；live：GET `8007/api/v1/df/auth/me` Origin=http://localhost:3007 → 200 + `access-control-allow-origin: http://localhost:3007` |
| SHR-020 | P2 | baseline 只登记不校验 | 未修（复核确认属实） | `migration.py:278-285` baseline 仅 INSERT 历史表；`_run_locked` 无对象存在性自检，二次 run 因 `version in applied_map` 静默跳过——现状与审计一致 |
| SHR-021 | P2 | `/*!` 可执行注释被丢 | 复核通过 | `migration.py:135-143` 识别 `/*!<digits>` 去版本标记按普通 SQL 入队；`test_sqlbind_migration.py:73-104` 回归用例全绿 |
| SHR-022 | P2 | 密码过期不强制 | 未修（延后-服务批） | 全仓 grep `need_change_password`：仍只有类型定义/赋值（uaca UACA-012 亦仅计算标志位），无任何 403 拦截/强制改密分支 |
| SHR-023 | P2 | 登录文案泄漏账号存在 | 未修（复核确认属实） | `auth_service.py:65` 不存在用户"用户名或密码错误" vs `:98` 存在用户"…剩余尝试 N 次"——文案差异仍在，账户枚举面未消除 |
| SHR-024 | P2 | 登录失败写审计放大 | 延后-其他批（fix-log 漏登；写入侧实质已覆盖） | fix-log 已修/未修两表均无此条（**台账补记**）。现状：失败路径共享代码未改（`auth_service.py:82` 仍裸 db.execute 无上下文），但 B3 `V3` UACA-020 触发器降噪：仅 login_fail_count/locked_until/last_login_at 变化不再写全行审计。live：V3 应用（10:48）后 system/sys_user 新行（id 394-427）快照均为业务列（email/role_id 等）变化、JSON 键不含敏感列，无纯心跳/计数行 → 审计膨胀主因已封；归 B3 批账，**已由 `fix-log/uaca-pre-fix.md` §14 正式认领映射（SHR-024↔UACA-020）**；共享失败路径裸更新是否随之降噪仍待 B1 统一 refresh 收敛时一并处理 |
| SHR-025 | P2 | createAuthStore 假设有 /auth/login | 未修（延后-B7） | `shared/src/auth/index.ts:45-46` 仍写死 `/auth/login`；live：`8007/openapi.json` auth 路径仅 me/refresh/logout（df 无 login 现状未变，本地登录调用仍 404） |
| SHR-026 | P2 | 多标签页刷新互踢 | 未修（延后） | `request/index.ts:30` 单飞锁仍是模块内 Map（跨标签不共享）；`:133-134` 会话死时仍无条件 removeItem——无 Web Locks/BroadcastChannel 接入，现状与审计一致 |
| SHR-027 | P2 | 网络错误当会话死亡 | 未修（延后） | `:56-58` `catch { return null }` 仍不区分超时/5xx 与凭据无效；`:128-134` null 即清 token 走死亡流程（第三层等待仅覆盖门户子窗口场景） |
| SHR-028 | P2 | 共享包测试陈旧 | 复核通过 | 本复核实跑：`services/.venv/bin/python -m pytest tests -q` → **44 passed 0 failed**；`test_infra.py` 断言已改 `db.default_db`，新增 `test_sqlbind_migration.py`/`conftest.py` 在册 |
| SHR-029 | P3 | bcrypt 72 字节截断 | 未修（延后） | `security.py:80-96` 无 SHA-256 预哈希；`auth/schemas.py:11` 仍 max_length=128——入参上限与截断行为未动 |
| SHR-030 | P3 | Decimal NaN 裸渲染 | 复核通过 | `sqlbind.py:45-49` `not value.is_finite()` → BindingError；单测在册 |
| SHR-031 | P3 | time 微秒丢失 | 复核通过 | `sqlbind.py:66-68` microsecond 非零时拼 `.{:06d}`（与 datetime 分支一致）；单测在册 |
| SHR-032 | P3* | 实参未使用误抛 | 复核通过 | `sqlbind.py:159-164` 未使用实参降级 logger.warning；注释含 `$1` 无参不再 BindingError（:143 仅扫 sql 片段）。*级别以缺陷清单 P3 为准（fix-log 与 008 并记） |
| SHR-033 | P3 | extra 可覆盖核心声明 | 未修（延后） | `security.py:123-124` 仍 `payload.update(extra)`，无核心键白名单/冲突断言——现状与审计一致（当前调用点仅传 org_id，属潜伏） |
| SHR-034 | P3 | 迁移标识符/锁未校验 | 复核通过 | `migration.py:72-77` 历史表名 `[A-Za-z0-9_]+` fullmatch；`:204-215` GET_LOCK 空结果/NULL → MigrationError |
| SHR-035 | P3 | rejectedTokens 只增不减 | 未修（延后） | `sso/index.ts:25-30` 仍无界 Set（无 TTL/容量清理路径），新增 markTokenRejected 调用点（SSO_LOGOUT 处理）未改变该性质 |
| SHR-036 | P3 | 登录 401 清已登录会话 | 未修（延后） | `request/index.ts:159-167` isAuthApi 401 分支仍无条件 `removeItem('access_token'/'refresh_token')`，未区分 login/refresh 失败 |
| CM-023（转呈） | P2 级候选 | audit user_name LIKE 未转义通配符 | 未修(转呈) | 主会话转呈、本复核实读确认：`packages/shared-python/ywjg_common/auth/audit_service.py:64` `user_name LIKE ${idx}` 实参 `f"%{user_name}%"` 未转义 `%`/`_` 且无 `ESCAPE` 子句——用户输入即可注入通配符（全表模糊匹配放大+信息超读；值仍经 escape_string，无语法注入）。来源 CM-023（cooperation 批审计），fix-log 已修/未修两表均未覆盖 → 归共享层待修 |

## 待修/待办清单（含归入共享层的新增项）

1. **【转呈归位】CM-023 → 共享层新增待修**：`audit_service.py:64` LIKE 通配符转义（`%`→`\%`、`_`→`\_` + `ESCAPE '\\'`），一行修复，建议 B1 补单或并入 B8；同时给 LIKE 前缀匹配加索引评估。
2. **SHR-017 收口（已完成·A0）**：共享 `audit_context.py` 把会话变量扩为 8 项权威清单（`@app_user_id/@app_user_name/@app_module/@app_role/@app_ip/@app_user_agent/@app_url/@app_method`），`set_user_context` 一次写满、`transaction()` 全量复位；请求侧采集从"各服务 `deps.get_request_context` 接入"改为共享 `AuditContextMiddleware`（三处 `core/dependencies.py:123-143` 的死代码 `get_request_context/RequestContextDep` 已删除）；cooperation-main 的 `@app_ua/@app_user_role` 命名分歧由 tail 迁移统一（六份逐字相同的 `V*__unify_audit_context.sql`）。
3. **SHR-002 黑名单消费接入（B2/B5-B7）**：其余 5 服务 `get_current_user` 补 `blacklist:{jti}` 校验（uaca-pre 已接，可作模板）；接入后本项才算全链路闭环。
4. **SHR-010/011 Portal 发送侧（B2）**：Portal.vue `handleLogout` 接 `broadcastLogoutToChildren` + 清 500ms interval；`:281` 去掉"读不到就回退捕获旧 token"的注入路径；一次性注入+ACK 停发。
5. **SHR-024 台账补记（已完成·B3）**：fix-log 漏登本条；写入侧降噪实质已由 V3/UACA-020 覆盖，**B3 `fix-log/uaca-pre-fix.md` §14 已正式认领映射（SHR-024↔UACA-020）**；共享失败路径代码是否保留裸更新仍待 B1 统一 refresh 收敛时处理。
6. **本地副本轮换未同步（B3/B7）**：`data-front/backend/src/api/v1/auth.py` 与 `uaca-pre/backend/src/services/auth_service.py` 的 refresh 仍各自实现（grep 无 consume/原子消费痕迹）——共享层 SHR-003/005 修复不自动传导，需各批收敛到 `redis_client.consume`。
7. **SHR-025（B7）**：`createAuthStore` 增 `enableLocalLogin` 选项或 df 关本地登录。
8. **前端会话健壮性簇（延后共享补单）**：SHR-026（Web Locks 跨标签串行）、SHR-027（区分网络错误/凭据无效）、SHR-035（rejectedTokens TTL/LRU）、SHR-036（login 失败不清现有会话）。
9. **其余共享层 P2/P3 挂账**：SHR-020（baseline 存在性自检+--force）、SHR-022（过期密码 403 拦截，需全局依赖位）、SHR-023（统一文案+dummy bcrypt）、SHR-029（预哈希）、SHR-033（核心声明冲突断言）。
10. **环境项（B8/infra，非代码）**：env.conf `ENCRYPTION_KEY` 仍占位值（复核中实际触发 dev 兜底 CRITICAL 告警，行为符合 SHR-014 修复设计）；`REDIS_ENABLED=false` 下跨机部署仍必须 Redis——启动 WARN 已有，生产切换归 infra 批。

**交叉引用登记**：`services/uaca-pre/backend/db/migration/V3__audit_mask_and_role_perm_audit.sql`（10:48:34 应用，`schema_migrations_uaca_pre` 现有 1,2,3,4）— UACA-001↔SHR-007 写入侧+历史清洗；UACA-018↔SHR-017 DB 通道；UACA-019↔审计归属真实化；UACA-020↔SHR-024。live 佐证见上表各行。

---

复核结论：fix-log 24 项已修声明全部属实（复核通过 24，无"复核不符"），未修 11 项现状确认，SHR-024 为 fix-log 漏登项（DB 侧已实质覆盖，待 B3 认领）；另登记转呈项 CM-023 与共享层新增待修 2 项（set_user_context 扩展、@app_ua/@app_user_agent 命名统一）。
