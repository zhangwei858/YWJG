# shared-packages 修复日志（2026-10-22）

> 修复范围：仅 `packages/shared-python/**` 与 `packages/shared/**`（B1 批）。
> 复核原则：逐条先复核缺陷属实再修；DB 触发器迁移/各服务业务代码未动。
> 服务进程：为加载共享包新代码，重启了 5 个后端（8002/8003/8004/8006/8007 + 8001），
> 环境状态已恢复（`sys_user.locked_until=NULL, login_fail_count=0`，临时机构行已删除）。

## 已修（含验证证据）

| # | 缺陷 | 文件:行 | 改动摘要 | 证据 | 状态 |
|---|---|---|---|---|---|
| 1 | SHR-001 P0 | `ywjg_common/auth/auth_service.py:281` | `/auth/me` 机构分支改读 `org_row["logo_url"]`（原取不存在列 `org_logo_url` → KeyError 500） | 插入临时机构 id=1 后 `/auth/me`：cooperation/quota/admin/drg/df 全部 HTTP 200 且返回 org_name（修复前同请求 100% 500 `KeyError: 'org_logo_url'`，见审计复现）；临时行已删除 | 已修 ✅ |
| 2 | SHR-002 P1 | `ywjg_common/auth/login_router.py:35-51`、`auth_service.py:245-247` | logout 端点从可选 `Authorization` 头解析 access jti 传入 `auth_service.logout()`，黑名单写入真正生效；注释标明消费点在各服务 `get_current_user`（归属 B2-B7 批接入，本批不动服务代码） | logout（带 Bearer）→ 同机降级存储出现 `blacklist:{jti}`、`rt:{rtjti}` 已吊销；被登出的 RT 再次 refresh → 401「刷新令牌已失效」 | 已修（黑名单消费留服务批次）✅ |
| 3 | SHR-003 P1 | `auth_service.py:178-183`、`redis_client.py:194-208`、`database.py`（无） | refresh 白名单改原子消费：新增 `RedisClient.consume(key)`（Redis 用 Lua GETDEL，内存/文件降级用单步 pop），单一 RT 并发刷新只能一个胜出 | 同一 RT 5 并发刷新 `/auth/refresh`：`[401,200,401,401,401]` 恰好 1 次 200（审计原 4/5 成功）；轮换链上新 RT 可正常轮换（200） | 已修 ✅ |
| 4 | SHR-004 P1 | `auth_service.py:78-96` | 非原子读改写改为单条原子自增 `SET locked_until = IF(login_fail_count + 1 >= N, ...), login_fail_count = login_fail_count + 1`（注意 SET 自左向右求值，IF 读自增前旧值），随后回读真实计数返回剩余尝试次数 | 4 并发错误密码：`login_fail_count` 0→4（旧实现只 0→1）；成功登录复位 0；4 次并发未触发提早锁定 | 已修 ✅ |
| 5 | SHR-006 P1 | `database.py:35-38,50-59,244-272` + `config.py`（DB_ACQUIRE_TIMEOUT） | ① 事务上下文经 `contextvars` 暴露事务 Session，事务内嵌套 `db.*` 自动复用事务连接（不再另取第二条池连接→池自锁）；② 所有池 acquire 包 `asyncio.wait_for(timeout=DB_ACQUIRE_TIMEOUT=10s)`，超时抛 `PoolTimeoutError`（可转 503） | 20 并发"事务内 sleep 后调 db.fetchval"全部完成（原版 asyncio.TimeoutError 自锁）；池满 20 后新请求 ~2s 返回，无永久挂起 | 已修 ✅ |
| 6 | SHR-007 P1（只修查询侧） | `auth/audit_service.py:22-45,..` | 输出前对 `before_data/after_data` 做 `_mask_audit_data()` 白名单脱敏：`password_hash/password/phone_encrypted/id_card_encrypted/password_expired_at/token` → `******(已脱敏)`（键保留）；写入侧触发器脱敏归触发器批次 | GET `/audit-logs` 30 条：password_hash 全部为 `******(已脱敏)`（共 90 处），无任何 bcrypt 原文外泄 | 已修（查询侧）✅ |
| 7 | SHR-018 P2 | `auth/audit_service.py:56-60` | `end_date` 边界改 `created_at < DATE_ADD($n, INTERVAL 1 DAY)`，包含结束日整天 | `GET /audit-logs?end_date=2026-10-22` total=276（原 0）；不传 end_date 同为 276 | 已修 ✅ |
| 8 | SHR-008 P1（+SHR-032） | `sqlbind.py:81-135,138-165` | 切分器补齐双引号字符串/反引号标识符/`--`、`#`、`/* */` 注释三类上下文，`$n` 仅在真 SQL 片段替换与计数；未使用实参从异常降级为 warning（SHR-032） | 单测：`SELECT "$1"`/`` `a$1` ``/`-- $1`/`/* $1 */` 均原样保留；注释含 `$1` 无参不再 BindingError；qa 基线 44 passed 无回归 | 已修 ✅ |
| 9 | SHR-009 P1 | `database.py:60-64,168-178` | `Session.execute()` INSERT 改返回影响行数 `INSERT 0 {rowcount}`（原 lastrowid 造成多值 INSERT 行数失真）；`connect_kwargs` 增加 `client_flag=CLIENT.FOUND_ROWS`（aiomysql 默认能力位自行 OR，UPDATE 返回 matched rows） | 多值 INSERT(2 行) → `INSERT 0 2`（旧 `INSERT 0 1`）；同值 UPDATE → `UPDATE 1`（旧假 0）；无行 UPDATE → `UPDATE 0` 正常 | 已修 ✅ |
| 10 | SHR-010 P1 | `shared/src/sso/index.ts:62-116` | 新增 `SSO_ALLOWED_ORIGINS` 白名单（3001-3007 + 自身 origin + `VITE_SSO_ALLOWED_ORIGINS` 追加）与 `isTrustedSsoMessage()`：校验 `event.origin` 且 `event.source === window.opener / window.parent`；`initSSOLogin` 收 SSO_AUTH 前先过校验，不通过直接丢弃并 DEV 告警 | `npm run build:local --workspaces` 六前端全绿；逻辑单飞不依赖运行时（静态校验），复现见审计（原接收端零校验） | 已修 ✅ |
| 11 | SHR-011 P1（共享侧） | `shared/src/sso/index.ts:105-141` | 新增 `SSO_LOGOUT` 消息接收（清理本地 token 并 `markTokenRejected`，阻断后续重放注入）+ 导出 `broadcastLogoutToChildren()` 与消息类型（供 Portal 侧接入）；Portal.vue 相应发送侧/interval 停发逻辑属 cooperation-main 批次 | 构建 ✓；协议面（接收端）落地，发送端接入建议在 B2 批 Portal.vue | 部分修复（共享侧完成）✅ |
| 12 | SHR-012 P1 | `shared/src/auth/index.ts:55-99,113-131` | token/refreshToken 改为对 localStorage 的 writable `computed`（localStorage 单一权威来源，store 是同步视图）；`tryRefresh()` 刷新前读 localStorage 当前 RT；`login/reset` 不再双写/双删 | 六前端构建全绿（一次性类型检查通过；运行时行为与拦截器写 localStorage 完全一致，不再存在 store 旧 RT 发送路径） | 已修 ✅ |
| 13 | SHR-014 P2 | `config.py:86-108` | AES 密钥按 UTF-8 字节计长；>32 字节明确 RuntimeError（原静默截断→轮换后旧密文不可解密）；<32 字节保留 dev 兜底并 CRITICAL 告警（兼容库中已用该兜底密钥加密的存量密文），production 继续 fail fast | 占位 29 字符 key → 32 字节且加解密往返成功（存量密文可解）；32 中文（96B）/40 字符 → RuntimeError 明确提示 | 已修 ✅ |
| 14 | SHR-015 P2 | `security.py:152-166` | `decode_token` 增加 `options={"require": ["exp","iat","sub","type","jti"]}`，缺任一核心声明的 token 直接拒（防签出永不过期 token） | 单测：去掉 exp/iat/sub/type/jti 任一项均抛 `PyJWTError`（新增 TestJWT.test_token_without_required_claims_rejected） | 已修 ✅ |
| 15 | SHR-016 P2 | `config.py:52-63,67-80` | JWT 密钥路径字段改为 `Field(default="", alias="JWT_*_KEY_PATH")` 与其他字段一致的 alias 体系（env_file 可读，环境变量优先），未配置时属性兜底 `cwd/secrets/` | cwd=仓库根（无环境变量注入）：`jwt_private_key_path` → `.secrets.local/jwt-private.pem`（env.conf 生效，原被忽略回 `/repo/secrets/`），`jwt_verify_key` 可加载，不再 FileNotFoundError | 已修 ✅ |
| 16 | SHR-019 P2 | `config.py:117-127` | CORS 默认白名单补 `http://localhost:3007` | `OPTIONS 8007 /api/v1/df/auth/me`（Origin 3007）→ 200 + `allow-origin: http://localhost:3007`（原 400） | 已修 ✅ |
| 17 | SHR-005 P1（按任务口径：修"多 worker 刷新 401"代码缺陷，不改环境要求） | `redis_client.py`（重写）+ `config.py:42-46` | Redis 未启用时降级由进程内字典改为**同机共享文件存储**（`LOCAL_KEY_STORE` 可配，缺省系统临时目录 `ywjg-local-key-store.json`；临时文件+原子替换写、mtime 检查拉新、读时整体替换保证删除可见），get/set/delete/consume 全套语义一致；启动仍 WARN"跨机部署必须 Redis"（环境要求不变） | 8001 登录 RT → 8002/8003/8004/8006/8007 逐一刷新全部 HTTP 200（审计原 5 服务 401）；单测文件跨实例可见性/原子消费 | 已修 ✅ |
| 18 | SHR-028 P2 | `tests/test_infra.py` + 新增 `tests/test_sqlbind_migration.py`、`tests/conftest.py` | 修正陈旧断言 `db._search_path` → `db.default_db`（2 个必失败用例清零）；补回归用例：sqlbind 上下文/Decimal/time、Redis 文件降级与 consume、JWT require-claims、migration 可执行注释切分 | `packages/shared-python` 单测 **44 passed**（修前 2 failed / 22 passed） | 已修 ✅ |
| 19 | SHR-013 P2（视工作量，已做） | `database.py:180-213` | `executemany` 对非事务连接自动包 BEGIN/COMMIT/ROLLBACK（失败整体回滚，不留半量数据）；事务内连接沿用外层事务（不嵌套 BEGIN） | 代码路径 + 会话标记 `_in_tx` 单测覆盖（六个服务现有调用点行为不变） | 已修 ✅ |
| 20 | SHR-021 P2（视工作量，已做） | `migration.py:127-150` | 切分器识别 `/*!<digits>` 可执行注释，去版本号标记后按普通 SQL 交给服务端执行（mysqldump 触发器/存储过程常见形态不再整块静默丢弃） | 单测：`/*!50003 CREATE TRIGGER ... */` → 语句保留且无版本号残留；现有 6 服务 14 个版本切分回归正常 | 已修 ✅ |
| 21 | SHR-034 P3（顺带） | `migration.py:73-78,196-208` | 历史表名标识符 `[A-Za-z0-9_]+` 白名单校验（防反引号逃逸）；`GET_LOCK` 返回 NULL/空结果 → MigrationError 而非 TypeError | 静态校验 + 正常迁移路径回归（启动日志"数据库结构已是最新"） | 已修 ✅ |
| 22 | SHR-030/031 P3（顺带） | `sqlbind.py:42-49,73-76` | Decimal NaN/Infinity → BindingError；`dt.time` 补微秒（TIME(6) 不丢精度）；datetime 分支行为不变 | 单测 `bind("SELECT $1", Decimal("NaN"))` 抛错；`time(1,2,3,456789)` → `'01:02:03.456789'` | 已修 ✅ |

