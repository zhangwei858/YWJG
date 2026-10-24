# infra 修复记录（2026-10-24 · B8a 批：编排 / 启动链 / 仓库卫生）

## 本轮切分与总体结论

B8（infra 30 条）按故障面拆四批：**B8a 编排与启动链**（本批 11 条：001 002 004 005 010 011 015 021 022 029 031，
并收口 data-front 转呈的 DF-012 与 DF-028 残留）、B8b 网关路由与安全（003/012/018/023/028）、
B8c 备份恢复（006/007/008/009）、B8d SPA/监控/CI/QA/迁移锁/分区（013/014/016/019/020/024/025/026/027/030）。

- 验证：`.logs/qa/b8a_verify.mjs` **63/63 PASS · 0 FAIL**（构造 14 组 `start-prod.sh check` 输入 + 4 组容量脚本阈值 + 37 条静态/YAML 断言）。
- `bash -n start-prod.sh start-dev.sh deploy/mysql/init-databases.sh deploy/monitoring/redis_check.sh` 全部通过。
- 本机无 docker/nginx：`docker compose config -q` 与 `nginx -t` 仍不可执行；compose 结构用 PyYAML 6.0.3 解析断言，行为矩阵用 `check`（不触 docker）真跑。
- `git ls-files env.conf` 为空（已停止跟踪）；`env.conf` 实体留在本机工作区，不入库、不回显口令。

## 一、compose 编排与服务发现（INFRA-001 / 002）✅

**INFRA-001** `docker-compose.infra.yml:10`：`env_file` 从 `../env.conf` 改为 `./env.conf`。compose 的 env_file 相对
**compose 文件所在目录**解析，原值落到仓库外，`start-prod.sh` 与 dev 直跑都起不来。mysql `:13/:16` 与 redis
`:50/:54` 现已全部读到仓库内同一份 env.conf。

**INFRA-002** `docker-compose.infra.yml:73-75`：网络改为 `external: true` + `name: platform-net`，与六个服务
compose（`services/*/docker-compose.yml` 的 `external: true`）指向同一个真实网络名。`start-prod.sh:132` 先建外部网络，
`down` 再删，生命周期与业务栈一致。

**INFRA-015（网络侧）**：`deploy/mysql/init-databases.sh:16` 支持 `MYSQL_APP_HOST`（默认 `%`，生产可收窄到
platform-net CIDR），应用账号不再无条件 `@'%'`。

## 二、生产预检与口令/密钥（INFRA-011 / 015 / DF-012 / DF-028）✅

`start-prod.sh:39-99` 重写预检，`up` 前强制执行、`check` 可单独跑（不触 docker）：

| 检查 | 位置 | 行为 |
|---|---|---|
| APP_ENV 必须 production | `start-prod.sh:55-61` | 非生产直接 fail，显式 `ALLOW_NON_PROD=1` 才放行并打 WARN |
| 占位口令扫描 | `start-prod.sh:63-69` + `is_placeholder()` `:45` | `<CHANGE_ME`/请修改/changeme/空值等一律拒绝 |
| root 与应用口令分离 | `start-prod.sh:71-74` | `DB_ROOT_PASSWORD` 未设或与 `DB_PASSWORD` 相同即拒 |
| AES 密钥强度 | `start-prod.sh:77-91` | 恰好 32 **字节**（UTF-8）+ 至少 8 种字符 + 拒绝顺序串；`ENCRYPTION_KEY_FILE` 不可读即拒 |
| Redis 硬约束 | `start-prod.sh:93-98` | 生产必须 `REDIS_ENABLED=true` 且 `REDIS_HOST` 非空（DF-028 跨机残留） |

**INFRA-015（口令/权限侧）**：`docker-compose.infra.yml:13` root 口令改取 `DB_ROOT_PASSWORD`（与
`MYSQL_PASSWORD` 的 `DB_PASSWORD` 不同）；`deploy/mysql/init-databases.sh:38` 先
`REVOKE ALL PRIVILEGES, GRANT OPTION`（官方镜像会预授 `GRANT ALL ON $MYSQL_DATABASE`），`:45` 再按
`APP_PRIVS`（业务 DML + 迁移所需 DDL/例程/触发器）逐域库授权；`:50-59` 可选独立备份账号（SELECT/LOCK TABLES/
SHOW VIEW/TRIGGER/EVENT + `SHOW_ROUTINE`）。健康检查口令也移出命令行：mysql 用 `MYSQL_PWD`、redis 用
`REDISCLI_AUTH`（`docker-compose.infra.yml:38/:58`）。

