#!/usr/bin/env bash
# 医务监管系统 — 从 mysqldump 备份恢复数据库
#
# 用法：./restore.sh dumps/ywjg_20260922_023000.sql.gz
#
# 行为：备份用 --databases --add-drop-database 生成，脚本里自带
#       DROP DATABASE / CREATE DATABASE / USE，所以直接灌进实例即可一次还原五个域库。
#       —— 会整体覆盖 public/admin/quota/drg/datafront，执行前务必确认备份文件正确。
#       gz 与纯文本两种产物都支持（按扩展名判断）。
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "用法：$0 <备份文件.sql.gz|.sql>" >&2
  exit 1
fi

FILE=$1
[ -f "$FILE" ] || { echo "文件不存在：$FILE" >&2; exit 1; }

CONTAINER="${MYSQL_CONTAINER:-med-mysql}"
ENV_CONF="${ENV_CONF:-$(cd "$(dirname "$0")/../.." && pwd)/env.conf}"
if [ -f "$ENV_CONF" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_CONF"
  set +a
fi
: "${DB_USER:?DB_USER 未设置（检查 env.conf）}"
: "${DB_PASSWORD:?DB_PASSWORD 未设置（检查 env.conf）}"

echo "目标容器 : $CONTAINER"
echo "备份文件 : $FILE ($(du -h "$FILE" | cut -f1))"
echo "警告：恢复会 DROP 并重建备份里包含的各个域库，现有数据全部丢失！"
read -r -p "确认继续？输入 yes ：" ans
[ "$ans" = "yes" ] || { echo "已取消"; exit 0; }

# 不加 --force：出错就停下，宁可人工看日志也不要"恢复完成"里混着没建成的对象。
# 备份与恢复用同一个 DB_USER，否则例程/触发器的 DEFINER 在目标实例上不存在会报 1227。
if [ "${FILE##*.}" = "gz" ]; then
  gunzip -c "$FILE" | docker exec -i -e MYSQL_PWD="$DB_PASSWORD" "$CONTAINER" \
    mysql -u "$DB_USER" --default-character-set=utf8mb4
else
  docker exec -i -e MYSQL_PWD="$DB_PASSWORD" "$CONTAINER" \
    mysql -u "$DB_USER" --default-character-set=utf8mb4 < "$FILE"
fi

echo "[$(date '+%F %T')] 恢复完成。建议重启各服务后端并抽查关键页面数据。"