## 未修 / 不适用

| # | 缺陷 | 状态 | 原因 |
|---|---|---|---|
| - | SHR-017 | 未修（共享侧半改无意义） | 需要 `set_user_context` 扩展 session 变量 + `sp_audit_log`/触发器接收 IP/UA（均为数据库迁移，归属其他批次）；单独改共享包无消费方 |
| - | SHR-010 Portal 发送侧、SHR-011 Portal interval/登出广播接入、SHR-026/027/036/035/020/022/023/025/029/033 | 未修 | 非本批必修清单；Portal.vue 与各服务代码归属对应批次（B2-B7），本批只修共享包必-修项与顺手 P3 |

## 验证总账

1. **共享包单测**：`packages/shared-python` 44 passed（0 failed）。
2. **QA 基线**：`services/.venv/bin/python -m pytest qa-tests/api qa-tests/backend -q` → **44 passed / 1 failed**（唯一失败为 `qa-tests/backend/test_dimensions.py` root 无密码连库的测试自身 bug，与基线一致；期间曾出现 `test_get_endpoints` 短暂失败，系 cooperation-main 批并行在改 `dashboard_service.py`（未提交的 82 行变更），非本批引入，其修复后复测通过）。
3. **六服务 `/auth/me`**：以 `user_admin/Admin@2026!` 登录 :8001 取 token → 8001/8002/8003/8004/8006/8007 全部 HTTP 200；插入临时机构行复发审计场景 → 全部 200（修复前 100% 500），临时行已清理。
4. **前端**：`export PATH="$HOME/.nvm/versions/node/v22.22.1/bin:$PATH" && npm run build:local --workspaces --if-present` → 六个服务前端 `✓ built`，无 error（EXIT 0）。
5. **实测证据**（均在本日志各条"证据"列）：SHR-003 恰好 1/5 成功、SHR-004 原子 0→4、SHR-005 六服务跨进程刷新 6/6 成功、SHR-006 并发事务 20 完成+池满有界、SHR-007 password_hash 脱敏 90 处、SHR-018 end_date 当天 total 276、SHR-002 黑名单写入+RT 吊销、SHR-019 预检 200。