**DF-012**：`env.conf` 已停止跟踪（`.gitignore:52`），仓库只保留脱敏模板；模板不再携带可用的 AES 密钥
（`env.conf.example:34-38` 仅注释说明生成方式）。生产脚本对 28 字符占位串、低熵串、顺序串全部拒绝。

## 三、空库 + baseline 拦截（INFRA-010）✅

`deploy/env.production.conf.example:36` 不再默认 `MIGRATION_BASELINE=1`（改为注释，并说明只有存量库接入才启用）。
`start-prod.sh:153-167` 在 infra 就绪后、业务服务启动前查询 `information_schema.tables`（`:161`）：
`MIGRATION_BASELINE=1` 且 `MIGRATION_BASELINE_FORCE!=1` 时，若五个域库表数为 0 直接失败，避免 V1 只登记不执行、
后续版本永久跳过建表；查询失败同样 fail（不把"查不到"当"非空"）。

## 四、启动链与冒烟（INFRA-004 / 022）✅

**INFRA-004**：`start-dev.sh:13-14` 优先 `services/.venv`（monorepo 依赖实际安装位置），仅在不存在时回退仓库根
`.venv`；`:20-22` 的错误提示给出可执行的建环境命令。`README.md:70-75` 第 3 步改为创建 `services/.venv` 并装
共享包 + 六份 requirements。

**INFRA-022**：`start-prod.sh:183-229` 冒烟从 `docker logs | grep` 改为就绪轮询：每个服务最多 60×2s，
`docker inspect .State.Running`（`:198`）先区分"容器已退出"与"尚未就绪"，再在容器内用 `urllib` 请求
`http://127.0.0.1:<port>/health`；网关单独轮询 `http://localhost/healthz`（`:220`）。任一失败只置
`SMOKE_FAIL`，最后统一以退出码反映。

## 五、Redis 持久化与容量告警（INFRA-021）✅

`docker-compose.infra.yml:54`：`--maxmemory-policy noeviction` + `--appendonly yes --appendfsync everysec`
（refresh token、黑名单、调度锁不再被 LRU 静默淘汰，重启可恢复）。新增
`deploy/monitoring/redis_check.sh`：`used_memory/maxmemory` 超阈值（默认 80%）退出 1，`maxmemory=0` 明确告警；
口令走 `REDISCLI_AUTH`（`:34`），不 source env.conf（`:29` grep 读取，口令含 `$`/反引号不会被 shell 展开）。

## 六、仓库卫生与文档一致性（INFRA-005 / 029 / 031）✅

**INFRA-005（工作区部分）**：`git rm --cached env.conf`，`.gitignore:49-53` 改为忽略 `env.conf` 与备份文件并写明
理由；`env.conf.example` 补 `DB_ROOT_PASSWORD`/`DB_APP_HOST`、删除可用的 AES 密钥值与 `SERVICE_*` 死开关。

**INFRA-029**：`.dockerignore:17-25` 排除 `env.conf`/`env.conf.*`/`.venv`/`**/.venv`/`.secrets.local`/
`deploy/secrets`/`**/secrets`/`*.pem`/`*.key`，构建上下文不再把密钥与虚拟环境送进 daemon；
`services/cooperation-main/frontend/Dockerfile:24-27` 补齐 `ARG VITE_BASE` / `ARG APP_VERSION` 与 ENV，
与其他五个前端一致（此前构建参数传了也不生效）。

