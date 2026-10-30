# uaca-pre 修复日志（批次 B3，2026-10-22 15:55-17:20）

> 修复范围：`status/uaca-pre.md` 的 **5 条未修 + 6 条部分修复 + 2 条已修的残留面**（共 13 条），
> 外加复核阶段被判"复核通过"但 live 复验不成立的 **SHR-012 回归 1 条**，以及 ADMIN-008/T-1 转呈的 V6 权限补种。
> 分支：`fix/audit-2026-1022`（A0 之后第二个 commit）。验收口径：**逐条 live + 真表独立重算**，
> 每条先复现修前缺陷，再取真实响应 + 独立 SQL 重算，最后回收探针。
> 环境：MySQL `127.0.0.1:3308`（五域库 public/admin/quota/drg/datafront）；六后端 8001/8002/8003/8004/8006/8007
> 由 `.logs/qa/restart-backends.sh` 全量重启（见"环境陷阱"）；前端 vite dev 门户 3001 + uaca 3002；
> JWT RS256 取 `.secrets.local`，AES 密钥取 `.secrets.local/aes-key`（32B，gitignore）。
> 探针 harness：`.logs/qa/b3_verify.py`（19 项）、`.logs/qa/b3_role_pw_verify.py`（11 项）——
> `.logs/` 已在 `.gitignore:8` 排除，故本文件把断言与实测值逐条抄录留证，不依赖脚本入库。
> 运行方式：`PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe .logs/qa/b3_verify.py`
> （**必须用仓库根 venv**：系统 python 无 `httpx`，直接 `python` 会 ModuleNotFoundError；
> GBK 控制台下中文断言输出需 `PYTHONIOENCODING=utf-8`）。

## 一、本批结论

| 指标 | 结果 |
|---|---|
| live 断言 | **30 项全 PASS**（19 + 11，失败 0；收尾时对两套 harness **各二次复跑一遍，仍 30/30 PASS、探针回收 0/0/0/0**） |
| 浏览器真实链路 | 角色新建/编辑/删除 + 密码过期强制改密 + 门户 SSO 登录跳转，均走真实 SPA/真实后端，配真表重算 |
| 状态转移 | 未修 5→0、部分修复 6→0（024 转延后-产品、028 转延后-其他批）、已修残留闭 2 条 |
| 回归 | 修复过程中**发现并闭掉 SHR-012 回归**（门户登录后无法进入首页），详见第四节 |
| 探针回收 | `sys_user` / `sys_role` / `sys_role_permission` / `audit_log` 同名前缀残留重算 **0/0/0/0** |

## 二、逐条修复与验证

### 1. UACA-005 【P1】软删除行占位唯一索引 → 500 且外泄内部错误 ✅

- 根因：`sys_user.username`、`sys_role.role_code`、`dict_item(dict_code,dict_value)` 的唯一索引均不含 `is_deleted`，
  软删行继续占位；应用层查重只过滤 `is_deleted=0`，撞库后 `pymysql.IntegrityError(1062)` 一路冒到 500。
- 改动：
  - `services/uaca-pre/backend/src/core/exceptions.py:96-104` 新增 `IntegrityError` 处理器：`errno==1062` →
    `{code:409,message:"数据已存在（唯一键冲突）…"}`，非 1062 原样抛出（不做兜底吞异常）。
  - `services/uaca-pre/backend/src/services/dict_service.py:56-67,108` 查重口径与库约束同域（含软删行），
    命中即 `ConflictError("字典项已存在: code=value")`；更新路径同样拦截改名撞库。
  - `services/uaca-pre/backend/src/api/v1/roles.py:101-108` 角色编码重复给 409 语义（含"历史角色占位"提示）。
- 验证（`.logs/qa/b3_verify.py`）：
  - 同名重建：建 `qa_probe_u5` → 软删 → 再建同名 → **409**（修前 500，响应体不含 pymysql 元组）；
  - 字典重建：`qa_probe_dict` v1 软删后重建同值 → **409**；
  - 真表重算：`select count(*) from sys_user where username='qa_probe_u5' and is_deleted=0` → 0（未产生半写脏行）。

### 2. UACA-022 【P2】登录可枚举：耗时侧信道 + 专属文案泄露 ✅

