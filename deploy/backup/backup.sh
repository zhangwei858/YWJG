#!/usr/bin/env bash
# 医务监管系统 — MySQL 逻辑备份（mysqldump，五个域库一起）
#
# 用法：
#   手动执行：./backup.sh
#   定时执行（主机 crontab -e）：
#     30 2 * * * /path/to/YWJG/deploy/backup/backup.sh >> /path/to/YWJG/deploy/backup/backup.log 2>&1
#
# 说明：
#   - 通过 docker exec 在 med-mysql 容器内执行 mysqldump，产物 gzip 压缩
#   - MySQL 没有"一个实例一个业务库"的概念：本项目按域拆成 public/admin/quota/drg/datafront
#     五个库，备份用 --databases 一次带走（含 CREATE DATABASE / USE），恢复时不用再逐库导
#   - --routines --triggers：编号函数、审计触发器、物化视图刷新过程都是业务结构，缺了就恢复不回原样
#     （不带 --events：本项目没有定时事件，刷新由应用侧调度器驱动，多要一份 EVENT 权限没必要）
#   - --single-transaction：InnoDB 一致性快照，备份期间不锁表
#   - 保留最近 KEEP_DAYS 天（默认 14），到期自动清理
#   - 凭据从根目录 env.conf 读取（DB_USER / DB_PASSWORD）；口令走 MYSQL_PWD，不落命令行
set -euo pipefail

CONTAINER="${MYSQL_CONTAINER:-med-mysql}"
BACKUP_DIR="${BACKUP_DIR:-$(cd "$(dirname "$0")" && pwd)/dumps}"
KEEP_DAYS="${KEEP_DAYS:-14}"
ENV_CONF="${ENV_CONF:-$(cd "$(dirname "$0")/../.." && pwd)/env.conf}"
# 与 ywjg_common.config.Settings.db_domains 默认值保持一致
DOMAINS="${DB_DOMAINS:-public admin quota drg datafront}"

if [ -f "$ENV_CONF" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_CONF"
  set +a
fi
: "${DB_USER:?DB_USER 未设置（检查 env.conf）}"
: "${DB_PASSWORD:?DB_PASSWORD 未设置（检查 env.conf）}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
FILE="$BACKUP_DIR/ywjg_${STAMP}.sql.gz"

docker exec -i -e MYSQL_PWD="$DB_PASSWORD" "$CONTAINER" \
  mysqldump -u "$DB_USER" --default-character-set=utf8mb4 \
    --single-transaction --routines --triggers --add-drop-database \
    --databases $DOMAINS | gzip > "$FILE"

# 空文件或 gzip 截断都算失败（管道里 gzip 成功不代表 mysqldump 成功）
if [ ! -s "$FILE" ] || ! gzip -t "$FILE" 2>/dev/null; then
  echo "[$(date '+%F %T')] 备份失败：$FILE 为空或损坏" >&2
  rm -f "$FILE"
  exit 1
fi

find "$BACKUP_DIR" -name "ywjg_*.sql.gz" -type f -mtime +"$KEEP_DAYS" -delete

echo "[$(date '+%F %T')] 备份完成：$FILE ($(du -h "$FILE" | cut -f1))，域库：$DOMAINS"
