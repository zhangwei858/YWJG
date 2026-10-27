#!/usr/bin/env bash
# 首次初始化：建五个域库并授权给应用账号
#
# 为什么需要这个脚本：MySQL 没有 PG 的 search_path/单库多 schema，本项目按业务域拆成
#   public / admin / quota / drg / datafront 五个库。官方镜像只会建 MYSQL_DATABASE 一个库，
#   并且只把这一个库授权给 MYSQL_USER —— 应用账号跨库读写和 Runner 补建库都会失败。
# 触发时机：docker-entrypoint-initdb.d 只在数据卷为空时执行一次（改动后需删卷重建）。
#
# 权限口径（INFRA-015）：应用账号只拿"业务读写 + 迁移所需的 DDL"，不再 GRANT ALL。
#   FILE / PROCESS / SUPER / RELOAD / SHUTDOWN / GRANT OPTION / CREATE USER 一律不给；
#   备份如需独立账号，设置 MYSQL_BACKUP_USER/MYSQL_BACKUP_PASSWORD 后此处建只读账号。
set -euo pipefail

# 与 packages/shared-python/ywjg_common/config.py 的 db_domains 默认值保持一致
DOMAINS="${DB_DOMAINS:-public admin quota drg datafront}"
APP_HOST="${MYSQL_APP_HOST:-%}"
: "${MYSQL_ROOT_PASSWORD:?需要 MYSQL_ROOT_PASSWORD（compose 由 env.conf 注入）}"
: "${MYSQL_USER:?需要 MYSQL_USER（应用账号）}"
: "${MYSQL_PASSWORD:?需要 MYSQL_PASSWORD（应用账号口令）}"

[[ $MYSQL_USER =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "非法账号名: $MYSQL_USER" >&2; exit 1; }
[[ $APP_HOST =~ ^[A-Za-z0-9_.%:-]+$ ]] || { echo "非法账号来源: $APP_HOST" >&2; exit 1; }

# 单引号字面量：口令里的 ' 需要成对转义，否则拼进 SQL 会被截断
sql_quote() { printf "%s" "$1" | sed "s/'/''/g"; }
APP_PASS_SQL="$(sql_quote "$MYSQL_PASSWORD")"

run() { mysql --protocol=socket -uroot -p"$MYSQL_ROOT_PASSWORD" -e "$1"; }

# 业务读写 + 迁移 DDL + 视图/例程/触发器（迁移 Runner 需要建这些对象）
APP_PRIVS="SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, REFERENCES,
           CREATE TEMPORARY TABLES, LOCK TABLES, EXECUTE, CREATE VIEW, SHOW VIEW,
           CREATE ROUTINE, ALTER ROUTINE, TRIGGER"

run "CREATE USER IF NOT EXISTS '${MYSQL_USER}'@'${APP_HOST}' IDENTIFIED BY '${APP_PASS_SQL}';"
# 官方镜像已给该账号 GRANT ALL ON $MYSQL_DATABASE；先清空再按最小集合重授，
# 否则下面的 GRANT 只是叠加、ALL 仍然生效
run "REVOKE ALL PRIVILEGES, GRANT OPTION FROM '${MYSQL_USER}'@'${APP_HOST}';"

for db in $DOMAINS; do
  # 库名要拼进 SQL 标识符位置，先做白名单校验
  [[ $db =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "非法库名: $db" >&2; exit 1; }
  run "CREATE DATABASE IF NOT EXISTS \`$db\`
         CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
       GRANT ${APP_PRIVS} ON \`$db\`.* TO '${MYSQL_USER}'@'${APP_HOST}';"
  echo "[init-databases] 就绪: $db"
done

# 可选：备份只读账号（mysqldump --single-transaction --routines 所需最小集合）
if [ -n "${MYSQL_BACKUP_USER:-}" ]; then
  : "${MYSQL_BACKUP_PASSWORD:?设置了 MYSQL_BACKUP_USER 就必须同时设置 MYSQL_BACKUP_PASSWORD}"
  [[ $MYSQL_BACKUP_USER =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || { echo "非法备份账号名: $MYSQL_BACKUP_USER" >&2; exit 1; }
  BACKUP_PASS_SQL="$(sql_quote "$MYSQL_BACKUP_PASSWORD")"
  run "CREATE USER IF NOT EXISTS '${MYSQL_BACKUP_USER}'@'${APP_HOST}' IDENTIFIED BY '${BACKUP_PASS_SQL}';"
  for db in $DOMAINS; do
    run "GRANT SELECT, LOCK TABLES, SHOW VIEW, TRIGGER, EVENT ON \`$db\`.* TO '${MYSQL_BACKUP_USER}'@'${APP_HOST}';"
  done
  # 8.0 的例程元数据需要 SHOW_ROUTINE 才能被 mysqldump --routines 读到
  run "GRANT SHOW_ROUTINE ON *.* TO '${MYSQL_BACKUP_USER}'@'${APP_HOST}';"
  echo "[init-databases] 备份只读账号就绪: $MYSQL_BACKUP_USER"
fi

run "FLUSH PRIVILEGES;"
