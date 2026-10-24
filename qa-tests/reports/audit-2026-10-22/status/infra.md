# infra 复核状态台账（2026-10-22 复核阶段）

> 复核方式：`deploy/**`、`docker-compose*.yml`、`deploy/nginx-gateway/nginx.conf`、`start-dev.sh`、`start-prod.sh`、`.github/workflows/*`、`qa-tests/*`、`tools/mysql-migration/*`、`services/spa_server.py`、`.dockerignore`、`env.conf`、`docs/数据库Schema所有权与变更约定.md` 在 git 工作区均无改动（与审计时逐行一致，`git status` 确认）；`packages/shared-python` 与两服务后端因其他批（SHR/CM/UACA）有改动，逐条核对是否连带修复本单元缺陷。
> live 验证：`bash -n` 六脚本全部通过；本机无 nginx/docker，`nginx -t`、`docker compose config` 不可执行（静态判定）；MySQL 只读 SELECT 复核分区与 audit_log；8001/8003 openapi 复核 V-1/V-2 写路由；`audit_partitions.py` 干跑复现。
> INFRA-005 仅报告行命中，不回显口令明文。
>
> **修复进度（2026-10-24 · B8a 编排/启动链）**：001 002 004 005 010 011 015 021 022 029 031 共 11 条已修；
> 验证 `.logs/qa/b8a_verify.mjs` **63/63 PASS · 0 FAIL**，锚点闸门 **68/68**。本机仍无 docker/nginx，
> `docker compose config -q` 与 `nginx -t` 未执行（compose 用 PyYAML 解析断言，脚本行为用不触 docker 的 `check` 真跑）。
>
> **修复进度（2026-10-24 · B8b 网关）**：003 012 018 023 028 共 5 条已修；验证 `.logs/qa/b8b_verify.mjs`
> **47/47 PASS · 0 FAIL**——下载官方 nginx 1.25.5 Windows 构建，替换容器名/端口后真跑 `nginx -t`，
> 起 12 个哑后端逐条断言静态资源去前缀、API 原样透传、未知 /api 404、301、安全头、限流分 zone。
> 剩余 14 条拆 B8c（006/007/008/009 备份）、B8d（013/014/016/019/020/024/025/026/027/030）。

> **修复进度（2026-10-24 · B8c 备份恢复）**：006 007 008 009 共 4 条已修；验证 `.logs/qa/b8c_verify.mjs`
> **37/37 PASS · 0 FAIL · 2 SKIP**——PATH 前置假 docker（mysqldump 输出可控、mysql 的 stdin 落盘），
> gzip/openssl/sha256sum 全为真实工具；覆盖失败清理、口令特殊字符、加密往返、恢复前快照与损坏归档不碰库。
> 2 个 SKIP 是 Windows 无 POSIX 权限位（700/600），由脚本静态断言 + Linux 部署环境保证。剩余 10 条 = B8d。
>
> **修复进度（2026-10-24 · B8d SPA/监控/CI/QA/迁移锁/分区）**：013 014 016 019 020 024 025 026 027 030 共 10 条已修；
> 验证 `.logs/qa/b8d_verify.mjs` **177/177 PASS · 0 FAIL**——真起 spa_server 打并发/回退/HEAD/502、假 docker 跑 slow_sql、
> 假 git 仓库跑 release meta 脚本、桩连接驱动迁移锁重试、临时仓库树向 schema_check 注入四类违规、分区期望值独立重算。
> 验证中发现并修复两处真问题：代理响应重复 `Content-Length`（Node 客户端直接拒收）、`require_creds()` 退出码 1≠文档的 2。
> 本机无 docker/MySQL，未构建镜像、未执行 `audit_partitions.py --apply`（补分区=延后-环境）。infra 未修 10→**0**，本单元清零。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | **0** | — |
| 已修✅(B8a) | **10** | 001 002 004 010 011 015 021 022 029 031 |
| 已修✅(B8b) | **5** | 003 012 018 023 028 |
| 已修✅(B8c) | **4** | 006 007 008 009 |
| 已修✅(B8d) | **10** | 013 014 019 020 024 025 026 027 030 + 016（代码侧，补分区=延后-环境） |
| 已修✅(工作区) | **2** | 005（B8a 停止跟踪+模板脱敏，口令轮换延后-环境）、017（A0 收尾） |
| 未确认 | 0 | — |
| 延后-产品 | 0 | — |
| 延后-其他批 | 0 | — |
| 延后-环境 | 0 | — |

