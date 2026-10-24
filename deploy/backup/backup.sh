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
#   - --databases 一次带走五个域库（含 CREATE DATABASE / USE），恢复时不用逐库导
#   - --routines --triggers：编号函数、审计触发器、物化视图刷新过程都是业务结构
#   - --single-transaction：InnoDB 一致性快照，备份期间不锁表
#   - 先写 .tmp，mysqldump/gzip 非 0 或 gzip -t 失败即删除，绝不把截断文件留在保留集
#   - umask 077 + 目录 700 + 文件 600；可选 AES-256 加密与异地副本
#   - 凭据只从 env.conf grep（不 source，口令里的 $ / 反引号不会被 shell 展开）
set -euo pipefail

CONTAINER="${MYSQL_CONTAINER:-med-mysql}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$SCRIPT_DIR/dumps}"
KEEP_DAYS="${KEEP_DAYS:-14}"
ENV_CONF="${ENV_CONF:-$(cd "$SCRIPT_DIR/../.." && pwd)/env.conf}"
BACKUP_PREFIX="${BACKUP_PREFIX:-ywjg}"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

# 只 grep 不 source：口令含 $ / 反引号 / 空格时 source 会展开或拆词（INFRA-007）
conf_get() {
  { grep -E "^[[:space:]]*$1=" "$ENV_CONF" 2>/dev/null || true; } | tail -1 | cut -d= -f2- | tr -d '\r'
}
conf_or_env() {
  local v="${!1:-}"
  [ -n "$v" ] || v="$(conf_get "$1")"
  printf '%s' "$v"
}

DB_USER="$(conf_or_env DB_USER)"
DB_PASSWORD="$(conf_or_env DB_PASSWORD)"
[ -n "$DB_USER" ] || fail "DB_USER 未设置（检查 env.conf）"
[ -n "$DB_PASSWORD" ] || fail "DB_PASSWORD 未设置（检查 env.conf）"

DOMAINS="${DB_DOMAINS:-$(conf_get DB_DOMAINS)}"
DOMAINS="${DOMAINS:-public admin quota drg datafront}"
case "$DOMAINS" in
  *[!a-zA-Z0-9_\ ]*) fail "DB_DOMAINS 只允许字母/数字/下划线/空格：$DOMAINS" ;;
esac

case "$BACKUP_PREFIX" in
  ''|*[!a-zA-Z0-9_-]*) fail "BACKUP_PREFIX 只允许字母/数字/下划线/连字符：$BACKUP_PREFIX" ;;
esac

# 加密：密钥文件优先，其次直接给密钥（两者都不上命令行/进程列表）
ENC_KEY_FILE="$(conf_or_env BACKUP_ENCRYPTION_KEY_FILE)"
ENC_KEY="$(conf_or_env BACKUP_ENCRYPTION_KEY)"
REQUIRE_ENC="$(conf_or_env BACKUP_REQUIRE_ENCRYPTION)"
use_enc=0
ENC_OPTS=()
if [ -n "$ENC_KEY_FILE" ]; then
  [ -r "$ENC_KEY_FILE" ] || fail "BACKUP_ENCRYPTION_KEY_FILE 不可读：$ENC_KEY_FILE"
  ENC_OPTS=(-pass "file:$ENC_KEY_FILE")
  use_enc=1
elif [ -n "$ENC_KEY" ]; then
  export YWJG_BACKUP_KEY="$ENC_KEY"
  ENC_OPTS=(-pass env:YWJG_BACKUP_KEY)
  use_enc=1
elif [ "$REQUIRE_ENC" = "1" ]; then
  fail "BACKUP_REQUIRE_ENCRYPTION=1 但未配置 BACKUP_ENCRYPTION_KEY_FILE / BACKUP_ENCRYPTION_KEY"
fi

umask 077
# install -m 在部分文件系统（Windows/MSYS、FAT、root-squash 的 NFS）不可用，回退到 mkdir+chmod
if ! install -d -m 700 "$BACKUP_DIR" 2>/dev/null; then
  mkdir -p "$BACKUP_DIR"
  chmod 700 "$BACKUP_DIR" 2>/dev/null || fail "无法收紧备份目录权限：$BACKUP_DIR"
