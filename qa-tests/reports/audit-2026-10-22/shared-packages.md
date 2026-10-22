# shared-packages 审计报告

## 概览

- 审计范围：`packages/shared-python/ywjg_common/**`（config/database/security/migration/sqlbind/redis_client/auth/*）、`packages/shared/src/**`（request/auth/sso/router/institution/user/utils）、`packages/shared-python/tests/**`
- 影响面：cooperation-main(8001)、uaca-pre(8002)、quota(8003)、administration(8004)、bern-drg(8006)、data-front(8007) × 各自前端
- 发现总数 **36** / P0 **1** / P1 **11** / P2 **15** / P3 **9**
- 验证方式：真实 HTTP 请求（多并发）、真实 MySQL 查询/临时表、独立验证脚本（`/tmp/audit/*.py`，未改任何业务代码）；库中临时写入的 `institution id=1`、`schema_migrations_audit_probe`、`t_audit_*` 均已清理

## 缺陷清单

### SHR-001 【P0】`/auth/me` 取错列名，机构数据存在时 100% 500，登录链路不可用
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:269`（SELECT `logo_url`）与 `:278`（读取 `org_row["org_logo_url"]`）
- 现象/触发条件：用户 `org_id` 非空且 `public.institution` 中存在该机构（真实部署必然存在）时，`GET /auth/me` 直接 500；前端路由守卫 `fetchCurrentUser()` 因此失败 → 被踢回登录页，登录后无法进入系统。当前开发库 institution 为空，掩盖了该缺陷。
- 根因：同函数内 `login()`（:135-144）用 `org_row["logo_url"]` 是正确的，`get_current_user_info()` 复制时把 SELECT 列名与读取键写岔；`UserInfo` 字段名与表列名不一致。
- 证据：
  ```bash
  # 插入临时机构行（id=1，user_admin.org_id=1）
  INSERT INTO institution (id,org_code,org_name,org_type,status) VALUES (1,'AUDIT_TMP','审计临时机构','hospital',1);
  curl -H "Authorization: Bearer $AT" http://127.0.0.1:8001/api/v1/cooperation/auth/me
  # HTTP 500  {"code":500,"message":"'org_logo_url'","data":null}
  # .logs/dev/cooperation-main-backend.log: KeyError: 'org_logo_url'
  # 删除该行后同一请求恢复 HTTP 200
  ```
- 修复建议：改为 `org_row["logo_url"]`；`/auth/me` 增加单测覆盖“有机构/无机构”两分支（现无任何覆盖）。
- 置信度：高

### SHR-002 【P1】登出未吊销 Access Token，黑名单是死代码（且路由根本不传 jti）
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:223-238`、`auth/login_router.py:31-35`；`services/*/backend/src/core/dependencies.py`（`get_current_user`，全部 6 服务）
- 现象/触发条件：`POST /auth/logout` 返回成功后，原 Bearer Token 在 30 分钟内仍可访问所有接口；被窃取的 access token 无法通过登出止损。
- 根因：①`login_router.logout()` 只传 `refresh_token`，`access_jti` 永远为 `None`，`blacklist:{jti}` 从未写入；②即使写入，`decode_token` 之后所有服务的 `get_current_user` 都不查 `blacklist:`，无任何消费方。
- 证据：
  ```bash
  AT=...; RT=$(login | jq .data.refresh_token)
  curl -X POST .../auth/logout -d "{\"refresh_token\":\"$RT\"}"   # {"code":200,"message":"已登出"}
  curl .../auth/me -H "Authorization: Bearer $AT"                 # HTTP 200 + 完整用户信息
  grep -rn "blacklist" services/*/backend/src                    # 仅写入点，无读取点
  ```
- 修复建议：登出/改密/禁用时把 access jti 写入 Redis 黑名单并在 `get_current_user` 校验（或改用短 TTL + 令牌世代校验）；`login_router` 从依赖里拿 `user.jti` 传入。
- 置信度：高

### SHR-003 【P1】Refresh 轮换存在 TOCTOU 竞态：同一 RT 并发刷新全部成功，令牌增殖且长期并存
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:176-214`（get→校验→delete→set）；同根因副本：`services/data-front/backend/src/api/v1/auth.py:42-88`、`services/uaca-pre/backend/src/services/auth_service.py:160-...`
- 现象/触发条件：同一 refresh_token 并发刷新 N 次，M 次同时通过校验，各自签发新 RT 并写入不同 `rt:{new_jti}`；旧 jti 被删但多个新 jti 同时有效 → “一次登录、多个可用刷新令牌”，旧令牌被窃后仍持续可用，无法靠轮换收敛。
- 根因：白名单校验与删除不是原子操作（Redis GET 与 DEL 两步，无 `GETDEL`/Lua/`SET NX`）；也没有把 jti 家族串成链。
- 证据：
  ```bash
  for i in 1..5; do curl -X POST .../auth/refresh -d "{\"refresh_token\":\"$RT\"}" & done
  # req1..req4 HTTP 200（4/5 成功），req5 401
  # 再分别用 4 个新 RT 刷新：
  # rf1 RT -> HTTP 200 / rf2 -> 200 / rf3 -> 200 / rf4 -> 200   （4 个令牌全部有效）
  ```
- 修复建议：用 Redis Lua 脚本或 `GETDEL` 原子消费 jti；轮换时把同一 `family_id` 的旧 jti 全部删除；发现已消费 jti 被再次使用时吊销整个家族。
- 置信度：高

### SHR-004 【P1】登录失败计数为非原子读改写，并发爆破可完全绕过账户锁定
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:78-96`（`new_fail = row["login_fail_count"] + 1` 后 UPDATE 绝对值）；同根因：`services/uaca-pre/backend/src/services/auth_service.py` 对应实现
- 现象/触发条件：对同一账号并发提交错误密码，所有请求都读到旧计数（0），最终 `login_fail_count` 只 +1，永不到达 `LOGIN_MAX_FAIL=5`，账户不会被锁 → 可无限并发猜密码。
- 根因：先 SELECT 再 UPDATE 覆盖写，非 `SET login_fail_count = login_fail_count + 1`；且失败计数更新不在事务/原子语句内。
- 证据：
  ```bash
  # 8 个并发错误密码请求，全部 401 “剩余尝试 4 次”
  SELECT login_fail_count, locked_until FROM sys_user WHERE username='user_admin';
  # -> login_fail_count=1, locked_until=NULL   （期望 5 / 已锁定）
  ```
- 修复建议：失败路径改为原子 `UPDATE ... SET login_fail_count = login_fail_count + 1, locked_until = IF(login_fail_count + 1 >= N, DATE_ADD(NOW(), INTERVAL m MINUTE), locked_until)`，成功路径同样用 `WHERE login_fail_count > 0`；并加 IP 维度限流。
- 置信度：高

### SHR-005 【P1】Redis 关闭时 refresh 白名单退化为进程内存：跨服务/跨 worker 刷新全部 401，SSO 会话断裂
- 位置：`packages/shared-python/ywjg_common/redis_client.py:19-74`（`_memory` 降级）、`config.py:42`（默认 `redis_enabled=False`）、`env.conf`（`REDIS_ENABLED=false`）；消费点 `auth/auth_service.py:124-128,177-214`
- 现象/触发条件：门户在 8001 登录后把同一 token/RT 通过 SSO 注入 6 个子应用；任一子应用刷新时请求打到自己的后端，该进程内存里没有 `rt:{jti}` → 401 → 子应用清空 token 并跳门户登录。开发/未启用 Redis 的单实例部署下 SSO 必然失效；多 worker 部署同理（同一服务内也会随机失败，重启即全员掉线）。
- 根因：共享 Redis 客户端在未启用时不是“不可用报错”，而是**静默降级为进程内字典**，导致跨进程共享的 refresh 白名单语义被破坏；`start-prod.sh` 仅打印 WARN 不阻断。
- 证据：
  ```bash
  RT=$(curl -s -X POST 8001/api/v1/cooperation/auth/login ... | jq -r .data.refresh_token)
  # 同一 RT 打各服务：
  8001 cooperation -> HTTP 200
  8002 uaca        -> HTTP 401 刷新令牌已失效
  8003 quota       -> HTTP 401
  8004 admin       -> HTTP 401
  8006 drg         -> HTTP 401
  8007 df          -> HTTP 401
  ```
- 修复建议：refresh 白名单必须落共享存储（Redis 或 MySQL 表）；`REDIS_ENABLED=false` 时仅允许“单服务单 worker”并显式告警/启动失败，禁止在多服务 SSO 场景降级。
- 置信度：高

### SHR-006 【P1】事务内嵌套 `db.*` + 连接池 acquire 无超时 → 连接池自锁，请求永久挂起
- 位置：`packages/shared-python/ywjg_common/database.py:239-257`（`transaction()` 独占一条连接）、`:207-213`（`_session()` 另取一条）；触发点 `services/administration/backend/src/services/credential_service.py:74-78`（事务内 `db.fetchval`）
- 现象/触发条件：`maxsize=20`，当 20 个并发请求进入“事务内再发起独立 `db.*` 调用”的代码路径时，每个请求各持 1 条连接又等待第 21 条连接，`pool.acquire()` 无 timeout、无排队上限 → 全部永久挂起（不是 500，是线程/请求永不返回），只能重启服务。
- 根因：事务与普通查询使用两套取连接入口，调用方无法察觉“事务内必须用 conn”；池 acquire 未设置 `timeout`，泄漏/自锁时无自愈。
- 证据（/tmp/audit/sqlbind_test.py 第 14 节）：
  ```python
  async def one():
      async with db.transaction() as c:
          await asyncio.sleep(0.05)
          return await db.fetchval("SELECT 1")
  await asyncio.wait_for(asyncio.gather(*[one() for _ in range(20)]), timeout=6)
  # -> asyncio.TimeoutError: TIMEOUT -> pool self-deadlock
  ```
- 修复建议：`pool.acquire()` 传入超时并转 503；`Database` 增加上下文变量（`contextvars`）检测嵌套取连并断言；事务内统一走 `conn`，把 credential_service 的查询移进事务（用 `conn.fetchval`）。
- 置信度：高

### SHR-007 【P1】`/audit-logs` 原样返回 `password_hash`、手机号/身份证密文（共享查询 + 审计触发器）
- 位置：`packages/shared-python/ywjg_common/auth/audit_service.py:60-93`（返回 `before_data/after_data`）；数据来源 `public.trg_audit_sys_user_upd`（`V2__mysql_routines.sql`，JSON_OBJECT 含 `password_hash`、`phone_encrypted`、`id_card_encrypted`）
- 现象/触发条件：任何持有 `system:audit:read` 的用户（admin 默认全权）调用 `GET /audit-logs` 即可拿到全体用户的 bcrypt 哈希与 PII 密文；哈希可离线爆破，密文在密钥泄漏后可批量解密。
- 根因：审计写入层把所有列无差别塞进 JSON，读取层不做字段白名单/脱敏。
- 证据：
  ```bash
  curl "$B/audit-logs?page=1&page_size=1" -H "Authorization: Bearer $AT"
  # before_data / after_data 中 password_hash = "$2b$12$HsHVnJxrZycV3..."（真实 bcrypt）
  ```
- 修复建议：触发器改为只记录变更列名+脱敏值（或哈希摘要）；`audit_service` 输出前对 `password_hash/phone_encrypted/id_card_encrypted` 等键做白名单剔除。
- 置信度：高

### SHR-008 【P1】SQL 绑定器在双引号字符串、反引号标识符、SQL 注释内替换 `$n`，产生错误 SQL
- 位置：`packages/shared-python/ywjg_common/sqlbind.py:72-99`（只识别单引号）、`:102-121`
- 现象/触发条件：MySQL 未启用 `ANSI_QUOTES`，`"..."` 是字符串字面量；注释与反引号同理。只要 SQL 文本中出现 `$1` 等（字面量、注释、`JSON path`、动态列名），就会被替换成 `'value'`，轻则查询结果错，重则语法错误 500；反向“无参时含 `$1` 的注释”会误抛 `BindingError`。
- 根因：切分器只处理 `'...'`，未处理 `"..."`、反引号、`--`/`#`/`/*...*/` 注释。
- 证据（/tmp/audit/sqlbind_test.py 1-4 节）：
  ```
  SELECT "$1" AS x      -> SELECT "'VALUE'" AS x          # 字符串变字面量拼接
  SELECT 1 AS a -- keep $1 -> SELECT 1 AS a -- keep 'VALUE'
  SELECT `a$1` FROM t   -> SELECT `a'VALUE'` FROM t       # 标识符被写坏
  bind("SELECT 1 /* note $1 */") -> BindingError
  ```
- 修复建议：切分器补齐双引号/反引号/三种注释；或直接改为真正的 `%s` 参数化（驱动侧绑定），从根上取消文本替换。
- 置信度：高

### SHR-009 【P1】`Session.execute()` 伪造 asyncpg 状态串：INSERT 用 lastrowid、UPDATE 用 changed-rows → 误判 404 与统计错误
- 位置：`packages/shared-python/ywjg_common/database.py:126-134`（`f"INSERT 0 {lastrowid or rowcount}"`）、`:58`（未设 `CLIENT.FOUND_ROWS`）
- 现象/触发条件：
  1) 多值 INSERT 返回 `INSERT 0 <首行自增ID>` 而非影响行数；
  2) `UPDATE` 提交与原值相同的数据，MySQL 返回 0（changed rows），调用方按 `UPDATE 0` 判定“记录不存在”；
  3) `INSERT ... ON DUPLICATE KEY UPDATE` 行数为 1/2/0，统计口径进一步失真。
  实际调用点：`services/cooperation-main/backend/src/services/institution_service.py:52-62`（`result == "UPDATE 0"` → 抛 `NotFoundError`）；`services/bern-drg/backend/src/consume/runners.py:58`（`int(status.split()[-1])` 当行数用）。
- 根因：用 MySQL 语义模拟 PG 状态串但取错了数值；连接未开 `FOUND_ROWS`。
- 证据（/tmp/audit/sqlbind_test.py 9-10 节，真实库）：
  ```
  UPDATE t SET v='x' WHERE id=1（值未变） -> UPDATE 0    # PG 应为 UPDATE 1
  UPDATE t SET v='z' WHERE id=999        -> UPDATE 0
  INSERT 三行 VALUES (4),(5),(6)         -> INSERT 0 4    # PG 应为 INSERT 0 3
  ```
- 修复建议：INSERT 返回 `rowcount`；连接加 `client_flag=CLIENT.FOUND_ROWS`（matched rows）；或让 `execute()` 直接返回 rowcount 整数，禁止业务层解析字符串。
- 置信度：高

### SHR-010 【P1】SSO postMessage 接收端无 `origin`/`source` 校验，任意窗口可注入 token（会话固定）
- 位置：`packages/shared/src/sso/index.ts:57-75`
- 现象/触发条件：6 个服务前端的 `main.ts` 都调用 `initSSOLogin()`（shim 仅 `export *`）。任何持有该窗口引用的页面（opener、被打开的父页面、同源 iframe）执行 `win.postMessage({type:'SSO_AUTH', token:'<攻击者自己的合法 token>', refresh_token:'...'}, '*')` 即被写入 `localStorage`；守卫只校验“有 token”，用户随即以攻击者身份操作（会话固定/操作留痕嫁祸）。
- 根因：只判断 `event.data.type`，未校验 `event.origin` 是否属于门户白名单，也未校验 `event.source === window.opener`。
- 证据（静态调用链）：
  ```ts
  window.addEventListener('message', (event) => {
    if (event.data && event.data.type === 'SSO_AUTH') {
      const { token, refresh_token, ... } = event.data
      if (token) { localStorage.setItem('access_token', token); ... }
  ```
  发送端 `Portal.vue:268-272` 已正确指定 `u.origin`，但接收端无对等校验；`services/*/frontend/src/utils/sso-init.ts` 均为 `export * from '@ywjg/shared/sso'`。
- 修复建议：维护允许的门户 origin 列表（按 BASE_URL 推导），校验 `event.origin` 且 `event.source === window.opener`；token 注入后再调一次 `/auth/me` 确认身份与预期一致。
- 置信度：高

### SHR-011 【P1】门户每 500ms 重发 token 且登出不停止：子窗口刷新即吊销门户 RT，登出不传播
- 位置：`services/cooperation-main/frontend/src/views/Portal.vue:257-297`（`sendAuth` 每次读 localStorage，读不到就回退到打开时捕获的 `token`；`setInterval` 仅 `win.closed` 时清除；`handleLogout` 不清 interval）；协议侧 `packages/shared-python/ywjg_common/auth/auth_service.py:209`（轮换删除旧 jti）、`packages/shared/src/sso/index.ts:65-68`（子窗口写入）
- 现象/触发条件：
  1) 子应用自行静默刷新 → 后端删除 `rt:{RT1}`、签发 `RT2`；门户仍持有 `RT1`，30 分钟后门户刷新失败 → 门户被登出；同时门户每 500ms 把 `RT1`+旧 access token 覆盖回子窗口 localStorage，子窗口也一起失效，且无法自愈。
  2) 点击“退出”后 `auth.logout()` 清空 localStorage，但 interval 仍在跑，`localStorage.getItem('access_token') || token` 回退到打开时捕获的旧 token，**继续向所有子窗口注入已登出的 token**（最长达 access token 30 分钟有效期），登出在多窗口场景完全失效。
- 根因：把“一次性凭据注入”实现成“无限期单向覆盖”，且没有跨窗口的令牌轮换同步（BroadcastChannel）与登出广播。
- 证据：代码路径如上；后端轮换单次消费已由 SHR-003 的实测证明（同一 RT 第二次使用返回 401）。
- 修复建议：只在窗口加载阶段注入并在收到 ACK 后停止；改用 `BroadcastChannel` 广播 `logout`/`token-rotated`；登出时遍历并关闭/通知所有子窗口，且不再回退使用捕获的旧 token。
- 置信度：高

### SHR-012 【P1】前端 token 双源（localStorage vs store ref）：静默刷新后 `logout()` 用旧 RT，真实会话无法吊销
- 位置：`packages/shared/src/request/index.ts:47-52`（拦截器只写 localStorage）、`packages/shared/src/auth/index.ts:55-97`（store `refreshToken` 初始化后不再同步）、`:119-127`（logout 发送 `refreshToken.value`）
- 现象/触发条件：会话期间发生过一次静默刷新后，store 中的 `refreshToken.value` 仍是 RT1，localStorage 已是 RT2。此时点“退出” → 后端删除不存在的 `rt:RT1`，返回“已登出”，而 `rt:RT2` 仍然有效 7 天；再叠加 SHR-002，等于登出完全没有吊销作用。同理 `tryRefresh()` 会在拦截器已轮换后继续发送过期 RT1 → 401 → `reset()` 直接把用户登出。
- 根因：同一状态两处存储、两套刷新实现（拦截器单飞 + store `tryRefresh`），且只做单向写入。
- 证据（真实请求模拟前端行为）：
  ```bash
  RT1=$(login) ; RT2=$(refresh RT1)
  curl -X POST .../auth/logout -d "{\"refresh_token\":\"$RT1\"}"   # 200 已登出（实际删的是不存在的 key）
  curl -X POST .../auth/refresh -d "{\"refresh_token\":\"$RT2\"}"  # HTTP 200 仍然可以刷新
  ```
- 修复建议：token 只保留一个来源（建议 store 为唯一权威，拦截器从 store 读写）；登录/刷新/登出统一走 store；logout 前先 `await` 同步当前 RT。
- 置信度：高

### SHR-013 【P2】`executemany()` 逐条执行且不在事务内，失败留下半量数据
- 位置：`packages/shared-python/ywjg_common/database.py:141-147`
- 现象/触发条件：`autocommit=True` 下循环 `_run`，第 N 条失败时前 N-1 条已提交；asyncpg 的 `executemany` 是原子的，调用方按旧契约不会补事务。
- 根因：未包 `begin/commit`，也未复用驱动批量接口。
- 证据（/tmp/audit/sqlbind_test.py 12 节）：
  ```
  executemany([(1,),(2,),(1,)]) -> IntegrityError
  SELECT COUNT(*) -> 2   （期望 0）
  ```
- 修复建议：`executemany` 内部自动开事务并回滚；或直接 `raise` 提示必须传入 `conn`。
- 置信度：高

### SHR-014 【P2】AES 密钥处理三处缺陷：按字符计长、超长静默截断、空键全 0 可预测
- 位置：`packages/shared-python/ywjg_common/config.py:76-89`、`security.py:70-74`
- 现象/触发条件：
  1) 多字节密钥（如 32 个中文）`len()==32` 通过校验，但 `encode()` 后 96 字节 → `AES256GCM.__init__` 抛 `ValueError`，首次加密即 500；
  2) 40 字符密钥被静默截断为前 32 字符，运维轮换/补长密钥后旧密文全部无法解密且无告警；
  3) `ENCRYPTION_KEY` 为空时使用 32 个 `0` 的可预测密钥（当前 `env.conf` 的占位值 29 字符也会被补 `000` 后使用），等于明文存储 PII。
- 根因：密钥长度校验用字符数，取字节用切片，无 KDF/版本号；`app_env` 只精确匹配 `"production"`。
- 证据（/tmp/audit/jwt_aes_test.py 5-7 节）：
  ```
  32×"密" -> bytes=96 -> ValueError AES-256 密钥必须为 32 字节
  40×"A"  -> 32 bytes tail b'AAAA'（静默截断）
  ""      -> b'00000000000000000000000000000000'
  不同密钥解密 -> InvalidTag
  ```
- 修复建议：`len(key.encode()) == 32` 严格校验并在启动时 fail fast；改用 `HKDF(secret, salt)` 派生并写入密钥版本号；禁止空键兜底（至少要求 32 字节随机）。
- 置信度：高

### SHR-015 【P2】`decode_token()` 未要求必需声明：无 `exp` 的 token 永不过期且可用
- 位置：`packages/shared-python/ywjg_common/security.py:152-160`
- 现象/触发条件：PyJWT 默认“有 exp 才校验”，缺失即跳过。持有签名密钥的任何内部组件/泄漏密钥可签发永久 access token；各服务 `get_current_user` 只校验 `type`，不校验 `exp` 存在。
- 根因：`jwt.decode` 未传 `options={"require": ["exp","iat","sub","type","jti"]}`。
- 证据：
  ```python
  payload = {..., "type":"access", "jti":"audit-noexp"}   # 无 exp，用真实私钥签名
  decode_token(tok) -> 成功
  curl /auth/me -H "Bearer <该 token>" -> HTTP 200 完整用户信息
  ```
- 修复建议：`require` 全部核心声明；`decode_token` 增加 `aud` 校验；对 `type` 做入参约束（access/refresh）。
- 置信度：高

### SHR-016 【P2】`JWT_PRIVATE_KEY_PATH/JWT_PUBLIC_KEY_PATH` 字段无 alias，env.conf 配置被静默忽略
- 位置：`packages/shared-python/ywjg_common/config.py:53-64`
- 现象/触发条件：所有其他字段都用 `alias="XXX"`，这两个字段靠 `default_factory=os.getenv(...)`，而 pydantic-settings 的 env_file 值**不会进入 os.environ**，`case_sensitive=True` 下大写键也匹配不到字段名。结果 `env.conf`/`deploy/env.production.conf.example` 里写的路径不生效，回落到 `cwd/secrets/`；一旦 cwd 下没有 `secrets/` 目录，首次登录即 `FileNotFoundError`（在仓库根目录直接 `python -c "get_settings().jwt_verify_key"` 可复现）。
- 根因：配置来源不一致（alias 体系 vs 工厂读 env），默认值恰好命中开发目录，掩盖问题。
- 证据：
  ```bash
  # cwd=仓库根，env.conf 中 JWT_PRIVATE_KEY_PATH=.secrets.local/jwt-private.pem
  python -c "from ywjg_common.config import get_settings; print(get_settings().jwt_private_key_path)"
  # -> /repo/secrets/jwt-private.pem   （env.conf 被忽略）
  python -c "from ywjg_common.config import get_settings; get_settings().jwt_verify_key"
  # -> FileNotFoundError: /repo/secrets/jwt-public.pem
  ```
- 修复建议：改为 `Field(default=..., alias="JWT_PRIVATE_KEY_PATH")`，与其他字段一致；启动时校验密钥文件可读并 fail fast。
- 置信度：高

### SHR-017 【P2】审计上下文只有 user_id/name/module，IP/UA/user_role 永远为空
- 位置：`packages/shared-python/ywjg_common/database.py:26`（`_CTX_VARS` 仅 3 个）、`:259-276`；`public.sp_audit_log` 的 INSERT 直接把 `user_role` 写 NULL、不含 `request_ip/user_agent`；各服务 `get_request_context()` 取到了 IP/UA 但未入库
- 现象/触发条件：所有审计行 `request_ip/user_agent/user_role` 均为空，无法做来源追溯、异常登录定位、越权取证。
- 根因：上下文传递只设计了 3 个会话变量，触发器和存储过程没有接收 IP/UA 的通道。
- 证据：
  ```sql
  SELECT COUNT(*), SUM(request_ip=''), SUM(user_agent=''), SUM(user_role='') FROM audit_log;
  -- 115, 115, 115, 115
  ```
- 修复建议：`set_user_context(conn, user_id, name, module, ip, ua)` 扩展为 5 个变量，`sp_audit_log` 读取 `@app_ip/@app_ua`；`deps.get_request_context` 接入调用点。
- 置信度：高

### SHR-018 【P2】审计查询 `end_date` 用 `created_at <= 'YYYY-MM-DD'`，当天记录全部查不到
- 位置：`packages/shared-python/ywjg_common/auth/audit_service.py:47-50`
- 现象/触发条件：前端日期选择“2026-10-22”时 `created_at <= '2026-10-22'` 等价于 `<= 2026-10-22 00:00:00`，当天 00:00 之后的数据被排除；跨天区间也会漏掉结束日整天。
- 根因：字符串直接绑定，未补 `23:59:59.999` 或改为 `< 次日`。
- 证据：
  ```bash
  GET /audit-logs?page=1&page_size=1&end_date=2026-10-22 -> total=0
  GET /audit-logs?page=1&page_size=1                    -> total=115
  ```
- 修复建议：`created_at < DATE_ADD($n, INTERVAL 1 DAY)`（对纯日期入参）或规范化到 `23:59:59.999`。
- 置信度：高

### SHR-019 【P2】CORS 默认白名单缺 3007，data-front 前端所有跨域请求被 400 拒绝
- 位置：`packages/shared-python/ywjg_common/config.py:91-101`（仅 3001-3006）、服务侧 `main.py` 的 `allow_origins=settings.cors_origin_list`
- 现象/触发条件：未显式配置 `CORS_ORIGINS` 时，`http://localhost:3007`（data-front 前端）无法调用 8007；预检直接 400 Disallowed CORS origin。
- 根因：新增第 6 个前端端口后默认值未同步；用列表默认值而非按服务注入。
- 证据：
  ```bash
  curl -i -X OPTIONS http://127.0.0.1:8007/api/v1/df/auth/me \
    -H 'Origin: http://localhost:3007' -H 'Access-Control-Request-Method: GET'
  # HTTP/1.1 400 Bad Request（不含 access-control-allow-origin）
  ```
- 修复建议：默认值补 3007（或由各服务 shim 注入自己的 origin）；增加启动自检。
- 置信度：高

### SHR-020 【P2】迁移 baseline 只登记不执行且无后续校验：结构缺失也能“已是最新”
- 位置：`packages/shared-python/ywjg_common/migration.py:250-263`、`:236-248`
- 现象/触发条件：设置 `MIGRATION_BASELINE=<高版本>`（或误用）后，所有 `<=N` 的脚本只写入历史表不执行；之后正常启动时因 `version in applied_map` 直接跳过，checksum 也永远匹配 → 服务在缺表结构上启动，直到运行期才 500。
- 根因：baseline 语义是“假定已执行”，但 Runner 不校验任何结构是否存在；checksum 保护只防内容变化，不防“从未执行”。
- 证据（/tmp/audit/migration_test.py E 节，探针服务 `audit_probe`）：
  ```
  run(baseline=1) applied: []
  目标表是否存在: False
  历史表记录: (1, <checksum>)
  二次 run applied: [] （无任何告警）
  ```
- 修复建议：baseline 仅允许低于最小版本且需显式 `--force`；登记后做“关键对象存在性”自检（或记录 baseline 标记，后续版本若依赖则拒绝启动）。
- 置信度：高

### SHR-021 【P2】迁移切分器把 `/*! ... */` 可执行注释整块丢弃（静默漏执行 DDL）
- 位置：`packages/shared-python/ywjg_common/migration.py:127-134`
- 现象/触发条件：mysqldump 生成的脚本常用 `/*!50003 CREATE ... */` 包裹触发器/存储过程；切分器把 `/*` 当普通注释跳到 `*/`，语句不会被加入执行队列，也不报错 → 对象缺失但迁移“成功”。
- 根因：未区分 `/*!`（MySQL 可执行注释）与普通注释。
- 证据（/tmp/audit/migration_test.py B 节）：
  ```python
  split_mysql_script("/*!50003 CREATE*/ ... TRIGGER trg ... */;") -> []
  ```
  当前仓库脚本尚未使用该语法（`grep -l '/\*!'` 无结果），属潜伏缺陷，一旦用 mysqldump 生成即触发。
- 修复建议：识别 `/*!` 前缀，保留内容（去掉版本号标记）交给服务端执行。
- 置信度：高

### SHR-022 【P2】密码过期只回一个布尔标志，后端与前端都不强制改密
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:147-150`；`packages/shared/src/auth/index.ts:26`（仅类型定义）；全仓无消费点
- 现象/触发条件：`password_expired_at` 到期后用户仍可登录并正常调用全部业务接口；`/auth/refresh` 也不检查，过期账号可无限续期。
- 根因：策略只做到“返回提示”，没有中间件/依赖拦截。
- 证据：
  ```bash
  grep -rn "need_change_password" services packages | grep -v node_modules
  # 仅出现于类型定义与赋值，无任何 if/redirect/403 分支
  ```
- 修复建议：在 `get_current_user` 或全局依赖中检查 `password_expired_at`，除改密/登出接口外一律 403 并给前端专用错误码。
- 置信度：高

### SHR-023 【P2】登录错误文案泄漏账号是否存在（“剩余尝试 N 次”）
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:64-65`（不存在）/`:96`（存在但密码错）/`:74`（已锁定带时间）
- 现象/触发条件：输入不存在的用户名返回“用户名或密码错误”；输入存在的用户名返回“用户名或密码错误，剩余尝试 4 次”，可直接枚举全部有效账号（再用 SHR-004 的并发绕过锁定爆破）。
- 根因：注释声称“避免账户枚举”，但失败分支把计数信息拼进了消息。
- 证据：
  ```bash
  POST /auth/login {"username":"no_such_user_xyz","password":"x"}
  # {"code":401,"message":"用户名或密码错误"}
  POST /auth/login {"username":"seed_admin","password":"x"}
  # {"code":401,"message":"用户名或密码错误，剩余尝试 2 次"}
  ```
- 修复建议：统一文案；剩余次数仅在已通过二次验证（验证码/OTP）后展示；对不存在用户也执行一次 dummy bcrypt 以消除时间差。
- 置信度：高

### SHR-024 【P2】登录失败也写审计，且全部归到 `system/sys_user`：未认证即可放大审计表 + 安全事件失真
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:81-95`（无 `set_user_context` 的裸 `db.execute`）+ `trg_audit_sys_user_upd`
- 现象/触发条件：每次密码错误都会触发 `sys_user` 的 AFTER UPDATE 审计，写入完整 before/after JSON（含 password_hash），但 `user_id=0/user_name='system'/module='sys_user'`，无法区分“登录失败”和“管理员改资料”；攻击者无需认证即可持续制造审计行（含大字段），造成审计日志膨胀。
- 根因：失败路径不走审计上下文，且触发器不区分业务动作。
- 证据：
  ```sql
  SELECT id,user_id,user_name,module,target_id FROM audit_log WHERE id IN (104,105,106);
  -- 0 | system | sys_user | 9002   （由错误密码请求产生）
  ```
- 修复建议：失败路径写独立的安全事件表（或 `module='auth', action='LOGIN_FAIL'` 并显式 set 上下文/目标用户）；`sys_user` 的 UPDATE 触发器过滤仅 `login_fail_count/last_login_at` 变化的“非人工操作”。
- 置信度：高

### SHR-025 【P2】共享 `createAuthStore` 假设存在 `/auth/login`，data-front 无该路由且刷新实现分叉
- 位置：`packages/shared/src/auth/index.ts:46-53`；`services/data-front/frontend/src/stores/auth.ts:6`（`createAuthStore('/api/v1/df')`）；`services/data-front/backend/src/api/v1/auth.py`（只有 `me/refresh/logout`，无 `login`）
- 现象/触发条件：data-front 登录页调用 `POST /api/v1/df/auth/login` → 404；同时它的 refresh/logout 是服务内复制实现（含 SHR-003 同款竞态），不享受共享层后续修复。
- 根因：共享 auth store 把“登录入口”写死为 `/auth/login`，而 data-front 被设计为纯 SSO 子应用却仍复用了含登录的 store。
- 证据：
  ```bash
  curl -X POST http://127.0.0.1:8007/api/v1/df/auth/login  -> 404 Not Found
  curl http://127.0.0.1:8007/openapi.json | jq '.paths|keys'  # 只有 me/refresh/logout
  ```
- 修复建议：`createAuthStore` 增加 `{ enableLocalLogin?: boolean }`，data-front 关闭本地登录并只保留 SSO；后端补 `/auth/login` 或显式 404 声明。
- 置信度：高

### SHR-026 【P2】多标签页无刷新协同：两个标签同时 401 会用同一 RT 刷新，互相吊销并清空共享 localStorage
- 位置：`packages/shared/src/request/index.ts:30-63`（单飞锁是模块内变量，跨标签页不共享）、`:133-134`（无条件 `removeItem`）
- 现象/触发条件：同源两个标签页（同一前端应用）同时收到 401，各自 POST `/auth/refresh`（SHR-003 下可能都成功，产生两个 RT）；Redis 只保留最后一次写入，另一个标签手里的 RT 立刻无效，下一次刷新失败后执行 `localStorage.removeItem('access_token'/'refresh_token')` —— 同一 origin 共享存储，**把仍然有效的标签页也一起登出**。
- 根因：缺少 `navigator.locks`/`BroadcastChannel`/localStorage 锁；失败清理不校验“我删的是不是仍是当前 token”。
- 证据：服务端竞态已实测（SHR-003：同一 RT 4/5 成功、4 个新 RT 并存）；前端清理为无条件删除（代码路径如上）。
- 修复建议：用 Web Locks API 串行化刷新；跨标签广播新 token；清理前比对当前 localStorage 值是否仍等于本次失败的 token。
- 置信度：中

### SHR-027 【P2】刷新遇到网络错误/5xx 也被当成“会话死亡”，立即清 token 并跳登录
- 位置：`packages/shared/src/request/index.ts:36-58`（`catch { return null }` 不区分错误类型）、`:128-158`
- 现象/触发条件：刷新请求超时（10s，弱网）或后端 502/503 时，返回 `null` → 删除 token、`markTokenRejected`、跳登录页；用户在网络抖动或服务滚动发布时被无故登出，且需重新走 SSO。
- 根因：把“不可判定”与“凭据无效”合并为同一分支。
- 证据：代码如上；`try { ... } catch { return null }` 吞掉 status 信息，`refreshAccessToken` 不返回失败原因。
- 修复建议：仅在 HTTP 401/403 时判定会话死亡；网络错误/5xx 保留 token 并提示重试（或指数退避重试一次）。
- 置信度：高

### SHR-028 【P2】共享包测试陈旧且有 2 个必失败用例，关键模块零覆盖
- 位置：`packages/shared-python/tests/test_infra.py:11-18`（断言已删除的 `_search_path`）
- 现象/触发条件：直接运行共享包测试 2 failed / 22 passed；sqlbind、database 事务/池、auth 登录/刷新/锁定、migration baseline 均无用例，SHR-001/003/004/008/009 都能轻松逃逸。
- 根因：`Database` 从 search_path 改为 `default_db` 后未同步测试；测试只覆盖纯函数。
- 证据：
  ```bash
  cd packages/shared-python && ../../services/.venv/bin/python -m pytest tests -q
  # 2 failed, 22 passed
  # AttributeError: 'Database' object has no attribute '_search_path'
  ```
- 修复建议：修正断言为 `db.default_db`；补 sqlbind 边界、登录锁定并发、refresh 轮换、事务上下文、migration baseline 的回归用例（可用真实 MySQL，仓库已有环境）。
- 置信度：高

### SHR-029 【P3】bcrypt 72 字节截断 + 密码上限 128 字符：长密码尾部不参与校验
- 位置：`packages/shared-python/ywjg_common/security.py:80-96`、`auth/schemas.py:11`（`max_length=128`）
- 现象/触发条件：bcrypt 只取前 72 字节，两个仅在第 72 字节之后不同的密码互相通过校验；管理员以为 128 位密码更安全，实际熵被截断。
- 根因：未在哈希前限制/预哈希（如 SHA-256 + base64）。
- 证据：`hash_password("a"*72+"X")` 用 `"a"*72+"Y"` 校验 → `True`
- 修复建议：入参限制 72 字节并提示，或先做 SHA-256 预哈希再 bcrypt。
- 置信度：高

### SHR-030 【P3】`Decimal('NaN'/'Infinity')` 被渲染为裸 `NaN`，SQL 语法错误直接 500
- 位置：`packages/shared-python/ywjg_common/sqlbind.py:42-43`（float 有校验，Decimal 直接 `str`）
- 现象/触发条件：`Decimal` 字段（金额/比率）通过 JSON 传 `NaN`（Python `json.loads` 接受该字面量）→ 绑定出 `SELECT NaN` → `OperationalError 1054` → 500，且 `APP_DEBUG=true` 时把 SQL 错误回显给前端。
- 根因：Decimal 分支缺少有限性校验。
- 证据：
  ```
  bind("SELECT $1", (Decimal("NaN"),)) -> SELECT NaN
  await db.fetchval("SELECT $1", Decimal("NaN")) -> OperationalError (1054, "Unknown column 'NaN'")
  ```
- 修复建议：`if not value.is_finite(): raise BindingError`；全局异常处理不要把 DB 错误原文回显（当前 `APP_DEBUG=true`）。
- 置信度：高

### SHR-031 【P3】`datetime.time` 微秒被丢弃，时间类字段精度丢失
- 位置：`packages/shared-python/ywjg_common/sqlbind.py:60-61`
- 现象/触发条件：`time(1,2,3,456789)` 写成 `'01:02:03'`；若业务用 TIME(6) 存排班/手术开始时间，毫秒直接丢失，且与 `datetime`（保留毫秒）行为不一致。
- 根因：格式化串未拼微秒。
- 证据：`bind("SELECT $1", (dt.time(1,2,3,456789),))` → `SELECT '01:02:03'`；真实查询返回 `{'t': '01:02:03'}`
- 修复建议：与 datetime 分支一致，拼接 `.ffffff`（按列精度裁剪）。
- 置信度：高

### SHR-032 【P3】`bind()` 的“实参必须全部使用”严格校验在合法动态 SQL 上误报
- 位置：`packages/shared-python/ywjg_common/sqlbind.py:122-124`、`:104-108`
- 现象/触发条件：SQL 注释/字符串中出现 `$n` 而实参给了别的编号时抛 `BindingError`；无参但注释含 `$1` 也抛错。若干服务用注释标注参数含义（`-- $1 = 用户ID`）时会 500。
- 根因：占位符识别不区分注释/字面量（与 SHR-008 同源，此处是反向误报的可观测面）。
- 证据：`bind("SELECT 1 /* note $1 */") -> BindingError: SQL 含占位符但未传参`；`bind("SELECT 1", (1,)) -> BindingError: 实参未被使用`
- 修复建议：随 SHR-008 一并修复切分器；未使用实参改为告警而非异常（或加 `strict=False`）。
- 置信度：高

### SHR-033 【P3】`create_access_token(extra=...)` 可覆盖 `sub/type/exp/role` 等核心声明
- 位置：`packages/shared-python/ywjg_common/security.py:123-124`（`payload.update(extra)`）
- 现象/触发条件：调用方传入 `extra` 时若键名撞上核心声明，可静默生成“refresh 类型但声称 access”“sub 指向他人”“exp 无限长”的令牌；目前调用点只传 `org_id`，属潜伏风险（未来扩展极易踩中）。
- 根因：无键白名单/冲突检查。
- 证据：
  ```python
  create_access_token(9002,"user_admin","admin",
      extra={"type":"refresh","exp":now+999999,"sub":"1"})
  # 解出: sub='1', type='refresh', exp-now=999999
  ```
- 修复建议：先 `assert not (set(extra) & CORE_CLAIMS)`，或把 extra 放进 `ext` 命名空间。
- 置信度：高

### SHR-034 【P3】迁移 Runner 的标识符/锁结果未校验（服务名注入、GET_LOCK 为 NULL 时 TypeError）
- 位置：`packages/shared-python/ywjg_common/migration.py:72-74`（`f"`public`.`schema_migrations_{service.replace('-','_')}`"` 直接拼接）、`:191-193`（`int(list(rows[0].values())[0])`）
- 现象/触发条件：`run(service=...)` 若被上层用配置/参数动态传入，反引号可逃逸出标识符（当前调用点为常量，暂不可达）；`GET_LOCK` 返回 NULL（连接异常/被 kill）时 `int(None)` 抛 TypeError，错误信息不可读且绕过 `MigrationError` 的“启动失败”语义。
- 根因：标识符未做 `[A-Za-z0-9_]` 校验；锁结果未判空。
- 证据：静态代码如上（`_ensure_domains` 对库名做了 `re.fullmatch`，历史表名没有）。
- 修复建议：`service` 走 `re.fullmatch(r"[A-Za-z0-9_]+", ...)`；`ok is None → MigrationError`；锁等待时间可配置。
- 置信度：高

### SHR-035 【P3】`rejectedTokens` 只增不减，长时间驻留页面会持续占用内存并误伤同名新 token
- 位置：`packages/shared/src/sso/index.ts:24-30`、`:64`
- 现象/触发条件：每次 401/守卫失败都 `add(token)`，永不清理；长时间运行的子窗口（护士站大屏）会累积大量 JWT 字符串；若同一 token 值被重新签发（当前 jti 保证不重复，风险低）会被永久忽略。
- 根因：无 TTL / 容量上限。
- 证据：代码路径如上（`Set` 无 `delete` 调用点）。
- 修复建议：改为 `Map<token, expireAt>` 并按 token 的 exp 清理，或只保留最近 N 条。
- 置信度：高

### SHR-036 【P3】登录接口 401 会清掉当前已登录会话的 token
- 位置：`packages/shared/src/request/index.ts:159-167`
- 现象/触发条件：已登录用户在登录页误输一次密码（或切换账号输错），`isAuthApi` 分支无条件 `removeItem('access_token'/'refresh_token')`，把原本有效的会话一并清掉；若用户放弃登录直接返回，需重新 SSO。
- 根因：认证接口的失败清理未判断“当前是否已有会话/失败的是登录还是刷新”。
- 证据：代码路径如上（`if (status === 401) { ... } else { localStorage.removeItem(...) }`）。
- 修复建议：仅 `/auth/refresh` 失败时清理；`/auth/login` 失败只提示，不动现有 token。
- 置信度：高

## 附：验证脚本与复现入口

| 脚本 | 覆盖 |
|---|---|
| `/tmp/audit/sqlbind_test.py` | SHR-006/008/009/013/030/031 + 值绑定注入闭环（已证明**参数值层面无注入**） |
| `/tmp/audit/migration_test.py` | SHR-020/021 + 真实脚本切分回归（6 服务 14 个版本全部可正确切分） |
| `/tmp/audit/jwt_aes_test.py` | SHR-014/015/023/029/033 |
| HTTP 复现 | SHR-001（临时机构行）、002、003、004、005、007、012、018、019、025 |

补充说明（已核实为“正常”，不计入缺陷）：JWT 验签已固定 `algorithms=[RS256]` 并校验 `iss`，不存在算法混淆；`sqlbind` 对字符串值使用 `escape_string` 并在真实库中完成 `' OR 1=1 -- \ 😀` 往返与等值查询（匹配 0 行），**值本身不存在 SQL 注入**；开发/生产使用同一套 RSA 密钥对（指纹一致），符合 SSO 设计。
