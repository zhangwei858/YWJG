#!/bin/bash
# =====================================================
# Docker 生产环境部署脚本（目标：Linux 服务器；本地 Mac 需装 Docker 也可用）
# 用法：./start-prod.sh [up|down|build|logs|restart|status|check]
#
# 拓扑：infra(mysql+redis) → 6 服务(backend+frontend) → nginx 网关（唯一入口：80 跳转 + 443 TLS）
# 注意：6 服务镜像构建依赖 monorepo 共享包 packages/shared-python，
#       compose 的 build.context 已指向仓库根，勿在 services/X 内单独 docker build
#
# 生产强校验：up 之前会跑 check（APP_ENV 必须 production、口令/密钥非占位且强度达标、
#   REDIS_ENABLED=true、root 与应用口令分离、空库不得设 MIGRATION_BASELINE）。
#   本机想用生产编排做联调时显式 `ALLOW_NON_PROD=1 ./start-prod.sh up`。
# =====================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

SERVICES=(cooperation-main uaca-pre quota administration bern-drg data-front)

cmd="${1:-up}"

# check 只做静态预检，不需要 docker/daemon（CI 与开发机都能跑）
if [ "$cmd" != "check" ]; then
  # docker compose V2 插件优先，回退 V1
  if docker compose version >/dev/null 2>&1; then
    DC() { docker compose "$@"; }
  elif command -v docker-compose >/dev/null 2>&1; then
    DC() { docker-compose "$@"; }
  else
    echo "[ERROR] 未安装 docker compose（V2 插件或 docker-compose）"
    exit 1
  fi
fi

# compose 变量插值（如 ${DB_PASSWORD}）不读 env_file，必须显式 --env-file
ENV_ARGS=(--env-file env.conf)

fail() { printf '[ERROR] %b\n' "$*" >&2; exit 1; }

# 从 env.conf 取单个键（只 grep 不 source：口令里有 $ / 反引号时 source 会被 shell 展开）
conf_get() { grep -E "^[[:space:]]*$1=" env.conf 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '\r'; }

# 仓库模板里的占位值：这些口令/密钥等于没有，生产一律拒
is_placeholder() {
  case "$1" in
    *'<CHANGE_ME'*|*请修改*|*请填写*|*changeme*|*CHANGE_ME*|*change-me*|*placeholder*|*your-password*|*your_password*|'') return 0 ;;
  esac
  return 1
}