fi

STAMP="$(date +%Y%m%d_%H%M%S)"
BASE="$BACKUP_DIR/${BACKUP_PREFIX}_${STAMP}.sql.gz"
TMP="$BASE.tmp"
TMP_ENC="$TMP.enc"
cleanup() { rm -f "$TMP" "$TMP_ENC"; }
trap cleanup EXIT

# 显式接管道退出码：set -e 会在这里直接退出，清理逻辑就走不到（INFRA-006）
set +e
docker exec -i -e MYSQL_PWD="$DB_PASSWORD" "$CONTAINER" \
  mysqldump -u "$DB_USER" --default-character-set=utf8mb4 \
    --single-transaction --routines --triggers --add-drop-database \
    --databases $DOMAINS | gzip > "$TMP"
rc=$?
set -e
if [ "$rc" -ne 0 ]; then
  fail "mysqldump/gzip 失败（退出码 $rc），已丢弃半成品备份"
fi

# 空文件、gzip 截断、mysqldump 尾哨兵缺失都不算成功
if [ ! -s "$TMP" ] || ! gzip -t "$TMP" 2>/dev/null; then
  fail "备份为空或 gzip 校验失败，已丢弃：$BASE"
fi
if ! gzip -cd "$TMP" | tail -n 80 | grep '^-- Dump completed' >/dev/null; then
  fail "备份缺少 mysqldump 结束标记（写入不完整），已丢弃：$BASE"
fi

if [ "$use_enc" = "1" ]; then
  FINAL="$BASE.enc"
  openssl enc -aes-256-cbc -salt -pbkdf2 -iter 200000 \
    -in "$TMP" -out "$TMP_ENC" "${ENC_OPTS[@]}" >/dev/null 2>&1 || \
    fail "备份加密失败（检查 BACKUP_ENCRYPTION_KEY_FILE）"
  chmod 600 "$TMP_ENC"
  mv -f "$TMP_ENC" "$FINAL"
else
  FINAL="$BASE"
  chmod 600 "$TMP"
  mv -f "$TMP" "$FINAL"
  printf '[WARN] 未配置备份加密密钥，产物为明文；生产请设置 BACKUP_ENCRYPTION_KEY_FILE\n' >&2
fi

( cd "$BACKUP_DIR" && sha256sum "$(basename "$FINAL")" > "$(basename "$FINAL").sha256" )
chmod 600 "$FINAL.sha256"

OFFSITE_DIR="$(conf_or_env BACKUP_OFFSITE_DIR)"
if [ -n "$OFFSITE_DIR" ]; then
  if ! install -d -m 700 "$OFFSITE_DIR" 2>/dev/null; then
    mkdir -p "$OFFSITE_DIR"
    chmod 700 "$OFFSITE_DIR" 2>/dev/null || fail "无法收紧异地目录权限：$OFFSITE_DIR"
  fi
  cp -p "$FINAL" "$OFFSITE_DIR/"
  cp -p "$FINAL.sha256" "$OFFSITE_DIR/"
  ( cd "$OFFSITE_DIR" && sha256sum -c "$(basename "$FINAL").sha256" >/dev/null ) || \
    fail "异地副本校验失败：$OFFSITE_DIR"
  echo "[$(date '+%F %T')] 异地副本已校验：$OFFSITE_DIR/$(basename "$FINAL")"
else
  echo "[WARN] 未配置 BACKUP_OFFSITE_DIR，备份只有本机一份（异地/离线副本需另行落实）" >&2
fi

find "$BACKUP_DIR" -maxdepth 1 -type f \
  \( -name "${BACKUP_PREFIX}_*.sql.gz" -o -name "${BACKUP_PREFIX}_*.sql.gz.enc" -o -name "${BACKUP_PREFIX}_*.sha256" \) \
  -mtime +"$KEEP_DAYS" -delete
# 上次异常中断留下的 .tmp（超过 1 天）一并清掉
find "$BACKUP_DIR" -maxdepth 1 -type f -name '*.tmp' -mtime +1 -delete

echo "[$(date '+%F %T')] 备份完成：$FINAL ($(du -h "$FINAL" | cut -f1))，域库：$DOMAINS"
