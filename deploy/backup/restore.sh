#!/usr/bin/env bash
# 医务监管系统 — 从 pg_dump 备份恢复数据库
#
# 用法：./restore.sh dumps/medical_supervision_20260816_023000.dump
#
# 行为：pg_restore --clean --if-exists —— 先删除已有对象再重建，
#       会覆盖目标库当前数据，执行前务必确认备份文件正确。
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "用法：$0 <备份文件.dump>" >&2
  exit 1
fi

FILE=$1
[ -f "$FILE" ] || { echo "文件不存在：$FILE" >&2; exit 1; }

CONTAINER="${PG_CONTAINER:-med-postgres}"
ENV_CONF="${ENV_CONF:-$(cd "$(dirname "$0")/../.." && pwd)/env.conf}"
if [ -f "$ENV_CONF" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_CONF"
  set +a
fi
: "${DB_USER:?DB_USER 未设置（检查 env.conf）}"
: "${DB_NAME:?DB_NAME 未设置（检查 env.conf）}"

echo "目标容器 : $CONTAINER"
echo "目标库   : $DB_NAME"
echo "备份文件 : $FILE ($(du -h "$FILE" | cut -f1))"
echo "警告：恢复将覆盖 $DB_NAME 中的现有对象！"
read -r -p "确认继续？输入 yes ：" ans
[ "$ans" = "yes" ] || { echo "已取消"; exit 0; }

docker exec -i "$CONTAINER" pg_restore -U "$DB_USER" -d "$DB_NAME" --clean --if-exists < "$FILE"

echo "[$(date '+%F %T')] 恢复完成。建议重启各服务后端并抽查关键页面数据。"