- 根因：用户名不存在的分支直接返回（≈1.4ms），存在分支走 bcrypt（≈385ms），耗时差即枚举 oracle；
  且"账户已被禁用/已锁定"文案在密码校验**之前**返回，未握密码者也能探测账号状态。
- 改动：
  - `packages/shared-python/ywjg_common/security.py:102-107` 新增固定 `_DUMMY_PASSWORD_HASH` 与
    `burn_password_verify()`（对不存在用户执行同成本 bcrypt，成本参数与真实哈希一致 cost=12）。
  - `services/uaca-pre/backend/src/services/auth_service.py:104-110` 不存在/已删除分支先 `burn_password_verify`
    再返回统一文案，并补记 `LOGIN_FAIL` 审计（`user_id=0`，爆破未在册用户名也留痕）。
  - `auth_service.py:112-121` 状态/锁定判定后置于密码校验之后：禁用与锁定文案只暴露给已掌握正确密码者。
  - `services/uaca-pre/backend/src/core/security.py:6,21` 本地导出对齐共享实现。
- 验证（live，同一账号三种输入各取中位耗时；本条在收尾时二次复跑）：
  - 存在用户错密 646ms vs 不存在用户 635ms → **Δ=11ms**（首轮复跑 Δ=5–9ms；修前 ≈384ms 差）；
  - 文案矩阵：用户名不存在 → "用户名或密码错误"；密码错 → "用户名或密码错误（剩余尝试 N 次）"；
    **禁用文案仅在密码正确时出现**（断言：密码错 + 禁用账号 → 不含"禁用"，实测
    正确密码 → "账户已被禁用，请联系管理员"）。

### 3. UACA-015 【P1】PII 加密使用仓库占位密钥 ✅

- 根因：`env.conf` 的 `ENCRYPTION_KEY` 是模板占位串（众所周知的密钥），且缺密钥时 dev 兜底补零，
  等于手机号/身份证"加密"可被任何拿到仓库的人解密。
- 改动：
  - `packages/shared-python/ywjg_common/config.py:24-25` `is_placeholder_aes_key()` 识别仓库/模板已知占位值；
    `:74-75` 新增 `ENCRYPTION_KEY_FILE`（密钥可不落环境变量，避免 `ps`/CI 日志带出）；
    `:102-116` `effective_encryption_key` = `ENCRYPTION_KEY` 优先、否则读文件，不可读即抛；
    `:123-134` 占位/非法密钥 → 非本地环境拒绝启动、本地环境 CRITICAL 告警。
  - `services/uaca-pre/backend/src/config.py:17-32` 启动即校验（占位值/长度不符即告警点名原因）。
  - `env.conf` + `start-dev.sh`：注入随机 32B 密钥到 gitignore 的 `.secrets.local/aes-key`，
    经 `ENCRYPTION_KEY_FILE` 引用（仓库内不再出现可用密钥）。
  - 读侧脱敏：审计/列表返回手机号为 `138****1234` 形态。
- 验证（live + 真值重算）：
  - 用 `.secrets.local/aes-key` 解密库中 `phone_encrypted` 密文 → **明文 = 13800001234**（与写入探针一致）；
  - 用仓库占位密钥解同一密文 → **解密失败**（证明占位密钥已不能读存量数据）；
  - 密钥文件字节数 32；`GET /users` 响应中手机号为掩码形态。

### 4. UACA-014 【P1】安全响应头缺失（后端部分）✅（nonce/state 另批）

- 根因：六个服务无任何嵌入/嗅探防护，任何站点可把页面 iframe 起来（点击劫持面）。
- 改动：`packages/shared-python/ywjg_common/security_headers.py`（新增，纯 ASGI 中间件）
  `X-Frame-Options: SAMEORIGIN` + `Content-Security-Policy: frame-ancestors 'self'` +
  `X-Content-Type-Options: nosniff` + `Referrer-Policy` + `Permissions-Policy` +
  `Cross-Origin-Resource-Policy: same-origin`；六服务 `main.py` 统一挂载
  （`administration:10,84`、`bern-drg:10,84`、`cooperation-main:10,81`、`data-front:13,87`、`quota:10,91`、`uaca:10,81`）。
  刻意不发完整 CSP：会打断 Swagger UI 内联脚本（已在文件头登记取舍）。
- 验证：对六个 `/health` 各发一次请求，**六服务全部命中 6 个头**（断言逐服务比对头名，非抽查）。
- 未动：SSO `nonce/state` 一次性校验（需门户-子应用协议改造，与 SHR-010/011 发送侧同批，见 ARGUS 第 4 项）。

