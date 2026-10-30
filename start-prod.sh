#!/bin/bash
# =====================================================
# Docker 生产环境部署脚本（目标：Linux 服务器；本地 Mac 需装 Docker 也可用）
# 用法：./start-prod.sh [up|down|build|logs|restart|status]
#
# 拓扑：infra(mysql+redis) → 5 服务(backend+frontend) → nginx 网关（唯一 80 入口）
# 注意：5 服务镜像构建依赖 monorepo 共享包 packages/shared-python，
#       compose 的 build.context 已指向仓库根，勿在 services/X 内单独 docker build
# =====================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

SERVICES=(cooperation-main uaca-pre quota administration bern-drg data-front)

cmd="${1:-up}"

# docker compose V2 插件优先，回退 V1
if docker compose version >/dev/null 2>&1; then
  DC() { docker compose "$@"; }
elif command -v docker-compose >/dev/null 2>&1; then
  DC() { docker-compose "$@"; }
else
  echo "[ERROR] 未安装 docker compose（V2 插件或 docker-compose）"
  exit 1
fi

# compose 变量插值（如 ${DB_PASSWORD}）不读 env_file，必须显式 --env-file
ENV_ARGS=(--env-file env.conf)

case "$cmd" in
  up)
    echo "========================================"
    echo "  Docker 生产环境启动"
    echo "========================================"

    # ---------- 1. 检查 env.conf ----------
    if [ ! -f "env.conf" ]; then
      echo "[ERROR] env.conf 不存在，请先执行:"
      echo "        cp deploy/env.production.conf.example env.conf"
      echo "        然后替换全部 <CHANGE_ME> 占位符"
      exit 1
    fi
    # 生产模式硬校验（development 模式宽松，便于本地 docker 调试）
    if grep -q '^APP_ENV=production' env.conf; then
      if grep -q '<CHANGE_ME' env.conf; then
        echo "[ERROR] env.conf 仍有 <CHANGE_ME> 占位符未替换"; exit 1
      fi
      KEY_LEN=$(grep '^ENCRYPTION_KEY=' env.conf | cut -d= -f2- | tr -d '\r' | wc -c | tr -d ' ')
      if [ "$KEY_LEN" -lt 33 ]; then
        echo "[ERROR] ENCRYPTION_KEY 少于 32 字符（当前 $((KEY_LEN-1))），生产环境将拒绝启动"; exit 1
      fi
      grep -q '^REDIS_ENABLED=true' env.conf || \
        echo "[WARN] REDIS_ENABLED 非 true：多实例/刷新令牌白名单将不可用"
    fi

    # ---------- 2. JWT 密钥对（5 服务共享同一对，支撑跨服务 SSO） ----------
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

    # ---------- 4. 5 个业务服务 ----------
    echo ""
    echo "[2/3] 构建并启动业务服务..."
    for svc in "${SERVICES[@]}"; do
      echo "  启动 $svc ..."
      DC "${ENV_ARGS[@]}" -f "services/$svc/docker-compose.yml" up -d --build
    done

    # ---------- 5. 统一网关（唯一对外 80） ----------
    echo ""
    echo "[3/3] 启动 Nginx 网关..."
    (cd deploy/nginx-gateway && DC up -d)
    echo "  ✓ 网关已启动 (port 80)"

    # ---------- 6. 冒烟 ----------
    echo ""
    echo "  健康检查..."
    SMOKE_FAIL=0
    for svc in "${SERVICES[@]}"; do
      CODE=$(docker logs "${svc}-backend" 2>&1 | grep -c "Application startup complete" || true)
      if [ "$CODE" -ge 1 ]; then
        echo "  ✓ ${svc}-backend 启动完成"
      else
        echo "  ✗ ${svc}-backend 未确认启动，请查: ./start-prod.sh logs $svc"
        SMOKE_FAIL=1
      fi
    done
    GW=$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://localhost/ || echo 000)
    [ "$GW" = "200" ] && echo "  ✓ 网关入口 http://localhost/ 200" || echo "  ✗ 网关入口 HTTP=$GW"

    echo ""
    echo "========================================"
    echo "  部署完成"
    echo "========================================"
    echo "  访问地址: http://<服务器IP>/"
    echo "  容器列表: docker ps --filter \"network=platform-net\""
    echo "  查看日志: ./start-prod.sh logs <service>"
    echo "  建议收尾: crontab 挂 deploy/backup/backup.sh；"
    echo "            慢 SQL 直接跑 deploy/monitoring/slow_sql.sh（performance_schema 默认开，无需装扩展）"
    echo ""
    [ "$SMOKE_FAIL" = "0" ]
    ;;

  down)
    echo "停止所有容器..."
    # 网关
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
      ST=$(docker inspect -f '{{.State.Health.Status}}{{.State.Status}}' "${svc}-backend" 2>/dev/null || echo "未创建")
      echo "  ${svc}-backend: $ST"
    done
    ;;

  restart)
    "$0" down
    sleep 3
    "$0" up
    ;;

  *)
    echo "用法: $0 {up|down|build|logs [service]|restart|status}"
    echo ""
    echo "  up       启动所有服务（首次部署）"
    echo "  down     停止所有服务"
    echo "  build    重新构建镜像"
    echo "  logs     查看容器日志"
    echo "  status   容器状态"
    echo "  restart  重启所有服务"
    exit 1
    ;;
esac
