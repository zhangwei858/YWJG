#!/usr/bin/env bash
# 首次初始化：建五个域库并授权给应用账号
#
# 为什么需要这个脚本：MySQL 没有 PG 的 search_path/单库多 schema，本项目按业务域拆成
#   public / admin / quota / drg / datafront 五个库。官方镜像只会建 MYSQL_DATABASE 一个库，
#   并且只把这一个库授权给 MYSQL_USER —— 应用账号跨库读写和 Runner 补建库都会失败。
# 触发时机：docker-entrypoint-initdb.d 只在数据卷为空时执行一次（改动后需删卷重建）。
set -euo pipefail

# 与 packages/shared-python/ywjg_common/config.py 的 db_domains 默认值保持一致
DOMAINS="${DB_DOMAINS:-public admin quota drg datafront}"
: "${MYSQL_ROOT_PASSWORD:?需要 MYSQL_ROOT_PASSWORD（compose 由 env.conf 注入）}"
: "${MYSQL_USER:?需要 MYSQL_USER（应用账号）}"

[[ $MYSQL_USER =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "非法账号名: $MYSQL_USER" >&2; exit 1; }

run() { mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" -e "$1"; }

for db in $DOMAINS; do
  # 库名要拼进 SQL 标识符位置，先做白名单校验
  [[ $db =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "非法库名: $db" >&2; exit 1; }
  run "CREATE DATABASE IF NOT EXISTS \`$db\`
         CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
       GRANT ALL PRIVILEGES ON \`$db\`.* TO '${MYSQL_USER}'@'%';"
  echo "[init-databases] 就绪: $db"
done

run "FLUSH PRIVILEGES;"