### 5. UACA-025 【P2】角色维护闭环（新建/编辑/删除 UI + DELETE 接口 + 系统角色不可清空）✅

- 根因：只有"配置权限"一个动作；无 `DELETE /roles/{id}`；超管可 `PATCH []` 清空内置角色权限使其全部账号瞬间失能。
- 改动：
  - `api/v1/roles.py:193-232` 新增 `DELETE /roles/{role_id}`：内置角色拒删 → 422；
    **仍被在用账号引用**的角色拒删 → 422（`sys_user` 登录查询 `INNER JOIN sys_role ON r.is_deleted=0`，
    删掉被引用角色会让这些账号瞬间无法登录）；通过后事务内软删 + 清 `sys_role_permission`。
  - `api/v1/roles.py:245-251` 系统内置角色权限清单为空 → 422（前后端同口径）。
  - `frontend/src/api/role.ts` 补 `createRole/updateRole/deleteRole`；
    `frontend/src/views/RoleList.vue` 工具条"新建角色"、操作列 配置权限/编辑/删除（`:disabled="row.is_system"` + 悬停说明）、
    新建/编辑弹窗（`role_code` 编辑态只读 + pattern `^[a-z][a-z0-9_]{1,31}$`、名称非空白、level 0-100、描述 ≤256），
    `handleDelete` 二次确认并提示在用账号数（:39,64,125,163-165,200,230）。
- 验证（`.logs/qa/b3_role_pw_verify.py` 11/11 + 浏览器实测）：
  - `POST /roles` → 200，真表 `{id:9, role_code:'qa_probe_role', is_system:0, is_deleted:0}`；
  - `DELETE /roles/1`（data_admin，内置）→ **422 "系统内置角色不可删除"**；
  - 引用中角色（绑 1 个在用账号）→ **422 "该角色仍有 1 个在用账号，请先调整账号角色后再删除"**；
  - 解除引用后 `DELETE` → 200，真表 `is_deleted=1`、`sys_role_permission` 剩余绑定 0；
  - `PATCH /roles/{admin}/permissions []` → **422**（内置角色不可清空）；
  - 浏览器：`QA-UPPER` 被前端 pattern 拦下（弹窗不关、行数不变）；改小写码后新建/编辑/删除走通，
    重算 `is_deleted=1` 且审计行 206-208 的 `user_role=admin / request_method / request_url` 齐备。

### 6. UACA-037 【P3】role_code 格式约束 ✅

- 改动：`api/v1/roles.py:28` `Pattern` 校验（小写字母开头、仅 `[a-z0-9_]`、2-32 位），保留 `admin` 保留字与空白拦截。
- 验证：`''` / `'a'`（过短）/ `'Abc'`（大写）/ `'1abc'`（数字开头）/ `'ab-cd'`（连字符）五种非法形态 → **全部 422**，
  且响应走 `{code,message,data.errors}` 契约。

### 7. UACA-039 【P3】reset-password 契约 ✅

- 改动：`api/v1/users.py:127` 改 `POST /users/{user_id}/reset-password` 路径参数（与其余 REST 端点同构）。
- 验证：路径参数形式 → 200；旧 `?user_id=` query 形式 → **405**（不再静默 422），
  真表重算：目标账号 `password_hash` 变更、`login_fail_count=0`、`locked_until=NULL`、`password_expired_at=+90d`。

### 8. UACA-012 【P1】密码过期只提示不拦截 → 前端强制改密闭环 ✅（闭残留）

- 根因（复核已记后端 403 拦截到位）：前端没有改密入口，且自助改密接口挂着 `system:user:password` 权限码——
  普通账号密码过期时既被 403 挡在所有业务外，又无权自救，只能等管理员重置。