> 说明：005（口令轮换）、012（TLS 证书）的文件内整改可在工作区完成，但"轮换已泄露口令/证书落地"须生产环境+甲方操作，在待修清单中标注归属（012 的"正式证书采购/域名解析"= 延后-环境，代码侧 443+HSTS+证书校验已落地）。017 由其他批（UACA-018 audit_context、CM-010 V3 迁移、login_router LOGIN 事件）连带修复。

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句，不含密钥明文）|
|---|---|---|---|---|
| INFRA-001 | P0 | infra compose env_file 指向仓库外，生产栈无法启动 | 已修✅(B8a) | `docker-compose.infra.yml:10` env_file 改 `./env.conf`（mysql/redis 同源）；`start-prod.sh:37` 统一 `--env-file env.conf`。本机无 docker，未跑 `compose config -q`；YAML 解析断言通过。 |
| INFRA-002 | P0 | infra 网络未声明 external/name，与业务容器不同网 | 已修✅(B8a) | `docker-compose.infra.yml:73-75` 改为 `external: true` + `name: platform-net`；六个服务 compose 同网；`start-prod.sh:132` 建网、`start-prod.sh:259` 删网。 |
| INFRA-003 | P0 | 网关静态资源 rewrite 后 map $uri 全部回落门户 | 已修✅(B8b) | `deploy/nginx-gateway/nginx.conf:69` 改 `map $request_uri $static_upstream`（rewrite break 只改 `$uri`，不改 `$request_uri`）。live：6 条静态路径分别命中 3002/3003/3004/3006/3007/3001 且前缀已剥离（`b8b_verify.mjs` 真实 nginx）。 |
| INFRA-004 | P1 | start-dev.sh 用仓库根 .venv，实际在 services/.venv | 已修✅(B8a) | `start-dev.sh:13-14` 优先 `services/.venv`、不存在才回退仓库根 `.venv`；`:20-22` 错误提示给出建环境命令；`README.md:70-75` 同步。 |
| INFRA-005 | P1 | 真实口令随 env.conf 入仓，声明与策略矛盾 | 已修✅(工作区·B8a) | `git ls-files env.conf` 为空（已 `git rm --cached`）；`.gitignore:52` 忽略 `env.conf`；模板 `env.conf.example:19` 补 `DB_ROOT_PASSWORD`、删除可用 AES 密钥值。**残留（延后-环境）**：历史提交中的旧口令/密钥需轮换并清理历史，需生产环境与甲方操作（不回显明文）。 |
| INFRA-006 | P1 | mysqldump 失败时 set -e 跳过清理，残留截断备份 | 已修✅(B8c) | `deploy/backup/backup.sh:80` 先写 `.tmp`，`:86-96` `set +e` 显式接 `rc`，非 0 即 `fail`；`:83` `trap cleanup EXIT` 删临时文件；`:98-101` `gzip -t` + `Dump completed` 尾哨兵；`:114-115` 全部通过后才 `chmod 600` + `mv` 成最终名。live：假 mysqldump 退出 2 / 输出非 SQL / 缺结束标三种情况均退出非 0 且目录中零残留。 |
| INFRA-007 | P1 | 备份/恢复用 source env.conf 读口令，$ 反引号被展开 | 已修✅(B8c) | `backup.sh:29-34` 与 `restore.sh:32-37` 统一 `conf_get()`：grep + tail + cut + 去 CR，**不 source**；环境变量优先。live：env.conf 口令设为 `p@ss$$w0rd\`id\``，假 docker 收到的 `MYSQL_PWD` 逐字节一致（无 PID 展开、无命令替换）。 |
| INFRA-008 | P1 | 备份产物 0644 明文，无加密无异地副本 | 已修✅(B8c)·环境残留 | `backup.sh:71-78` `umask 077` + `install -d -m 700`（不支持时 mkdir+chmod）；`:110/:114` 产物 600；`:107-113` 可选 `openssl enc -aes-256-cbc -pbkdf2 -iter 200000`（密钥走 `file:`/`env:`，不上命令行），`:119-120` 写 600 的 sha256 旁文件；`:122-134` `BACKUP_OFFSITE_DIR` 复制后 `sha256sum -c`；`:137-141` 保留期清理。live：加密产物可逆向解密、异地哈希独立重算一致、明文 `.gz` 不存在。**残留（延后-环境）**：密钥托管、离线介质与恢复演练由运维落实。 |
| INFRA-009 | P1 | restore 未先验归档完整性即 DROP DATABASE | 已修✅(B8c) | `deploy/backup/restore.sh:52-92` 先解密/`gzip -t` 并全量解到 700 临时目录；`:97-101` 校验 `Dump completed` 与 `CREATE DATABASE` 数量；`:114-119` 二次确认后先 `BACKUP_PREFIX=pre-restore` 打快照，失败即中止；`:124` 从临时文件重定向导入（不再边解压边灌）。live：损坏 gzip / 缺尾标 / 域库数不符三例均在调用 docker 前退出；正常恢复先 dump 后 import，快照内容完整。 |
| INFRA-010 | P1 | 生产模板默认 MIGRATION_BASELINE=1，空库跳过 V1 执行 V2 崩溃 | 已修✅(B8a) | `deploy/env.production.conf.example:36` 改为注释（不再默认 1）；`start-prod.sh:153-167` 查 `information_schema.tables`，空库 + baseline=1 直接失败，查询失败同样 fail。 |
| INFRA-011 | P1 | start-prod 对非 production env.conf 完全放行 | 已修✅(B8a) | `start-prod.sh:52-61` APP_ENV 非 production 直接 fail，只有显式 `ALLOW_NON_PROD=1` 才放行并打 WARN。 |
| INFRA-012 | P1 | 网关只监听 80，无 443/TLS | 已修✅(B8b)·环境残留 | `deploy/nginx-gateway/nginx.conf:100-111` `listen 443 ssl; http2 on;` + TLSv1.2/1.3 + 会话缓存；`:116` HSTS；`:94-96` 80 侧除 `/healthz`/ACME 外 301 到 HTTPS；`deploy/nginx-gateway/docker-compose.yml:13-14` 发布 80+443、`:20` 挂载证书；新增 `check-certs.sh`（存在/有效期/公私钥配对，`start-prod.sh:181` 网关启动前 fail-fast）与 `gen-self-signed.sh`。**残留（延后-环境）**：正式证书采购与域名解析由甲方提供。 |
| INFRA-013 | P2 | spa_server 单线程 HTTPServer 阻塞静态资源 | 已修✅(B8d) | `services/spa_server.py:22` 改 import `ThreadingHTTPServer`，`:227` `class SPAServer(ThreadingHTTPServer)` + `daemon_threads`。live：1.2s 慢代理请求与静态资源并发，静态资源 <800ms 完成（`b8d_verify.mjs`）。 |
| INFRA-014 | P2 | 未知 /api 与 HEAD 被 SPA 回退吞掉返回 200 HTML | 已修✅(B8d) | 网关侧已在 B8b 落地；`spa_server.py:31-34` `is_api_path`、`:118-132` GET/HEAD 对 /api 单独分流、`:126` 覆写 do_HEAD、`:102-112` translate_path 仅非 API 才回退。live：未配置代理的 `/api/unknown/foo` GET/HEAD 均 404 JSON 且无正文，不再回 index.html。 |
| INFRA-015 | P2 | root 口令=应用口令，应用账号 GRANT ALL@'%' | 已修✅(B8a) | `docker-compose.infra.yml:13` root 取 `DB_ROOT_PASSWORD`；`deploy/mysql/init-databases.sh:38` 先 `REVOKE ALL PRIVILEGES, GRANT OPTION`，`:45` 按 `APP_PRIVS` 逐域库最小授权，`:50-59` 可选备份只读账号；`MYSQL_APP_HOST` 可收窄网段。**残留（延后-环境）**：存量数据卷的 root/应用口令变更需甲方窗口。 |
| INFRA-016 | P2 | audit_log 缺 2026-10/11 分区，脚本只比最大边界检不出空洞 | 已修✅(B8d)·环境残留 | `tools/mysql-migration/audit_partitions.py:63-78` 改为逐月边界集合判定（本月起每月的 `LESS THAN` 必须存在，中间洞也能发现）、`:111-135` 按"边界大于缺失月份的第一个现有分区"切分（含 pmax，同宿主合并）、`:81` `existing()` 补 async。live：harness 独立重算 required_bounds(1/2/3) 与 3 组 plan_splits 逐字一致，重复边界报错、`--months 0` 退出 2。**残留（延后-环境）**：本机无 MySQL，未执行 `--apply`；补建分区需在有库环境低峰执行。 |
| INFRA-017 | P2 | audit_log IP/URL/UA 恒 NULL 且无 LOGIN 事件 | 已修✅(A0 收尾) | 复核阶段依据（原 live SELECT：LOGIN/LOGIN_FAIL/REVOKE 行 request_ip 全非空，但 request_url 仅部分；`get_request_context` 死代码；XFF 无条件采信）成立。**A0 收尾**：① 三处 `core/dependencies.py` 的 `get_request_context/RequestContextDep` 死代码已删（admin/cooperation/quota；文件现仅 27 行，无该定义）；② XFF 改为仅在直连对端命中 `TRUSTED_PROXY_CIDRS` 时采信（`packages/shared-python/ywjg_common/audit_context.py:125` `client_ip_of`，默认不信任何 XFF）；③ LOGIN/LOGIN_FAIL 直插行补写 request_url/request_method（`uaca-pre/services/auth_service.py::_audit_login`）。live：`audit_log` 最新 LOGIN/LOGIN_FAIL 行五列全非空（url=`http://127.0.0.1:8002/api/v1/uaca/auth/login`、method=POST、role=admin、UA 按请求实值）。nginx 侧 real_ip 配置仍属 INFRA-018（B8） |
| INFRA-018 | P2 | 登录限流 5r/m 按 IP，六服务共用 zone，NAT 出口误封 | 已修✅(B8b) | `deploy/nginx-gateway/nginx.conf:55-60` 六个独立 zone（`auth_coop`…`auth_df`，30r/m + burst 15，账号级防爆破仍在后端）；`:132-167` 六个登录 location 各绑各的 zone；`realip.conf` 默认仅信任 `127.0.0.1/::1`（`:9-10`），网关前有 LB 时按注释追加网段。live：uaca 连打 25 次登录后 ≥3 个 429，quota 登录仍 200（互不牵连）。 |
| INFRA-019 | P2 | V-1/V-2 违规写路径仍在线上，schema_check 恒退 0 | 已修✅(B8d) | 写路由已下线：quota `departments.py` 仅 GET、cooperation `system.py` 仅 GET，配置写统一到 `services/uaca-pre/backend/src/api/v1/system.py:32` PUT；`schema_check.py:86` KNOWN 置空、`:210-222` 已到期条目直接 ERROR。live：AST 断言两文件无写方法；注入未登记他域写/过期 KNOWN/裸表名跨库/audit_log 直接 DML 四例均退出 1，当前仓库扫描 ERROR=0。 |
| INFRA-020 | P2 | 容器 root 运行、无 healthcheck/资源/日志限制、tag 浮动 | 已修✅(B8d) | 6 个 backend Dockerfile 多阶段 + `USER app`(uid 10001)（如 quota `:7/:25/:49`），6 个 frontend `USER nginx` + pid 移 `/tmp`（quota `frontend/Dockerfile:37`）；compose 加 `read_only`/tmpfs/`cap_drop: ALL`/healthcheck/资源上限/日志轮转（quota compose `:23-46`、`:66-87`）；网关 `no-new-privileges` + healthcheck + 限额但不丢 CAP_NET_BIND_SERVICE；`mysql:8.0.40`。live：177 条静态/YAML 断言（本机无 docker，未实际构建起容器；CI `compose-config` 作业补位）。 |
| INFRA-021 | P2 | Redis allkeys-lru 且未开 AOF，刷新令牌可被淘汰/丢失 | 已修✅(B8a) | `docker-compose.infra.yml:54` `noeviction` + `--appendonly yes --appendfsync everysec`；新增 `deploy/monitoring/redis_check.sh:50` 容量占用超阈值退出 1，`maxmemory=0` 明确告警，口令走 `REDISCLI_AUTH`。 |
| INFRA-022 | P2 | start-prod 用 docker logs\|grep 判活、无就绪等待 | 已修✅(B8a) | `start-prod.sh:183-229` 改 `/health` 就绪轮询（60×2s），`:198` 用 `.State.Running` 区分"容器退出"与"未就绪"；网关轮询 `/healthz` `:220`。 |
| INFRA-023 | P2 | nginx upstream 启动时解析容器 IP，重部署后 502 | 已修✅(B8b) | `deploy/nginx-gateway/nginx.conf:35-36` `resolver 127.0.0.11 valid=10s`，全部 upstream 改 `set $upstream 容器名:端口` + 变量式 `proxy_pass`（静态 `upstream{}` 已删）；DNS 每 10s 重解析，容器换 IP 自动跟随，无需 reload。 |
| INFRA-024 | P2 | release 工作流缺 packages:write、master 判断错误、发布不等 CI | 已修✅(B8d) | `release.yml:13-14` 顶层 `contents: read`，`:221-223` push-staging 单独 `packages: write`；`:17-25` 改 `workflow_run`(CI completed) 触发，`:39` 仅 CI success 进入 derive；`:51` checkout 对齐 `head_sha`；`:56-91` 用 `GITHUB_REF_TYPE`/`GITHUB_EVENT_NAME` 判断，workflow_run 时取 `head_branch`，输出 `branch`/`is_release`/`created_at`。live：抽 meta 脚本 + 假 git 仓库跑 4 种事件——workflow_run(master)→v1.5.0、push(master) 不再误判 patch、workflow_run(version-2.0)→v1.4.3、tag v2.3.4 原样且 is_release=true。 |
| INFRA-025 | P2 | QA 硬编码 root 空口令与已知 admin 口令，种子可造后门 | 已修✅(B8d) | `qa-tests/qa_creds.py:25-36` 缺凭据 `sys.exit(2)`、`:48` `db_config` 只认 `DB_DEFAULTS_FILE` 或 `DB_USER`+`DB_PASSWORD`（不回落 root/空口令）；conftest token fixture 缺失即 skip；`seed_test_data.sql:13-17` 实例守卫（无 `@QA_TEST_INSTANCE` 引用不存在的表）、`:49-50` 9001/9002 均为不可登录占位哈希；口令由 `set_qa_password.py` 现算 bcrypt。live：缺凭据 creds=None/独立脚本退出 2、仅 DB_USER=root 不回落、qa-tests 内无已知可登录口令。 |
| INFRA-026 | P2 | 迁移全局锁固定 60s 无重试，六服务并发冷启动互超时 | 已修✅(B8d) | `packages/shared-python/ywjg_common/migration.py:50-54` 默认 300s×3/退避 5s，`:108-117` `MIGRATION_LOCK_TIMEOUT/_RETRIES/_BACKOFF` 覆盖且非法值 fail fast，`:121-146` 按退避重试、NULL/空结果各自报错。live：桩连接首次 GET_LOCK=0 后重试成功；耗尽/`1.5`/`0`/负数均抛 MigrationError。 |
| INFRA-027 | P3 | spa_server 目录列表开启、502 回显异常与 Python 版本 | 已修✅(B8d) | `spa_server.py:114-116` 覆写 `list_directory` 返回 404 JSON、`:84-85` Server 头只留 `spa`、`:199-209` 代理响应剔除重复 `content-length/server/date`（本批验证发现 Node 客户端报 Duplicate Content-Length，已修）、`:217-219` 502 固定 JSON、详情仅写日志。live：目录请求 404、`Server: spa`、502 不含后端地址/堆栈。 |
| INFRA-028 | P3 | 网关无安全响应头、server_tokens 未关、Cache-Control 重复 | 已修✅(B8b) | `deploy/nginx-gateway/nginx.conf:39` `server_tokens off`；`:116-120` HSTS/nosniff/SAMEORIGIN/Referrer-Policy/Permissions-Policy（静态 location 因 add_header 不继承，`:177-181` 重复一份）；`:176` 只写一条 `Cache-Control "public, max-age=2592000, immutable"`，`expires` 已删。live：静态响应恰好 1 个 Cache-Control，`Server: nginx` 无版本号。 |
| INFRA-029 | P3 | .dockerignore 未排除 venv/密钥；门户前端 Dockerfile 缺 ARG | 已修✅(B8a) | `.dockerignore:17-25` 排除 `env.conf*`/`.venv`/`secrets`/`*.pem`/`*.key`；`services/cooperation-main/frontend/Dockerfile:24-27` 补 `VITE_BASE`/`APP_VERSION`。 |
| INFRA-030 | P3 | slow_sql.sh 把 MIN_MS 直接拼进 SQL，可注入 | 已修✅(B8d) | `deploy/monitoring/slow_sql.sh:39-47` MIN_MS/TOP 只接受纯数字（TOP 另要求 ≥1）。live：`MIN_MS='1;DROP…'`、`TOP='1);DROP…'`、`TOP=0` 均退出 2 且不调用 docker；合法 TOP 进 LIMIT、MIN_MS 进 WHERE；口令 `$`/反引号原样传给 MYSQL_PWD。 |
| INFRA-031 | P3 | 文档/配置与代码漂移：README 不可用、服务数、死开关、V-4 矛盾 | 已修✅(B8a) | `README.md:65-67` 第 2 步改为"建网络 + MySQL/Redis（Nginx 仅生产）"；`start-prod.sh:6-7`/`:117` 服务数统一为 6；模板删除不存在的 `SERVICE_*`；`ci.yml` 新增 `compose-config` 作业（模板生成 env.conf 后校验 infra/六服务/网关）；`docs/数据库Schema所有权与变更约定.md:146` 的 V-4 表述已在 B1 订正、本批复验一致。 |