**INFRA-031**：`README.md:65-67` 第 2 步改为"创建 platform-net + MySQL/Redis（Nginx 仅生产编排）"；
`start-prod.sh:6-7` 服务数与 `SERVICES` 数组一致（6），`:117` "5 服务共享 JWT" 笔误一并改为 6；`ci.yml` 新增 `compose-config` 作业（用模板生成 env.conf 后校验 infra/六服务/网关编排）；
模板删除不存在的 `SERVICE_*` 开关；Schema 文档 `:146` 的 "V-4 已整改" 表述在 B1（7aaf6ab）已订正，本批复验一致。

## 七、验证矩阵（`.logs/qa/b8a_verify.mjs`，63/63）

- `check` 行为：合法生产=0；缺 env.conf / 占位口令 / root 缺失 / root==app / 28 字节密钥 / 低熵密钥 /
  顺序密钥 / Redis 关闭 / Redis host 缺失 / 非生产未放行 / 密钥文件不可读 = 1；非生产 + `ALLOW_NON_PROD=1`、
  `ENCRYPTION_KEY_FILE` 32 字节 = 0。
- YAML 结构：env_file、root/app 变量、固定镜像 tag、noeviction+AOF、external 网络、健康检查口令不进命令行。
- 脚本/模板：最小权限 REVOKE、模板无 baseline=1 与 SERVICE_*、venv 回退、`--env-file`、空库拦截、
  `/health`+`/healthz` 轮询、忽略规则、README、门户 Dockerfile ARG、容量脚本数字校验与退出码、CI compose 校验作业。

## 八、残留与下一批

- **INFRA-005 残留（延后-环境）**：历史提交中的旧 env.conf 仍含已泄露口令/密钥，轮换与历史清理需生产环境与甲方
  操作；本批只保证"当下不再入库、模板无可用密钥、启动脚本拒绝弱值"。
- **INFRA-015 残留（延后-环境）**：生产库已有数据卷上的 root/应用口令变更需甲方窗口执行；新装环境由
  `init-databases.sh` 直接按新口径创建。
- **INFRA-010** 只拦"空库误设 baseline"；存量库确实需要 baseline 时用 `MIGRATION_BASELINE_FORCE=1` 显式确认。
- 下一批 **B8b**：`deploy/nginx-gateway/nginx.conf` 的静态 upstream 选择、443/TLS、real_ip 与限流维度、
  resolver 变量式 proxy_pass、安全响应头。

---

# B8b · 网关路由与安全（2026-10-24）

范围：`deploy/nginx-gateway/**`、`start-prod.sh`（网关启动前校验）、`.github/workflows/ci.yml`、`.gitignore`。
审计原文见 `status/infra.md` 的 INFRA-003/012/018/023/028。

## 一、INFRA-003（P0）静态资源 rewrite 后全部回落门户

**根因**：`map $uri $static_upstream` 与静态 location 里的 `rewrite ^/uaca/(.*)$ /$1 break;` 同时存在。
nginx 先做 server 级 `map` 求值（此时 `$uri` 还是带前缀的原值），但变量在真正使用（`proxy_pass`）时才取值；
`rewrite ... break` 已经把 `$uri` 改成去前缀后的路径，于是 `map` 永远落到 `default` → 所有子服务静态资源都打到门户。

**修复**：`deploy/nginx-gateway/nginx.conf:69` 改 `map $request_uri $static_upstream`。
`$request_uri` 是原始请求行，不随 rewrite 变化。`:171-173` 静态 location 仍用 rewrite 去前缀，但选源已不受影响。

**验证**：真实 nginx 下 6 条路径（uaca/quota/admin/drg/datafront/门户）分别命中 3002/3003/3004/3006/3007/3001，
且哑后端收到的 `req.url` 均以 `/assets/...` 开头（前缀已剥离）。

## 二、INFRA-012（P1）无 443/TLS

**修复**：
- `deploy/nginx-gateway/nginx.conf:99-111`：`listen 443 ssl; http2 on;`，`ssl_protocols TLSv1.2 TLSv1.3`，会话缓存 10m/1d，关闭 session tickets。
- `:116` HSTS（`max-age=31536000; includeSubDomains`）。
- 80 侧只保留 `/healthz`、ACME challenge，其余 `:94-96` 301 到 `https://$host$request_uri`（保留路径与 query）。
- `deploy/nginx-gateway/docker-compose.yml:13-14` 发布 80+443，`:20` 只读挂载 `./certs`。
- 新增 `deploy/nginx-gateway/check-certs.sh`：文件存在/可读、PEM 有效、24h 内不过期、证书与私钥公钥指纹一致；
  错误信息不回显密钥内容。`start-prod.sh:181` 在 `docker compose up` 之前调用，证书有问题直接失败，
  不再出现"网关容器起不来但错误埋在 nginx 日志里"。
