#!/usr/bin/env bash
# 医务监管系统 — 从 mysqldump 备份恢复数据库
#
# 用法：./restore.sh dumps/ywjg_20260922_023000.sql.gz[.enc]
#
# 行为：备份用 --databases --add-drop-database 生成，脚本里自带
#       DROP DATABASE / CREATE DATABASE / USE，直接灌进实例即可一次还原五个域库。
#       —— 会整体覆盖 public/admin/quota/drg/datafront。
#
# 安全顺序（INFRA-009）：
#   1) 先 gzip -t / 解密，全量解到临时文件 —— 归档损坏在碰库之前就失败
#   2) 校验 mysqldump 结束标记与 CREATE DATABASE 数量
#   3) 确认后先打一份 pre-restore 快照；快照失败则中止，数据库保持原样
#   4) 从临时文件重定向导入（不是边解压边灌），mysql 非 0 即停
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "用法：$0 <备份文件.sql.gz[.enc]|.sql[.enc]>" >&2
  exit 1
fi

FILE=$1
[ -f "$FILE" ] || { echo "文件不存在：$FILE" >&2; exit 1; }

CONTAINER="${MYSQL_CONTAINER:-med-mysql}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_CONF="${ENV_CONF:-$(cd "$SCRIPT_DIR/../.." && pwd)/env.conf}"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

# 与 backup.sh 相同：只 grep 不 source（INFRA-007）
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
EXPECTED_DBS=0
for _d in $DOMAINS; do EXPECTED_DBS=$((EXPECTED_DBS + 1)); done

umask 077
WORK="$(mktemp -d "${TMPDIR:-/tmp}/ywjg-restore.XXXXXX")"
chmod 700 "$WORK"
trap 'rm -rf "$WORK"' EXIT

PLAIN="$WORK/dump.sql"
NAME="$(basename "$FILE")"
PAYLOAD="$FILE"

case "$NAME" in
  *.enc)
    ENC_KEY_FILE="$(conf_or_env BACKUP_ENCRYPTION_KEY_FILE)"
    ENC_KEY="$(conf_or_env BACKUP_ENCRYPTION_KEY)"
    [ -r "$FILE" ] || fail "备份不可读：$FILE"
    PAYLOAD="$WORK/payload"
    if [ -n "$ENC_KEY_FILE" ]; then
      [ -r "$ENC_KEY_FILE" ] || fail "BACKUP_ENCRYPTION_KEY_FILE 不可读：$ENC_KEY_FILE"
      openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in "$FILE" -out "$PAYLOAD" \
        -pass "file:$ENC_KEY_FILE" >/dev/null 2>&1 || fail "解密失败（密钥不匹配或文件损坏）：$FILE"
    elif [ -n "$ENC_KEY" ]; then
      export YWJG_BACKUP_KEY="$ENC_KEY"
      openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in "$FILE" -out "$PAYLOAD" \
        -pass env:YWJG_BACKUP_KEY >/dev/null 2>&1 || fail "解密失败（密钥不匹配或文件损坏）：$FILE"
    else
      fail "备份已加密，但未配置 BACKUP_ENCRYPTION_KEY_FILE / BACKUP_ENCRYPTION_KEY"
    fi
    case "$NAME" in
      *.gz.enc) ;;
      *) cp -f "$PAYLOAD" "$PLAIN"; PAYLOAD="" ;;
    esac
    ;;
esac

if [ "$PAYLOAD" = "$FILE" ] || [ -n "$PAYLOAD" ]; then
  case "$NAME" in
    *.gz|*.gz.enc)
      gzip -t "$PAYLOAD" 2>/dev/null || fail "gzip 完整性校验失败（归档已损坏）：$FILE"
      gzip -cd "$PAYLOAD" > "$PLAIN" || fail "解压失败：$FILE"
      ;;
    *)
      cp -f "$PAYLOAD" "$PLAIN"
      ;;
  esac
fi

[ -s "$PLAIN" ] || fail "解出的 SQL 为空：$FILE"
tail -n 80 "$PLAIN" | grep '^-- Dump completed' >/dev/null || \
  fail "缺少 mysqldump 结束标记（归档被截断），已中止且未改动数据库"
DB_COUNT="$(grep -c '^CREATE DATABASE' "$PLAIN" || true)"
[ "$DB_COUNT" -eq "$EXPECTED_DBS" ] || \
  fail "备份含 $DB_COUNT 个 CREATE DATABASE，期望 $EXPECTED_DBS 个（域库：$DOMAINS）；已中止且未改动数据库"

echo "目标容器 : $CONTAINER"
echo "备份文件 : $FILE ($(du -h "$FILE" | cut -f1))"
echo "校验结果 : gzip/结束标记通过，CREATE DATABASE $DB_COUNT 个"
echo "警告：恢复会 DROP 并重建备份里包含的各个域库，现有数据全部丢失！"
if [ "${RESTORE_CONFIRM:-}" = "yes" ]; then
  echo "（RESTORE_CONFIRM=yes，跳过交互确认）"
else
  read -r -p "确认继续？输入 yes ：" ans
  [ "$ans" = "yes" ] || { echo "已取消"; exit 0; }
fi

if [ "${RESTORE_SKIP_PRE_SNAPSHOT:-}" = "1" ]; then
  echo "[WARN] RESTORE_SKIP_PRE_SNAPSHOT=1：不创建恢复前快照（不建议用于生产）" >&2
else
  echo "创建恢复前快照 ..."
  BACKUP_PREFIX=pre-restore "$SCRIPT_DIR/backup.sh" || \
    fail "恢复前快照失败，已中止（数据库未被改动）"
fi

# 不加 --force：出错就停下。备份与恢复用同一个 DB_USER，否则 DEFINER 会报 1227。
docker exec -i -e MYSQL_PWD="$DB_PASSWORD" "$CONTAINER" \
  mysql -u "$DB_USER" --default-character-set=utf8mb4 < "$PLAIN"

echo "[$(date '+%F %T')] 恢复完成。建议重启各服务后端并抽查关键页面数据。"
