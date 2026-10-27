#!/usr/bin/env bash
# 医务监管系统 — 慢 SQL 监控（performance_schema 语句摘要 + 慢查询日志）
#
# 前提：MySQL 8.0 的 performance_schema 默认开启，语句摘要表按 SQL 指纹（DIGEST）累计，
#       实例重启后清零；慢查询日志在 docker-compose.infra.yml 已开
#       （--slow-query-log=1、--long-query-time=1、--slow-query-log-file=/var/lib/mysql/slow.log）。
#
# 用法：
#   ./slow_sql.sh            # 平均耗时 TOP 20
#   ./slow_sql.sh 50         # 平均耗时 TOP 50
#   MIN_MS=100 ./slow_sql.sh # 只看平均 ≥100ms 的语句
#   ./slow_sql.sh tail       # 直接看慢查询日志尾部 40 行
set -euo pipefail

TOP="${1:-20}"
MIN_MS="${MIN_MS:-0}"
SLOW_LOG="${SLOW_LOG:-/var/lib/mysql/slow.log}"
CONTAINER="${MYSQL_CONTAINER:-med-mysql}"
ENV_CONF="${ENV_CONF:-$(cd "$(dirname "$0")/../.." && pwd)/env.conf}"

# 只 grep 不 source：生产口令含 $ / 反引号时 source 会被 shell 展开（INFRA-007 同类问题）
conf_get() {
  { grep -E "^[[:space:]]*$1=" "$ENV_CONF" 2>/dev/null || true; } \
    | tail -1 | cut -d= -f2- | tr -d '\r'
}
if [ -f "$ENV_CONF" ]; then
  [ -n "${DB_USER:-}" ] || DB_USER="$(conf_get DB_USER)"
  [ -n "${DB_PASSWORD:-}" ] || DB_PASSWORD="$(conf_get DB_PASSWORD)"
fi
: "${DB_USER:?DB_USER 未设置（检查 env.conf）}"
: "${DB_PASSWORD:?DB_PASSWORD 未设置（检查 env.conf）}"

if [ "$TOP" = "tail" ]; then
  echo "===== 慢查询日志尾部 40 行（容器内 $SLOW_LOG） ====="
  docker exec "$CONTAINER" tail -n 40 "$SLOW_LOG"
  exit 0
fi

# 外部输入只接受纯数字：MIN_MS/TOP 直接拼进 SQL，任何非数字都可能是注入面（INFRA-030）
if ! [[ "$MIN_MS" =~ ^[0-9]+$ ]]; then
  echo "错误：MIN_MS 必须是非负整数（当前：${MIN_MS}）" >&2
  exit 2
fi
if ! [[ "$TOP" =~ ^[0-9]+$ ]] || [ "$TOP" -lt 1 ]; then
  echo "错误：TOP 必须是正整数（当前：${TOP}）" >&2
  exit 2
fi

# TIMER_* 单位是皮秒，/1e9 换算毫秒；派生表里先把列算好，外层才能按 mean_ms 过滤
docker exec -i -e MYSQL_PWD="$DB_PASSWORD" "$CONTAINER" \
  mysql -u "$DB_USER" --default-character-set=utf8mb4 -t <<SQL
SELECT '===== 慢 SQL TOP（按平均耗时） =====' AS '';
SELECT db, mean_ms, total_ms, calls, rows_examined, query
FROM (
  SELECT IFNULL(SCHEMA_NAME, '-')            AS db,
         ROUND(AVG_TIMER_WAIT / 1e9, 1)      AS mean_ms,
         ROUND(SUM_TIMER_WAIT / 1e9, 1)      AS total_ms,
         COUNT_STAR                          AS calls,
         SUM_ROWS_EXAMINED                   AS rows_examined,
         LEFT(DIGEST_TEXT, 120)              AS query
  FROM performance_schema.events_statements_summary_by_digest
  WHERE DIGEST_TEXT NOT LIKE '%performance_schema%'
) t
WHERE t.mean_ms >= ${MIN_MS}
ORDER BY t.mean_ms DESC
LIMIT ${TOP};

SELECT '===== 累计耗时 TOP（按总耗时） =====' AS '';
SELECT db, mean_ms, total_ms, calls, rows_examined, query
FROM (
  SELECT IFNULL(SCHEMA_NAME, '-')            AS db,
         ROUND(AVG_TIMER_WAIT / 1e9, 1)      AS mean_ms,
         ROUND(SUM_TIMER_WAIT / 1e9, 1)      AS total_ms,
         COUNT_STAR                          AS calls,
         SUM_ROWS_EXAMINED                   AS rows_examined,
         LEFT(DIGEST_TEXT, 120)              AS query
  FROM performance_schema.events_statements_summary_by_digest
  WHERE DIGEST_TEXT NOT LIKE '%performance_schema%'
) t
ORDER BY t.total_ms DESC
LIMIT 10;
SQL