- 新增 `gen-self-signed.sh`（RSA 2048、825 天、SAN localhost/127.0.0.1、私钥 0600）供联调。
- `.gitignore:44-47` 忽略 `certs/*.pem|*.key|*.crt`，只保留 `.gitkeep`。

**残留（延后-环境）**：正式证书采购、域名解析、证书续期 cron 由甲方/运维提供；代码侧只保证"没有有效证书就不启动"。

## 三、INFRA-018（P2）六服务共用 5r/m 登录 zone，NAT 出口互相误封

**修复**：`deploy/nginx-gateway/nginx.conf:55-60` 六个独立 zone（`auth_coop`/`auth_uaca`/`auth_quota`/`auth_admin`/`auth_drg`/`auth_df`），
30r/m + `burst=15 nodelay`；账户级防爆破仍由后端 `LOGIN_MAX_FAIL=5` / 锁 15 分钟负责，网关只挡洪水。
`deploy/nginx-gateway/nginx.conf:28` include `realip.conf`；`realip.conf:9-10` 默认只信任 `127.0.0.1`/`::1`，
前置 LB 的网段由运维按注释追加——默认不信任任何来源，避免客户端自带 XFF 绕过限流。

**验证**：对 uaca 登录连打 25 次，≥3 个 429、≥10 个 200（burst 15 + 30r/m 平滑）；
随后 quota 登录首次请求仍 200，证明 zone 隔离生效。

## 四、INFRA-023（P2）静态 upstream 解析一次，重部署后 502

**根因**：`upstream { server cooperation-main-backend:8001; }` 在 nginx 启动时解析成 IP，容器重建换 IP 后
连接旧地址直到网关重启。

**修复**：`deploy/nginx-gateway/nginx.conf:35-36` 加 `resolver 127.0.0.11 valid=10s ipv6=off; resolver_timeout 5s;`，
删除全部 `upstream {}` 块，改为 `set $upstream 容器名:端口; proxy_pass http://$upstream$request_uri;`
（静态资源/前端前缀用 `$uri$is_args$args`）。变量式 proxy_pass 强制走 resolver，每 10s 重解析。

## 五、INFRA-028（P3）安全头/版本号/Cache-Control 重复

**修复**：
- `:39` `server_tokens off;`
- `:116-120` 五项安全头（HSTS / nosniff / SAMEORIGIN / Referrer-Policy / Permissions-Policy）。
- 静态 location 因 nginx `add_header` 不继承 server 级配置，`:177-181` 重复同样五项（漏写会让静态资源响应缺头）。
- `:176` 删除 `expires 30d`，只写一条 `Cache-Control "public, max-age=2592000, immutable" always`。
- `:194-197` 补 `location /api/` 返回 404 JSON（同时收口 INFRA-014 的网关侧）。

**验证**：静态响应 `Cache-Control` 头计数恰为 1；`Server` 值为 `nginx` 不含版本；五项安全头在 API 与静态响应均存在。

## 六、测试与 CI

- `.logs/qa/b8b_verify.mjs`：**47/47 PASS · 0 FAIL**
  - 18 条静态断言（配置结构、compose 端口/挂载、`.gitignore`、部署指南、start-prod 前置校验、CI 作业）；
  - 4 条证书脚本行为（生成/校验/缺失/公私钥不匹配）；
  - 真实 nginx 1.25.5（官方 Windows 构建，复制到 ASCII 临时目录，替换容器名为 `127.0.0.1:190xx`）：
    `nginx -t` 通过 → 起 12 个哑后端 → 25 条路由/头/限流断言。
