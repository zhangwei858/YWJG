# 基础设施与工程链路 审计报告

## 概览
- 发现总数：31 / P0：3 / P1：9 / P2：14 / P3：5
- 审计对象：启动脚本、SPA 静态服务器、deploy/**、compose/Dockerfile、GitHub Actions、env.conf、迁移工具、QA 脚本、Schema 所有权文档
- 审计方式：只读；实跑 `bash -n`、`start-dev.sh status`、`spa_server.py` 本地实例、`schema_check.py`、`pytest`、MySQL 只读查询、备份脚本 fake-docker 演练

### 审计执行记录（可复现）
```bash
# 语法检查（全部通过）
bash -n start-dev.sh && bash -n start-prod.sh && \
bash -n deploy/backup/backup.sh && bash -n deploy/backup/restore.sh && \
bash -n deploy/mysql/init-databases.sh && bash -n deploy/monitoring/slow_sql.sh   # 全部 OK

# 实跑（失败）
./start-dev.sh status
# [ERROR] 找不到 /…/YWJG/.venv 虚拟环境（先 python -m venv .venv && 安装依赖）  EXIT=1
# 但 3001-3007 / 8001-8007 实际均在监听（lsof 已确认）

services/.venv/bin/python -m pytest qa-tests/backend/test_dimensions.py -q
# 1 failed, 19 passed；失败原因：Access denied for user 'root'@'localhost' (using password: NO)

services/.venv/bin/python qa-tests/schema_check.py
# 结果：ERROR=0  KNOWN-VIOLATION=4  WARN=0（V-1 三处 + V-2 一处）

services/.venv/bin/python tools/mysql-migration/audit_partitions.py
# 现有边界 : ['2026-09-01', '2026-10-01', '2026-12-01', '2027-01-01'] + pmax
# 分区充足，无需变更
```

未执行项：本机无 `docker` / `docker compose` / `nginx` / `mysql` 客户端，因此 `docker compose config`、`nginx -t`、真实备份/恢复未实跑；compose/nginx 缺陷以配置解析 + 官方语义静态判定，并已用假 `docker` 复现备份脚本控制流。`apply_baselines.py --reset`、`verify_baselines.py` 会改库/删行，按只读要求未执行。

---

## 缺陷清单

### INFRA-001 【P0】基础设施 compose 的 env_file 指向仓库外，生产栈无法启动
- 位置：`docker-compose.infra.yml:7-8`、`docker-compose.infra.yml:44-45`
- 现象/触发条件：按 README 快速开始执行 `docker compose -f docker-compose.infra.yml up -d`，compose 解析阶段直接报 `env file …/Claudezw/env.conf not found`，MySQL/Redis 均不会创建。
- 根因：`docker-compose.infra.yml` 位于仓库根目录，却写成 `env_file: ../env.conf`（该相对路径是它仍在 `deploy/` 时的遗留）；compose 的 `env_file` 相对路径按 compose 文件所在目录解析。
- 证据：
  ```bash
  $ ls ../env.conf
  ls: ../env.conf: No such file or directory
  # 解析结果（脚本按 compose 文件目录拼接）
  $ python3 - <<'PY'
  import yaml,os
  d=yaml.safe_load(open('docker-compose.infra.yml'))
  for s in d['services'].values():
      for p in s.get('env_file',[]):
          print(os.path.normpath(os.path.join(os.getcwd(),p)), os.path.exists(...))
  PY
  env_file -> /…/Claudezw/env.conf exists: False
  ```
  同样的错误还写在 `env.conf:5` 的注释里，说明是移动文件后未同步。
- 修复建议：改为 `env_file: env.conf`（或 `./env.conf`）；在 CI 增加 `docker compose -f docker-compose.infra.yml config -q` 校验；同步修正 `env.conf:5` 注释。
- 置信度：高

### INFRA-002 【P0】infra compose 未声明 external/name，MySQL/Redis 与业务容器不在同一网络
- 位置：`docker-compose.infra.yml:38-39`、`docker-compose.infra.yml:62-64`、`services/*/docker-compose.yml:43-45`、`start-prod.sh:73`
- 现象/触发条件：`start-prod.sh up` 先 `docker network create platform-net`，业务 compose 以 `platform-net: external: true` 加入该网络；而 infra compose 里 `platform-net` 是“项目内网络”，Compose 实际创建名为 `<project>_platform-net`（如 `ywjg_platform-net`）。结果 MySQL/Redis 只挂在 `ywjg_platform-net`，6 个后端挂在 `platform-net`，后端按 `DB_HOST=mysql` 解析失败、连接被拒，服务启动即崩溃并无限重启。
- 根因：同一逻辑网络在两处用了两种声明方式（external 真实名 vs 项目前缀名），且 infra compose 未写 `name: platform-net` 或 `external: true`。
- 证据：
  ```bash
  grep -n "^name:\|external" docker-compose.infra.yml
  # 无输出（既无顶层 name，也无 external）
  grep -n "platform-net" docker-compose.infra.yml
  38:    networks:  → 39: - platform-net
  62:networks:
  63:  platform-net:
  64:    driver: bridge
  grep -n "external" services/*/docker-compose.yml deploy/nginx-gateway/docker-compose.yml
  # 均为 external: true
  ```
- 修复建议：infra 网络改为 `platform-net: { name: platform-net, external: true }`（并去掉 `driver`），或统一由 infra compose 创建后所有业务 compose 复用同一 `name`；`start-prod.sh` 增加 `docker network inspect platform-net --format '{{.Containers}}'` 断言 mysql/redis 在内。
- 置信度：高

### INFRA-003 【P0】网关静态资源 location 先 rewrite 再取 `$uri`，5 个子应用 CSS/JS 全部被转发到门户
- 位置：`deploy/nginx-gateway/nginx.conf:56-63`、`deploy/nginx-gateway/nginx.conf:107-113`
- 现象/触发条件：生产访问 `/admin/assets/index-xxxx.js`、`/quota/assets/*.css` 等。请求命中正则静态 location，`rewrite ^/(admin|quota|…)/(.*)$ /$1 break` 把 `$uri` 改成 `/assets/…`；随后 `proxy_pass $static_upstream` 触发 `map $uri` 求值，此时 `$uri` 已无子路径前缀，全部落到 `default http://portal_fe`。门户 dist 里没有对应 hash 文件，返回 index.html（HTML），浏览器拒绝作为模块执行，子应用白屏。
- 根因：`map` 变量是惰性求值（content 阶段），在 rewrite 之后才读取 `$uri`；按“rewrite 前的前缀”选 upstream 的设计不成立。
- 证据：
  ```nginx
  map $uri $static_upstream {          # 56
      ~^/uaca/ http://uaca_fe;         # 57
      ...
      default  http://portal_fe;       # 62
  }
  location ~* ^/(?:uaca/|…|)?.+\.(?:js|css|…)$ {   # 107
      rewrite ^/(?:uaca|quota|admin|drg|datafront)/(.*)$ /$1 break;  # 108
      proxy_pass $static_upstream;     # 109 ← $uri 此时已是 /assets/…
  }
  ```
  本机无 nginx/docker，未做 `nginx -t` 与真实回放；结论基于 nginx 变量求值顺序（rewrite 修改 `$uri`，content 阶段才展开 map 变量）。
- 修复建议：用 rewrite 前的原始路径选 upstream，例如 `map $request_uri $static_upstream { ~^/admin/ … }`（`$request_uri` 不会被 rewrite 改写），或在每个子路径 location 内写死 `proxy_pass http://admin_fe`，不要依赖 `$uri`；补一条 curl 断言 `/admin/assets/<真实文件>` 返回 `content-type: application/javascript`。
- 置信度：高

### INFRA-004 【P1】start-dev.sh 使用仓库根 `.venv`，实际虚拟环境在 `services/.venv`，脚本任何命令都直接退出
- 位置：`start-dev.sh:12-20`、`README.md:66-71`
- 现象/触发条件：按 README 执行 `./start-dev.sh`（或 `status`/`stop`/`logs`）立即报 `[ERROR] 找不到 …/.venv 虚拟环境` 并以 1 退出，无法启动、停止、查看状态。
- 根因：脚本硬编码 `VENV="$SCRIPT_DIR/.venv"`；仓库根无 `.venv`，本机实际是 `services/.venv`（审计简报亦以 `services/.venv/bin/python` 为准）。README 也未提供建 venv/装依赖步骤。
- 证据：
  ```bash
  $ ls -d .venv
  ls: .venv: No such file or directory
  $ ls services/.venv/bin/python
  services/.venv/bin/python
  $ ./start-dev.sh status
  [ERROR] 找不到 /…/YWJG/.venv 虚拟环境…  EXIT=1
  # 同期 lsof 显示 3001-3007、8001-8007 全部在监听（人工启动），脚本却完全不可用
  ```
- 修复建议：`VENV` 改为 `$SCRIPT_DIR/services/.venv`（或 `PYTHON=${PYTHON:-$SCRIPT_DIR/services/.venv/bin/python}` 且回退检测根 `.venv`）；README 增加 `python3.11 -m venv services/.venv && services/.venv/bin/pip install -r …`；CI 增加 `./start-dev.sh status` 冒烟。
- 置信度：高

### INFRA-005 【P1】真实数据库口令随 `env.conf` 入仓，文件头却声明“已 gitignore，勿提交”；加密密钥同时弱且可预测
- 位置：`env.conf:6`、`env.conf:20`、`env.conf:29`、`.gitignore:38-40`
- 现象/触发条件：任何能读仓库的人（含 CI、fork、外包、历史 clone）都拿到应用库口令 `med_admin` 的明文；`ENCRYPTION_KEY` 仅 28 字符且是固定占位串，开发环境由 `aes_key_bytes` 用 `"0"` 补齐到 32 字节，等价于固定 AES 密钥。
- 根因：`.gitignore` 明确“env.conf 提交”、文件头却写“含真实敏感值，已加入 .gitignore，勿提交”，策略自相矛盾；密钥模板未替换真实值，弱密钥在非 production 下静默降级。
- 证据：
  ```bash
  $ git ls-files env.conf
  env.conf                     # 已被跟踪（首次提交 403aa73）
  $ git log --oneline -1 -- env.conf
  f1e0608 feat: MySQL 8.0 全量迁移…
  $ python3 - <<'PY'
  import re; s=open('env.conf').read(); m=re.search(r'^ENCRYPTION_KEY=(.*)$',s,re.M)
  print(len(m.group(1)))        # 28
  PY
  28
  # packages/shared-python/ywjg_common/config.py:77-91：<32 且非 production 时 ljust(32,'0') 并只打 critical 日志
  ```
- 修复建议：`git rm --cached env.conf`，轮换 DB 口令与 JWT 密钥对（历史已泄露）；`.gitignore` 恢复忽略 `env.conf`，仓库只保留 `env.conf.example`；加密密钥强制 ≥32 随机字节，开发环境也禁止补齐降级（fail fast）。
- 置信度：高

### INFRA-006 【P1】mysqldump 失败时 `set -e` 在完整性校验前退出，dumps 目录留下可被误用的截断备份
- 位置：`deploy/backup/backup.sh:40-50`
- 现象/触发条件：MySQL 口令错误、权限不足、磁盘满、容器重启等导致 `mysqldump` 非 0。管道因 `set -o pipefail` 立即让脚本以非 0 退出，`46-50` 行的“空文件/损坏则删除并报错”永远不执行，损坏的 `ywjg_*.sql.gz` 留在备份目录，文件名为合法时间戳，后续 restore/巡检会把它当有效备份。
- 根因：错误清理逻辑写在可能被 `set -e` 跳过的位置，未用 `trap`/显式 `||` 捕获。
- 证据（假 docker 复现，mysqldump 报 1045）：
  ```bash
  $ PATH=/tmp/fakebin:$PATH ENV_CONF=/tmp/env.conf BACKUP_DIR=/tmp/dumps \
      bash deploy/backup/backup.sh
  mysqldump: Error 1045 (28000): Access denied
  EXIT=2
  $ ls -l /tmp/dumps
  -rw-r--r-- 1 aden staff 20 … ywjg_20261022_004007.sql.gz   # 残留、未清理
  ```
- 修复建议：把备份写成 `set +e; … | gzip > "$FILE.tmp"; rc=$?; set -e`，非 0 或 `gzip -t` 失败时 `rm -f` 并 `exit 1`；成功后再 `mv` 成最终文件名，避免半成品进入保留集；cron 增加“最近一次备份 mtime/大小”告警。
- 置信度：高

### INFRA-007 【P1】备份/恢复脚本用 `source env.conf` 读口令，`$`、反引号、空格会被 shell 展开导致连库失败
- 位置：`deploy/backup/backup.sh:27-32`、`deploy/backup/restore.sh:22-27`
- 现象/触发条件：生产强口令常含 `$`、`!`、空格。`set -a; . env.conf` 会把 `pa$$word` 展开成 `pa<pid>word`，把 `` `…` `` 当命令执行，把含空格的值拆成多条命令；备份/恢复用错口令失败，或执行 env.conf 中的任意命令。
- 根因：与 `start-dev.sh:64` 明确“只 grep 不 source，口令里有 $ / 反引号时 source 会被 shell 展开”的做法相反，备份链路仍直接 source 不可信配置文件。
- 证据：
  ```bash
  $ printf 'DB_USER=med_admin\nDB_PASSWORD=pa$$word\n' > /tmp/env.conf
  $ bash -c '. "$1"; echo "DB_PASSWORD=[$DB_PASSWORD]"' _ /tmp/env.conf
  DB_PASSWORD=[pa65271word]          # $$ 被替换为当前 shell PID
  ```
- 修复建议：统一改为 `conf_get()`（grep + cut）读取 `DB_USER/DB_PASSWORD`，或使用 `--defaults-extra-file`/`MYSQL_PWD` + `read -r` 逐行解析；禁止 source 生产 env.conf。
- 置信度：高

### INFRA-008 【P1】备份产物是 0644 明文，无加密、无异地/离线副本，医疗数据可被本机任意用户读取
- 位置：`deploy/backup/backup.sh:36-43`、`deploy/backup/README.md:78-81`
- 现象/触发条件：默认 umask 022 下 `mkdir -p dumps` 为 0755、gzip 输出为 0644；同机任何账号可读取五个域库的全量患者/医师/审计数据。README 只建议“纳入异地/离线存储”，脚本未实现加密或异地同步。
- 根因：备份链路只考虑可用性，未落实医疗数据保密性（PIPL/等保）；目录与文件权限未收紧。
- 证据：
  ```bash
  $ ls -l /tmp/dumps/ywjg_20261022_004007.sql.gz
  -rw-r--r-- 1 aden staff 20 …      # 0644
  # backup.sh:36  mkdir -p "$BACKUP_DIR"（无 chmod 700）
  # backup.sh:43  … | gzip > "$FILE"（无 age/gpg/openssl 加密）
  ```
- 修复建议：`umask 077` + `install -d -m 700 "$BACKUP_DIR"`；产物用 `age`/`gpg` 或 `openssl enc` 加密并单独保管密钥；增加异地对象存储同步与恢复演练；README 标注数据分级与保留期。
- 置信度：高

### INFRA-009 【P1】restore.sh 在验证归档完整性之前就开始 DROP DATABASE，损坏备份会把现有库打掉一半
- 位置：`deploy/backup/restore.sh:39-45`
- 现象/触发条件：备份文件尾部截断/传输损坏（如上一条的残留文件）时，`gunzip -c | docker exec mysql` 会先执行文件头部的 `DROP DATABASE`/`CREATE DATABASE`，随后 gunzip 报错退出；数据库已被覆盖，且没有恢复前快照可回退。
- 根因：边解压边灌库，未先 `gzip -t` 全量校验，也未在恢复前做一次安全快照；只校验了文件存在。
- 证据：
  ```bash
  # restore.sh:39-45
  if [ "${FILE##*.}" = "gz" ]; then
    gunzip -c "$FILE" | docker exec -i … mysql …   # 流式：DROP 先落库，gunzip 后失败
  else
    docker exec -i … mysql … < "$FILE"
  fi
  # 脚本全程没有 gzip -t、没有恢复前 mysqldump/快照
  ```
- 修复建议：恢复前强制 `gzip -t` 并校验 dump 头尾哨兵（`-- End of dump` 不存在于 mysqldump，可校验 `CREATE DATABASE` 数量与末尾 `-- Dump completed` 时间戳）；先恢复到临时容器/临时库做行数比对，再切换；对生产恢复自动先打一份 `pre-restore-<ts>.sql.gz`。
- 置信度：中

### INFRA-010 【P1】生产模板默认 `MIGRATION_BASELINE=1`，全新空库会跳过 V1 却执行 V2 触发器，六个服务全部启动失败
- 位置：`deploy/env.production.conf.example:27`、`packages/shared-python/ywjg_common/migration.py:250-263`、`services/cooperation-main/backend/db/migration/V2__mysql_routines.sql:206`
- 现象/触发条件：按文档 `cp deploy/env.production.conf.example env.conf` 后直接部署（注释只写“已有数据的旧环境才设 1”“全新空库无需设置”，但文件里该值是启用的）。迁移 Runner 对 `version <= 1` 只登记不执行；V2 里的 `CREATE TRIGGER … ON institution` 找不到 V1 建的表，抛 `MigrationError`，服务启动即终止并进入重启循环。
- 根因：模板把“迁移到 migration 体系的一次性开关”设成默认值，部署脚本 `start-prod.sh:46-56` 也没有检查“空库 + MIGRATION_BASELINE=1”这一矛盾组合。
- 证据：
  ```bash
  $ grep -n "MIGRATION_BASELINE" deploy/env.production.conf.example
  27:MIGRATION_BASELINE=1
  $ grep -n -m1 "CREATE TRIGGER" services/cooperation-main/backend/db/migration/V2__mysql_routines.sql
  206:CREATE TRIGGER `trg_audit_institution_ins` AFTER INSERT ON `institution` …
  # migration.py:256  if baseline_version is not None and version <= baseline_version:
  #                        INSERT …（不执行 SQL）
  ```
- 修复建议：模板默认注释掉该变量（或置空），start-prod 检测 `MIGRATION_BASELINE=1` 且 `information_schema.tables` 中五个域库为空时直接拒绝启动并提示；文档把“旧环境接入”流程拆成单独小节。
- 置信度：高

### INFRA-011 【P1】start-prod.sh 对“非 production 的 env.conf”完全放行，会把开发配置（DB_HOST=localhost、Redis 关闭）部署到生产
- 位置：`start-prod.sh:39-56`、`env.conf:11-23`
- 现象/触发条件：仓库自带的 `env.conf` 是 `APP_ENV=development`、`APP_DEBUG=true`、`DB_HOST=localhost`、`REDIS_ENABLED=false`。`start-prod.sh` 只有 `if grep -q '^APP_ENV=production'` 才做占位符/密钥检查，否则静默跳过。直接 `./start-prod.sh up` 会把 `DB_HOST=localhost` 注入容器（容器内 localhost 无 MySQL）、刷新令牌降级为进程内存、调试配置上线。
- 根因：生产入口不校验生产前置条件，默认信任调用者已替换 env.conf；错误配置没有 fail fast。
- 证据：
  ```bash
  $ grep -nE '^(APP_ENV|APP_DEBUG|DB_HOST|REDIS_ENABLED)=' env.conf
  11:APP_ENV=development
  12:APP_DEBUG=true
  16:DB_HOST=localhost
  23:REDIS_ENABLED=false
  # start-prod.sh:46  if grep -q '^APP_ENV=production' env.conf; then
  #                   …（否则整段校验被跳过）
  ```
- 修复建议：`up` 分支强制 `APP_ENV=production`、`DB_HOST` 必须是容器服务名、`REDIS_ENABLED=true`，不满足直接退出；或在 compose 中覆盖 `DB_HOST=mysql` 并以 production 模板为唯一入口。
- 置信度：高

### INFRA-012 【P1】生产网关只监听 80，无 443/TLS，登录口令与 JWT 全程明文
- 位置：`deploy/nginx-gateway/docker-compose.yml:11-12`、`deploy/nginx-gateway/nginx.conf:65-69`
- 现象/触发条件：任何用户通过 `http://<服务器IP>/` 登录，密码、`access_token`、`refresh_token`、患者数据都以明文经过内网/公网；同网段可嗅探、可中间人篡改。
- 根因：网关只发布 `80:80`，nginx server 只 `listen 80`，没有 TLS 终止、证书挂载、HSTS 或跳转。
- 证据：
  ```yaml
  # deploy/nginx-gateway/docker-compose.yml
  ports:
    - "80:80"
  ```
  ```nginx
  server {
      listen 80;          # nginx.conf:66
      server_name _;
  ```
- 修复建议：增加 443 + 证书（或前置云 LB/Ingress 终止 TLS），80 仅做 301 跳转；`proxy_set_header X-Forwarded-Proto $scheme` 已具备，后端可据此生成 secure cookie；启动前强制证书存在。
- 置信度：高

### INFRA-013 【P2】spa_server 用单线程 HTTPServer，一个慢 API 会阻塞同源所有静态资源请求
- 位置：`services/spa_server.py:209`、`services/spa_server.py:149-155`
- 现象/触发条件：任一后端接口耗时（报表导出、大查询）时，浏览器对同一 SPA 的 JS/CSS 请求排队，页面长时间白屏；并发用户越多越明显。
- 根因：`HTTPServer` 是 `socketserver.TCPServer`（单线程、无 `ThreadingMixIn`），`_proxy_request` 同步 `urlopen` 最长 30s，期间无法处理其他连接。
- 证据（本地 3997 实例，代理到 sleep 2s 的后端）：
  ```bash
  $ ( curl -s -o /dev/null -w "API %{time_total}\n" http://127.0.0.1:3997/api/slow & )
  $ sleep 0.3; curl -s -o /dev/null -w "STATIC-while-API-busy %{time_total}\n" \
      http://127.0.0.1:3997/assets/a.js
  API 2.030714
  STATIC-while-API-busy 1.725586     # 本应 <5ms
  ```
- 修复建议：改用 `ThreadingHTTPServer`（或 `socketserver.ThreadingMixIn` + daemon_threads），代理层设置连接池/超时；开发环境也可直接用 vite preview + 反代。
- 置信度：高

### INFRA-014 【P2】未知 `/api/*` 与 HEAD 请求被 SPA 回退吞掉，返回 200 HTML；生产网关同样缺 `/api` 兜底
- 位置：`services/spa_server.py:71-76`、`services/spa_server.py:88-100`、`deploy/nginx-gateway/nginx.conf:157-161`
- 现象/触发条件：前端调用不存在的 API（路径拼错、服务未部署、代理前缀不匹配）时，开发 SPA 返回 `200 text/html` 的 index.html；`HEAD /api/...` 也被静态处理器接走。生产网关对未命中六个前缀的 `/api/v1/*` 走 `location /` → 门户 SPA 同样 200 HTML。前端 `request` 拦截器拿到 HTML，报 JSON 解析错误而非明确 404。
- 根因：静态回退条件只排除 `/assets/`，未排除 `/api/`；`do_HEAD` 未覆写；nginx 没有 `location /api/ { return 404 … }` 兜底。
- 证据：
  ```bash
  $ curl -s -o /dev/null -w '%{http_code} %{content_type}\n' \
      http://127.0.0.1:3001/api/v1/does-not-exist
  200 text/html
  $ curl -s -I http://127.0.0.1:3001/api/v1/cooperation/auth/login | head -1
  HTTP/1.0 200 OK
  Content-type: text/html        # HEAD 未代理，返回 index.html
  ```
- 修复建议：`translate_path` 对 `/api/` 前缀不回落；实现 `do_HEAD` 代理；网关增加 `location /api/ { default_type application/json; return 404 '{"code":404,"message":"not found"}'; }`；前端拦截器对 `content-type` 非 JSON 给出明确错误。
- 置信度：高

### INFRA-015 【P2】MySQL root 口令与应用账号相同，应用账号对五库拥有 ALL（含 DROP）且授权给 `'%'`
- 位置：`docker-compose.infra.yml:10-13`、`deploy/mysql/init-databases.sh:24`
- 现象/触发条件：任一应用层 SQL 注入、配置泄露或容器逃逸拿到 `med_admin` 口令，即等同拿到 root（同一口令），可 DROP 五库、读写全部医疗数据；`'%'` 允许任意来源主机（若后续发布 3306 或同网段容器被攻陷）。
- 根因：为省事复用 `DB_PASSWORD` 作为 `MYSQL_ROOT_PASSWORD`，并用 `GRANT ALL` 一把梭；没有区分迁移账号/应用读写账号/只读报表账号。
- 证据：
  ```yaml
  environment:
    MYSQL_ROOT_PASSWORD: ${DB_PASSWORD}   # 10
    MYSQL_USER: ${DB_USER}                 # 12
    MYSQL_PASSWORD: ${DB_PASSWORD}         # 13
  ```
  ```bash
  # init-databases.sh:24
  GRANT ALL PRIVILEGES ON \`$db\`.* TO '${MYSQL_USER}'@'%';
  ```
- 修复建议：root 使用独立强口令并仅本机 socket；应用账号只授 `SELECT/INSERT/UPDATE/DELETE`（按表/按库最小化），DDL 交给独立 migration 账号；限制 `'%'` 为容器网段（如 `'172.%'`）；备份改用只读 `SELECT, LOCK TABLES, SHOW VIEW, TRIGGER, EVENT` 账号。
- 置信度：高

### INFRA-016 【P2】audit_log 缺少 2026-10/11 月分区，滚动脚本只比较最大边界，检测不到中间空洞
- 位置：`tools/mysql-migration/audit_partitions.py:86-95`、`tools/mysql-migration/audit_partitions.py:92`
- 现象/触发条件：数据库实际分区为 `p202608(→09-01) / p202609(→10-01) / p202612(→12-01) / p202701(→2027-01-01) / pmax`，10 月、11 月分区不存在；当前月审计数据全部落进 `pmax`，分区裁剪失效，审计报表/清理按月份无法命中。脚本 `audit_partitions.py` 仍打印“分区充足”，cron 永远不会修复。
- 根因：`missing = [b for b in need if not bounds or b > bounds[-1]]` 只用最后一个边界判断，未检查 `bounds` 序列是否覆盖每个连续月份；`apply_baselines` 只补未来 2 个月，历史空洞无补建逻辑。
- 证据：
  ```sql
  SELECT partition_name, partition_description FROM information_schema.partitions
   WHERE table_schema='public' AND table_name='audit_log' AND partition_name IS NOT NULL;
  -- audit_log_p202608  '2026-09-01'
  -- audit_log_p202609  '2026-10-01'
  -- audit_log_p202612  '2026-12-01'   ← 缺 2026-10-01~2026-12-01 之间的 p202610/p202611
  -- audit_log_p202701  '2027-01-01'
  -- audit_log_pmax     MAXVALUE
  ```
  ```bash
  $ services/.venv/bin/python tools/mysql-migration/audit_partitions.py
  现有边界 : ['2026-09-01', '2026-10-01', '2026-12-01', '2027-01-01'] + audit_log_pmax
  分区充足，无需变更
  ```
- 修复建议：`ensure()` 逐月遍历 `required_bounds` 判定“边界集合 ⊇ 所需集合”，缺任意一个月即 `REORGANIZE`（注意一次只能切 pmax，需按序补）；增加“分区名连续且与月份一致”的校验与 CI/巡检；补建 p202610/p202611 并统计已落 pmax 的行数。
- 置信度：高

### INFRA-017 【P2】audit_log 的 request_ip/request_url/user_agent 全为 NULL，且没有 LOGIN 事件；`get_request_context` 是死代码
- 位置：`packages/shared-python/ywjg_common/database.py:26`、`packages/shared-python/ywjg_common/database.py:262-278`、`services/cooperation-main/backend/src/core/dependencies.py:123-143`
- 现象/触发条件：登录/增删改后查 `public.audit_log`，`request_ip`、`request_url`、`user_agent` 全空；`action` 只有 CREATE/UPDATE（触发器产生），没有 LOGIN/LOGOUT。审计无法定位“谁从哪台机器做了什么”，医疗合规追溯失效。
- 根因：触发器只读 `@app_user_id/@app_user_name/@app_module` 三个会话变量，没有 IP/URL/UA 变量；`get_request_context()` 定义了 `client_ip` 但全仓无调用方（grep 仅定义处），且其实现直接信任客户端可伪造的 `X-Forwarded-For` 首段。
- 证据：
  ```sql
  SELECT action,COUNT(*),SUM(request_ip IS NULL) FROM public.audit_log GROUP BY action;
  -- CREATE 21 21
  -- UPDATE 85 85      （106/106 行 request_ip 为空，无 LOGIN）
  ```
  ```bash
  $ grep -rn "get_request_context" services packages/shared-python --include='*.py'
  # 仅 3 处 def 定义 + 3 处 Depends 别名，无业务调用
  ```
- 修复建议：把 IP/URL/UA 纳入 `set_user_context`（新增 `@app_ip/@app_url/@app_ua` 并在触发器中写入），或由审计中间件显式 INSERT；登录/登出/失败登录单独记事件；XFF 只信任网关（`--forwarded-allow-ips` 或网关覆盖头）。
- 置信度：高

### INFRA-018 【P2】登录限流 5 次/分钟按 IP 且六个服务共用，医院 NAT 出口下会误封整栋楼
- 位置：`deploy/nginx-gateway/nginx.conf:48-53`、`deploy/nginx-gateway/nginx.conf:79-103`
- 现象/触发条件：医院/公司通常一个出口 IP 数百人；`auth_limit` 以 `$binary_remote_addr` 为 key、`rate=5r/m burst=5`，且六个 `/auth/login` location 共用同一 zone。早高峰 10 次登录后同 IP 所有用户收到 429，持续到令牌桶恢复。
- 根因：限流粒度选错（应按账号+IP、或每 IP 更高阈值），且未配置 `real_ip`/可信代理，NAT 后无法区分用户。
- 证据：
  ```nginx
  limit_req_zone $binary_remote_addr zone=auth_limit:10m rate=5r/m;   # 50
  location = /api/v1/cooperation/auth/login {
      limit_req zone=auth_limit burst=5 nodelay;                     # 80
  ```
  六个 login location 均引用 `auth_limit`（79-103）。
- 修复建议：按 `$binary_remote_addr$account`（需先从 body 取 username，或应用层限流）或把阈值提到 30-60/min；网关配置 `set_real_ip_from` + `real_ip_header X-Forwarded-For` 并只信任 LB；429 返回统一 JSON 与 `Retry-After`。
- 置信度：中

### INFRA-019 【P2】V-1/V-2 违规写路径仍在线上，schema_check 把已知违规降级为 KNOWN 并始终退出 0
- 位置：`docs/数据库Schema所有权与变更约定.md:79-80`、`services/quota/backend/src/api/v1/departments.py:38-73`、`services/cooperation-main/backend/src/api/v1/system.py:33`
- 现象/触发条件：quota 仍暴露 `POST/PUT/DELETE /api/v1/quota/departments` 直写 administration 拥有的 `public.department`；cooperation-main 仍暴露 `PUT /api/v1/cooperation/system/configs/{key}` 直写 uaca-pre 拥有的 `public.sys_config`。绕过 owner 服务的校验、审计与并发控制；文档写“列入整改”，实际未整改。
- 根因：整改计划只落到文档与 `KNOWN_VIOLATIONS` 白名单，CI 对已知项仅打印不计失败（`schema_check.py` 末尾 `if errors: return 1`，knowns 不影响退出码），没有到期强制。
- 证据：
  ```bash
  $ curl -s http://127.0.0.1:8003/openapi.json | python3 -c "…"
  POST   /api/v1/quota/departments
  PUT    /api/v1/quota/departments/{dept_id}
  DELETE /api/v1/quota/departments/{dept_id}
  $ curl -s http://127.0.0.1:8001/openapi.json | python3 -c "…"
  PUT    /api/v1/cooperation/system/configs/{key}
  $ services/.venv/bin/python qa-tests/schema_check.py; echo EXIT=$?
  结果：ERROR=0  KNOWN-VIOLATION=4  WARN=0
  退出码 0：无未登记违规（KNOWN 项见约定 2.4 整改计划）      EXIT=0
  ```
- 修复建议：下线 quota 的 POST/PUT/DELETE 与 cooperation-main 的 PUT（保留 GET）；从 `KNOWN_VIOLATIONS` 移除并让 CI 变红；如必须保留，改为调用 owner 服务 API 而非直写；加一条契约测试断言 405。
- 置信度：高

### INFRA-020 【P2】业务容器全部 root 运行、无健康检查/资源/日志限制，镜像 tag 浮动
- 位置：`services/cooperation-main/backend/Dockerfile:5-30`、`services/*/docker-compose.yml:3-40`、`deploy/nginx-gateway/docker-compose.yml:9-18`
- 现象/触发条件：后端镜像 `FROM python:3.11-slim` 且无 `USER`，进程以 root 运行并保留 gcc；六个业务 compose 与网关均无 `healthcheck`、`deploy.resources`、`logging.options.max-size`；镜像用 `mysql:8.0`、`redis:7-alpine`、`nginx:1.25-alpine`、`python:3.11-slim`、`node:20-alpine` 浮动 tag。容器被攻陷即 root + 可写文件系统；日志无限增长可撑满磁盘；重建镜像不可复现。
- 根因：Dockerfile/compose 只覆盖“能跑”，未做最小权限、可观测与可复现基线。
- 证据：
  ```bash
  $ grep -rn "USER\|HEALTHCHECK" services/*/backend/Dockerfile services/*/frontend/Dockerfile
  # 无输出
  $ grep -rn "healthcheck" services/*/docker-compose.yml deploy/nginx-gateway/docker-compose.yml
  # 无输出（仅 infra 的 mysql/redis 有）
  $ grep -rn "mem_limit\|max-size\|deploy:" services/*/docker-compose.yml docker-compose.infra.yml
  # 无输出
  ```
- 修复建议：后端增加非 root 用户（`useradd -r app` + `USER app`），构建阶段装 gcc、运行阶段不装；compose 增加 `healthcheck`（curl `/health`）、`read_only`+`tmpfs`、`cap_drop: [ALL]`、CPU/内存限制和 `logging: json-file: max-size: 10m/max-file: 3`；镜像固定到 digest 或精确 patch 版本。
- 置信度：高

### INFRA-021 【P2】Redis 使用 `allkeys-lru` 且未开 AOF，刷新令牌白名单会被淘汰、重启即丢
- 位置：`docker-compose.infra.yml:46`、`docker-compose.infra.yml:47-48`
- 现象/触发条件：内存到 512MB 后任意 key（含 `rt:*` 刷新令牌、登出吊销标记）被 LRU 淘汰；容器/主机重启后仅靠默认 RDB（可能未及时落盘）恢复，用户被随机登出、已吊销令牌可能“复活”。
- 根因：缓存与安全状态共用同一实例，策略选了 `allkeys-lru` 而非 `volatile-lru`/`noeviction`；未启用 `appendonly yes`。
- 证据：
  ```yaml
  command: redis-server --requirepass ${REDIS_PASSWORD} --maxmemory 512mb --maxmemory-policy allkeys-lru
  volumes:
    - redis_data:/data          # 无 appendonly 配置
  ```
- 修复建议：令牌/吊销 key 使用独立 DB 或独立实例，策略改 `volatile-lru`（仅淘汰带 TTL 的缓存）或 `noeviction` + 监控；`--appendonly yes --appendfsync everysec`；对 `rt:*` 设置容量告警。
- 置信度：高

### INFRA-022 【P2】start-prod.sh 用 `docker logs | grep` 判活、无就绪等待，服务正常也可能被判失败并返回 1
- 位置：`start-prod.sh:106-132`
- 现象/触发条件：`up` 在 `docker compose up -d --build` 后立即 grep 日志 “Application startup complete”；六个服务并发跑迁移/建连接池，首次启动常超过数秒，日志尚未出现即打印“✗ 未确认启动”并把 `SMOKE_FAIL=1`，脚本最终 `exit 1`。运维会误判部署失败并重复执行；反之进程活着但业务不可用（DB 未连上）也可能因日志旧记录被误判成功。
- 根因：没有 healthcheck/HTTP 探活，只匹配日志字符串且不等待；`docker logs` 还包含历史日志。
- 证据：
  ```bash
  # start-prod.sh:111
  CODE=$(docker logs "${svc}-backend" 2>&1 | grep -c "Application startup complete" || true)
  # 无 sleep/重试；:132  [ "$SMOKE_FAIL" = "0" ]
  # 六个业务 compose 均无 healthcheck
  ```
- 修复建议：为后端加 `/health` 健康检查并 `docker inspect` 轮询 `healthy`（超时 120s）；失败时输出最近 50 行日志并保留现场；网关健康检查用 `/healthz` 汇总上游；部署脚本区分“启动失败”和“超时未就绪”。
- 置信度：高

### INFRA-023 【P2】nginx upstream 在启动时解析容器 IP，重部署后旧 IP 残留导致 502，直到手工重启网关
- 位置：`deploy/nginx-gateway/nginx.conf:24-36`、`start-prod.sh:95-104`
- 现象/触发条件：`start-prod.sh up` 重建 `quota-backend` 等容器后，Docker 给新容器分配新 IP；`ywjg-gateway` 未被重建（其 compose 未变更），nginx 仍向后端旧 IP 发请求，所有 `/api/v1/quota/*` 502。必须 `docker compose restart gateway` 才恢复。
- 根因：`upstream { server name:port; }` 在 worker 启动时解析一次并缓存；未使用 `resolver 127.0.0.11 valid=10s` + 变量式 `proxy_pass`，也没有 `nginx -s reload` 钩子。
- 证据：
  ```nginx
  upstream quota_be { server quota-backend:8003; }     # 24-36 全部静态解析
  ```
  ```bash
  # start-prod.sh:95-98 逐个 up -d --build 业务服务
  # start-prod.sh:103 (cd deploy/nginx-gateway && DC up -d) —— 配置未变时不会重建容器
  ```
- 修复建议：网关 `resolver 127.0.0.11 valid=10s ipv6=off;` + `set $backend http://quota-backend:8003; proxy_pass $backend;`（配合 `$request_uri`），或在每次服务重建后 `docker exec ywjg-gateway nginx -s reload`；更好的做法是网关与服务同一 compose 项目统一 `up`。
- 置信度：高

### INFRA-024 【P2】Release 工作流缺 `packages: write`、版本递增分支判断错误、且先发镜像不等 CI
- 位置：`.github/workflows/release.yml:26-64`、`.github/workflows/release.yml:78-80`、`.github/workflows/release.yml:185-197`、`.github/workflows/ci.yml:14-19`
- 现象/触发条件：
  1) `push-staging` job 未声明 `permissions`，在默认只读 GITHUB_TOKEN 的仓库里 `docker buildx imagetools create` 推送 GHCR 必然 403；只有 `build-and-push` 有 `packages: write`。
  2) `elif [[ "${GITHUB_HEAD_REF:-}" == "refs/heads/master" ]]` 对 push 事件恒为假（`GITHUB_HEAD_REF` 仅 PR 有值且不带 `refs/heads/`），master push 走 else 递增 **patch**，与注释“master 递增 minor”不符；`version-*` 分支逻辑不可达，因为 `on.push.branches` 只有 `master` 和 tag。
  3) release 与 CI 相互独立，`push master` 时镜像在测试未通过前就发布 `vX.Y.Z`/staging 标签，部署端可能拉到坏镜像。
- 根因：工作流权限、条件表达式与触发矩阵未对齐；发布未设置 `needs`/`workflow_run` 依赖。
- 证据：
  ```yaml
  # release.yml:185-197  push-staging 无 permissions
  push-staging:
    needs: [derive, build-and-push]
    if: … contains(github.ref, 'refs/heads/master')
    steps:
      - uses: docker/login-action@v3 …
      - run: docker buildx imagetools create …
  # release.yml:43
  elif [[ "${GITHUB_HEAD_REF:-}" == "refs/heads/master" ]]; then
  ```
- 修复建议：workflow 顶层 `permissions: {contents: read, packages: write}`；改用 `github.ref == 'refs/heads/master'`（或 `github.ref_name`）；`version-*` 要么加入 `on.push.branches` 要么删除；发布 job 用 `workflow_run` 等待 CI success 或把测试设为 `needs`；Actions 固定到 commit SHA。
- 置信度：中（权限失败取决于仓库默认设置；版本分支判断为高）

### INFRA-025 【P2】QA 测试硬编码 root 无口令与管理员口令，种子脚本可造出已知口令的 admin 后门
- 位置：`qa-tests/backend/test_dimensions.py:151-152`、`qa-tests/conftest.py:24-25`、`qa-tests/seed_test_data.sql:28-42`、`qa-tests/smoke/regression_smoke.py:13-14`
- 现象/触发条件：`test_dimensions` 默认用 `root` + 空口令连库，在当前环境必失败（已实跑 1 failed），掩盖真实回归；20+ 个 QA 脚本把 `user_admin/Admin@2026!` 写死，`diag_security_extra.py` 还会连续 20 次错误登录把该账号锁 15 分钟。`seed_test_data.sql` 用已知 bcrypt 哈希创建 `user_admin`（id 9002，role=admin，`is_admin` 绕过权限点），仅靠注释“生产必须删掉”约束，无环境守卫。
- 根因：测试与种子数据把环境凭据当常量；缺少 `QA_*`/`DB_*` 必填校验与“仅测试库”断言。
- 证据：
  ```bash
  $ services/.venv/bin/python -m pytest qa-tests/backend/test_dimensions.py -q
  1 failed, 19 passed
  E  pymysql.err.OperationalError: (1045, "Access denied for user 'root'@'localhost' (using password: NO)")
  ```
  ```sql
  -- seed_test_data.sql:37-40
  INSERT IGNORE INTO public.sys_user (id, username, password_hash, …)
  VALUES (9001,'seed_admin','$2b$12$seedplaceholder…'),
         (9002,'user_admin','$2b$12$HsHVnJxrZycV3i1PlYYqcORJj0oh/…', …);
  ```
- 修复建议：DB 连接必须从 `DB_*`/`DB_DEFAULTS_FILE` 读取且缺失即 skip（而非 root 回退）；账号口令只从环境变量读取，缺省不提供；种子脚本首行断言 `SELECT @@hostname/DB` 属于本地/CI 测试实例，或改为 pytest fixture 用随机口令创建临时账号并在 teardown 删除；生产库禁止执行该文件的检查纳入 CI。
- 置信度：高

### INFRA-026 【P2】迁移全局锁固定 60s 且无重试，六服务并发冷启动可能互相超时
- 位置：`packages/shared-python/ywjg_common/migration.py:43-45`、`packages/shared-python/ywjg_common/migration.py:190-195`
- 现象/触发条件：六个服务同时启动，`GET_LOCK('ywjg_migration', 60)` 串行执行各自 V1/V2（合计约 700KB SQL、151 个触发器）。排在后面的服务超过 60s 拿不到锁即抛 `MigrationError` 终止启动；compose `restart: unless-stopped` 反复重启，日志刷屏，首屏可用时间被拉长。
- 根因：锁等待时间硬编码 60s，未按基线体量评估，也没有“等待+重试/退避”或启动编排。
- 证据：
  ```python
  _LOCK_TIMEOUT = 60                                    # migration.py:45
  rows = await _execute(conn, f"SELECT GET_LOCK('{_LOCK_NAME}', {int(_LOCK_TIMEOUT)}) …")
  if not rows or … != 1:
      raise MigrationError(f"未取得迁移锁 {_LOCK_NAME}（超时 {_LOCK_TIMEOUT}s）")
  ```
  ```bash
  du -sh services/*/backend/db/migration
  # 200K/236K/36K/80K/84K/56K；V2 每个服务 20+ 触发器
  ```
- 修复建议：把 `_LOCK_TIMEOUT` 提到 300s 并允许 `MIGRATION_LOCK_TIMEOUT` 覆盖；失败时按 5s 退避重试而非直接终止；或由部署脚本串行预热（先跑 `apply_baselines.py`）再启动业务；监控迁移耗时直方图。
- 置信度：中

### INFRA-027 【P3】spa_server 开启目录列表、502 回显内部异常与 Python 版本
- 位置：`services/spa_server.py:68-86`、`services/spa_server.py:156-162`
- 现象/触发条件：`GET /assets/` 返回完整文件清单；代理后端不可达时响应体包含 `Bad gateway: <urlopen error …>` 和 `Server: SimpleHTTP/0.6 Python/3.x`，可用于探测内网拓扑/版本。
- 根因：继承 `SimpleHTTPRequestHandler.list_directory` 未关闭；`send_error(502, f"…{e}")` 把异常字符串直接回显。
- 证据：
  ```bash
  $ curl -s http://127.0.0.1:3001/assets/ | head -5
  <title>Directory listing for /assets/</title>
  <li><a href="dashboard-CEaS3zSM.js">…
  $ curl -si http://127.0.0.1:3997/api/v1/x/y | head -1
  HTTP/1.0 502 Bad gateway: <urlopen error [Errno 61] Connection refused>
  ```
- 修复建议：重写 `list_directory` 返回 404；502 只回 `{"code":502}`，详情写日志；响应头去掉 `Server`/`Python` 版本；仅开发环境使用该服务器。
- 置信度：高

### INFRA-028 【P3】网关无安全响应头、`server_tokens` 未关，静态 location 产生重复 Cache-Control
- 位置：`deploy/nginx-gateway/nginx.conf:65-69`、`deploy/nginx-gateway/nginx.conf:107-113`
- 现象/触发条件：所有响应缺少 `X-Content-Type-Options`、`X-Frame-Options`/`frame-ancestors`、`Referrer-Policy`、CSP；`Server` 头暴露 nginx 版本；静态资源同时由 `expires 30d` 和 `add_header Cache-Control "public, immutable"` 写入两个 Cache-Control。
- 根因：网关只做了路由/压缩/限流，未配置安全头基线。
- 证据：
  ```nginx
  server {
      listen 80;
      server_name _;
      client_max_body_size 50m;      # 65-69：无 add_header / server_tokens off
  }
  location ~* … {
      expires 30d;                                  # 111
      add_header Cache-Control "public, immutable"; # 112
  }
  ```
- 修复建议：`server_tokens off;` + `add_header X-Content-Type-Options nosniff always;`、`X-Frame-Options DENY`、`Referrer-Policy no-referrer`、按前端需求配置 CSP（至少 `frame-ancestors 'none'`）；静态资源只保留 `expires` 或 `add_header` 一种写法（`expires` 已生成 Cache-Control）。
- 置信度：高

### INFRA-029 【P3】构建上下文未排除本地虚拟环境与密钥目录；cooperation-main 前端 Dockerfile 未声明 VITE_BASE/APP_VERSION
- 位置：`.dockerignore:1-16`、`services/cooperation-main/frontend/Dockerfile:22-23`、`services/cooperation-main/docker-compose.yml:33-35`
- 现象/触发条件：构建上下文为仓库根，`.dockerignore` 未排除 `.venv`、`services/.venv`、`.secrets.local`、`services/*/secrets`、`deploy/secrets`，每次构建把数百 MB 依赖和私钥字节发送给 Docker daemon/远程 builder；compose 给 cooperation-main 前端传 `VITE_BASE`/`APP_VERSION`，但其 Dockerfile 没有 `ARG`，参数被静默忽略（当前 base 恰为 `/`，暂无可见故障，后续改门户子路径即踩坑）。
- 根因：`.dockerignore` 只考虑了 node_modules/dist；Dockerfile 由其他子服务复制而来但漏了 ARG 段。
- 证据：
  ```bash
  $ grep -nE "venv|secrets|pem" .dockerignore
  # 无输出
  $ grep -n "ARG" services/cooperation-main/frontend/Dockerfile
  # 无输出（其他 5 个前端均有 ARG VITE_BASE/APP_VERSION）
  ```
- 修复建议：`.dockerignore` 增加 `.venv/`、`services/.venv/`、`.secrets.local/`、`**/secrets/`、`deploy/secrets/`、`reports/`；cooperation-main Dockerfile 补 `ARG VITE_BASE=/`、`ARG APP_VERSION=0.1.0` 并 `ENV` 注入，与其他前端对齐。
- 置信度：高

### INFRA-030 【P3】slow_sql.sh 把 `MIN_MS` 直接拼进 SQL，可注入任意表达式
- 位置：`deploy/monitoring/slow_sql.sh:50`
- 现象/触发条件：`MIN_MS` 来自环境变量，未校验数字即 `${MIN_MS}` 插入 heredoc 的 `WHERE`；传入 `0 OR 1=1` 会改变查询语义，传入引号/注释可构造更复杂语句。虽然以 `DB_USER` 执行、影响有限，但属于可避免的注入面。
- 根因：运维脚本把外部输入当 SQL 片段拼接，未做 `case` 数字校验。
- 证据：
  ```bash
  $ MIN_MS='0 OR 1=1' PATH=/tmp/fakebin:$PATH bash deploy/monitoring/slow_sql.sh
  # fake docker 捕获到的 SQL：
  13: WHERE t.mean_ms >= 0 OR 1=1
  ```
- 修复建议：`[[ "$MIN_MS" =~ ^[0-9]+$ ]] || exit 1`，`TOP` 同理；用 `--init-command` 或 `PREPARE/EXECUTE` 绑定参数。
- 置信度：高

### INFRA-031 【P3】文档/配置与代码漂移：README 快速开始不可用、服务数写错、服务开关是死配置
- 位置：`README.md:66-71`、`start-prod.sh:6`、`start-prod.sh:15`、`deploy/env.production.conf.example:53-59`、`env.conf:48-54`、`docs/数据库Schema所有权与变更约定.md:88,145`
- 现象/触发条件：
  - README 快速开始第 2 步声称启动 “MySQL, Redis, Nginx”，但 infra compose 只有 mysql/redis；第 3 步 `./start-dev.sh` 因 `.venv` 路径直接失败（INFRA-004），且没有安装依赖步骤。
  - `start-prod.sh` 头部写“5 服务”，实际 `SERVICES` 有 6 个（含 data-front）。
  - `env.conf`/模板注释称 “SERVICE_* 开关由 start-dev.sh 自动读取”，但 `start-dev.sh` 从未 grep `SERVICE_`，六个服务永远全启；生产模板还漏了 `SERVICE_DATA_FRONT`。
  - Schema 文档第 145 行仍写 “登记 V-1 / V-2 / V-4 三项”，第 88 行又说 V-4 已整改，前后矛盾。
- 根因：脚本/模板/文档多次重构后未做一致性校验，缺少文档中的命令在 CI 实跑。
- 证据：
  ```bash
  $ grep -c "SERVICE_" start-dev.sh
  0
  $ grep -n "SERVICES=(" start-prod.sh
  15:SERVICES=(cooperation-main uaca-pre quota administration bern-drg data-front)
  $ grep -n "Nginx" README.md
  # 第 2 步注释包含 Nginx，但 docker-compose.infra.yml 只有 mysql/redis
  ```
- 修复建议：把 README 的启动命令纳入 CI（至少 `bash -n` + `start-dev.sh status`）；统一“6 服务”表述；删除 `SERVICE_*` 开关或在 start-dev 中真正读取；模板补齐 data-front 并加入 CORS/域名变量；文档以代码生成或定期校验。
- 置信度：高

---

## 修复顺序建议（摘要）
1. 先修 INFRA-001/002：生产环境当前无法把 MySQL 拉起来，这两条不修，其余部署项都无从验证。
2. 再修 INFRA-003：即使栈起来了，五个子应用在生产也会白屏（静态资源全走错 upstream）。
3. 安全线：INFRA-005（轮换已泄露口令/密钥）+ INFRA-012（TLS）+ INFRA-008/009（备份可恢复且不泄露）。
4. 其余按 P2 分批：审计分区/审计字段、限流粒度、容器基线、CI 发布门禁。