- 改动：
  - `api/v1/users.py:108-114` 自助改密改挂 `get_current_user`（不再要权限码）；越权改他人仍由服务层
    `user_id != operator.user_id → 403`（UACA-030）拦死。
  - `frontend/src/api/auth.ts` 新增 `changeOwnPassword()`；新增 `frontend/src/views/ChangePassword.vue`
    （过期告警、账号只读、新密两次一致、密码策略与后端同规则：长度/去空白/禁同名/四类字符命中 ≥3）；
    `frontend/src/router/index.ts:41-42` 注册 `ChangePassword` 子路由（无 icon，不进菜单）。
  - `packages/shared/src/router/index.ts:43-58` 新增 `passwordChangeRedirect()`，
    在子服务守卫（公共分支 :69 与登录后 :118）和门户守卫（:166）三处接入；
    仅当该 SPA 注册了 `ChangePassword` 路由才生效（其它服务保持原行为）。
  - `packages/shared/src/request/index.ts:215` 403 改为透出后端 `message`（403 有两类：权限不足 / 密码已过期）。
- 验证（`.logs/qa/b3_role_pw_verify.py` + 浏览器）：
  - 把探针账号 `password_expired_at` 改到过去 → `/auth/me` `need_change_password=true`、
    `GET /users` → **403 "密码已过期，请先修改密码"**；
  - 浏览器落到 `/roles` 时被守卫强制跳 `/change-password`；弱口令提交被前端校验拦下并给出口径；
  - `PUT /users/9016/password` → 200，真表重算：`password_hash` 前缀 `$2b$12$`、
    `password_expired_at` 落在 +89~+91 天、`login_fail_count=0`、`locked_until=NULL`；
  - 旧 token `/auth/me` → **401**（改密即吊销世代），新密码登录 200 且 `need_change_password=false`，旧密码登录 401；
  - 改他人密码 → 403 "只能修改自己的密码（他人密码请由管理员重置）"；
  - 该链路 7 条审计行缺列=[]（A0 口径复算）。

### 9. UACA-035 【P3】深分页上限 ✅（闭残留）

- 改动：`api/v1/users.py:22-30` `_MAX_PAGE` + `page: int = Query(1, ge=1, le=_MAX_PAGE)`（与审计日志同口径）。
- 验证：`GET /users?page=1001` → **422**；`page=1000` → 200。

### 10. UACA-021 【P2】422 原生 detail 数组破坏前端契约 ✅（闭残留）

- 根因：只有 uaca 注册了 `RequestValidationError` 处理器，其余五个服务仍返回 FastAPI 原生
  `detail:[{loc,msg,…}]`；共享拦截器把 `detail` 当字符串用 → ElMessage 里渲染成 `[object Object]`。
- 改动：`packages/shared/src/request/index.ts:33-52` 新增 `extractErrorMsg()`——`message` 优先，
  `detail` 为字符串直接采用，为数组时拼成 `参数校验失败：field: msg；…`（剥掉 `body` 前缀）；
  拦截器错误分支统一走它（:130）。uaca 侧 `core/exceptions.py:81-94` 的 422 契约保持不变。
- 验证：uaca 的 422（新契约）与"未注册处理器的服务"形态各自断言；`role_code` 五形态 422 提示可读。
- 未动：把 `IntegrityError`/`RequestValidationError` 两个处理器提升到共享包、让其余五服务同契约输出 → **B1**（ARGUS 队列第 4 项）。

### 11. UACA-027 【P2】前端声明的科室接口后端全 404 ✅

- 判定：科室主数据的维护权在 administration（8004 `api/v1/departments.py`），uaca 侧只做只读 tree/flat 是对的；
  前端那五个 `summary/CRUD/physicians` 声明在本服务恒 404 且**没有任何页面调用**。
- 改动：`frontend/src/api/department.ts` 删除五个死声明并在文件头登记口径（只读 tree/flat + 维护归 8004）。
- 验证：`grep -rn "summary\|physicians" services/uaca-pre/frontend/src` → 仅注释命中；
  后端 `departments.py` 路由仍只有 `""`/`/flat`（与前端声明一致，无悬空引用）；`vue-tsc --noEmit` 通过。

### 12. UACA-028 【P2】新用户 org_id / institution 主数据（本单元部分）✅ + 延后-其他批

- 本单元已到位（复核即判已修）：create_user 机构继承 + 显式校验 + 跨机构建号禁止。
- 剩余：`/auth/me` 的 `org_name=null` 源于 `institution` 表无 id=1 基线记录——该表属 **cooperation 域**，
  播种归 **B2**（ARGUS 队列第 3/4 项已挂 pointer）。本单元不再改动。

### 13. UACA-024 【P2】字典分组实体 ✅部分 → 剩余转延后-产品

