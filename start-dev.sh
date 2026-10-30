#!/bin/bash
# =====================================================
# 本地开发环境启动脚本
# 用法：./start-dev.sh [start|stop|restart|status|logs]
# =====================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# 虚拟环境在 services/.venv（依赖清单与共享包都按 monorepo 装在那一层）；
# 只有旧工作副本才在仓库根 .venv，保留回退探测（INFRA-004）。
VENV="$SCRIPT_DIR/services/.venv"
[ -x "$VENV/Scripts/python.exe" ] || [ -x "$VENV/bin/python" ] || VENV="$SCRIPT_DIR/.venv"
if [ -x "$VENV/Scripts/python.exe" ]; then
  PYTHON="$VENV/Scripts/python.exe"
elif [ -x "$VENV/bin/python" ]; then
  PYTHON="$VENV/bin/python"
else
  echo "[ERROR] 找不到虚拟环境（优先 services/.venv，回退仓库根 .venv）"
  echo "        新建：python -m venv services/.venv"
  echo "              services/.venv/Scripts/pip install -e packages/shared-python -r services/<服务>/backend/requirements.txt"
  exit 1
fi
LOG_DIR="$SCRIPT_DIR/.logs/dev"
PID_DIR="$SCRIPT_DIR/.pids/dev"

mkdir -p "$LOG_DIR" "$PID_DIR"

SERVICES_BACKEND=(
  "cooperation-main:8001"
  "uaca-pre:8002"
  "quota:8003"
  "administration:8004"
  "bern-drg:8006"
  "data-front:8007"
)

SERVICES_FRONTEND=(
  "cooperation-main:3001"
  "uaca-pre:3002"
  "quota:3003"
  "administration:3004"
  "bern-drg:3006"
  "data-front:3007"
)

# 确保 env.conf 存在
if [ ! -f "env.conf" ]; then
  echo "[WARN] env.conf 不存在，使用 env.conf.example"
  cp env.conf.example env.conf
fi

# 确保 .secrets.local 存在
if [ ! -d ".secrets.local" ]; then
  echo "[INFO] 生成本地 JWT 密钥对 → .secrets.local/"
  mkdir -p .secrets.local
  openssl genrsa -out .secrets.local/jwt-private.pem 2048 2>/dev/null
  openssl rsa -in .secrets.local/jwt-private.pem -pubout -out .secrets.local/jwt-public.pem 2>/dev/null
fi

# 导出 JWT 密钥路径到环境
export JWT_PRIVATE_KEY_PATH="$(pwd)/.secrets.local/jwt-private.pem"
export JWT_PUBLIC_KEY_PATH="$(pwd)/.secrets.local/jwt-public.pem"

# UACA-015：PII 加密密钥（手机号/身份证 AES-256-GCM）——随机 32 字节，只落 gitignore 目录
if [ ! -s ".secrets.local/aes-key" ]; then
  echo "[INFO] 生成本地 PII 加密密钥 → .secrets.local/aes-key"
  openssl rand -base64 24 > .secrets.local/aes-key
fi
export ENCRYPTION_KEY_FILE="$(pwd)/.secrets.local/aes-key"

cmd="${1:-start}"

# 从 env.conf 取单个键（只 grep 不 source：口令里有 $ / 反引号时 source 会被 shell 展开）
conf_get() { grep -E "^[[:space:]]*$1=" env.conf | tail -1 | cut -d= -f2- | tr -d '\r'; }

# MySQL 连通性检查：mysqladmin 不在 PATH 时只告警，不把它当成"数据库挂了"
db_check() {
  local host port user pass
  host="$(conf_get DB_HOST)"; port="$(conf_get DB_PORT)"
  user="$(conf_get DB_USER)"; pass="$(conf_get DB_PASSWORD)"
  if ! command -v mysqladmin >/dev/null 2>&1; then
    echo "[WARN] 未安装 mysqladmin，跳过数据库连通性检查"
    return 0
  fi
  MYSQL_PWD="$pass" mysqladmin ping -h "${host:-127.0.0.1}" -P "${port:-3306}" \
    -u "${user:-root}" --silent >/dev/null 2>&1
}