preflight() {
  [ -f "env.conf" ] || fail "env.conf 不存在，请先执行:\n        cp deploy/env.production.conf.example env.conf\n        然后替换全部 <CHANGE_ME> 占位符"

  APP_ENV_VAL="$(conf_get APP_ENV)"
  if [ "$APP_ENV_VAL" != "production" ]; then
    if [ "${ALLOW_NON_PROD:-0}" != "1" ]; then
      fail "APP_ENV=${APP_ENV_VAL:-<未设置>}：start-prod.sh 只用于生产栈。本地开发请用 ./start-dev.sh；确需在本机验证生产编排时显式 ALLOW_NON_PROD=1"
    fi
    echo "[WARN] ALLOW_NON_PROD=1：跳过生产强校验（当前 APP_ENV=${APP_ENV_VAL:-<未设置>}）"
  fi

  # 1) 占位值扫描（口令/密钥）
  local k v
  for k in DB_PASSWORD DB_ROOT_PASSWORD REDIS_PASSWORD ENCRYPTION_KEY MYSQL_BACKUP_PASSWORD; do
    v="$(conf_get "$k")"
    [ -n "$v" ] || continue
    is_placeholder "$v" && fail "$k 仍是占位值，生产环境拒绝启动"
  done

  # 2) root 与应用口令必须分离（INFRA-015）
  [ -n "$(conf_get DB_ROOT_PASSWORD)" ] || fail "DB_ROOT_PASSWORD 未设置（root 不再复用应用口令）"
  [ "$(conf_get DB_ROOT_PASSWORD)" != "$(conf_get DB_PASSWORD)" ] || \
    fail "DB_ROOT_PASSWORD 不能与 DB_PASSWORD 相同"

  # 3) AES 密钥：恰好 32 字节 + 非低熵（DF-012：改前只校验长度）
  local key key_file bytes distinct
  key="$(conf_get ENCRYPTION_KEY)"
  key_file="$(conf_get ENCRYPTION_KEY_FILE)"
  if [ -z "$key" ] && [ -n "$key_file" ]; then
    [ -r "$key_file" ] || fail "ENCRYPTION_KEY_FILE 不可读：$key_file"
    key="$(tr -d '\r\n' < "$key_file")"
  fi
  [ -n "$key" ] || fail "ENCRYPTION_KEY / ENCRYPTION_KEY_FILE 未设置"
  bytes=$(printf %s "$key" | wc -c | tr -d ' ')
  [ "$bytes" -eq 32 ] || fail "ENCRYPTION_KEY 必须恰好 32 字节（UTF-8，当前 $bytes；多字节字符按字节算）"
  distinct=$(printf %s "$key" | fold -w1 | sort -u | wc -l | tr -d ' ')
  [ "$distinct" -ge 8 ] || fail "ENCRYPTION_KEY 熵过低（仅 $distinct 种字符），请用 openssl rand 生成"
  case "$key" in
    *0123456789*|*1234567890*|*abcdefghij*|*ABCDEFGHIJ*) fail "ENCRYPTION_KEY 是顺序占位串" ;;
  esac

  # 4) 生产必须启用 Redis（DF-008/DF-028 残留：跨机部署文件降级不可用）
  if [ "$APP_ENV_VAL" = "production" ]; then
    [ "$(conf_get REDIS_ENABLED)" = "true" ] || \
      fail "REDIS_ENABLED 必须为 true：refresh token、黑名单与调度锁的跨机一致性依赖 Redis（文件降级仅单机有效）"
    [ -n "$(conf_get REDIS_HOST)" ] || fail "REDIS_HOST 未设置"
  fi
}