- 已到位：`dict_code min_length=1` 堵死空编码。
- 剩余（分组实体 / `POST /dicts/groups` / "删组内最后一项整组消失"）需要先确定"分组是否升格为独立实体"的产品口径，
  非单方可修 → **延后-产品**（与 UACA-016 同组）。

### 14. SHR-024 ↔ UACA-020 认领（B3 正式登记）

- 复核遗留第 5 项要求 B3 fix-log 认领映射：**SHR-024（登录审计写入侧降噪）实质由 uaca V3 迁移
  `trg_audit_sys_user_upd`（仅登录列变化不记）+ `auth_service._audit_login` 精简行覆盖**，
  即 UACA-020 的落地即 SHR-024 的闭包；共享侧失败路径的裸 UPDATE 是否保留降噪逻辑，随 B1 统一 refresh 收敛时一并处理。

### 15. ADMIN-008 / T-1 转呈：V6 权限补种 ✅

- 背景：B4 给 administration 题库接口新增 `training:question:manage`（非该码持有者剥离答案/解析），
  但 uaca V4 的 111 码全集播种早于该码诞生 → 非 admin 的题库管理者永久无权。
- 改动：`services/uaca-pre/backend/db/migration/V6__seed_training_question_manage_perm.sql`
  （`NOT EXISTS` 幂等补种 + 绑定内置 admin 角色）。
- 验证：应用后真表重算 `sys_permission` 中该码 =1、`sys_role_permission` 绑定 =1，`count(*)` 由 111 → **112**。

## 三、A0 回归闸门（本批复跑）

`b3_verify.py` 末段两闸门均 PASS：
1. **API 写路径五列**：本批产生的 7 条审计行 `user_role / request_url / request_method / user_agent / request_ip` 缺列=[]；
2. **登录事件（预认证）归因**：`LOGIN/LOGIN_FAIL` 行的 `user_role` 只在 `user_id=0`（用户名不在册）时允许为 NULL，
   在册账号（含失败）必须带角色——live 实测 id=144 `user_admin/admin` 与失败行一致，未知用户名行 `user_id=0 + user_role NULL`。

harness 自身写库的归因已隔离：`.logs/qa/b3_verify.py` 的 `run()` 在**同一连接**上写满 8 个审计会话变量
（`@app_user_name='qa-probe-cleanup'`），使探针清理行不会被误归给 `system`；
`pre_clean()` 幂等回收上一轮崩溃残留，含刻意制造的 `user_admin` 失败登录行——
否则台账里会留一排看起来像真实爆破事件的审计（回收后重算为 0）。

## 四、回归：SHR-012（复核通过 → 复核不符 → 本批修复）

这是本批唯一"修 A 坏 B"级发现，**由 B3 浏览器实测暴露，不是静态读码能看出来的**：

- 现象：门户登录成功（`/auth/login` 200、token 已写入 localStorage、"欢迎回来"提示出现），
  但页面停在 `/login?redirect=/`，必须手工刷新才进得去首页。
- 复现证据（真实 SPA，`router.push('/')` 返回值抓取）：
  `{"beforeWrite":{"isLoggedIn":false,"token":"\"\""},"afterDirectStorageWrite":{"isLoggedIn":false,"token":"\"\""},"ls":"PROBE_aa"}`
  —— localStorage 有 624 字符 token，store 视图仍是空串；push 失败原因
  `Avoided redundant navigation to current location: "/login?redirect=/"`（守卫用 `isLoggedIn` 把 `/` 弹回登录页）。
- 根因：`packages/shared/src/auth/index.ts` 为收口"token 双源"把 `token/refreshToken` 改成
  **writable computed 代理 localStorage**（SHR-012）。但 `localStorage` 不是响应式源，
  **依赖图为空的 computed 会永久缓存首次求值的值**：store 在空 localStorage 时建立，之后所有写入
  （登录、静默刷新、SSO 注入）都不会让它重新求值 → `isLoggedIn` 恒为登录前的假值。
  复核阶段只读码确认"改了代理"，故误判 复核通过。