## 待修清单（B8 剩余；B8a 已完成项标注 ✅）

**已完成（B8a，2026-10-24）**
- ✅ INFRA-001/002：env_file 改 `./env.conf`；platform-net 改 `name+external`；CI 新增 `compose-config` 作业。
- ✅ INFRA-004：`services/.venv` 优先 + 根 `.venv` 回退，README 同步。
- ✅ INFRA-005（工作区部分）：env.conf 停止跟踪、模板脱敏；**轮换/历史清理=延后-环境**。
- ✅ INFRA-010/011：模板不再默认 baseline=1；start-prod 空库拦截 + 非 production fail fast。
- ✅ INFRA-015：root 独立口令、应用账号最小权限 + 网段限定 + 可选备份只读账号；**存量口令变更=延后-环境**。
- ✅ INFRA-021/022：Redis noeviction + AOF + 容量告警脚本；冒烟改 `/health` 轮询并按容器退出区分。
- ✅ INFRA-029/031：.dockerignore 补 venv/密钥排除、门户 Dockerfile 补 ARG；README/服务数/死开关/Schema 文档订正。

**已完成（B8b，2026-10-24）**
- ✅ INFRA-003：`map $request_uri` 选静态源，6 条路径真实路由验证通过。
- ✅ INFRA-012（代码侧）：80→443 跳转、TLS1.2/1.3、HSTS、HTTP/2、证书校验收口到 `check-certs.sh` 并由启动脚本前置调用；**正式证书/域名=延后-环境**。
- ✅ INFRA-018：六服务各自限流 zone（30r/m + burst 15）+ realip 默认只信本机；live 验证互不牵连。
- ✅ INFRA-023：`resolver 127.0.0.11` + 变量式 `proxy_pass`，去掉全部静态 upstream。
- ✅ INFRA-028：`server_tokens off`、五项安全头、Cache-Control 单写；CI 新增 `gateway-config` 作业跑真实镜像 `nginx -t`。

