#!/usr/bin/env bash
# 医务监管系统 — PostgreSQL 定时物理备份（pg_dump 自定义格式）
#
# 用法：
#   手动执行：./backup.sh
#   定时执行（主机 crontab -e）：
#     30 2 * * * /path/to/YWJG/deploy/backup/backup.sh >> /path/to/YWJG/deploy/backup/backup.log 2>&1
#
# 说明：
#   - 通过 docker exec 在 med-postgres 容器内执行 pg_dump，产物为 -Fc 自定义压缩格式
#   - 保留最近 KEEP_DAYS 天（默认 14），到期自动清理
#   - 凭据从根目录 env.conf 读取（DB_USER / DB_NAME）
set -euo pipefail

CONTAINER="${PG_CONTAINER:-med-postgres}"
BACKUP_DIR="${BACKUP_DIR:-$(cd "$(dirname "$0")" && pwd)/dumps}"
KEEP_DAYS="${KEEP_DAYS:-14}"
ENV_CONF="${ENV_CONF:-$(cd "$(dirname "$0")/../.." && pwd)/env.conf}"

# 读取数据库配置
if [ -f "$ENV_CONF" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_CONF"
  set +a
fi
: "${DB_USER:?DB_USER 未设置（检查 env.conf）}"
: "${DB_NAME:?DB_NAME 未设置（检查 env.conf）}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
FILE="$BACKUP_DIR/${DB_NAME}_${STAMP}.dump"

docker exec "$CONTAINER" pg_dump -U "$DB_USER" -Fc "$DB_NAME" > "$FILE"

if [ ! -s "$FILE" ]; then
  echo "[$(date '+%F %T')] 备份失败：$FILE 为空" >&2
  rm -f "$FILE"
  exit 1
fi

# 清理过期备份
find "$BACKUP_DIR" -name "${DB_NAME}_*.dump" -type f -mtime +"$KEEP_DAYS" -delete

echo "[$(date '+%F %T')] 备份完成：$FILE ($(du -h "$FILE" | cut -f1))"