case "$cmd" in
  up)
    echo "========================================"
    echo "  Docker 生产环境启动"
    echo "========================================"

    # ---------- 1. 环境与 compose 预检 ----------
    preflight
    echo "  校验 compose 语法与变量插值..."
    DC "${ENV_ARGS[@]}" -f docker-compose.infra.yml config -q || fail "docker-compose.infra.yml 校验失败"
    for svc in "${SERVICES[@]}"; do
      DC "${ENV_ARGS[@]}" -f "services/$svc/docker-compose.yml" config -q || \
        fail "services/$svc/docker-compose.yml 校验失败"
    done
    DC -f deploy/nginx-gateway/docker-compose.yml config -q || fail "网关 compose 校验失败"

    # ---------- 2. JWT 密钥对（6 服务共享同一对，支撑跨服务 SSO） ----------
    # 生成到 deploy/secrets/（gitignore），分发到各服务 backend/secrets/
    # （compose 统一挂载 ./backend/secrets:/app/secrets:ro，密钥必须落在 backend/secrets/）
    if [ ! -f "deploy/secrets/jwt-private.pem" ]; then
      echo "[INFO] 生成生产 JWT 密钥对 → deploy/secrets/（请异地备份）"
      mkdir -p deploy/secrets
      openssl genrsa -out deploy/secrets/jwt-private.pem 2048 2>/dev/null
      openssl rsa -in deploy/secrets/jwt-private.pem -pubout -out deploy/secrets/jwt-public.pem 2>/dev/null
    fi
    for svc in "${SERVICES[@]}"; do
      mkdir -p "services/$svc/backend/secrets"
      cp deploy/secrets/jwt-private.pem "services/$svc/backend/secrets/"
      cp deploy/secrets/jwt-public.pem  "services/$svc/backend/secrets/"
      # 容器内非 root（uid 10001）只读挂载，密钥须全局可读
      chmod 644 "services/$svc/backend/secrets/jwt-private.pem" \
                "services/$svc/backend/secrets/jwt-public.pem"
    done

    # ---------- 3. 网络 + 基础设施 ----------
    docker network create platform-net 2>/dev/null || true

    echo ""
    echo "[1/3] 启动基础设施 (MySQL + Redis)..."
    DC "${ENV_ARGS[@]}" -f docker-compose.infra.yml up -d
    echo "  等待数据库健康检查..."
    for i in $(seq 1 60); do
      ST=$(docker inspect -f '{{.State.Health.Status}}' med-mysql 2>/dev/null || echo unknown)
      [ "$ST" = "healthy" ] && break
      sleep 2
    done
    if [ "$ST" != "healthy" ]; then
      echo "[ERROR] mysql 120s 内未就绪，请查日志: docker logs med-mysql"
      exit 1
    fi
    ST=$(docker inspect -f '{{.State.Health.Status}}' med-redis 2>/dev/null || echo unknown)
    [ "$ST" = "healthy" ] || { echo "[ERROR] redis 未就绪（$ST）"; exit 1; }
    echo "  ✓ 基础设施就绪"

    # ---------- 3.5 空库 + MIGRATION_BASELINE 拦截（INFRA-010） ----------
    # baseline=1 会让 V1 "只登记不执行"；对着空库误设，后续版本因已登记而永久跳过建表。
    if [ "$(conf_get MIGRATION_BASELINE)" = "1" ] && [ "$(conf_get MIGRATION_BASELINE_FORCE)" != "1" ]; then
      DOMAINS_VAL="$(conf_get DB_DOMAINS)"
      DOMAINS_VAL="${DOMAINS_VAL:-public admin quota drg datafront}"
      DB_LIST=""
      for d in $DOMAINS_VAL; do DB_LIST="${DB_LIST}'${d}',"; done
      DB_LIST="${DB_LIST%,}"
      TABLE_COUNT=$(docker exec -e MYSQL_PWD="$(conf_get DB_PASSWORD)" med-mysql \
        mysql -u "$(conf_get DB_USER)" -Nse \
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema IN (${DB_LIST})" 2>/dev/null || true)
      [ -n "$TABLE_COUNT" ] || fail "无法确认数据库是否为空（信息模式查询失败），请先排查 MySQL 连接"
      if [ "$TABLE_COUNT" -eq 0 ]; then
        fail "数据库为空但设置了 MIGRATION_BASELINE=1：V1 会只登记不建表。请删除该变量后重试（旧环境接入才需要）"
      fi
      echo "  ✓ 存量库检测：${TABLE_COUNT} 张表，MIGRATION_BASELINE=1 允许"
    fi

    # ---------- 4. 6 个业务服务 ----------
    echo ""
    echo "[2/3] 构建并启动业务服务..."
    for svc in "${SERVICES[@]}"; do
      echo "  启动 $svc ..."
      DC "${ENV_ARGS[@]}" -f "services/$svc/docker-compose.yml" up -d --build
    done

    # ---------- 5. 统一网关（80 跳转 + 443 TLS） ----------
    echo ""
    echo "[3/3] 启动 Nginx 网关..."
    # 证书缺失/过期/与私钥不匹配时 nginx 会直接起不来，先给出可执行的错误
    bash deploy/nginx-gateway/check-certs.sh || fail "TLS 证书校验失败，网关未启动（见上）"
    (cd deploy/nginx-gateway && DC up -d)
    echo "  ✓ 网关已启动 (80 → 443)"

    # ---------- 6. 冒烟：轮询 /health，区分"容器退出"与"尚未就绪"（INFRA-022） ----------
    echo ""
    echo "  健康检查（每个后端最多等 120s）..."
    SMOKE_FAIL=0
    for svc in "${SERVICES[@]}"; do
      case "$svc" in
        cooperation-main) port=8001 ;;
        uaca-pre)         port=8002 ;;
        quota)            port=8003 ;;
        administration)   port=8004 ;;
        bern-drg)         port=8006 ;;
        data-front)       port=8007 ;;
      esac
      OK=0
      for i in $(seq 1 60); do
        RUNNING=$(docker inspect -f '{{.State.Running}}' "${svc}-backend" 2>/dev/null || echo false)
        if [ "$RUNNING" != "true" ]; then
          echo "  ✗ ${svc}-backend 容器已退出，请查: ./start-prod.sh logs $svc"
          break
        fi
        if docker exec "${svc}-backend" python -c \
          "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${port}/health', timeout=2)" \
          >/dev/null 2>&1; then
          OK=1
          break
        fi
        sleep 2
      done
      if [ "$OK" = "1" ]; then
        echo "  ✓ ${svc}-backend /health 就绪（port $port）"
      else
        [ "$RUNNING" = "true" ] && echo "  ✗ ${svc}-backend 120s 内 /health 未就绪，请查: ./start-prod.sh logs $svc"
        SMOKE_FAIL=1
      fi
    done
    GW=000
    for i in $(seq 1 30); do
      GW=$(curl -s -o /dev/null -w '%{http_code}' -m 3 http://localhost/healthz || echo 000)
      [ "$GW" = "200" ] && break
      sleep 2
    done
    if [ "$GW" = "200" ]; then
      echo "  ✓ 网关探活 http://localhost/healthz 200"
    else
      echo "  ✗ 网关探活 HTTP=$GW（60s 内未就绪）"
      SMOKE_FAIL=1
    fi

    echo ""
    echo "========================================"
    echo "  部署完成"
    echo "========================================"
    echo "  访问地址: https://<服务器IP>/（80 自动跳转）"
    echo "  容器列表: docker ps --filter \"network=platform-net\""
    echo "  查看日志: ./start-prod.sh logs <service>"
    echo "  建议收尾: crontab 挂 deploy/backup/backup.sh；"
    echo "            慢 SQL 直接跑 deploy/monitoring/slow_sql.sh（performance_schema 默认开，无需装扩展）"
    echo ""
    [ "$SMOKE_FAIL" = "0" ]
    ;;

  check)
    preflight
    echo "[OK] 预检通过（静态校验；未连接 docker/数据库）"
    ;;

  down)
    echo "停止所有容器..."
    (cd deploy/nginx-gateway && DC down 2>/dev/null) || true
    # 各服务
    for svc in "${SERVICES[@]}"; do
      DC "${ENV_ARGS[@]}" -f "services/$svc/docker-compose.yml" down 2>/dev/null || true
    done
    # 基础设施
    DC "${ENV_ARGS[@]}" -f docker-compose.infra.yml down 2>/dev/null || true
    # 网络
    docker network rm platform-net 2>/dev/null || true
    echo "全部停止"
    ;;

  build)
    echo "重新构建所有镜像..."
    for svc in "${SERVICES[@]}"; do
      echo "  构建 $svc ..."
      DC "${ENV_ARGS[@]}" -f "services/$svc/docker-compose.yml" build
    done
    echo "构建完成"
    ;;

  logs)
    svc="${2:-}"
    if [ -n "$svc" ]; then
      docker logs -f "${svc}-backend" 2>&1 || docker logs -f "${svc}-frontend" 2>&1
    else
      docker ps --filter "network=platform-net" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
    fi
    ;;

  status)
    docker ps --filter "network=platform-net" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
    echo ""
    for svc in "${SERVICES[@]}"; do
      ST=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${svc}-backend" 2>/dev/null || echo "未创建")
      echo "  ${svc}-backend: $ST"
    done
    ;;

  restart)
    "$0" down
    sleep 3
    "$0" up
    ;;

  *)
    echo "用法: $0 {up|down|build|logs [service]|restart|status|check}"
    echo ""
    echo "  up       启动所有服务（首次部署，内含 check）"
    echo "  check    只做生产环境预检（口令/密钥/Redis/baseline），不启容器"
    echo "  down     停止所有服务"
    echo "  build    重新构建镜像"
    echo "  logs     查看容器日志"
    echo "  status   容器状态"
    echo "  restart  重启所有服务"
    exit 1
    ;;
esac
