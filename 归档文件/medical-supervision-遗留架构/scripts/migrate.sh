#!/bin/bash
# =====================================================
# 数据库迁移脚本执行器
# 用法: ./scripts/migrate.sh
# 依赖: psql, PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD 环境变量
# =====================================================
set -e

PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGDATABASE="${PGDATABASE:-medical_supervision}"
PGUSER="${PGUSER:-med_admin}"
PGPASSWORD="${PGPASSWORD:-}"
export PGPASSWORD

MIGRATIONS_DIR="$(cd "$(dirname "$0")/../sql/migrations" && pwd)"
echo "=== 执行数据库迁移 ==="
echo "数据库: ${PGUSER}@${PGHOST}:${PGPORT}/${PGDATABASE}"

for f in $(ls "${MIGRATIONS_DIR}"/*.sql 2>/dev/null | sort); do
    name=$(basename "$f")
    echo "  → 执行: $name"
    PGPASSWORD="$PGPASSWORD" psql -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" -d "$PGDATABASE" -f "$f" || {
        echo "  ✗ 失败: $name"
        exit 1
    }
    echo "  ✓ 完成: $name"
done

echo "=== 迁移完成 ==="