case "$cmd" in
  start)
    echo "========================================"
    echo "  本地开发环境启动"
    echo "========================================"

    # 1. 检查 MySQL
    if ! db_check; then
      echo "[ERROR] MySQL 连接失败（$(conf_get DB_HOST):$(conf_get DB_PORT), user=$(conf_get DB_USER)）"
      echo "  请先启动 MySQL：brew services start mysql@8.0"
      echo "  或用基础设施容器：docker compose -f docker-compose.infra.yml up -d mysql"
      echo "  新库还需落地基线：$PYTHON tools/mysql-migration/apply_baselines.py"
      exit 1
    fi
    echo "[OK] MySQL 连接正常"

    # 2. 启动后端服务
    echo ""
    echo "[1/3] 启动后端服务..."
    for entry in "${SERVICES_BACKEND[@]}"; do
      name="${entry%%:*}"
      port="${entry##*:}"
      log="$LOG_DIR/${name}-backend.log"
      pidfile="$PID_DIR/${name}-backend.pid"

      # 杀掉旧进程
      if [ -f "$pidfile" ]; then
        old_pid=$(cat "$pidfile")
        kill "$old_pid" 2>/dev/null || true
        rm -f "$pidfile"
      fi

      cd "$SCRIPT_DIR/services/$name/backend"
      "$PYTHON" run.py >"$log" 2>&1 &
      echo $! > "$pidfile"
      echo "  ✓ $name 后端 (port $port) PID=$!"
    done
    cd "$SCRIPT_DIR"

    # 3. 启动前端 SPA Server
    echo ""
    echo "[2/3] 启动前端 SPA Server..."
    for entry in "${SERVICES_FRONTEND[@]}"; do
      name="${entry%%:*}"
      port="${entry##*:}"
      log="$LOG_DIR/${name}-frontend.log"
      pidfile="$PID_DIR/${name}-frontend.pid"

      if [ -f "$pidfile" ]; then
        old_pid=$(cat "$pidfile")
        kill "$old_pid" 2>/dev/null || true
        rm -f "$pidfile"
      fi

      DIST_DIR="$SCRIPT_DIR/services/$name/frontend/dist"
      # 后端地址用 127.0.0.1：Windows 上 localhost 先解析 ::1，后端只监听 IPv4，
      # 每次代理都要等 IPv6 连接超时（实测 +2s/请求）。
      case "$name" in
        cooperation-main) PROXY="/api/v1/cooperation:http://127.0.0.1:8001" ;;
        uaca-pre)         PROXY="/api/v1/uaca:http://127.0.0.1:8002" ;;
        quota)            PROXY="/api/v1/quota:http://127.0.0.1:8003" ;;
        administration)   PROXY="/api/v1/admin:http://127.0.0.1:8004" ;;
        bern-drg)         PROXY="/api/v1/drg:http://127.0.0.1:8006 --proxy /api/v1/quota:http://127.0.0.1:8003" ;;
        data-front)       PROXY="/api/v1/df:http://127.0.0.1:8007" ;;
      esac

      "$PYTHON" "$SCRIPT_DIR/services/spa_server.py" "$port" "$DIST_DIR" --proxy $PROXY >"$log" 2>&1 &
      echo $! > "$pidfile"
      echo "  ✓ $name 前端 (port $port) PID=$!"
    done

    # 4. 等待服务就绪
    echo ""
    echo "[3/3] 等待服务启动..."
    sleep 3

    echo ""
    echo "========================================"
    echo "  启动完成"
    echo "========================================"
    echo ""
    echo "  前端访问："
    echo "    http://localhost:3001  服务门户"
    echo "    http://localhost:3002  UACA 预评"
    echo "    http://localhost:3003  绩效监测"
    echo "    http://localhost:3004  医政管理"
    echo "    http://localhost:3006  DRG 分析"
    echo "    http://localhost:3007  数据集成"
    echo ""
    echo "  后端 API："
    echo "    http://localhost:8001/docs  cooperation-main"
    echo "    http://localhost:8002/docs  uaca-pre"
    echo "    http://localhost:8003/docs  quota"
    echo "    http://localhost:8004/docs  administration"
    echo "    http://localhost:8006/docs  bern-drg"
    echo "    http://localhost:8007/docs  data-front"
    echo ""
    echo "  日志目录: $LOG_DIR"
    echo "  停止服务: ./start-dev.sh stop"
    echo "  查看状态: ./start-dev.sh status"
    echo ""

    ;;

  stop)
    echo "停止所有服务..."
    # 1. 通过 PID 文件停止
    for pidfile in "$PID_DIR"/*.pid; do
      [ -f "$pidfile" ] || continue
      pid=$(cat "$pidfile")
      name=$(basename "$pidfile" .pid)
      kill "$pid" 2>/dev/null && echo "  ✓ 已停止 $name" || echo "  - $name 未运行"
      rm -f "$pidfile"
    done
    # 2. 通过端口杀掉残留进程（兜底）
    for entry in "${SERVICES_BACKEND[@]}" "${SERVICES_FRONTEND[@]}"; do
      name="${entry%%:*}"
      port="${entry##*:}"
      old_pid=$(lsof -ti :"$port" 2>/dev/null)
      if [ -n "$old_pid" ]; then
        kill "$old_pid" 2>/dev/null && echo "  ✓ 已停止 $name (port $port) 残留进程"
      fi
    done
    # 3. 清理 spa_server 和 run.py 残留
    pkill -f "spa_server.py" 2>/dev/null || true
    pkill -f "$VENV/.*/python.*run\.py" 2>/dev/null || true
    echo "全部停止"
    ;;

  restart)
    "$0" stop
    sleep 2
    "$0" start
    ;;

  status)
    echo "========================================"
    echo "  服务状态"
    echo "========================================"
    for entry in "${SERVICES_BACKEND[@]}"; do
      name="${entry%%:*}"
      port="${entry##*:}"
      pidfile="$PID_DIR/${name}-backend.pid"
      if [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
        if lsof -i :"$port" >/dev/null 2>&1; then
          echo "  ✓ $name 后端  port $port (PID $(cat "$pidfile"))"
        else
          echo "  ✗ $name 后端  port $port (进程存但端口未监听)"
        fi
      else
        echo "  ✗ $name 后端  port $port (未运行)"
      fi
    done
    for entry in "${SERVICES_FRONTEND[@]}"; do
      name="${entry%%:*}"
      port="${entry##*:}"
      pidfile="$PID_DIR/${name}-frontend.pid"
      if [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
        if lsof -i :"$port" >/dev/null 2>&1; then
          echo "  ✓ $name 前端  port $port (PID $(cat "$pidfile"))"
        else
          echo "  ✗ $name 前端  port $port (进程存但端口未监听)"
        fi
      else
        echo "  ✗ $name 前端  port $port (未运行)"
      fi
    done
    echo ""
    # MySQL
    if db_check; then
      echo "  ✓ MySQL  $(conf_get DB_HOST):$(conf_get DB_PORT)"
    else
      echo "  ✗ MySQL  $(conf_get DB_HOST):$(conf_get DB_PORT) (未连接)"
    fi
    echo "========================================"
    ;;

  logs)
    service="${2:-}"
    if [ -n "$service" ]; then
      log="$LOG_DIR/${service}-backend.log"
      [ -f "$log" ] && tail -f "$log" || echo "日志文件不存在: $log"
    else
      echo "查看最新日志..."
      for log in "$LOG_DIR"/*.log; do
        [ -f "$log" ] && echo "--- $(basename "$log") ---" && tail -5 "$log" && echo ""
      done
    fi
    ;;

  *)
    echo "用法: $0 {start|stop|restart|status|logs [service]}"
    echo ""
    echo "  start    启动所有服务"
    echo "  stop     停止所有服务"
    echo "  restart  重启所有服务"
    echo "  status   查看服务状态"
    echo "  logs     查看日志 (可选: logs quota 查看单个)"
    exit 1
    ;;
esac
