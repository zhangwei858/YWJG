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

---

# 第二轮 · B1（2026-10-22 复核台账未修项清零）

> 来源：`status/shared-packages.md` 待修项 6（本地 refresh 副本收敛）、8（前端会话健壮性簇 SHR-026/027/035/036）、9（SHR-020/022/023/029/033）、转呈项 CM-023，以及 SHR-002 的"黑名单消费点仅 uaca"缺口与 SHR-024 的共享侧残余。
> **SHR-025 不在本批**：台账第 7 项明确归 B7（data-front 无 `/auth/login`），本批只登记不修。
> 验收口径（三条腿，缺一即拒单）：① 单元用例入 `qa-tests/unit/`；② 对 3308 验证库/真实后端/真实浏览器发真实请求；③ **独立重算**——期望值来自 `pymysql` 直查真表、`information_schema` 或本地跨进程密钥文件，绝不来自被测代码自身。
> 复算工装：`.logs/qa/b1a_verify.py`(24)、`b1a_pw_verify.py`(15)、`b1b_verify.py`(62)、`b1c_verify.py`(18)，本轮全部重跑，**失败 0 项**。

## 一、后端共享包

| # | 缺陷 | 修复前（台账复核属实原状） | 改动（文件:行） | 修复后证据（live + 独立重算） | 状态 |
|---|---|---|---|---|---|
| 1 | SHR-002 P1 黑名单消费缺口 | 全仓 grep：消费点只有 uaca `dependencies.py:104`，其余 5 服务解完 JWT 即放行——登出后 access token 在有效期内仍可用 | 新增唯一权威守卫 `ywjg_common/auth/guard.py`：`:118-121` 查 `blacklist:{jti}`、`:126-133` 比对 `epoch` 与 `rt-epoch:{uid}`；六个 `services/*/backend/src/core/dependencies.py` 收敛为薄 shim（导入时 `configure()` 注入本服务 db/redis/异常类） | `b1b_verify`：登出前同一 token 六服务 6/6 可用 → 登出后六服务 **6/6 401「令牌已注销」**；真·键库重算 `blacklist:{access jti}` 已写入且 `1500 < TTL ≤ 1800s`（与 access 剩余期同量级）；df（8007）自身 logout 亦写黑名单并删 `rt:{jti}`，被登出 RT 重放 → 401 | 已修 ✅ |
| 2 | SHR-003/待修项6 本地 refresh 副本未原子化 | `uaca-pre/backend/src/services/auth_service.py` 与 `data-front/backend/src/api/v1/auth.py` 各自实现 refresh，grep 无 `consume` 痕迹——共享层原子消费不自动传导 | uaca `auth_service.py:235` 改 `redis_client.consume(f"rt:{jti}")` 单步消费并删除其后的 `delete()`；data-front `api/v1/auth.py:42,58` 整段转发 `ywjg_common.auth.auth_service`（本地实现删除，仅 `/me` 保留原有紧凑返回结构） | `b1b_verify`：同一 RT 并发刷新 3 次 → **恰好 1 次 200**、其余 401；真·键库重算旧 `rt:{jti}` 已消失、`rt:` 键总数守恒（消费旧+签发新，无重放增殖）；旧 RT 再重放 → 401 | 已修 ✅ |
| 3 | SHR-022 P2 密码过期不强制 | 全仓 `need_change_password` 只有类型定义/赋值，无 403 拦截分支 | `guard.py:34-38` `PASSWORD_EXPIRY_EXEMPT_MARKERS=("/auth/","/password","/reset-password")`、`:154` 过期账号抛 403「密码已过期，请先修改密码」 | `b1b_verify`：探针账号 `password_expired_at` 置为过去时间（真表复算 `expired=1`）→ 仍可登录（`/auth/` 豁免，回 `need_change_password`）、`/auth/me` 与 `/auth/refresh` 200，**六个服务业务接口全部 403**；取消过期标记后同一账号 8003 → 200（证明 403 只由过期时间引起） | 已修 ✅ |
| 4 | SHR-023 P2 登录文案泄漏账号存在 | 不存在用户「用户名或密码错误」vs 存在用户「…剩余尝试 N 次」→ 账户枚举 oracle | `ywjg_common/auth/auth_service.py`：两分支统一 401「用户名或密码错误」，锁定提示不再外泄剩余次数；不存在用户走 `burn_password_verify` 恒时 | `b1a_verify`：8001/8002 两分支文案**逐字一致**且不含次数；不存在用户 + 100 字节口令 → 401（修复前 500） | 已修 ✅ |
| 5 | SHR-029 P3 bcrypt 72 字节截断 | `security.py:80-96` 无预哈希、`auth/schemas.py:11` `max_length=128` → 超长口令被静默按前 72 字节互认 | `security.py:89-96/109` 口令先 SHA-256+base64 再 bcrypt（全长度参与哈希，72 字节截断不再影响判定）；新哈希前缀 `v2$`（库里形如 `v2$$2b$12$…`），校验兼容无前缀旧哈希与 `$2a$`(pgcrypto) 存量。**`schemas.py:11` 的 128 字符入参上限刻意保留**：那是输入边界而非本缺陷主体，截断风险已由预哈希消除 | `b1a_pw_verify`（15 项全通过）：两条仅尾部不同的 100 字节近似口令不再互认（401）；改密接受长口令并落 `v2$` 前缀；改密后新长口令可登录（200）；探针账号与 `qa_` 前缀 0 残留 | 已修 ✅ |
| 6 | SHR-033 P3 `extra` 可覆盖核心声明 | `security.py:123-124` 直接 `payload.update(extra)`，调用点传同名键即可覆盖 `sub/exp/type/jti` | `security.py:133-135` `_CORE_CLAIMS` 白名单（sub/username/role/type/jti/iat/exp/iss/pwd_expired）、`:151-153` 冲突即 `ValueError`（当前调用点仅 `org_id`，属潜伏面封堵） | 单元 `qa-tests/unit/test_shared_security_sqlbind.py`：`test_extra_cannot_override_core_claims`（逐个核心键抛错）+ `test_extra_still_carries_non_core_claims`（`org_id` 正常注入）；`b1a_verify` 登录/刷新链复用无回归 | 已修 ✅ |
| 7 | CM-023（转呈）LIKE 通配符未转义 | 关键字查询把 `%`/`_` 当通配符 → 用户输入 `%` 可拖全表、`_` 误命中 | `ywjg_common` LIKE 入参统一转义（`\`、`%`、`_`）+ `ESCAPE` 子句 | `b1a_verify`：关键字 `%`/`_` 的命中集合与 `INSTR`（不走 LIKE）真表重算**逐条相等**；正常关键字结果不变 | 已修 ✅ |
| 8 | SHR-020 P2 baseline 只登记不校验 | `migration.py:278-285` baseline 仅 INSERT 历史表，二次 run 因 `version in applied_map` 静默跳过——结构缺失的"旧环境"被伪装成已迁移 | `migration.py:133` `_created_objects()`（扫 `USE`/`CREATE [OR REPLACE] TABLE|VIEW`，识别限定名、忽略注释与字符串）、`:160` `_missing_objects()`（`information_schema.TABLES` 元组 IN 重算）、`:356` 缺对象即抛 MigrationError、`:79` `baseline_force_from_env()` 显式豁免；六个 `main.py` 传 `force=` | 单元 `test_migration_baseline.py` **23 passed**；`b1c_verify` **18/18**：假 baseline 被拒（历史表 0 行）、`MIGRATION_BASELINE_FORCE=1` 才登记且 `t_ghost` 仍不存在（checksum=sha256(脚本)）、二次 run 幂等、**六份真实 V1 脚本对 3308 全量核账**（administration 45 / bern-drg 20 / cooperation 2 / data-front 34 / quota 18 / uaca 8 个对象，缺失 0） | 已修 ✅ |
| 9 | 异常契约分裂（UACA-021 残留 / CM-022 转呈） | 仅 uaca 注册 422 处理器，其余五服务吐原生 `detail` 数组；MySQL 1062 直接冒 500 并外泄 pymysql 元组；生产 debug 泄漏异常原文 | 新增 `ywjg_common/exceptions.py`（AppException 族 + RequestValidationError→422 `data.errors` + `IntegrityError` 1062/1451→409、其余→500 + `Exception` 兜底 `:207` 仅在 `app_debug and app_env != "production"` 透出原文），六个 `core/exceptions.py` 改 shim | 单元 `test_shared_exceptions.py` **15 passed**（含六服务 shim 复导出同一对象的断言）；live `b1b_verify`：六服务 无 token/伪造 token → 401 契约结构、入参缺失 → 422 且 `detail` 收敛为 `data.errors`、重复用户名 → 409（真表复算未产生第二行） | 已修 ✅ |
| 10 | SHR-024 共享侧残余（台账遗留"共享失败路径裸更新是否仍降噪"） | 台账 §24 留问：共享 `auth_service` 登录失败仍裸 `db.execute` UPDATE，是否绕开 V3 触发器降噪 | 未改代码——收敛后写库仍只碰 `locked_until/login_fail_count`（`:81-83`）与成功路径 `+last_login_at`（`:117`），恰在 `trg_audit_sys_user_upd` 的非实质变更白名单内 | live：`audit_log(target_type='sys_user')` 前=40 后=40、**增量 0**，同时真表 `login_fail_count` 0→1 证明 UPDATE 确实发生；探针计数已复位为 0 | 已闭合 ✅（无需改码） |

## 二、前端共享包（`packages/shared`）

| # | 缺陷 | 修复前 | 改动（文件:行） | 修复后证据（六 SPA 类型检查 + 真实浏览器） | 状态 |
|---|---|---|---|---|---|
| 11 | SHR-026 P2 多标签页刷新互踢 | `request/index.ts:30` 单飞锁是模块内 `Map`（跨标签不共享），会话死时 `:133-134` 无条件 `removeItem` | 新增 `session-safety.ts`；`request/index.ts:82-86` `withTabLock()`（Web Locks，按 apiBase 一把锁，不支持则退化本标签单飞）、`:88-95` 本标签单飞 Map、`:97-100` 排到锁后**重读** localStorage：AT 已被别的标签换掉就直接复用不再打后端 | 真实浏览器（同源两上下文：顶层页 + 同源 iframe，共享同一份 localStorage 与同一把 Web Lock）：置同一个失效 AT 后并发 8 个 `fetchCurrentUser()` → 后端日志 `GET /auth/me 401` **8 条**、`POST /auth/refresh` **恰好 1 条**、两个上下文最终 AT 完全一致且 8/8 成功；真·键库重算新 `rt:{jti}` 存在、值为 `9002:0`、TTL≈7 天 | 已修 ✅ |
| 12 | SHR-027 P2 网络错误当会话死亡 | `:56-58` `catch { return null }` 不区分超时/5xx 与凭据无效，`:128-134` null 即清 token 走死亡流程 | `session-safety.ts` `RefreshOutcome` 三态 + `isTransientHttpStatus()`（5xx/408/425/429/无状态码一律 transient）；`request/index.ts:190-199` transient 只 `throttledError` 提示可重试、**保留会话**，`:201-223` 仅 `fatal` 才清 token+跳转；store 侧 `auth/index.ts:129-151` 新增 `sessionAlive()`，`fetchCurrentUser` 不再替拦截器清登录态 | 真实断连（只停 8002 进程树 PID 6416/21692/23196，Vite 代理对 `/api/v1/uaca/*` 真实返回 500）：`fetchCurrentUser()` **不抛错**、`user` 保留、AT/RT 的 jti 与停机前完全一致（`e2134df1`/`7701789f`）、URL 未跳登录页；重启六服务（/health 6/6 200）后注入失效 AT → 401 → **同一条停机前的 RT 刷新成功 200**、RT 轮换 `7701789f → 12db4856`；真·键库重算旧 `rt:7701789f` 已消失、`rt:12db4856` 为 `9002:0` | 已修 ✅ |
| 13 | SHR-035 P3 rejectedTokens 只增不减 | `sso/index.ts:25-30` 无界 `Set`，SSO_LOGOUT 新增调用点未改变该性质 | 新增 `sso/token-reject.ts`：`TokenRejectList`（按 token 的 `exp` 记到期时间、`:11` 无 exp 兜底 30min TTL、`:14` 容量上限 200、`:47` 已过期的 token 不再占位）；`sso/index.ts:28` 换用该实现、`:123` 注入前 `isTokenRejected()` 否决 | 单元 `shared_session_safety.test.ts`（`node --test` **12 passed**）：灌 5000 个被压到 200、到期自动失忆、prune/clear 语义；真实浏览器：门户侧 `SSO_LOGOUT` → 子上下文清凭据 → 同一死 token 再注入（含 200ms 间隔连续 3 次重发）**始终不被采纳**，而一次真实登录拿到的新 token 注入即被采纳并 `/auth/me` 通过 | 已修 ✅ |
| 14 | SHR-036 P3 登录 401 清已登录会话 | `request/index.ts:159-167` `isAuthApi` 的 401 分支无条件 `removeItem('access_token'/'refresh_token')`——另一个标签页提交错密码会打掉同源已登录会话 | `request/index.ts:224-229` 拆出 `isLoginEndpoint(url)` 分支：登录自身 401 只 `throttledError` 报错，不动 token、不跳转（`session-safety.ts:51` 判定） | 真实浏览器（门户 3001：顶层已登录 + 同源 iframe 打开 `/login` 走真实 `auth.login` 提交错误密码）→ 后端 `POST /api/v1/cooperation/auth/login` 真实 **401**，顶层 AT/RT 长度与前缀**逐字未变**、URL 未跳、随后顶层 `/auth/me` 与 dashboard 连续 200；真表 `login_fail_count` 0→1、`locked_until` NULL（失败被正确记账，会话未被打掉），探针计数已复位 | 已修 ✅ |

## 三、类型与构建闸门

- **六 SPA `vue-tsc --noEmit`**：cooperation-main / uaca-pre / quota / administration / bern-drg / data-front **全部 exit=0、零输出**。
- **覆盖性负控**（防止"绿色其实是没检查"）：向 `packages/shared/src/request/session-safety.ts` 注入 `const __qaTypeProbe: number = "not-a-number"` 后复查，cooperation-main 报 `../../../packages/shared/src/request/session-safety.ts(54,7): error TS2322` 且 exit=2 —— 证明共享包源码确实在各 SPA 类型检查范围内；探针已删除、文件已还原。
- **单元**：`qa-tests/unit` **65 passed**（pytest）+ `shared_session_safety.test.ts` **12 passed**（`node --test`）。

## 四、本批遗留与更正（如实登记）

1. **SHR-025 未修**：`createAuthStore` 仍写死 `/auth/login`，data-front（8007）无本地登录端点——按台账第 7 项归 **B7**，本批未动。
2. **SHR-028 证据更正**：第一轮 fix-log 与复核台账引用的 `services/.venv/bin/python -m pytest tests -q → 44 passed` **不可复现**——`.gitignore:83` 的 `tests/` 使该目录整体未入库，换机器/新克隆即"无测试可跑"。本轮把回归用例落到入库路径 `qa-tests/unit/`（`test_shared_exceptions.py` 15 + `test_migration_baseline.py` 23 + `test_shared_security_sqlbind.py` 等，共 65 passed），后续批次一律以该目录为准。
3. **IntegrityError 1062/1451 → 409 分支**：由单元用例证明（live 里 1062 都被 uaca 的前置查重先拦掉，走不到驱动层）；跨服务 live 409 需另造无前置查重的写入点，归后续批次顺手补。
4. **同源 iframe 代替第二标签页**：桌面浏览器自动化不暴露新开标签句柄、`window.open` 被弹窗拦截，故用"顶层页 + 同源 iframe"构造两个 browsing context——它们共享同一份 localStorage 且竞争同一把 Web Lock，正是 SHR-026/035 依赖的机制面；真实多窗口仍建议发布前人工复验一次。
5. **`status >= 500` 分支未走 `throttledError`**：SHR-027 停机场景实测出现 4 条重复「服务器异常，请稍后重试」（`request/index.ts:250`），属既有实现的消息刷屏面，不在本批四条缺陷编号内，登记待后续收敛。
6. **门户发送侧未动**：`Portal.vue:301` 500ms 无条件重发、`:309` handleLogout 未接 `broadcastLogoutToChildren` —— 仍归 **B2**（本批只保证接收端具备否决能力）。

## 五、B1e · 跨单元转呈闭口（CM-006 / CM-027 / CM-029 残余）

这三条是 B2 复核台账 `status/cooperation-main.md` 待办 T-2/T-3/T-5 转呈给 B1 的，根因都在共享件；CM-011/CM-028 的读侧实际已由 B1 二轮的两处收敛（六 `dependencies.py` → 共享 `guard.py`、`sso/token-reject.ts`）顺带闭掉，一并在此登记改判依据。

| # | 缺陷 | 修复前（live 实测原状，见 `.logs/qa/b1e_before.out`） | 改动（文件:行） | 修复后证据（双路径 live + 真表重算） | 状态 |
|---|---|---|---|---|---|
| 15 | CM-006 P1 refresh 丢 `org_id` | 8001/8002 刷新一次即签出**无 `org_id` 声明**的 AT（`token=None db=1`），登录 AT 与刷新 AT 身份漂移；共享侧连 `epoch` 也不带（世代吊销链只覆盖登录 AT）<br>*影响面如实登记*：本仓当前的机构隔离判定走 `guard.py:131-145` 的**真表查询**，没有任何消费方从 access token 读 `org_id`（全仓 grep 仅命中单测断言）——故本条修的是**声明漂移**：任何按令牌声明做归属的组件（外部系统解 JWT、或后续把过滤条件下沉到令牌）会在刷新后拿到 null。台账原级 P1 属"潜在放大"，不是当前已发生的越权 | 两处 refresh 的 SELECT 补 `u.org_id`，签出改 `extra={"org_id": row["org_id"], "epoch": current_epoch}`：`ywjg_common/auth/auth_service.py:203-226`、`services/uaca-pre/backend/src/services/auth_service.py:246-269`（uaca 原本只带 epoch，现与共享逐字对齐） | **8001（共享）与 8002（本地副本）各跑同一套断言**：新 AT `org_id=1` 与真表 `sys_user.org_id` 逐值相等、与登录 AT 不漂移、`epoch` 与降级键文件 `rt-epoch:9002` 相等、`GET /auth/me` 200；另加前瞻分支：探针账号 `org_id=NULL` 时刷新 200 且声明为 `null`（不抛错）。单元 `qa-tests/unit/test_shared_refresh_claims.py` **9 passed**（含 SQL 文本断言：SELECT 必含 `u.org_id`） | 已修 ✅ |
| 16 | CM-027 P3 refresh 不校验角色软删 | refresh 的 `JOIN sys_role` 无 `AND r.is_deleted=0`：探针角色软删后 8001/8002 **仍返回 200** 并签出带 `role` 的 AT，报错点被推到后续业务接口的 guard（401「用户不存在或已删除」），排查路径与真因相隔两跳 | 两处改 `LEFT JOIN … AND r.is_deleted = 0`，`role_code IS NULL` 即 `AuthError("角色已失效，请联系管理员")`（401），与 login `:54`/guard `:138` 同口径；用 LEFT JOIN 而非 INNER 是为把"角色没了"与"用户没了"分成两条可判定的分支 | live（专用探针角色，不触碰共享 admin 角色）：软删前置 `is_deleted=1` 真表复核通过 → refresh **401** 且 message 逐字「角色已失效，请联系管理员」（不是「用户不存在」）→ 软删前签出的旧 AT 在 guard 侧同样 401，两侧口径一致；随后置回 0 并整行删除，`sys_user/sys_role/audit_log` 残留 **0/0/0**。单元断言 SQL 文本含 `LEFT JOIN` 与 `r.is_deleted = 0` | 已修 ✅ |
| 17 | CM-029 残余（T-5）降级键存储无容量上限 | `REDIS_ENABLED=false` 时 `_memory` 只在命中时惰性删过期键，无容量上限：长期运行进程里 `rt:`/`blacklist:` 只增不减（本轮 live 基线：键文件 91 键，其中含 `exp<=now` 的过期条目仍占位） | `ywjg_common/redis_client.py:29-36` `_MEMORY_MAX_KEYS=5000` + `_NO_EVICTION_PREFIX="blacklist:"`；`:72-92 _prune()` 挂在 `_persist_file()` 前——先扫过期条目，仍超限再按插入序淘汰，**黑名单键跳过**（提前淘汰一条 `blacklist:{jti}` 等于让已登出的 access token 复活；只剩黑名单且超限时宁超容量并打 WARN）。六个 `services/*/backend/src/redis_client.py` 均为共享件 re-export，无副本需跟修 | live `.logs/qa/b1e_cm029_verify.py` **10/10**：注入 200 条**已过期**探针键 → 服务端自身写入路径登录后清扫（残留 0）；未过期活键集合逐条保留（`缺失=[]`）、本次登录 `rt:{jti}` 仍在册、刷新 200、登出后同一 AT 401（吊销语义未被淘汰打断）。单元 `test_local_key_store_cap.py` **5 passed**（过期扫描、内存/文件一致、超限淘汰跳过黑名单、纯黑名单超限仍保留吊销） | 已修 ✅ |

**遗留（B1e 如实登记）**

1. **共享 login 侧 AT 仍不带 `epoch`**：`auth_service.py:124-129` 只有 `extra={"org_id"}`，本轮只把 refresh 侧补齐（`epoch` 与 RT 世代同源）。差异后果：改密/重置后，非 uaca 域的**登录** AT 仍可活到自然过期（RT 刷新链本就被 `:199` 的世代比对挡住）；uaca 域因 login 也带 epoch 而无此窗口。补齐它需要跨服务口径确认（改密即踢下线会打断 cooperation-main 的门户会话），且 `rt-epoch` 的 bump 写入方目前只有 uaca `user_service.py:71-77` → 归 B2/B9 决策，不在本批单方面改行为。
2. **`guard` 读的是真表而非令牌声明**：机构过滤未下沉到令牌，故 CM-006 属声明一致性修复（见上表"影响面如实登记"）。若将来按令牌做隔离，必须同时约束"refresh 与 login 声明集合相同"——`test_shared_refresh_claims.py` 的 SQL 文本断言即为此准备的闸门。

**汇总（B1 全批）**：单元 `qa-tests/unit` **79 passed** + `node --test` **12 passed**；live `b1a 24 / b1a_pw 15 / b1b 62 / b1c 18 / b1e 27 / b1e_cm029 10` 全 PASS；六 SPA `vue-tsc --noEmit` 全 exit=0；探针残留 `sys_user/sys_role/audit_log = 0/0/0`、键文件 `qa_b1e_*` = 0。

**环境陷阱补记（B3 排障记录的复现）**：本轮首次跑 `b1e_verify` 得到 11 项 FAIL，逐条核对后确认是**旧进程仍在服务**而非修复无效——Windows 下 `WatchFiles` 打出 `Reloading...` 后旧 uvicorn 子进程并未退出、仍在同端口 accept（`.logs/dev/cooperation-main-backend.log` 只见一行 `Reloading...` 而无后继 `Started server process`）；`touch src/main.py` 不足以换码，必须走 `.logs/qa/restart-backends.sh` 整树重启。该 11 项 FAIL 因此保留为**修复前基线**（`.logs/qa/b1e_before.out`），整树重启后同套断言 27/27 通过。教训：**live 验收前必须先确认被测进程是新起的**，否则"改了没生效"会被误读成"修不动"。