- `.github/workflows/ci.yml` 新增 `gateway-config` 作业：生成临时自签证书后用 `nginx:1.25.5-alpine` 真跑 `nginx -t`。
- 环境适配：Git Bash 的 MSYS 路径转换会把 `-subj /CN=localhost` 改写成 Windows 路径，
  harness 以 `MSYS_NO_PATHCONV=1` 启动证书脚本；`check-certs.sh` 的 `fail()` 从 `printf '%b'` 改 `%s`，
  避免路径中的反斜杠被当成转义序列。

## 七、残留与下一批

- **INFRA-012 残留（延后-环境）**：正式证书、域名、续期 cron。
- **INFRA-018 前置**：若生产在网关前再加 LB/WAF，必须把其出口 CIDR 写入 `realip.conf`，否则限流维度仍是 LB IP。
- 下一批 **B8c**：`backup.sh` / `restore.sh` 的临时文件、conf_get、权限与加密、完整性校验与前快照（006/007/008/009）。

---

# B8c · 备份恢复链路（2026-10-24）

范围：`deploy/backup/backup.sh`、`restore.sh`、`README.md`、`deploy/env.production.conf.example`。
审计原文见 `status/infra.md` 的 INFRA-006/007/008/009。

## 一、INFRA-006（P1）失败时 set -e 跳过清理，留下截断备份

**根因**：`mysqldump | gzip > "$FILE"` 在 `set -euo pipefail` 下，管道非 0 立即退出，
后面的"空/损坏则删除"永远不可达；文件名是合法时间戳，后续 restore/巡检会误当有效备份。

**修复**：
- 先写 `$BASE.tmp`，`set +e` 执行管道并显式接 `rc`，非 0 直接 `fail`；
- `trap cleanup EXIT` 在任何退出路径删除 `.tmp/.tmp.enc`；
- `gzip -t` + `tail -n 80 | grep '^-- Dump completed'` 双重完整性校验；
- 全部通过后才 `chmod 600` 并 `mv` 成最终文件名（`backup.sh:80,83,86-101,114-115`）。

**验证**：假 docker 三种失败（退出码 2 / 输出非 SQL / 缺结束标）均退出非 0，dump 目录零残留、无 `.tmp`。

## 二、INFRA-007（P1）source env.conf 展开口令

**修复**：两个脚本统一 `conf_get()`（grep + tail + cut + 去 CR，`backup.sh:29-34`、`restore.sh:32-37`），
环境变量优先、否则读 env.conf；不再 `set -a; .`。

**验证**：env.conf 写入 `DB_PASSWORD=p@ss$$w0rd\`id\``，假 docker 记录到的 `MYSQL_PWD` 与原文逐字节一致
（没有 PID 展开、没有命令替换）。

## 三、INFRA-008（P1）0644 明文、无加密、无异地

**修复**：
- `umask 077`；`install -d -m 700`（不支持的文件系统回退 `mkdir -p` + `chmod 700`）；产物与 sha256 旁文件 600。
- 可选 AES-256 加密：`openssl enc -aes-256-cbc -salt -pbkdf2 -iter 200000`，密钥经 `-pass file:` / `-pass env:`，
  不上命令行；`BACKUP_ENCRYPTION_KEY_FILE` / `BACKUP_ENCRYPTION_KEY` 二选一，`BACKUP_REQUIRE_ENCRYPTION=1` 时无密钥直接失败。
- `BACKUP_OFFSITE_DIR`：复制产物与 `.sha256` 后执行 `sha256sum -c`，失败整次备份判失败。
- 保留期同时清理 `.sql.gz` / `.sql.gz.enc` / `.sha256`，并清超过 1 天的异常 `.tmp`。
- README 补充密钥保管、异地挂载、产物校验命令；生产模板给出三个变量示例。

**验证**：密钥文件加密后产物仅 `.enc`、可逆向解密且内容含结束标；sha256 旁文件用 Node `crypto` 独立重算一致；
异地副本哈希一致；`BACKUP_REQUIRE_ENCRYPTION=1` 无密钥时拒绝。**SKIP**：Windows 无 POSIX 权限位，
700/600 由静态断言与 Linux 部署环境保证。

