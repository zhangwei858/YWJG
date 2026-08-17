#!/usr/bin/env bash
# 医务监管系统 — 慢 SQL 监控（pg_stat_statements）
#
# 前提：docker-compose.infra.yml 的 postgres 已带
#       shared_preload_libraries=pg_stat_statements 并重启过；
#       本脚本首次运行会自动 CREATE EXTENSION。
#
# 用法：
#   ./slow_sql.sh            # 平均耗时 TOP 20
#   ./slow_sql.sh 50         # 平均耗时 TOP 50
#   MIN_MS=100 ./slow_sql.sh # 只看平均 ≥100ms 的语句
set -euo pipefail

TOP="${1:-20}"
MIN_MS="${MIN_MS:-0}"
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

docker exec "$CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 <<SQL
-- 首次使用：启用扩展（需 shared_preload_libraries 已加载）
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

\pset pager off
\echo '===== 慢 SQL TOP（按平均耗时） ====='
SELECT
  round(total_exec_time)::bigint                                       AS total_ms,
  round(mean_exec_time, 1)                                             AS mean_ms,
  calls,
  round(100 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0), 1) AS cache_hit_pct,
  left(regexp_replace(query, '[\n\r\t ]+', ' ', 'g'), 120)             AS query
FROM pg_stat_statements
WHERE query NOT LIKE '%pg_stat_statements%'
  AND mean_exec_time >= ${MIN_MS}::double precision
ORDER BY mean_exec_time DESC
LIMIT ${TOP};

\echo ''
\echo '===== 累计耗时 TOP（按总耗时） ====='
SELECT
  round(total_exec_time)::bigint AS total_ms,
  calls,
  round(mean_exec_time, 1)       AS mean_ms,
  left(regexp_replace(query, '[\n\r\t ]+', ' ', 'g'), 120) AS query
FROM pg_stat_statements
WHERE query NOT LIKE '%pg_stat_statements%'
ORDER BY total_exec_time DESC
LIMIT 10;
SQL
