#!/bin/bash
# scripts/start-demo.sh — 一键启动前后端 Demo

set -e

cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"

echo "=== 医院医务监管系统 Demo 版 ==="
echo ""

# 检查依赖
command -v psql >/dev/null 2>&1 || { echo "错误: PostgreSQL 未安装"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "错误: Python 3.11+ 未安装"; exit 1; }
command -v node >/dev/null 2>&1 || { echo "错误: Node.js 18+ 未安装"; exit 1; }

# 启动后端
echo "[1/2] 启动后端服务..."
cd "$PROJECT_ROOT/services/backend"
if [ ! -d "venv" ]; then
    echo "  创建虚拟环境..."
    python3 -m venv venv
fi
source venv/bin/activate
pip install -q -r requirements.txt
python -m uvicorn src.main:app --reload --port 8000 &
BACKEND_PID=$!
echo "  后端已启动 (PID: $BACKEND_PID) → http://localhost:8000"

# 启动前端
echo "[2/2] 启动前端服务..."
cd "$PROJECT_ROOT/services/frontend"
[ -d node_modules ] || npm install
npm run dev &
FRONTEND_PID=$!
echo "  前端已启动 (PID: $FRONTEND_PID) → http://localhost:5173"

echo ""
echo "=== 启动完成 ==="
echo "  后端 API:   http://localhost:8000"
echo "  Swagger:    http://localhost:8000/docs"
echo "  前端页面:   http://localhost:5173"
echo "  默认账号:   user_admin / Test@123"
echo ""
echo "按 Ctrl+C 停止所有服务"

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo; echo '服务已停止'; exit" INT TERM
wait