**已完成（B8c，2026-10-24）**
- ✅ INFRA-006：`.tmp` + 显式退出码 + `trap` 清理 + gzip/尾标双校验，失败零残留。
- ✅ INFRA-007：备份/恢复改 `conf_get()`，`$`/反引号口令逐字节原样。
- ✅ INFRA-008（代码侧）：`umask 077` + 700/600 + AES-256 加密 + sha256 + 异地副本；**密钥托管/离线介质=延后-环境**。
- ✅ INFRA-009：恢复先解压校验、再校验尾标与域库数、二次确认后打 pre-restore 快照，最后从临时文件导入。

**已完成（B8d，2026-10-24）**
- ✅ INFRA-013：`ThreadingHTTPServer` + daemon 线程；慢代理与静态资源并发不再互阻。
- ✅ INFRA-014：`/api` 只走代理，未知路径 404 JSON；HEAD 独立覆写并代理，不再回退 index。
- ✅ INFRA-016（代码侧）：逐月边界集合判定 + 宿主分区 REORGANIZE（空洞/`pmax` 都能补）；补分区 `--apply` = 延后-环境。
- ✅ INFRA-019：V-1/V-2 写路由下线、KNOWN 清空、到期硬失败；四类违规注入均 exit 1。
- ✅ INFRA-020：6×backend 非 root 多阶段镜像、6×frontend 非 root nginx、compose 加固/探活/限额/轮转、tag 固定。
- ✅ INFRA-024：release 顶层最小权限、workflow_run 等 CI 成功、真实触发分支与 `head_sha`、staging 单独提权。
- ✅ INFRA-025：QA 凭据只从环境变量读取（缺失 skip/exit 2）、DB 不回落 root、种子实例守卫 + 占位哈希。
- ✅ INFRA-026：迁移锁 300s×3 + 退避可配置，非法配置 fail fast。
- ✅ INFRA-027：目录列表关闭、Server 头去版本、502 不回显；顺带修掉代理重复 `Content-Length`。
- ✅ INFRA-030：MIN_MS/TOP 纯数字正则，注入串在调用 docker 前即退出 2。
