#!/bin/bash
# scripts/init-db.sh — 数据库初始化脚本
# 用法: bash scripts/init-db.sh [postgres_password]

set -e

PG_PASS="${1:-}"

echo "=== 医务监管系统数据库初始化 ==="
echo ""

# 检查 psql
if ! command -v psql &>/dev/null; then
    echo "错误: PostgreSQL 未安装，请先安装: brew install postgresql@16"
    exit 1
fi

# 设置密码环境变量（本地 Homebrew 默认无密码，但保留兼容性）
if [ -n "$PG_PASS" ]; then
    export PGPASSWORD="$PG_PASS"
fi

SQL_DIR="$(cd "$(dirname "$0")/.." && pwd)/sql/init"

echo "[1/7] 创建数据库与用户..."
psql -U postgres -f "$SQL_DIR/01-database.sql"

echo "[2/7] 创建表结构..."
psql -U postgres -d medical_supervision -f "$SQL_DIR/02-tables.sql"

echo "[3/7] 创建视图..."
psql -U postgres -d medical_supervision -f "$SQL_DIR/03-views.sql"

echo "[4/7] 创建函数..."
psql -U postgres -d medical_supervision -f "$SQL_DIR/04-functions.sql"

echo "[5/7] 创建触发器..."
psql -U postgres -d medical_supervision -f "$SQL_DIR/05-triggers.sql"

echo "[6/7] 写入种子数据..."
psql -U postgres -d medical_supervision -f "$SQL_DIR/06-seed-data.sql"

echo "[7/7] 资质授权模块（第2轮）..."
psql -U postgres -d medical_supervision -f "$SQL_DIR/07-credential.sql"

# 授予 med_admin 对所有表的权限（避免表 owner 不一致导致权限问题）
psql -U postgres -d medical_supervision <<'GRANT_SQL'
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO med_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO med_admin;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO med_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO med_admin;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO med_admin;
GRANT_SQL

echo ""
echo "=== 数据库初始化完成 ==="
echo "数据库: medical_supervision"
echo "用户:   med_admin / MedAdmin@2026!"