## 四、INFRA-009（P1）未校验就 DROP DATABASE

**修复**（`restore.sh`）：
1. 解密（如需）→ `gzip -t` → 全量解到 `mktemp -d` + `chmod 700` 的临时目录；
2. 校验 `-- Dump completed` 与 `CREATE DATABASE` 数量等于 `DB_DOMAINS`；
3. 二次确认（`RESTORE_CONFIRM=yes` 可自动化）后先调用 `BACKUP_PREFIX=pre-restore backup.sh` 打快照，
   快照失败即中止，数据库保持原样；`RESTORE_SKIP_PRE_SNAPSHOT=1` 才跳过（打 WARN）；
4. 从临时文件 `< "$PLAIN"` 导入，不再边解压边灌；mysql 非 0 即停。

**验证**：损坏 gzip / 缺结束标 / `CREATE DATABASE` 数量不符三例均在调用 docker 之前退出；
正常恢复的 fake-docker 调用顺序为 `mysqldump`（快照）→ `mysql`（导入），导入内容与源 dump 完全一致；
加密备份可恢复、无密钥时拒绝。

## 五、环境说明与残留

- 验证脚本 `.logs/qa/b8c_verify.mjs`（37 PASS / 0 FAIL / 2 SKIP）：PATH 前置假 docker 承接
  `exec -i -e MYSQL_PWD=... mysqldump|mysql`，mysqldump 输出可控、mysql 的 stdin 落盘；gzip/openssl/sha256sum 均真实。
- **Windows 限制**：MSYS 的 `install -m` 无法改 ACL，脚本已做 fallback；`chmod` 在 Windows 返回 0 但不改权限，
  因此 700/600 两项在本机只能静态断言，Linux 部署环境按脚本语义生效。
- **延后-环境**：备份密钥托管（建议独立 KMS）、异地介质高可用、每季度恢复演练由运维落实；
  脚本已提供加密、异地校验与 pre-restore 快照能力。

---

# B8d · SPA / 监控 / CI / QA / 迁移锁 / 分区（INFRA-013/014/016/019/020/024/025/026/027/030）

范围：`services/spa_server.py`、`tools/mysql-migration/audit_partitions.py`、`qa-tests/{schema_check.py,qa_creds.py,seed_test_data.sql,set_qa_password.py,...}`、
`packages/shared-python/ywjg_common/migration.py`、`.github/workflows/{ci,release}.yml`、六个 `services/*/Dockerfile` 与 `docker-compose.yml`、
`deploy/nginx-gateway/docker-compose.yml`、`docker-compose.infra.yml`、`deploy/monitoring/slow_sql.sh`。
审计原文见 `status/infra.md` 的上述编号。

## 一、SPA 开发服务器（INFRA-013/014/027）

**问题**：`HTTPServer` 单线程，一个慢 API 阻塞整页静态资源；`translate_path` 只豁免 `/assets/`，
未知 `/api` 与 HEAD 均回落 `index.html` 返回 200 HTML；目录可列举、502 回显异常与 Python 版本。

**修复**：
- `SPAServer(ThreadingHTTPServer)` + `daemon_threads`（`spa_server.py:22,227`）；
- `is_api_path()` 统一判定，`/api` 只认代理规则，未命中 → 404 JSON（GET/HEAD 分流，`:31-34,118-132`）；
- `do_HEAD` 走代理/JSON 404 且不写正文；`translate_path` 仅非 API 才回退 `index.html`（`:102-112`）；
- `list_directory` 覆写为 404 JSON（`:114-116`）；`version_string` 只返回 `spa`（`:84-85`）；
- 502 固定 JSON、异常详情只进日志（`:217-219`）；
- **验证中新发现**：代理转发把后端的 `Content-Length`/`Server`/`Date` 原样带回，再叠加本服务器的同名头，
  Node/strict 客户端直接报 `Duplicate Content-Length`；改为这些头由本服务器重写（`:199-209`）。
- `Cache-Control` 每响应只补一次（`:87-100`）。