- 修复（保持 SHR-012"localStorage 单一权威"的设计意图不变，只补响应式依赖）：
  - 新增 `packages/shared/src/auth/token-epoch.ts`：`tokenEpoch = ref(0)` + `bumpTokenEpoch()` + `touchTokenEpoch()`；
  - `auth/index.ts:62-83` getter 里 `touchTokenEpoch()` 登记依赖、setter 写完后 `bumpTokenEpoch()`；
  - 三处**绕过 store 的直写点**同步通知：`request/index.ts:83`（静默刷新成功）、`:166`/`:200`（会话死亡清理）、
    `sso/index.ts:119`（门户注入）、`:174`（`clearSSOToken`）。
  - 依赖方向：`token-epoch` 只 import `vue`，被 `auth`/`request`/`sso` 引用 → 无循环导入。
- 验证：
  - 门户：清空 localStorage → 走真实登录表单提交 → URL 变为 `/` 且渲染驾驶舱，**无需手工刷新**；
  - 子应用：向 `:3002` 注入门户签发的 RS256 token → `/roles` 表格真实渲染 2 行（admin/data_admin），
    列头含"用户数/系统内置"，`新建角色` 按钮在位；
  - 六个 SPA `vue-tsc --noEmit` 全 OK（uaca / cooperation-main / quota / bern-drg / data-front / administration）。
- 归因：SHR-012 的原始修复来自 commit `f89188c`（本审计修复的第一批），因此这是**修复批自引入的回归**，
  已在 `status/shared-packages.md` 把 SHR-012 状态由 复核通过 改为 复核不符→已修✅(B3)。

## 五、环境陷阱（必须随批登记，否则下批复验会踩）

`services/*/backend/run.py` 在 Windows 下是**三层进程树**：venv 启动器 → `run.py` 父进程（持有监听 socket）→
`--multiprocessing-fork` 子进程（真正服务）。`.logs/qa/restart-backends.sh` 原先只杀 netstat 里的端口属主，
留下孤儿子进程继续用**旧代码**在同一端口服务——本批就出现过
"源码 `roles.py:193` 已有 `@router.delete`、直接 import 该 router 打印出 DELETE，
但 live 8002 仍无该路由"的假象。修法：整树 kill（匹配 `run.py` 或 `--multiprocessing-fork` 的 python 进程）+
**端口未真空出即拒绝启动**并报错 + 停服即六服务全量重启。重启后：六 `/health` 均 200 且带
`x-content-type-options: nosniff`，18 个 python 进程（6×3 层），`/api/v1/uaca/roles/{role_id}` 方法集为
`['delete','get','put']`。

## 六、本批未动 / 转出

1. **SSO nonce/state 一次性校验**（UACA-014 剩余）与 **Portal.vue 登出广播 + interval 停发**（SHR-010/011 发送侧）→ B2/B1。
2. **409/422 异常处理器提升到共享包**，让其余五服务不再吐原生 `detail`（UACA-021 的剩余面）→ B1。
3. **`institution` id=1 基线播种**（UACA-028 剩余）→ B2（cooperation 域）。
4. **字典分组实体**（UACA-024 剩余）、**sys_config 种子与新增接口**（UACA-016）→ 延后-产品。
5. **审计分区按月滚动**（UACA-034）→ 延后-迁移（运维脚本）。
6. **跨账号 level 提权面**（UACA-011 残留：持 `system:user:manage` 者仍能把他人升为 admin）——
   需先定"角色 level 是否构成授权上界"的口径，本批未动。
7. **uaca/data-front 本地 refresh 未收敛到 `redis_client.consume`**（SHR-003/005 不自动传导）→ B1/B7。
8. `packages/shared/src/auth/index.ts` 的 `token` 代理改造**同时影响六个 SPA**，
   本批已用 6×`vue-tsc` + 门户/子应用双真实链路覆盖；其余四个 SPA 的登录链路未做浏览器实测（改动为纯依赖登记，风险低）。

## 七、静态改动的 live 补验说明

复核台账风险第 7 条要求"下一修复批收尾时须按各条 curl 复跑并补 uaca-pre-fix.md"。
本批对复核阶段标"静态"的条目已按下述方式补做真实写操作复验：
005（同名重建 409）、022（三输入耗时 + 文案矩阵）、025（POST/DELETE/PATCH 全链）、035（page=1001→422）、
037（五形态 422）、039（路径参数 200 + 旧 query 405）、012（过期→403→改密→重登）、015（真密钥解密）、
021（422 可读文案）、014（六服务头命中）。
**仍未 live** 的静态项：003/029/031/032/033（复核时即判已修，本批未重跑写路径，代码未变动，风险可控）。