**验证**（`b8d_verify.mjs`，真起 Python 服务 + Node 哑后端）：18 项全 PASS——首页/前端路由回退、MIME、
未配置代理的 `/api` GET/HEAD 404 JSON、已知 `/api` GET/POST/HEAD 代理、非 API POST 405、后端不可达 502 且不泄露地址、
`Server: spa`、目录 404、Cache-Control 恰一条、1.2s 慢接口不阻塞静态资源（静态 <800ms）。

## 二、audit_log 分区覆盖（INFRA-016）

**修复**（`audit_partitions.py`）：
- `required_bounds(n)` 从本月起逐月生成 `LESS THAN` 边界，按**集合**判覆盖，不再只看最大边界（`:63-78`）；
- `plan_splits()` 为每个缺失边界切"边界大于它的第一个现有分区"（可能是中间分区，也可能是 `pmax`），
  同一宿主分区的多个缺失边界合并为一条 `REORGANIZE`（`:111-135`）；
- `existing()` 补 async 定义（原实现 `await` 在同步函数内，直接 SyntaxError），按边界排序并识别 `pmax`（`:81-103`）。

**验证**：本机无 MySQL，期望值由 harness 用独立实现重算：`required_bounds(1/2/3)`、中间空洞/同 `pmax`/双宿主
三组 `plan_splits` 与 Python 输出逐字一致；分区名错配告警、重复边界报错、`--months 0` 退出 2。
**残留（延后-环境）**：`--apply` 需在有库环境低峰执行，属运维动作。

## 三、Schema 所有权与写路径（INFRA-019）

**修复**：quota `departments.py` 与 cooperation `system.py` 只保留 GET，配置写统一到 uaca-pre
`PUT /api/v1/uaca/system/configs/{key}`；`schema_check.py:86` `KNOWN_VIOLATIONS` 置空，
`:210-222` 已过整改期限的条目直接记 ERROR（不再允许"永久 KNOWN"）。

**验证**：AST 断言两份路由文件无写方法、uaca 写路由仍在；临时仓库树注入四类违规——未登记他域写、
已过期 KNOWN、裸表名跨库引用、`audit_log` 直接 DML——全部退出 1 且报错定位到文件:行；
未过期 KNOWN 退出 0 但打印 `[KNOWN-VIOLATION]`；当前仓库扫描 `ERROR=0`。

## 四、容器与编排加固（INFRA-020）

**修复**：
- 六个 backend Dockerfile：`python:3.11.9-slim-bookworm` 多阶段（gcc 只在 builder）、`--prefix=/install`、
  运行层 `USER app`(uid/gid 10001)、`PYTHONDONTWRITEBYTECODE=1`、`/app` chown 给 app。
- 六个 frontend Dockerfile：`node:20.18.0-alpine` + `nginx:1.25.5-alpine`，删 `user` 指令、pid 移 `/tmp`、
  chown 缓存与静态目录，`USER nginx`。
- 六个服务 compose：backend `read_only` + `/tmp` tmpfs + `cap_drop: ALL` + `no-new-privileges` +
  标准库 `/health` 探活 + `deploy.resources.limits` + json-file 轮转；frontend 同样加固并加 `/var/cache/nginx` tmpfs。
- 网关 compose：`no-new-privileges`（不 `cap_drop`，需绑 80/443）、`/healthz` 探活、限额与轮转；镜像 `nginx:1.25.5-alpine`。
- `docker-compose.infra.yml`：`mysql:8.0.40`、mysql/redis 限额与轮转。

**验证**：六个服务 ×9 组、网关 2 组、infra 3 组静态/YAML 断言全 PASS（本机无 docker，未实际构建起容器；
CI `compose-config` 作业补位）。

## 五、release 工作流（INFRA-024）

**修复**：
- 顶层 `permissions: contents: read`，push-staging 单独 `packages: write`；
- 触发改 `workflow_run`（CI completed，仅 master/version-*），derive 仅在 CI success 时执行；
- checkout 对齐 `workflow_run.head_sha`；分支判断改用 `GITHUB_REF_TYPE`/`GITHUB_EVENT_NAME`，
  workflow_run 下取 `event.workflow_run.head_branch`（`GITHUB_REF` 是默认分支）；
- 输出 `branch`/`is_release`/`created_at`，OCI `created` 改用 derive 时刻。

**验证**：抽出 meta 脚本在临时 git 仓库（tag v1.4.2）真跑 4 种事件——
workflow_run(master)→v1.5.0/branch=master、push(master) 同样 minor+1（旧 `GITHUB_HEAD_REF` 恒假导致掉进 patch 分支）、
workflow_run(version-2.0)→v1.4.3、tag v2.3.4 原样且 is_release=true；`created_at` 为 UTC ISO。

## 六、QA 凭据与种子（INFRA-025）

**修复**：
- 新增 `qa-tests/qa_creds.py`：`creds()` 只读 `QA_USER`/`QA_PASS`；`require_creds()` 缺失打印到 stderr 并 **exit 2**；
  `db_config()` 只认 `DB_DEFAULTS_FILE` 或 `DB_USER`+`DB_PASSWORD`，不回落 root/空口令；
- `conftest.py` 与 `qa-tests/{api,backend,e2e,smoke}` 下脚本统一改走该入口（pytest skip / 脚本 exit 2）；
- `seed_test_data.sql` 开头加实例守卫：未注入 `@QA_TEST_INSTANCE` 时 `PREPARE` 引用不存在的表，
  在写入任何行之前报错；9001/9002 均为不可登录占位哈希；
- 新增 `set_qa_password.py`：从环境变量取口令现算 bcrypt（并自检），单行更新、影响行数≠1 回滚，
  明文不打印不落盘；CI 增加守卫正反两例。

**验证**：缺凭据 `creds()=None`、独立脚本退出 2；仅 `DB_USER=root` 不产生连接配置；空白用户名视为缺失；
qa-tests 源码/种子无已知可登录口令；种子守卫与 `--init-command` 执行方式已写入文档。

**验证中修正**：`require_creds()` 原实现 `sys.exit("消息")` 退出码是 1，与文档的 2 不一致，已改为
`print(..., stderr)` + `sys.exit(2)`。

## 七、迁移锁（INFRA-026）

**修复**：`_LOCK_TIMEOUT_DEFAULT=300`、`_LOCK_RETRIES_DEFAULT=3`、`_LOCK_BACKOFF_DEFAULT=5.0`，
可用 `MIGRATION_LOCK_TIMEOUT/_RETRIES/_BACKOFF` 覆盖；`_positive_from_env` 对非数字/`1.5`/≤0 一律
`MigrationError`（fail fast，不把半个配置带进锁逻辑）；`acquire_lock` 按退避重试，GET_LOCK 返回 NULL
或查询无结果分别报错，耗尽后抛 `MigrationError`。

**验证**：桩连接首次返回 0、第二次返回 1 → 成功且退避 1 次、SQL 用覆盖后的 timeout；NaN/NULL/空结果三例报错文案正确。

## 八、慢 SQL 脚本（INFRA-030）

**修复**：`slow_sql.sh` 在拼接 SQL 前校验 `MIN_MS` 为非负整数、`TOP` 为正整数，非法即退出 2；
`tail` 分支不拼 SQL。

**验证**：假 docker（PATH 前置）记录调用与 stdin——注入串/`TOP=0` 均退出 2 且 docker 零调用；
合法参数下 `LIMIT`/`WHERE mean_ms >=` 正确；`DB_PASSWORD` 含 `$` 与反引号时 `MYSQL_PWD` 逐字节一致。

## 九、验证与残留

- `.logs/qa/b8d_verify.mjs`：**177 PASS / 0 FAIL / 0 SKIP**，输出存 `.logs/qa/b8d_verify.out`。
- `python -m compileall -q qa-tests tools/mysql-migration services/spa_server.py packages/shared-python` → exit 0。
- 本机限制：无 docker / 无 MySQL / 无外网，镜像构建与容器运行、`audit_partitions.py --apply` 未执行；
  compose 用 PyYAML 解析断言，行为用真 Python/Node/假 docker/假 git 驱动。
- **延后-环境**：audit_log 分区补建（`--apply`）由 DBA 在低峰执行；镜像构建/推理由 CI 完成。
